#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

python3 -m venv .venv
source ".venv/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo
echo "Окружение готово. Активируйте: source .venv/bin/activate"
