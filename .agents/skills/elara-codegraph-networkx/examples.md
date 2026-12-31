# Examples

## Self-test (must fail the bad fixtures)

```
python engine/cli.py --self-test
```

| Fixture | Expected |
| --- | --- |
| `connected_dag.py` | complete |
| `orphan.py` | orphans fail |
| `cycle.py` | call DAG fail |
| `extra_edge.py` | LRO min excess > 0 |

## Cone on the send codec

```
python engine/cli.py crates/lro-bitshift --out public/codegraph.json
```

`encode` / `decode` / `parse_gate` / `collect` are entries. Helpers that nothing
calls are orphans. Mutual recursion on the call layer fails. CFG loops inside
`scan_order` are the Markov kernel.

## Runtime trace (Python fixtures only)

```
python engine/cli.py engine/fixtures --runtime engine/fixtures/connected_dag.py --out /tmp/rt.json
```

## LRO kernel lock (Phase 1)

```
python /path/to/elara-LRO-Math-verification/run_lro_verification.py \
  engine/kernel.py --spec engine/kernel_spec.json --prepare \
  --report-dir elara_verification_reports
```

Stop. Print the lock ID. Do not `--confirm` until the I/O table is accepted.
