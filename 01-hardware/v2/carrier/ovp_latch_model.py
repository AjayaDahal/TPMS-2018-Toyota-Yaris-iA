#!/usr/bin/env python3
"""DC model of the carrier's overvoltage latch (Q103 / Q104 / Q105 with R110, R114, R115...), audit PCB-44.

    python ovp_latch_model.py            # the values in carrier_design.py
    python ovp_latch_model.py --rev-a    # the first release: R110 4.7k, R115 330, R114 10k

It answers three questions, over battery voltage and temperature:
  1. How much cathode current must the two CJ431s sink together before the latch sets? That has to stay above
     their own bias current (JSCJ datasheet: ~45 uA typ. each at a healthy rail, 0.45 mA typ. / 1 mA max. at the
     knee), or the latch trips without an overvoltage.
  2. Does a tripped CJ431 (cathode at ~2 V) turn Q102 off?
  3. Does the latch then hold by itself, and from which battery voltage?
Ebers-Moll transistors (MMBT5401, MMBT5551), solved by a damped Newton iteration. Needs numpy. Exit code 1 if the
latch would set below MIN_FIRE_A, a trip would not open Q102, or the latch would not hold at the bucks' 8.0 V
start threshold.
"""
import argparse
import itertools
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import carrier_design as D  # noqa: E402

K_B, Q_E, EG = 1.380649e-23, 1.602176634e-19, 1.11
MIN_FIRE_A = 1.25e-3        # one CJ431 at its 1 mA maximum knee current plus the other idling
BUCK_START_V = 8.0          # R207/R208 and R307/R308
REV_A = {"R110": "4.7k", "R115": "330", "R114": "10k"}
NODES = ("T", "B3", "B5", "L", "N", "C4", "G")     # OVP_TRIG, Q103_B, Q105_B, OVP_LATCH, OVP_B_N, Q104_C, Q102_G


def ohms(value):
    mult = {"m": 1e-3, "k": 1e3, "M": 1e6}.get(value[-1])
    return float(value[:-1]) * mult if mult else float(value)


def resistors(overrides=None):
    values = {p["ref"]: p["value"] for p in D.PARTS}
    values.update(overrides or {})
    return {r: ohms(values[r]) for r in ("R108", "R109", "R110", "R112", "R113", "R114", "R115", "R116", "R117",
                                         "R118", "R119")}


def bjt(vbe, vbc, i_s, bf, br, vt):
    """Transport model, NPN signs: (collector current, base current)."""
    fwd = i_s * np.expm1(np.clip(vbe / vt, -60, 40))
    rev = i_s * np.expm1(np.clip(vbc / vt, -60, 40))
    return fwd - rev - rev / br, fwd / bf + rev / br


def solve(vrp, r, temp_c, x0, sink=0.0, k_clamp=None, hfe=150.0):
    """Node voltages for a 431 sinking `sink` amps from OVP_K, or holding OVP_K at k_clamp volts. None: no
    solution from this start."""
    t = temp_c + 273.15
    vt = K_B * t / Q_E
    scale = (t / 298.15) ** 3 * np.exp(EG * Q_E / K_B * (1 / 298.15 - 1 / t))
    is_p, is_n = 21.5e-15 * scale, 2.5e-15 * scale

    def f(x):
        tt, b3, b5, lat, n, c4, g = x
        i_k = sink if k_clamp is None else max((tt - k_clamp) / r["R115"], 0.0)
        ic3, ib3 = bjt(vrp - b3, lat - b3, is_p, hfe, 4.0, vt)         # Q103, PNP: emitter 12V_RP, collector OVP_LATCH
        ic5, ib5 = bjt(vrp - b5, g - b5, is_p, hfe, 4.0, vt)           # Q105, PNP: collector Q102_G
        ic4, ib4 = bjt(n, n - c4, is_n, hfe, 3.0, vt)                  # Q104, NPN: emitter GND
        return np.array([
            (vrp - tt) / r["R110"] - i_k - (tt - b3) / r["R116"] - (tt - b5) / r["R117"] - (tt - c4) / r["R114"],
            (tt - b3) / r["R116"] + ib3,
            (tt - b5) / r["R117"] + ib5,
            ic3 - (lat - n) / r["R112"] - lat / (r["R118"] + r["R119"]),
            (lat - n) / r["R112"] - n / r["R113"] - ib4,
            (tt - c4) / r["R114"] - ic4,
            (vrp - g) / r["R108"] + ic5 - g / r["R109"],
        ])

    x = np.array(x0, dtype=float)
    fx = f(x)
    for _ in range(400):
        if np.max(np.abs(fx)) < 1e-12:
            break
        jac = np.empty((7, 7))
        for j in range(7):
            xp = x.copy()
            xp[j] += 1e-7
            jac[:, j] = (f(xp) - fx) / 1e-7
        try:
            step = np.clip(np.linalg.solve(jac, -fx), -0.2, 0.2)
        except np.linalg.LinAlgError:
            return None
        lam = 1.0
        while True:
            xn = x + lam * step
            fn = f(xn)
            if np.max(np.abs(fn)) < np.max(np.abs(fx)) or lam < 2e-4:
                break
            lam /= 2
        x, fx = xn, fn
    if np.max(np.abs(fx)) > 1e-9:
        return None
    s = dict(zip(NODES, x))
    s["vgs_q102"] = s["G"] - vrp
    s["i_k"] = sink if k_clamp is None else max((s["T"] - k_clamp) / r["R115"], 0.0)
    s["p"] = {"R110": (vrp - s["T"]) ** 2 / r["R110"], "R114": (s["T"] - s["C4"]) ** 2 / r["R114"],
              "R115": s["i_k"] ** 2 * r["R115"]}
    return s


