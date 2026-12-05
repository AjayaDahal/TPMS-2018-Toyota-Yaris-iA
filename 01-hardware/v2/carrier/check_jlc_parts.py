#!/usr/bin/env python3
"""Ask JLCPCB's parts catalogue about every LCSC number the carrier's BOM uses: is it still the part the design
names, in the assembly-library class the BOM says (basic / preferred / extended), in stock, and a part Economic
PCBA takes?

    python check_jlc_parts.py                 # the default (full) BOM and the hand-solder parts
    python check_jlc_parts.py --variant lite  # a variant's BOM (carrier_variants.py)
    python check_jlc_parts.py --boards 2      # boards to assemble (default 2): stock is judged against it

Run it right before you pay (PREMORTEM_v2.md, gate G8; PCB-P8, PCB-P12): a part that turned "extended" adds a
fee and can push the order over the $59.00 shipping threshold, and a part that ran out of stock stalls it. It
needs internet access and uses the same public search the JLCPCB parts page uses (no account). Nothing is
written. Exit code 1 if a part is missing, is another part, changed class, has less than MIN_STOCK_FACTOR
times the quantity the order needs, or carries the catalogue's mark of a Standard-PCBA-only part.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carrier_design as D  # noqa: E402

PROD = os.path.normpath(os.path.join(HERE, "..", "..", "..", "03-manufacturing", "v2_carrier"))
API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 "
                         "Safari/537.36", "Accept": "application/json, text/plain, */*",
           "Content-Type": "application/json", "Origin": "https://jlcpcb.com"}
MIN_STOCK_FACTOR = 20          # warn below 20 x the order's quantity: the stock can be gone within days
ECONOMIC_TYPE = 0              # "componentProductType" of a part Economic PCBA takes. Not documented by JLCPCB: read
#                                off the catalogue on 2026-12-04, where all 64 of this board's parts and other ordinary
#                                parts (RP2040, USB-C sockets) are 0 and the ESP32-WROOM modules, which JLCPCB
#                                assembles in Standard PCBA only, are 2


def lookup(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 25, "searchSource": "search"}).encode()
    req = urllib.request.Request(API, data=body, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.load(r)
    items = ((data.get("data") or {}).get("componentPageInfo") or {}).get("list") or []
    return next((c for c in items if c.get("componentCode") == code), None)


def library_class(c):
    if c.get("componentLibraryType") == "base":
        return "basic"
    return "preferred" if c.get("preferredComponentFlag") else "extended"


def norm(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", help="check this assembly variant's BOM instead of the default one")
    ap.add_argument("--boards", type=int, default=2)
    args = ap.parse_args()
    bom = os.path.join(PROD, f"{D.PROJECT}_bom_jlcpcb.csv") if not args.variant else os.path.join(
        PROD, "variants", args.variant, f"{D.PROJECT}_{args.variant}_bom_jlcpcb.csv")
    with open(bom, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    want = [(r["LCSC Part #"], r["Library"], int(r["Qty"]), r["Designator"].split(",")[0], r["Comment"]) for r in rows]
    hand = {}
    for ref, text in D.HAND.items():
        for code in re.findall(r"\bC\d{4,}\b", text):
            hand.setdefault(code, []).append(ref)
    problems, notes, fees, standard_only = [], [], 0, []
    print(f"{os.path.relpath(bom, PROD)}: {len(want)} lines, {sum(q for _, _, q, _, _ in want)} parts a board, "
          f"{args.boards} boards")
    for code, claimed, qty, first, comment in want:
        c = lookup(code)
        time.sleep(0.4)
        if c is None:
            problems.append(f"{code} ({comment}, {first}...): not in JLCPCB's assembly catalogue")
            continue
        actual = library_class(c)
        stock = c.get("stockCount") or 0
        need = qty * args.boards
        model = str(c.get("componentModelEn"))
        fees += actual == "extended"
        expect = D.MPN.get(code, "")
        if expect and norm(expect.split()[-1]) not in norm(model) and norm(model) not in norm(expect):
            problems.append(f"{code}: the catalogue says {model}, the design {expect}")
        if actual != claimed:
            problems.append(f"{code} {model}: BOM says {claimed}, JLCPCB says {actual}")
        if c.get("componentProductType") != ECONOMIC_TYPE:
            standard_only.append(code)
            problems.append(f"{code} {model}: the catalogue types it {c.get('componentProductType')!r}, as it does its "
                            "Standard-PCBA-only parts: check that Economic assembly still takes it")
        if stock < need:
            problems.append(f"{code} {model}: stock {stock}, the order needs {need}")
        elif stock < need * MIN_STOCK_FACTOR:
            problems.append(f"{code} {model}: stock {stock} is under {MIN_STOCK_FACTOR} x the {need} needed")
        elif stock < 2000:
            notes.append(f"{code} {model}: stock {stock}")
        print(f"  {code:10s} {model[:28]:28s} {str(c.get('componentSpecificationEn'))[:16]:16s} {actual:9s} "
              f"stock {stock:>9}  x{qty}")
    print(f"extended-fee lines by JLCPCB's count: {fees}")
    print("Economic PCBA: " + ("every line carries the catalogue's ordinary part type" if not standard_only else
                               f"{len(standard_only)} line(s) typed like Standard-only parts"))
    if not args.variant:
        print("hand-soldered parts (bought from LCSC; JLCPCB's stock shown as a hint):")
        for code, refs in sorted(hand.items()):
            c = lookup(code)
            time.sleep(0.4)
            print(f"  {code:10s} {str(c.get('componentModelEn') if c else 'NOT FOUND')[:28]:28s} "
                  f"stock {(c or {}).get('stockCount', 0):>9}  {', '.join(refs)}")
            if c is None:
                problems.append(f"{code} ({', '.join(refs)}): not found")
    for n in notes:
        print("note: low stock: " + n)
    for p in problems:
        print("PROBLEM: " + p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
