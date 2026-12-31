#!/usr/bin/env bash
# Witness runner for lro-bitshift-optimisation-rust.
# CFD product: curl twin metrics + oracle-vs-DNS aggregate.
# Send product (this repo): cargo witness → public/witness.json.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$ROOT"

if [[ -n "${FLOW_SOLVE_URL:-}" ]]; then
  echo "== twin/metrics =="
  curl -fsS "${FLOW_SOLVE_URL%/}/v1/twin/metrics"
  echo
  echo "== oracle-vs-DNS aggregate =="
  curl -fsS "${FLOW_SOLVE_URL%/}/v1/twin/oracle-vs-dns"
  echo
fi

echo "== send lever-3 witness =="
cargo run --release -p lro-bitshift --bin witness
echo "wrote public/witness.json"