def latched(s, vrp):
    return s is not None and s["L"] > vrp - 1.0 and s["vgs_q102"] > -0.5


def fire_current(vrp, r, temp_c):
    """The 431s' total cathode current at which the un-latched state is lost."""
    x = [vrp, vrp, vrp, 0.0, 0.0, vrp, vrp * r["R109"] / (r["R108"] + r["R109"])]
    for sink in np.arange(0, 8e-3, 2e-6):
        s = solve(vrp, r, temp_c, x, sink=sink)
        if s is None or s["L"] > 1.0:
            return sink
        x = [s[k] for k in NODES]
    raise RuntimeError("the latch does not set below 8 mA")


def latched_state(vrp, r, temp_c, hfe, k_clamp=None):
    """The latched solution, if there is one: tried from several starting points."""
    for vbe, drop in itertools.product((0.60, 0.68, 0.76, 0.84), (0.7, 0.9, 1.3, 2.0)):
        s = solve(vrp, r, temp_c, [vrp - drop, vrp - vbe, vrp - vbe, vrp - 0.1, vbe, 0.1, vrp - 0.1],
                  k_clamp=k_clamp, hfe=hfe)
        if latched(s, vrp):
            return s
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rev-a", action="store_true", help="model the first release's resistor values")
    args = ap.parse_args()
    r = resistors(REV_A if args.rev_a else None)
    print(f"R110 {r['R110']:g} R, R115 {r['R115']:g} R, R114 {r['R114']:g} R" + (" (rev A)" if args.rev_a else ""))
    problems = []

    print("1. the latch sets at this total CJ431 cathode current:")
    for temp in (-20, 25, 60, 85):
        fire = [fire_current(v, r, temp) for v in (9.0, 12.0, 14.4)]
        print(f"   {temp:4d} C: " + "  ".join(f"{v:4.1f} V {i * 1e3:5.2f} mA" for v, i in zip((9.0, 12.0, 14.4), fire)))
        if min(fire) < MIN_FIRE_A:
            problems.append(f"sets at {min(fire) * 1e3:.2f} mA at {temp} C: below the 431s' bias "
                            f"({MIN_FIRE_A * 1e3:.2f} mA worst case)")

    print("2. a tripped CJ431 (cathode at 2.0 V), gain 60:")
    for vrp in (6.0, 8.0, 12.0, 14.4, 35.5):
        s = latched_state(vrp, r, 25, 60.0, k_clamp=2.0)
        if s is None:
            print(f"   {vrp:4.1f} V: Q102 stays ON")
            problems.append(f"a trip does not open Q102 at {vrp} V")
            continue
        print(f"   {vrp:4.1f} V: Q102 off (Vgs {s['vgs_q102']:+.2f} V), {s['i_k'] * 1e3:4.1f} mA through the 431, "
              + ", ".join(f"{k} {p * 1e3:.0f} mW" for k, p in s["p"].items()))

    print("3. the latch holds by itself (gain 60):")
    for temp in (-20, 25, 85):
        holds = {v: latched_state(v, r, temp, 60.0) for v in (4.0, 5.0, 6.0, 7.0, 8.0, 12.0, 14.4)}
        print(f"   {temp:4d} C: " + "  ".join(f"{v:g} V {'yes' if s else 'NO'}" for v, s in holds.items()))
        if not holds[BUCK_START_V]:
            problems.append(f"does not hold at {BUCK_START_V} V at {temp} C, where the bucks can restart")
        if temp == 25:
            s = holds[14.4]
            print("          latched at 14.4 V: " + ", ".join(f"{k} {p * 1e3:.0f} mW" for k, p in s["p"].items()
                                                              if k != "R115"))
    for msg in problems:
        print("PROBLEM: " + msg)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
