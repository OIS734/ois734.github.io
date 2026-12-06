#!/usr/bin/env python3
"""Reads AIP weekly retail State Average prices (public, no sign-up) and writes fuel-prices.json.
Usage: python3 fetch_prices.py CURRENT_FILE OUTPUT_FILE
Exit 0 = output written. Exit 2 = nothing safe to publish (see REPORT lines)."""
import json, re, sys, urllib.parse, urllib.request
from datetime import date, datetime, timedelta

BASE = "https://aip.com.au/pricing/"
PAGES = {  # state: (petrol page, diesel page, row label)
 "NSW": ("petrol/new-south-wales-act-retail-petrol-prices", "diesel/new-south-wales-act-retail-diesel-prices", "State Average"),
 "ACT": ("petrol/new-south-wales-act-retail-petrol-prices", "diesel/new-south-wales-act-retail-diesel-prices", "Canberra"),
 "QLD": ("petrol/queensland-retail-petrol-prices", "diesel/queensland-retail-diesel-fuel-prices", "State Average"),
 "VIC": ("petrol/victorian-retail-petrol-prices", "diesel/victorian-retail-diesel-prices", "State Average"),
 "WA":  ("petrol/western-australian-retail-petrol-prices", "diesel/western-australia-retail-diesel-prices", "State Average"),
 "SA":  ("petrol/south-australian-retail-petrol-prices", "diesel/south-australian-retail-diesel-prices", "State Average"),
 "TAS": ("petrol/tasmania-retail-petrol-prices", "diesel/tasmania-retail-diesel-prices", "State Average"),
 "NT":  ("petrol/northern-territory-retail-petrol-prices", "diesel/northern-territory-retail-diesel-prices", "State Average"),
}
MAX_MOVE = 0.12      # a state moving more than 12% in one step is not published
MAX_AGE_DAYS = 10    # AIP week older than this = stale, nothing published
UA = {"User-Agent": "Mozilla/5.0"}

def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers=UA)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")

def text(html):
    html = re.sub(r"(?s)<(script|style).*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))

def table(slug):
    url = BASE + slug + "/"
    m = re.search(r"post_id:\s*'(\d+)'", get(url))
    if not m: raise RuntimeError("no post_id on " + slug)
    body = urllib.parse.urlencode({"action": "load_fuel_table", "post_id": m.group(1), "current_url": url}).encode()
    return text(get("https://aip.com.au/wp-admin/admin-ajax.php", body))

def week_end(t):
    m = re.search(r"Week ending \w+, (\d+)(?:st|nd|rd|th) (\w+) (\d{4})", t)
    if not m: raise RuntimeError("no 'Week ending' date")
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %B %Y").date()

def row(t, label):
    m = re.search(re.escape(label) + r"\s+(\d{3}\.\d)\b", t)
    if not m: raise RuntimeError("no row " + label)
    return round(float(m.group(1)) / 100, 3)

def main(cur_path, out_path):
    cur = json.load(open(cur_path))["prices"]
    prices, report, weeks, cache = {}, [], set(), {}
    for st, (pp, dp, label) in PAGES.items():
        try:
            for slug in (pp, dp):
                if slug not in cache: cache[slug] = table(slug)
            wk = {week_end(cache[pp]), week_end(cache[dp])}; weeks |= wk
            new = {"ulp": row(cache[pp], label), "diesel": row(cache[dp], label)}
        except Exception as e:
            report.append(f"{st}: could not read ({e}); kept old value"); prices[st] = cur[st]; continue
        for k in ("ulp", "diesel"):
            if abs(new[k] / cur[st][k] - 1) > MAX_MOVE:
                report.append(f"{st} {k}: {cur[st][k]} -> {new[k]} is a move over {int(MAX_MOVE*100)}%; kept old value")
                new[k] = cur[st][k]
        prices[st] = new
    if not weeks:
        print("REPORT: AIP unreachable or unreadable; nothing published"); sys.exit(2)
    newest = max(weeks)
    if date.today() - newest > timedelta(days=MAX_AGE_DAYS):
        print(f"REPORT: newest AIP week ends {newest}, older than {MAX_AGE_DAYS} days; nothing published"); sys.exit(2)
    if prices == cur:
        report.append("No change from the current file.")
    out = {"updated": date.today().isoformat() + "T00:00:00Z",
           "week_ending": newest.isoformat(),
           "source": "Australian Institute of Petroleum weekly retail State Averages (ULP, diesel); ACT = Canberra. Indicative only.",
           "prices": prices}
    json.dump(out, open(out_path, "w"), indent=2); open(out_path, "a").write("\n")
    for r in report: print("REPORT:", r)
    print("OK: wrote", out_path, "week ending", newest)

main(sys.argv[1], sys.argv[2])
