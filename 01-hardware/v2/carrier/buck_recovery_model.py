#!/usr/bin/env python3
"""How far does a 5 V rail overshoot when its buck recovers from a supply dip or an overload? (audit PCB-46)

    python buck_recovery_model.py

The overvoltage latch trips at 5.62 / 5.83 / 6.02 V (minimum / typical / maximum). It can't be set higher: the
Raspberry Pi 4's absolute maximum on its 5 V input is 6.0 V. Below it sits the TPS54560B's own overvoltage
comparator at 109 % of the reference (5.64 V on these rails). TI's datasheet (SLVSF00, 7.3.12) describes when a
healthy regulator gets there: after an overload, or a supply dip that left it running wide open, the error
amplifier is still at its limit when the output comes back, and the output overshoots until the loop catches up.

This is a cycle-by-cycle model of that recovery with the values in carrier_design.py: peak-current-mode control
(17 A/V), the transconductance error amplifier (350 uA/V, +-30 uA) with its R-C compensation, the command clamped
at the current limit (6.3 / 7.9 / 9.5 A), the 109 % comparator, a constant-current load. Each figure is the worst of
several instants within a switching period at which the supply can return. Slope compensation, the frequency
foldback and the 47 pF on COMP are left out, so read the result to +-0.1 V.

It is the pessimistic reading of the datasheet. The overview (7.1) also says "output overload conditions reset the
soft-start timer", and a recovery under soft start would not overshoot; it does not say what counts as an overload,
and 7.3.8 lists only EN and thermal shutdown as resets. So this is an estimate for planning the bench test (bring-up
step 3, bench test B3b), not a substitute for it. Takes about ten seconds.

Exit code 1 if a typical board's recovery peak comes within 0.15 V of the typical trip point.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import carrier_design as D  # noqa: E402
import check_pinmap as CP  # noqa: E402

GM_EA, I_EA_MAX, GM_PS = 350e-6, 30e-6, 17.0          # TPS54560B SLVSF00 6.5 / 6.6
I_LIMIT = (6.3, 7.9, 9.5)                             # current limit, all temperatures
OVP_ON, OVP_OFF = 1.09, 1.06                          # 7.3.12
V_DIODE, R_SWITCH = 0.5, 0.12
DIP_V, DIP_S = 4.7, 0.003                             # the bench test's 12 V -> ~4.7 V -> 12 V. The error amplifier
#                                                       is at its limit within 0.1 ms, so 3 ms of dip is as good as 100
PHASES = (0.0, 0.2, 0.4, 0.6, 0.8)                    # where in a switching period the supply comes back
MARGIN_V = 0.15


def stage(rail):
    by = {p["ref"]: p for p in D.PARTS}
    top, bot, rc, cc, rt, lref, caps = {
        "PI": ("R203", "R204", "R205", "C211", "R206", "L201", ("C206", "C207", "C208", "C209", "C210")),
        "ESP": ("R303", "R304", "R305", "C311", "R306", "L301", ("C306", "C307", "C308", "C309", "C310"))}[rail]
    ohm = lambda r: CP._ohms(by[r]["value"])
    return dict(k=1 + ohm(top) / ohm(bot), r4=ohm(rc), c5=CP._farads(by[cc]["value"]),
                fsw=92417.0 / (ohm(rt) / 1e3) ** 0.991 * 1e3, ind=float(by[lref]["value"].replace("uH", "")) * 1e-6,
                cout=sum(CP._farads(by[c]["value"]) for c in caps) * CP.COUT_DERATE)


def recovery_peak(s, load_a, i_limit, **kw):
    """Peak output voltage after the supply returns from DIP_V (or after an overload on the output is released)."""
    return max(_one_recovery(s, load_a, i_limit, phase=phase, **kw) for phase in PHASES)


def _one_recovery(s, load_a, i_limit, vin=12.0, vref=CP.BUCK_VREF[1], overload_ohm=None, phase=0.0):
    period = 1.0 / s["fsw"]
    vo, il = vref * s["k"], load_a
    vc5 = load_a / GM_PS
    t, peak, ovp = 0.0, 0.0, False
    t0, edge = 0.0005, 20e-6
    t1 = t0 + DIP_S + phase * period
    while t < t1 + 0.002:
        supply, load = vin, load_a
        if t0 <= t < t1:
            if overload_ohm is None:
                supply = DIP_V
            else:
                load += vo / overload_ohm
        elif t1 <= t < t1 + edge and overload_ohm is None:
            supply = DIP_V + (vin - DIP_V) * (t - t1) / edge
        vfb = vo / s["k"]
        ovp = vfb > OVP_ON * vref or (ovp and vfb > OVP_OFF * vref)
        i_ea = max(-I_EA_MAX, min(I_EA_MAX, GM_EA * (vref - vfb)))
        vcomp = vc5 + i_ea * s["r4"]
        clamp = i_limit / GM_PS
        if vcomp > clamp:
            vcomp, i_c5 = clamp, (clamp - vc5) / s["r4"]
        else:
            i_c5 = i_ea
        vc5 = min(vc5 + i_c5 * period / s["c5"], clamp)
        command = max(0.0, GM_PS * vcomp)
        on = not ovp and il < command
        dt = period / 40
        for _ in range(40):
            if on:
                il += (supply - il * R_SWITCH - vo) / s["ind"] * dt
                on = il < command
            else:
                il = max(0.0, il - (vo + V_DIODE) / s["ind"] * dt)
            vo = max(0.0, vo + (il - load) / s["cout"] * dt)
        t += period
        if t > t1:
            peak = max(peak, vo)
    return peak


def main():
    numbers = CP.power_numbers(D.PARTS)
    problems, corner = [], -1.0
    for rail, loads in (("PI", (0.5, 2.4)), ("ESP", (0.3, 1.0))):
        s = stage(rail)
        lo, typ, hi = numbers[f"ovp_trip_{rail}"]
        print(f"5V_{rail}: latch trips at {lo:.2f} / {typ:.2f} / {hi:.2f} V; the buck's own comparator at "
              f"{OVP_ON * CP.BUCK_VREF[1] * s['k']:.2f} V; {s['cout'] * 1e6:.0f} uF, {s['fsw'] / 1e3:.0f} kHz")
        for load in loads:
            dips = [recovery_peak(s, load, lim) for lim in I_LIMIT]
            over = recovery_peak(s, load, I_LIMIT[1], overload_ohm=0.5)
            worst = recovery_peak(s, load, I_LIMIT[2], vin=14.4, vref=CP.BUCK_VREF[2] * 1.017)
            print(f"   load {load:.1f} A: after a dip to {DIP_V} V  {dips[0]:.2f} / {dips[1]:.2f} / {dips[2]:.2f} V "
                  f"(current limit {I_LIMIT[0]} / {I_LIMIT[1]} / {I_LIMIT[2]} A);  after a 0.5 ohm overload "
                  f"{over:.2f} V;  every tolerance high {worst:.2f} V")
            if max(dips[1], over) > typ - MARGIN_V:
                problems.append(f"5V_{rail} at {load} A: a typical board recovers to {max(dips[1], over):.2f} V, "
                                f"within {MARGIN_V} V of the typical trip at {typ:.2f} V")
            corner = max(corner, worst - lo)
    if corner > 0:
        print(f"note: with every tolerance against it a board's recovery passes the lowest trip point by up to "
              f"{corner:.2f} V: what the bench test is for")
    for msg in problems:
        print("PROBLEM: " + msg)
    print("OK: a typical board's recovery stays clear of a typical latch" if not problems
          else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
