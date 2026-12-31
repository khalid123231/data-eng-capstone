"""Writes the dashboards in dashboards/. Run it after a change: python3 build.py"""
import json, pathlib
HERE = pathlib.Path(__file__).parent
ALERTS = (HERE / "../sql/alerts.sql").read_text().strip().rstrip(";")  # the demo's own rule
BLUE, GREY = "#257de0", "#a3a3a0"
STATUS = {"silent": ("#f18a59", "◆ silent"), "spike": ("#fbb315", "▲ spike"), "normal": ("#0aac23", "● normal"),
          "too few": ("#a3a3a0", "· too few"), "new": ("#d3d3ce", "▪ new")}
SRC = {"chi_speed": ("Chicago speed", "#257de0"), "chi_red": ("Chicago red light", "#00b894"),
       "sf_speed": ("San Francisco speed", "#6a4ce2"), "act_fixed": ("Canberra", "#ee7fac")}
NAME = "CASE {c} " + " ".join(f"WHEN '{k}' THEN '{v[0]}'" for k, v in SRC.items()) + " END"
src = lambda c="source": NAME.format(c=c)
PG = {"type": "grafana-postgresql-datasource", "uid": "cameras"}
AF = {"type": "grafana-postgresql-datasource", "uid": "airflow"}
T = "day::timestamp AT TIME ZONE 'UTC' AS time"
smap = [{"type": "value", "options": {k: {"color": c, "text": t, "index": i} for i, (k, (c, t)) in enumerate(STATUS.items())}}]
fixed = lambda n, c: {"matcher": {"id": "byName", "options": n}, "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
prop = lambda n, **k: {"matcher": {"id": "byName", "options": n}, "properties": [{"id": i.replace("__", "."), "value": v} for i, v in k.items()]}
STATCOL = [fixed(k, v[0]) for k, v in STATUS.items()]
SRCCOL = [fixed(*v) for v in SRC.values()]
cellstatus = prop("status", mappings=smap, custom__cellOptions={"type": "color-background", "mode": "basic"}, custom__width=110)
camlink = [{"title": "Open this camera", "url": "/d/camera/4-one-camera?var-camera=${__data.fields.camera_id}"}]


class Dash:
    def __init__(s, uid, title, desc, vars=(), time=("2026-05-01T00:00:00Z", "2026-05-31T23:59:59Z"), picker=False):
        s.d = dict(uid=uid, title=title, description=desc, tags=["camera-health"], timezone="utc", schemaVersion=41, editable=True, graphTooltip=1,
                   time={"from": time[0], "to": time[1]}, timepicker={"hidden": not picker}, refresh="", templating={"list": list(vars)},
                   links=[{"type": "dashboards", "tags": ["camera-health"], "asDropdown": False, "title": "", "includeVars": False, "keepTime": False}], panels=[])
        s.x = s.y = s.h = 0

    def add(s, kind, title, sql, w, h, desc="", ds=PG, fmt="table", opts=None, defaults=None, over=None, tf=None):
        if s.x + w > 24: s.x, s.y, s.h = 0, s.y + s.h, 0
        p = dict(id=len(s.d["panels"]) + 1, type=kind, title=title, description=desc, gridPos=dict(x=s.x, y=s.y, w=w, h=h),
                 options=opts or {}, fieldConfig={"defaults": defaults or {}, "overrides": over or []})
        if sql: p |= dict(datasource=ds, targets=[dict(refId="A", datasource=ds, rawSql=sql.strip(), format=fmt, rawQuery=True, editorMode="code")])
        if tf: p["transformations"] = tf
        s.d["panels"].append(p); s.x += w; s.h = max(s.h, h)

    def text(s, md, h=3, w=24): s.add("text", "", None, w, h, opts={"mode": "markdown", "content": md})

    def stats(s, sql, w=24, h=4, title="", desc="", ds=PG, defaults=None, over=None, fields=""):
        s.add("stat", title, sql, w, h, desc, ds, defaults=defaults, over=over, opts={"colorMode": "none", "graphMode": "none", "justifyMode": "center", "textMode": "value_and_name",
              "orientation": "vertical", "reduceOptions": {"calcs": ["lastNotNull"], "fields": fields or "/.*/", "values": False}})

    def table(s, title, sql, w, h, desc="", over=None, ds=PG, defaults=None):
        s.add("table", title, sql, w, h, desc, ds, over=over, defaults=defaults or {"custom": {"filterable": False}}, opts={"cellHeight": "sm", "showHeader": True})

    def lines(s, title, sql, w, h, desc="", over=None, bars=False, stack=False, unit="short", points=False, legend=True, ds=PG, minmax=None):
        c = {"drawStyle": "bars" if bars else "line", "lineWidth": 0 if bars else 2, "fillOpacity": 100 if bars else 0, "barWidthFactor": .7, "showPoints": "always" if points else "never",
             "pointSize": 6, "stacking": {"mode": "normal" if stack else "none", "group": "A"}, "spanNulls": False, "axisSoftMin": 0}
        s.add("timeseries", title, sql, w, h, desc, ds, fmt="time_series", over=over, defaults={"custom": c, "unit": unit, "color": {"mode": "fixed", "fixedColor": BLUE}, **(minmax or {})},
              opts={"legend": {"showLegend": legend, "displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi", "sort": "none"}})

    def bars(s, title, sql, w, h, x, desc="", over=None, horizontal=False, stack="none", legend=False, unit="short", ds=PG, values="auto", colorby=None):
        o = {"xField": x, "orientation": "horizontal" if horizontal else "vertical", "stacking": stack, "showValue": values, "barWidth": .75, "barRadius": .1, "groupWidth": .8,
             "legend": {"showLegend": legend, "displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}, "xTickLabelRotation": 0}
        if colorby: o["colorByField"] = colorby
        s.add("barchart", title, sql, w, h, desc, ds, over=over, opts=o, defaults={"unit": unit, "color": {"mode": "fixed", "fixedColor": BLUE}, "custom": {"fillOpacity": 100, "lineWidth": 0, "axisSoftMin": 0}})

    def save(s, f): (HERE / "dashboards" / f).write_text(json.dumps(s.d, indent=1, ensure_ascii=False))


def var(name, label, sql, cur, text=None, multi=False):
    if multi: c = {"text": ["All"], "value": ["$__all"]}
    else: c = {"text": text or cur, "value": cur}
    return dict(name=name, label=label, type="query", datasource=PG, query=sql, definition=sql, refresh=1, sort=0, multi=multi, includeAll=multi, current=c, options=[])

DAY = var("day", "Day", "SELECT DISTINCT day::text FROM capstone.camera_daily ORDER BY 1 DESC", "2026-05-13")
CITY = var("city", "City", "SELECT DISTINCT city FROM capstone.camera_daily ORDER BY 1", "San Francisco")
SOURCES = var("source", "Source", f"SELECT DISTINCT {src()} AS __text, source AS __value FROM capstone.camera_daily ORDER BY 1", None, multi=True)
CAMERA = var("camera", "Camera", "SELECT DISTINCT coalesce(address, '(no address)') || ' · ' || camera_id AS __text, camera_id AS __value FROM capstone.camera_daily ORDER BY 1",
             "sf_speed:MTAF037", "EB 467 BRYANT ST · sf_speed:MTAF037")
statuscounts = ", ".join(f"count(*) FILTER (WHERE status = '{k}') AS \"{k}\"" for k in STATUS)
READ = {"citywide": ("#dc3c3d", "✖ Citywide: check the source"), "area quiet": ("#f18a59", "◆ Area quiet: look for something local"), "probably schools closed": ("#a3a3a0", "Probably schools closed: no alert")}
readcol = prop("what it means", mappings=[{"type": "value", "options": {k: {"color": c, "text": t} for k, (c, t) in READ.items()}}], custom__cellOptions={"type": "color-text"})

# 1 ------------------------------------------------------------------ one day
d = Dash("today", "1 · What to check today", "Which cameras went quiet or spiked on one day, and is it one camera, an area or a whole city?", [DAY, CITY])
d.stats(f"SELECT {statuscounts}, count(*) AS \"all cameras\" FROM capstone.camera_daily WHERE day = '$day' AND city = '$city'", title="$city on $day")
d.table("How wide is the silence? (every city)", f"""SELECT {src()} AS cameras, reading AS "what it means", place, silent, judged FROM ({ALERTS}) a
WHERE day = '$day' ORDER BY reading = 'probably schools closed', reading <> 'citywide', silent DESC""", 24, 6,
        "Uses the demo's own rule (sql/alerts.sql). Read this first: if a whole source is silent, check the source before sending a crew.", [readcol, prop("silent", custom__width=90), prop("judged", custom__width=90)])
d.add("geomap", "Where they are: $city", """
WITH d AS (SELECT * FROM capstone.camera_daily WHERE day = '$day' AND city = '$city'),
p AS (SELECT d.*, l.latitude, l.longitude FROM d CROSS JOIN LATERAL (
  SELECT latitude, longitude FROM own.camera_days s WHERE s.camera_id = d.camera_id AND latitude IS NOT NULL ORDER BY violation_date DESC LIMIT 1) l)
SELECT status, address, coalesce(area, '-') AS area, violations AS today, usual, camera_id, latitude,
       longitude + 0.0015 * (row_number() OVER (PARTITION BY round(latitude::numeric, 3), round(longitude::numeric, 3) ORDER BY camera_id) - 1) AS longitude
FROM p ORDER BY status IN ('silent', 'spike'), status""", 13, 17, "Two cameras often share a pole. They are drawn side by side so you can see both.",
      over=[prop("status", mappings=smap, links=camlink), prop("latitude", custom__hideFrom={"tooltip": True, "viz": False, "legend": False}), prop("longitude", custom__hideFrom={"tooltip": True, "viz": False, "legend": False})],
      opts={"view": {"id": "fit", "allLayers": True, "padding": 8, "lat": 37.77, "lon": -122.44, "zoom": 12}, "basemap": {"type": "default", "name": "Map"}, "tooltip": {"mode": "details"},
            "controls": {"showZoom": True, "mouseWheelZoom": False, "showAttribution": True},
            "layers": [{"type": "markers", "name": "Cameras", "location": {"mode": "coords", "latitude": "latitude", "longitude": "longitude"}, "tooltip": True,
                        "config": {"showLegend": False, "style": {"color": {"field": "status", "fixed": BLUE}, "size": {"fixed": 6, "min": 4, "max": 12}, "opacity": 1,
                                                                 "symbol": {"mode": "fixed", "fixed": "img/icons/marker/circle.svg"}, "lineWidth": 1}}}]})
d.table("Silent and spiking cameras, furthest from usual first", """SELECT address, status, violations AS today, usual, coalesce(area, '-') AS area, camera_id FROM capstone.camera_daily
WHERE day = '$day' AND city = '$city' AND status IN ('silent', 'spike') ORDER BY gap DESC""", 11, 17, "Click an address to see that camera's history.",
        [cellstatus, prop("address", links=camlink, custom__width=210), prop("today", custom__width=70), prop("usual", custom__width=70), prop("camera_id", custom__hideFrom={"viz": True}, custom__hidden=True)])
d.save("1-today.json")

# 2 ------------------------------------------------------------------ the month
W = "$__timeFilter(day::timestamp AT TIME ZONE 'UTC') AND source IN ($source)"
d = Dash("month", "2 · How the month went", "Every day side by side, so a bad day stands out.", [SOURCES], picker=True)
d.lines("Cameras by status, each day", f"SELECT {T}, {statuscounts} FROM capstone.camera_daily WHERE {W} GROUP BY day ORDER BY 1", 24, 9, over=STATCOL, bars=True, stack=True)
d.lines("Share of judged cameras that were silent", f"""SELECT {T}, {src()} AS metric, 100.0 * count(*) FILTER (WHERE status = 'silent') / nullif(count(*), 0) AS " " FROM capstone.camera_daily
WHERE {W} AND status IN ('silent', 'spike', 'normal') AND schedule = 'every day' GROUP BY day, source HAVING count(*) >= 20 ORDER BY 1""", 12, 9,
        "Only cameras that work every day, and only days with at least 20 judged cameras. Above 20% the demo calls it citywide. A gap in a line means too few cameras could be judged.",
        over=SRCCOL, unit="percent", points=True, minmax={"max": 100, "min": 0})
d.table("What the demo raised", f"""SELECT day::text AS day, {src()} AS cameras, reading AS "what it means", place, silent, judged FROM ({ALERTS}) a WHERE {W} ORDER BY day, reading""", 12, 9,
        over=[readcol, prop("day", custom__width=95), prop("silent", custom__width=65), prop("judged", custom__width=65)])
for k, (n, c) in SRC.items():
    d.lines(f"{n}: counted and usual", f"""SELECT {T}, sum(violations) AS counted, sum(usual) AS usual FROM capstone.camera_daily
WHERE $__timeFilter(day::timestamp AT TIME ZONE 'UTC') AND source = '{k}' GROUP BY day ORDER BY 1""", 12, 7, "Usual adds up each camera's own usual for that weekday.", over=[fixed("counted", BLUE), fixed("usual", GREY)])
d.table("Cameras that were silent most often", f"""SELECT address, {src()} AS cameras, count(*) FILTER (WHERE status = 'silent') AS "days silent", count(*) AS "days in the table",
round(avg(usual)::numeric, 1) AS "average usual", max(day) FILTER (WHERE violations > 0)::text AS "last day it counted", camera_id FROM capstone.camera_daily WHERE {W}
GROUP BY camera_id, address, source HAVING count(*) FILTER (WHERE status = 'silent') > 0 ORDER BY 3 DESC, 5 DESC LIMIT 100""", 24, 10,
        over=[prop("address", links=camlink), prop("camera_id", custom__hidden=True, custom__hideFrom={"viz": True})])
d.save("2-month.json")

# 3 ------------------------------------------------------------------ the rules' blind spots
d = Dash("missed", "3 · What the rules miss", "Where the simple rules give no verdict, or the wrong one.", [{**DAY, "current": {"text": "2026-05-25", "value": "2026-05-25"}}])
JUDGED = "status IN ('silent', 'spike', 'normal')"
DROP = "status = 'normal' AND violations > 0 AND usual >= 20 AND violations < 0.25 * usual"
d.stats(f"""SELECT count(*) AS "cameras", count(*) FILTER (WHERE {JUDGED}) AS "judged", count(*) FILTER (WHERE NOT {JUDGED}) AS "no verdict",
round(100.0 * count(*) FILTER (WHERE NOT {JUDGED}) / nullif(count(*), 0)) AS "% with no verdict", count(*) FILTER (WHERE {DROP}) AS "big drops called normal" FROM capstone.camera_daily WHERE day = '$day'""", title="All cities on $day")
d.lines("Cameras with a verdict and without one, May 2026", f"""SELECT {T}, count(*) FILTER (WHERE {JUDGED}) AS "judged", count(*) FILTER (WHERE status = 'too few') AS "too few", count(*) FILTER (WHERE status = 'new') AS "new"
FROM capstone.camera_daily WHERE $__timeFilter(day::timestamp AT TIME ZONE 'UTC') GROUP BY day ORDER BY 1""", 12, 9, over=[fixed("judged", BLUE), fixed("too few", GREY), fixed("new", "#d3d3ce")], bars=True, stack=True)
d.bars("Who gets no verdict on $day", f"""SELECT {src()} AS cameras, count(*) FILTER (WHERE {JUDGED}) AS "judged", count(*) FILTER (WHERE status = 'too few') AS "too few", count(*) FILTER (WHERE status = 'new') AS "new"
FROM capstone.camera_daily WHERE day = '$day' GROUP BY source ORDER BY count(*) DESC""", 12, 9, "cameras", over=[fixed("judged", BLUE), fixed("too few", GREY), fixed("new", "#d3d3ce")], horizontal=True, stack="normal", legend=True, values="never")
d.table("Big drops still called normal, May 2026", f"""SELECT day::text AS day, address, {src()} AS cameras, violations AS today, usual, round((100 * violations / usual)::numeric) AS "% of usual", camera_id
FROM capstone.camera_daily WHERE $__timeFilter(day::timestamp AT TIME ZONE 'UTC') AND {DROP} ORDER BY violations / usual, usual DESC""", 12, 12,
        "Not zero, but under a quarter of a usual count of 20 or more. Silent only means exactly 0, so the demo says normal.",
        [prop("address", links=camlink), prop("day", custom__width=95), prop("today", custom__width=65), prop("usual", custom__width=65), prop("% of usual", custom__width=90), prop("camera_id", custom__hidden=True, custom__hideFrom={"viz": True})])
d.table("Called new on $day, but they used to count", f"""
WITH n AS (SELECT * FROM capstone.camera_daily WHERE day = '$day' AND status = 'new' AND violations = 0),
l AS (SELECT n.*, x.last_day, x.first_day FROM n CROSS JOIN LATERAL (
  SELECT max((violation_date AT TIME ZONE 'UTC')::date) AS last_day, min((violation_date AT TIME ZONE 'UTC')::date) AS first_day FROM own.camera_days s
  WHERE s.camera_id = n.camera_id AND violations > 0 AND violation_date < '$day'::timestamp AT TIME ZONE 'UTC') x),
b AS (SELECT l.*, (SELECT sum(violations) / 56 FROM own.camera_days s WHERE s.camera_id = l.camera_id
  AND violation_date > (l.last_day - 56)::timestamp AT TIME ZONE 'UTC' AND violation_date <= l.last_day::timestamp AT TIME ZONE 'UTC') AS before FROM l)
SELECT address, {src()} AS cameras, last_day::text AS "last counted", '$day'::date - last_day AS "days quiet", round(before::numeric, 1) AS "daily average before", first_day::text AS "first seen", camera_id
FROM b WHERE last_day - first_day >= 56 AND before >= 5 AND NOT (schedule = 'weekdays' AND extract(isodow FROM '$day'::date) > 5) ORDER BY before DESC""", 12, 12,
        "They used to count 5 or more a day, and today they are at 0. Too many of their last 8 same weekdays were empty, so the demo calls them new and raises no alert.",
        [prop("address", links=camlink), prop("days quiet", custom__width=85), prop("camera_id", custom__hidden=True, custom__hideFrom={"viz": True})])
d.save("3-missed.json")

# 4 ------------------------------------------------------------------ one camera
C = "camera_id = '$camera'"
d = Dash("camera", "4 · One camera", "The history of one camera, and why it got its status.", [CAMERA, DAY])
d.table("On $day", f"""SELECT address, coalesce(area, '-') AS area, {src()} AS cameras, schedule, status, violations AS today, usual, days_seen || ' of 8' AS "same weekdays with a count" FROM capstone.camera_daily WHERE day = '$day' AND {C}""",
        24, 4, over=[cellstatus])
d.table("Why: the 8 same weekdays before", f"""SELECT to_char('$day'::date - 7 * w, 'Dy DD Mon YYYY') AS day, coalesce(s.violations, 0) AS violations FROM generate_series(1, 8) w
LEFT JOIN own.camera_days s ON s.{C} AND s.violation_date = ('$day'::date - 7 * w)::timestamp AT TIME ZONE 'UTC' ORDER BY w""", 7, 10, "Usual is the middle value of these eight. With fewer than 6 above 0, the camera counts as new. A missing day counts as 0.")
d.lines("Counted and usual, May 2026", f"SELECT {T}, violations AS counted, usual FROM capstone.camera_daily WHERE $__timeFilter(day::timestamp AT TIME ZONE 'UTC') AND {C} ORDER BY 1", 17, 10, over=[fixed("counted", BLUE), fixed("usual", GREY)], points=True)
d.add("state-timeline", "Status each day, May 2026", f"SELECT {T}, status FROM capstone.camera_daily WHERE $__timeFilter(day::timestamp AT TIME ZONE 'UTC') AND {C} ORDER BY 1", 24, 5, fmt="table",
      defaults={"mappings": smap, "custom": {"fillOpacity": 100, "lineWidth": 1}, "color": {"mode": "fixed", "fixedColor": GREY}}, opts={"showValue": "auto", "mergeValues": True, "rowHeight": .8, "legend": {"showLegend": False}})
d.bars("Violations each month, since the data starts", f"""SELECT to_char(m, 'YYYY-MM') AS month, coalesce(v, 0) AS violations FROM (SELECT date_trunc('month', violation_date AT TIME ZONE 'UTC') AS m, sum(violations) AS v FROM own.camera_days WHERE {C} GROUP BY 1) x ORDER BY 1""", 15, 9, "month",
       "A month with no rows at all has no bar.", values="never")
d.bars("Average by weekday", f"""SELECT to_char(violation_date AT TIME ZONE 'UTC', 'Dy') AS weekday, round(avg(violations)::numeric, 1) AS "average" FROM own.camera_days WHERE {C} GROUP BY 1, extract(isodow FROM violation_date AT TIME ZONE 'UTC') ORDER BY extract(isodow FROM violation_date AT TIME ZONE 'UTC')""", 9, 9, "weekday", "Only days that have a row.")
d.save("4-camera.json")

# 5 ------------------------------------------------------------------ can we trust it
d = Dash("trust", "5 · Can we trust the data?", "Rows through the pipeline, totals against the cities, and Airflow's runs.", [{**DAY, "current": {"text": "2024-08-27", "value": "2024-08-27"}}])
d.stats("""SELECT r.n AS "copied (raw)", r.n - c.n AS "left out", c.n AS "kept (clean)", c.bad AS "bad rows left", s.n - r.cams AS "cameras that sent nothing", s.n AS "saved" FROM
(SELECT count(*) n, count(DISTINCT camera_id) cams FROM capstone.camera_days_raw WHERE run_day = '$day') r,
(SELECT count(*) n, count(*) FILTER (WHERE camera_id IS NULL OR violations IS NULL OR violations < 0) bad FROM capstone.camera_days_clean WHERE run_day = '$day') c,
(SELECT count(*) n FROM capstone.camera_daily WHERE day = '$day') s""", title="Rows through the four tasks on $day", desc="During Proof 2, left out becomes 0 and bad rows left becomes 1. The run stops and saved does not change. Press Proof 1 to put it right.")
d.table("Do our totals match the cities' own?", """
WITH ours AS (SELECT source, count(*) AS n, sum(violations) AS total FROM own.camera_days GROUP BY source),
city AS (SELECT CASE t WHEN 'speed_cams' THEN 'chi_speed' WHEN 'red_cams' THEN 'chi_red' WHEN 'sf_cams' THEN 'sf_speed' ELSE 'act_fixed' END AS source, n, total FROM own.source_totals)
SELECT """ + src() + """ AS cameras, o.n AS "camera-days", o.total AS "our violations", c.total AS "city's violations", CASE WHEN o.total = c.total THEN '✓ same' ELSE '✗ different' END AS "check"
FROM ours o JOIN city c USING (source) ORDER BY o.n DESC""", 14, 7, defaults={"unit": "locale", "decimals": 0})
d.table("How fresh is each source?", f"""SELECT {src()} AS cameras, min(violation_date AT TIME ZONE 'UTC')::date::text AS "first day", max(violation_date AT TIME ZONE 'UTC')::date::text AS "last day", count(DISTINCT camera_id) AS "cameras in it" FROM own.camera_days GROUP BY source ORDER BY 3""", 10, 7,
        "The files are downloaded once, when the demo is first started. The cities publish at different speeds.")
d.bars("Rows with no camera ID, by year", """SELECT y::text AS year, count(s.*) AS rows FROM generate_series(2014, 2026) y LEFT JOIN own.camera_days s ON s.camera_id IS NULL AND extract(year FROM s.violation_date AT TIME ZONE 'UTC') = y GROUP BY y ORDER BY y""", 14, 8, "year",
       "These are the rows clean_day leaves out.", over=[prop("year", unit="string")])
d.table("Rows left out on $day", """SELECT source, coalesce(camera_id, '(empty)') AS camera_id, address, violations FROM capstone.camera_days_raw WHERE run_day = '$day' AND (camera_id IS NULL OR violations IS NULL OR violations < 0)""", 10, 8)
d.table("Rows each day", """SELECT r.day::text AS day, r.n AS copied, r.n - coalesce(c.n, 0) AS "left out", coalesce(c.n, 0) AS kept, coalesce(s.n, 0) - r.cams AS "sent nothing", coalesce(s.n, 0) AS saved
FROM (SELECT run_day AS day, count(*) n, count(DISTINCT camera_id) cams FROM capstone.camera_days_raw GROUP BY 1) r LEFT JOIN (SELECT run_day AS day, count(*) n FROM capstone.camera_days_clean GROUP BY 1) c USING (day) LEFT JOIN (SELECT day, count(*) n FROM capstone.camera_daily GROUP BY 1) s USING (day) ORDER BY 1 DESC""", 12, 11)
state = prop("state", mappings=[{"type": "value", "options": {"success": {"color": "#0aac23", "text": "✓ success"}, "failed": {"color": "#dc3c3d", "text": "✗ failed"}, "running": {"color": BLUE, "text": "▶ running"}, "queued": {"color": GREY, "text": "queued"}}}],
             custom__cellOptions={"type": "color-background", "mode": "basic"}, custom__width=105)
d.table("Airflow's latest runs", """SELECT to_char(logical_date AT TIME ZONE 'UTC', 'YYYY-MM-DD') AS "day it ran for", state, run_type AS "started by", to_char(start_date AT TIME ZONE 'Asia/Riyadh', 'DD Mon HH24:MI:SS') AS "started (Riyadh)",
(SELECT round(sum(duration)::numeric, 1) FROM task_instance t WHERE t.dag_id = r.dag_id AND t.run_id = r.run_id) AS "seconds in tasks" FROM dag_run r WHERE dag_id = 'capstone_daily' ORDER BY start_date DESC NULLS FIRST LIMIT 60""", 12, 11, "Press Proof 2 in the notebook, then refresh this page: the run turns red here too.", [state], AF)
d.bars("Average time for each task", """SELECT task_id AS task, round(avg(duration)::numeric, 2) AS seconds FROM task_instance WHERE dag_id = 'capstone_daily' AND state = 'success' GROUP BY 1
ORDER BY array_position(ARRAY['copy_day', 'clean_day', 'check_day', 'save_day'], task_id::text)""", 24, 7, "task", ds=AF, unit="s", horizontal=True)
d.save("5-trust.json")

# 6 ------------------------------------------------------------------ all years
d = Dash("years", "6 · All the years", "1.76 million camera-days from 2014 to 2026.", [], time=("2014-07-01T00:00:00Z", "2026-12-31T00:00:00Z"), picker=True)
M = "date_trunc('month', violation_date AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
d.stats("""SELECT count(DISTINCT camera_id) AS "cameras", count(*) AS "camera-days", sum(violations) AS "violations", count(DISTINCT source) AS "sources", count(DISTINCT city) AS "cities" FROM own.camera_days""", defaults={"unit": "short"})
for k, (n, c) in SRC.items():
    d.lines(f"{n}: violations each month", f"SELECT {M} AS time, sum(violations) AS violations FROM own.camera_days WHERE source = '{k}' AND $__timeFilter(violation_date) GROUP BY 1 ORDER BY 1", 12, 7, "Each chart has its own scale. The last month may be incomplete.", over=[fixed("violations", BLUE)], legend=False)
d.lines("Cameras that sent something, each month", f"SELECT {M} AS time, {src()} AS metric, count(DISTINCT camera_id) AS \" \" FROM own.camera_days WHERE violations > 0 AND $__timeFilter(violation_date) GROUP BY 1, source ORDER BY 1", 24, 8, over=SRCCOL)
d.table("The 25 busiest cameras of all time", f"""SELECT max(address) AS address, {src()} AS cameras, sum(violations) AS violations, round(avg(violations)::numeric, 1) AS "average a day", min(violation_date AT TIME ZONE 'UTC')::date::text AS "first day", max(violation_date AT TIME ZONE 'UTC')::date::text AS "last day"
FROM own.camera_days WHERE camera_id IS NOT NULL GROUP BY camera_id, source ORDER BY 3 DESC LIMIT 25""", 24, 10, "Average over the days that have a row.", over=[prop("violations", unit="locale")])
d.save("6-years.json")
print("6 dashboards written")
