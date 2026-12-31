# Dashboards

Six Grafana dashboards on top of the demo's Postgres. They are extra: the demo runs the same without them.

Start the demo first (`bash start.sh` in the folder above). Then:

```bash
cd dashboards && bash start.sh
```

Open **http://localhost:8097**. There is no login. The first start downloads Grafana.

| Dashboard | What it answers |
|:---|:---|
| 1 · What to check today | Which cameras are silent or spiking on one day, and is it one camera, an area or a whole city? |
| 2 · How the month went | Which days stood out in May 2026? |
| 3 · What the rules miss | Which cameras get no verdict, or the wrong one? |
| 4 · One camera | What is its history, and why did it get its status? |
| 5 · Can we trust the data? | How many rows passed each task, do the totals match, and did Airflow's runs succeed? |
| 6 · All the years | What do the 1.76 million camera-days look like from 2014 to 2026? |

The dashboards log in to Postgres as `dash`, a user that `start.sh` adds and that can only read. The live part is not here, because it runs through Kafka and Flink, not Postgres.

- **Stop:** `bash stop.sh`
- **Delete them:** `docker compose down -v`. Do this before you delete the demo.
- **Change a dashboard:** edit `build.py`, then run `python3 build.py`. Grafana picks it up in a few seconds.
- **Check every panel's query:** `python3 check.py`
- **Port 8097 is in use:** `GRAFANA_PORT=9097 bash start.sh`
