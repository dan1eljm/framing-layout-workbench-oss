#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
umask 077
exec python -m uvicorn workbench.app:app --host 127.0.0.1 --port "${WORKBENCH_PORT:-8765}" --no-access-log
