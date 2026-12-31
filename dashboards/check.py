"""Runs every panel's query through Grafana and prints what comes back. Some days have no rows left out, so that panel can be empty. python3 check.py [day] [-v]"""
import calendar, json, pathlib, sys, time, urllib.error, urllib.request, concurrent.futures as cf
B = "http://localhost:8097"; V = {"day": next((a for a in sys.argv[1:] if a[0] != "-"), "2026-05-13"), "city": "San Francisco", "camera": "sf_speed:MTAF037"}
SR = "'chi_speed','chi_red','sf_speed','act_fixed'"
def one(d, p):
    q = dict(p["targets"][0]); s = q["rawSql"].replace("$source", SR)
    for k, v in V.items(): s = s.replace("$" + k, v)
    q |= {"rawSql": s, "maxDataPoints": 1000, "intervalMs": 86400000}
    ms = lambda t: str(calendar.timegm(time.strptime(t, "%Y-%m-%dT%H:%M:%SZ")) * 1000)
    r = urllib.request.Request(B + "/api/ds/query", json.dumps({"queries": [q], "from": ms(d["time"]["from"]), "to": ms(d["time"]["to"])}).encode(), {"Content-Type": "application/json"})
    t = time.time()
    try: body = json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e: body = json.loads(e.read())
    a = body.get("results", {}).get("A", {}); f = a.get("frames") or [{}]
    vals = f[0].get("data", {}).get("values", [])
    n = len(vals[0]) if vals else 0
    first = {c["name"]: v[0] for c, v in zip(f[0].get("schema", {}).get("fields", []), vals) if v}
    return d["title"], p["title"], len(f), n, round(time.time() - t, 2), a.get("error") or body.get("message") or "", first
jobs = [(d, p) for f in sorted(pathlib.Path(__file__).parent.glob("dashboards/*.json")) for d in [json.loads(f.read_text())] for p in d["panels"] if p.get("targets")]
bad = 0
with cf.ThreadPoolExecutor(4) as ex:
    for t, p, fr, n, s, err, first in ex.map(lambda j: one(*j), jobs):
        bad += bool(err) or n == 0
        print(("ERROR " if err else "EMPTY " if n == 0 else "ok    ") + f"{t[:3]} {p[:52]:52} frames={fr} rows={n} {s}s {err[:200]}")
        if "-v" in sys.argv: print("        ", str(first)[:330])
print(len(jobs), "panels,", bad, "to look at")
