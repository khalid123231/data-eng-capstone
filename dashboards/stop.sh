#!/usr/bin/env bash
# Stop the dashboards. The demo keeps running.
cd "$(dirname "$0")" && docker compose stop
