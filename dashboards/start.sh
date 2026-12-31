#!/usr/bin/env bash
# Start the dashboards. Start the demo first, with bash start.sh in the folder above.
set -euo pipefail
cd "$(dirname "$0")"
pg() { docker exec -i camera-health-demo-postgres-1 psql -qAt -U de -v ON_ERROR_STOP=1 "$@"; }
pg -d rides -c 'select 1' >/dev/null 2>&1 || { echo "The demo is not running. Start it first: cd .. && bash start.sh"; exit 1; }
# A login that can only read the camera tables and Airflow's list of runs
pg -d rides <<'SQL'
DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='dash') THEN CREATE ROLE dash LOGIN PASSWORD 'dash'; END IF; END $$;
ALTER ROLE dash SET default_transaction_read_only = on;
ALTER ROLE dash SET statement_timeout = '30s';
GRANT USAGE ON SCHEMA own, capstone TO dash;
GRANT SELECT ON ALL TABLES IN SCHEMA own, capstone TO dash;
ALTER DEFAULT PRIVILEGES FOR ROLE de IN SCHEMA own, capstone GRANT SELECT ON TABLES TO dash;
SQL
pg -d airflow -c 'GRANT SELECT ON dag_run, task_instance TO dash'
docker compose up -d
for _ in $(seq 60); do curl -fs localhost:${GRAFANA_PORT:-8097}/api/health >/dev/null 2>&1 && { echo "Ready. Open http://localhost:${GRAFANA_PORT:-8097}/dashboards"; exit 0; }; sleep 1; done
echo "Grafana did not start. See: docker compose logs grafana"; exit 1
