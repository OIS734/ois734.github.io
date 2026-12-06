#!/usr/bin/env python3
"""Checks a candidate fuel-prices.json against the one on main. Exit 0 = safe to merge."""
import json, re, sys
cand, main_ = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
STATES = {"NSW","QLD","VIC","WA","SA","TAS","NT","ACT"}
errs = []
if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", str(cand.get("updated",""))): errs.append("bad 'updated'")
elif cand["updated"] < main_["updated"]: errs.append("'updated' is older than the file on main")
p = cand.get("prices", {})
if set(p) != STATES: errs.append(f"states must be exactly {sorted(STATES)}")
for st in STATES & set(p):
    for k, lo, hi in (("ulp", 1.5, 3.5), ("diesel", 1.5, 3.8)):
        v = p[st].get(k)
        if not isinstance(v, (int, float)) or not lo <= v <= hi: errs.append(f"{st} {k}={v} outside {lo}-{hi}"); continue
        old = main_["prices"].get(st, {}).get(k)
        if old and abs(v/old - 1) > 0.15: errs.append(f"{st} {k} moved {old}->{v} (>15%)")
print("\n".join(errs) if errs else "valid")
sys.exit(1 if errs else 0)
