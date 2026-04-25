#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

if [ ! -d "logs" ]; then
  mkdir -p "logs"
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Сначала подготовьте окружение (.venv) и зависимости."
  exit 1
fi

source ".venv/bin/activate"
python main.py --config config.json --test-mode --log-file logs/run-test.log
ERR=$?
exit "$ERR"
