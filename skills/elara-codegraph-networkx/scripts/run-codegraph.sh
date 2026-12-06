#!/usr/bin/env bash
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$SKILL/../../.." && pwd)"
if [[ ! -f "$ROOT/package.json" ]]; then
  ROOT="$(cd "$SKILL/../../../.." && pwd)"
fi
python3 -m pip install --user -q networkx z3-solver
python3 "$SKILL/engine/cli.py" --self-test
python3 "$SKILL/engine/cli.py" "$ROOT/crates/lro-bitshift" --out "$ROOT/public/codegraph.json"
echo "wrote $ROOT/public/codegraph.json"
