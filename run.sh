#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
pip install -q -r requirements.txt
if [[ ! -f secrets.env ]]; then
  cp secrets.env.example secrets.env
  echo "Fill OPENAI_API_KEY in secrets.env"
  exit 1
fi
set -a
. ./secrets.env
set +a
if [[ "${1:-}" == "--cached" ]]; then
  export YLEEX_WORKER=0
fi
exec python -m gunicorn --bind 127.0.0.1:11224 --timeout 180 --workers 2 app:app
