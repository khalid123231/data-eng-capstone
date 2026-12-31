# Camera health

Which traffic cameras went quiet or spiked today, compared with their own usual day? And is it one camera, an area or a whole city?

## What you need

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), running, with at least 8 GB of memory
- About 10 GB of free disk space, and internet for the first start
- A Bash terminal: macOS, Linux, WSL, or Git Bash on Windows

## Start

In the folder of this repo:

```bash
bash start.sh
```

The first start downloads the programs and the data, which takes about 10 to 20 minutes. Later starts take about a minute. When it says `Ready`, open **http://localhost:8096**.

## Use it

1. **Parts 1 to 6:** the design: the scenario, the question, the data, the rows we trust, the table and the owner. In part 5, choose a city and a day for the map.
2. **How the design becomes our pipeline:** choose a day to follow it through the four tasks.
3. **Two proofs:** press **Proof 1**, then **Proof 2**. Press **Proof 1** again to end on green.
4. **Live:** press **Start the replay**. Click a camera, then **Stop its heartbeat**. It turns red in about 2 seconds.

To change the owner's name in part 6, edit `OWNER` near the top of `capstone_demo.py`, then run `docker compose restart notebook` and reload the page.

To set the live map back to 00:00, run `bash start.sh` again and reload the page.

## All the pages

`bash start.sh` starts all of these. They open on the computer that runs the demo, and none needs a login.

| Page | Address |
|:---|:---|
| **Notebook**, the one to present from | http://localhost:8096 |
| Live map | http://localhost:8095 |
| Airflow, the four daily tasks | http://localhost:8079/dags/capstone_daily |
| Flink, the live job and its windows | http://localhost:8098 |
| Kafka, the live topics and messages | http://localhost:8099 |
| Postgres, the tables and SQL | http://localhost:8094 |

The Kafka and Postgres pages are read only. The Flink page can cancel the live job. If that happens, run `bash start.sh` again.

The Grafana [dashboards](dashboards/README.md) are an extra on top. Start them after the demo with `bash dashboards/start.sh`:

| Dashboard | Address |
|:---|:---|
| 1 · What to check today | http://localhost:8097/d/today |
| 2 · How the month went | http://localhost:8097/d/month |
| 3 · What the rules miss | http://localhost:8097/d/missed |
| 4 · One camera | http://localhost:8097/d/camera |
| 5 · Can we trust the data? | http://localhost:8097/d/trust |
| 6 · All the years | http://localhost:8097/d/years |

## Stop

```bash
bash stop.sh
```

To delete everything, including the data:

```bash
docker compose down -v && rm -rf data
```

## If something goes wrong

- **A port is already in use:** choose others, for example `NOTEBOOK_PORT=9096 MAPS_PORT=9095 AIRFLOW_PORT=9079 FLINK_PORT=9098 KAFKA_UI_PORT=9099 PGWEB_PORT=9094 bash start.sh`.
- **A download stops:** run `bash start.sh` again. It continues with the files that are missing.
- **The live part does not work:** choose **Recorded run** in the live part.

## Data

Public data from the City of Chicago, DataSF, the City of New Orleans, and the ACT Government (Canberra, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). `start.sh` downloads it from their sites. The tickets are real. The heartbeats in the live part are simulated.
