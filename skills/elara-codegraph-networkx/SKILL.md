---
name: elara-codegraph-networkx
description: >
  Parse a cone of Python, Rust and TypeScript to AST, port four NetworkX layers
  (AST, call, dataflow, CFG/runtime), then Z3-attack connectivity, orphans,
  call-layer cycles, a Markov–Chapman–Kolmogorov CFG kernel, and LRO min-cost
  on the calling layer (cpu + 80*io + mem). Use when the user asks for a
  codegraph, NetworkX static/runtime graph, orphan/cycle proof, or LRO-minimum
  calling layer.
---

# elara-codegraph-networkx

Oracle first on the **graphs**, not on a speed anecdote. NetworkX is the store.
Z3 is the certificate. 100 GB/s is TARGET, not measured. ~480k× is not a
compression ratio.

```
AST → NetworkX layers → Z3 attack → witness JSON
```

## Layers

| Layer | Nodes | Edges | Cycles |
| --- | --- | --- | --- |
| `ast` | files, functions | contains | tree |
| `call` | functions (externals are gateways) | calls | **FAIL** if cyclic |
| `dataflow` | names | read / write | allowed |
| `cfg` | per-function states + optional `sys.settrace` | seq / branch / loop / trace | **Markov kernel**, allowed |

## Certificates (Z3)

1. **No orphans** — every non-entry function has a call in-edge. Externals are gateways, not product orphans.
2. **Connected** — BFS tree from declared entries is a Z3 potential model; unreachable nodes stay unreachable under the edge set.
3. **Call DAG** — strict integer potentials `p[u] < p[v]` on every call edge. CFG loops are not call edges.
4. **Markov CFG** — integer counts `n_ij >= 0`, row mass `d_i >= 1` (terminals are absorbing `n_ii = 1`). Chapman–Kolmogorov then holds by associativity of time-homogeneous composition. Empirical two-step traces, when supplied, are checked as `P2 == P1 @ P1`.
5. **LRO minimum** — calling-layer weight is `cpu + 80*io + mem` (send-speed shape). The selected cone must equal the transitive reduction of entry→sink. Excess transitive calls fail the min. Rapidity compare remains `nL*dR − nR*dL`.

## Run

`${CLAUDE_SKILL_DIR}` is this skill's directory (`.cursor/skills/elara-codegraph-networkx` in this repo).

```
python "${CLAUDE_SKILL_DIR}/engine/cli.py" --self-test
python "${CLAUDE_SKILL_DIR}/engine/cli.py" crates/lro-bitshift --out public/codegraph.json
python "${CLAUDE_SKILL_DIR}/scripts/run-codegraph.sh"
```

Needs `networkx` and `z3-solver`. The full LRO math-verification lock is `engine/kernel.py` + `engine/kernel_spec.json` (3-node unrolling). Phase 1: `--prepare`. Phase 2 waits on the lock ID. Do not confirm in the same turn the lock is requested.

## After the run

Attach `hermes-skill-improvement-loop`. Measure → patch → log → commit.
