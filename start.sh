#!/usr/bin/env bash
# Start the whole demo. The first run also downloads the data and builds the table.
# Run it again to set the live map back to 00:00.
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1     # Git Bash on Windows: leave container paths alone
mkdir -p data
sql() { docker compose exec -T postgres psql -U de -d "${2:-rides}" -qAt -v ON_ERROR_STOP=1 -c "$1" < /dev/null; }
step() { echo; echo "== $1"; }
FLINK="docker compose exec -T flink"

step "1/5 Start the services (the first time, this downloads about 3 GB)"
docker compose build flink maps
docker compose up -d --wait postgres airflow kafka flink flink-worker

step "2/5 Get the camera data (about 210 MB the first time)"
docker compose run --rm -T --no-deps --user "$(id -u):$(id -g)" maps bash /app/fetch.sh < /dev/null

step "3/5 Build own.camera_days"
if [ "$(sql "SELECT to_regclass('own.camera_area') IS NOT NULL")" = t ]; then echo "already there"; else
  for f in load transform; do docker compose exec -T postgres psql -U de -d rides -q -v ON_ERROR_STOP=1 < sql/$f.sql; done
fi

step "4/5 Run the pipeline for May 2026 and 27 August 2024"
days() { [ "$(sql "SELECT to_regclass('capstone.camera_daily') IS NOT NULL")" = t ] && sql "SELECT count(DISTINCT day) FROM capstone.camera_daily WHERE day BETWEEN '$1' AND '$2'" || echo 0; }
backfill() {   # from, to, number of days
  [ "$(days "$1" "$2")" = "$3" ] && { echo "$1 to $2: already there"; return; }
  for i in $(seq 30); do   # only one backfill can run at a time
    docker compose exec -T airflow airflow backfill create --dag-id capstone_daily --from-date "$1" --to-date "$2" \
      --reprocess-behavior completed < /dev/null > /tmp/camera_backfill.log 2>&1 && break
    [ "$i" = 30 ] && { tail -5 /tmp/camera_backfill.log; exit 1; }; sleep 3
  done
  for i in $(seq 200); do [ "$(days "$1" "$2")" = "$3" ] && { echo "$1 to $2: done"; return; }; sleep 3; done
  echo "The pipeline did not finish. Look at http://localhost:${AIRFLOW_PORT:-8079}"; exit 1
}
backfill 2026-05-01 2026-05-31 31
backfill 2024-08-27 2024-08-27 1

step "5/5 Get the live replay ready"
docker compose run --rm -T --no-deps --user "$(id -u):$(id -g)" maps python /app/live/prepare.py < /dev/null
docker compose stop maps > /dev/null 2>&1
for id in $($FLINK curl -fsS http://localhost:8081/jobs < /dev/null | grep -oE '"id":"[0-9a-f]+","status":"(RUNNING|RESTARTING|CREATED)"' | cut -d'"' -f4); do
  $FLINK curl -fsS -X PATCH "http://localhost:8081/jobs/$id?mode=cancel" < /dev/null > /dev/null
done
docker compose exec -T kafka bash -c '
K="/opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092"
$K --delete --if-exists --topic "camera\.(events|5min|now)\.v1" 2> /dev/null
for i in $(seq 20); do $K --list | grep -qE "^camera\." || break; sleep 0.5; done
$K --create --topic camera.events.v1 --partitions 4 && $K --create --topic camera.5min.v1 --partitions 2 --config cleanup.policy=compact &&
$K --create --topic camera.now.v1 --partitions 2 --config cleanup.policy=compact' < /dev/null > /tmp/camera_kafka.log 2>&1 || { cat /tmp/camera_kafka.log; exit 1; }
$FLINK ./bin/sql-client.sh -f /live/flink.sql < /dev/null > /tmp/camera_flink.log 2>&1 || true
grep -q 'Job ID' /tmp/camera_flink.log && ! grep -q ERROR /tmp/camera_flink.log || { tail -30 /tmp/camera_flink.log; exit 1; }
docker compose up -d maps
docker compose up -d --wait notebook
docker compose up -d kafka-ui pgweb || echo "The Kafka and Postgres pages did not start. The demo works without them."

echo; echo "Ready. Open http://localhost:${NOTEBOOK_PORT:-8096}"
