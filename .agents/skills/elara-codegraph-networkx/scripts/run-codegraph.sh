#!/usr/bin/env bash
# Portable self-test + optional cone bake. Run from repo root or pass CODEGRAPH_CONE.
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
ENGINE="$SKILL/engine"
python3 -m pip install -q -r "$ENGINE/requirements.txt"
if [[ ! -d "$ENGINE/node_modules/acorn" ]]; then
  (cd "$ENGINE" && npm install --no-fund --no-audit)
fi
python3 "$ENGINE/cli.py" --self-test
if [[ -n "${CODEGRAPH_CONE:-}" ]]; then
  OUT="${CODEGRAPH_OUT:-./codegraph.json}"
  python3 "$ENGINE/cli.py" "$CODEGRAPH_CONE" --out "$OUT"
  echo "wrote $OUT"
fi