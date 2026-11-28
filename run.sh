#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
if [[ ! -x .venv/bin/python ]]; then
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "É necessário Python 3.12 ou superior.")'
    python3 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/pixeldigest-requirements.txt; then
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/pixeldigest-requirements.txt
fi
exec .venv/bin/python -m pixeldigest "$@"
