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

1. **No orphans**: every non-entry function has a call in-edge. Externals are gateways, not product orphans.
2. **Connected**: BFS tree from declared entries is a Z3 potential model; unreachable nodes stay unreachable under the edge set.
3. **Call DAG**: strict integer potentials `p[u] < p[v]` on every call edge. CFG loops are not call edges.
4. **Markov CFG**: integer counts `n_ij >= 0`, row mass `d_i >= 1` (terminals are absorbing `n_ii = 1`). Chapman–Kolmogorov then holds by associativity of time-homogeneous composition. Empirical two-step traces, when supplied, are checked as `P2 == P1 @ P1`.
5. **LRO minimum**: calling-layer weight is `cpu + 80*io + mem` (send-speed shape). The selected cone must equal the transitive reduction of entry→sink. Excess transitive calls fail the min. Rapidity compare remains `nL*dR − nR*dL`.

## Run

`${CLAUDE_SKILL_DIR}` is this skill's directory (`.cursor/skills/elara-codegraph-networkx` in this repo).

```
python "${CLAUDE_SKILL_DIR}/engine/cli.py" --self-test
python "${CLAUDE_SKILL_DIR}/engine/cli.py" crates/lro-bitshift --out public/codegraph.json
python "${CLAUDE_SKILL_DIR}/scripts/run-codegraph.sh"
```

Needs `networkx` and `z3-solver`. The full LRO math-verification lock is `engine/kernel.py` + `engine/kernel_spec.json` (3-node unrolling). Phase 1: `--prepare`. Phase 2 waits on the lock ID. Do not confirm in the same turn the lock is requested.

## What a run reads

`cli.py <folder or file>` reads `.py`, `.rs`, `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs` and `.cjs`. JavaScript needs Node.js and one `npm install` in `engine/`; without them the run stops with exit 2 and says so. TypeScript and JSX go through a regex reader, so read the source before acting on an orphan there. Files that do not parse are listed under `unread` and make `complete` false. A cone with no functions exits 3: an empty graph proves nothing. A very large cone can run out of memory: a killed run is no result, so take a smaller folder.

## After the run

Attach `hermes-skill-improvement-loop`. Measure → patch → log → commit.

## Debugging with the graph (measured 2026-12-06, elara-home website)

The graph is evidence only if a wrong graph would fail a check. Before you trust a verdict, run the fixtures: `proof-work/codegraph-2026-12-06/fixtures/check_fixtures.py`. That gives two false-positive traps and two true controls (a real ping/pong cycle, a real `never_called`). All 4 must pass.

| Symptom in the receipt | Cause found | What to do |
| --- | --- | --- |
| Self-loops on `__init__`, `start`, `check` | Calls resolved by short name. `super().__init__` and `Thread().start()` bound to the caller's own function | Resolve by scope: imports, class, `self`. A method on an unknown receiver is `may_call`, never `call` |
| Dozens of orphans in a script that runs | Module-level code and callbacks (`onload = f`, `setTimeout(f)`) were invisible | Give every file a `<module>` entry. A function used as a value is a `may_call` edge |
| JS cycles inside strings or comments | Regex reader | Use the AST: `engine/js_extract.cjs` (esprima, hoisting, shadowing) |
| Orphan that grep shows is called | **Cone boundary.** The caller sits in a file outside the cone (`site_chrome.apply` ← `compression/build/build_site.py`) | Widen the cone until it is closed under callers. A dead-code verdict holds only for a closed cone |
| Self-loop on a JS function that only reschedules itself | An anonymous callback inside `f` that calls `f` is attributed to `f`. That is async re-entry, not recursion | Read it before reporting. Known precision limit, still open |
| Z3 out of memory on the Markov proof | Dense encoding builds n² Ints | Sparse encoding: one Int per non-zero cell. Check it agrees with dense on a small n, plus planted-deadlock and absorbing controls |
| Exit 0 but no receipt | `cmd \| tee` returns tee's exit code | `cmd > log 2>&1; echo exit=$?` |

**Certain vs may edges decide safe declutter.**
- Cycles and LRO minimum use certain `call` edges only. An over-approximation must not invent a cycle.
- Orphans and reachability use `call` plus `may_call`. Live code must never read as dead.
- Delete only what is unreachable on both edge kinds, in a closed cone, and confirmed by a second probe of a different shape (grep across every repo that could import it).

Measured effect on four cones (before → after, cycles / orphans):

| Cone | Before | After |
| --- | --- | --- |
| runtime_js | 8 / 40 | 1 / 0 |
| release_tools | 1 / 9 | 0 / 0 |
| try_api | 1 / 40 | 0 / 6 |
| generator | 1 / 32 | 1 / 2 (closed cone) |

The cycles left are both real: `sanitise.walk` recurses over the DOM, and `check` reschedules itself asynchronously. The two generator orphans, `build_site.build` and `not_chosen_categories`, have no caller in either repo. The six try_api orphans are not yet triaged.

**Network layer: the graph locates the gap, the trace names it.**
1. Z3 gives a lower bound for paint: document end, plus the LCP resource when the LCP is an image.
2. LCP minus that bound is the gap.
3. A trace attributes the gap. On /try/ the LCP is text (`P.lede`), so no resource holds it back. Layout before paint is 538 ms of a 938 ms gap (median of 3 clean runs).
4. Fix the layout, not the bytes.

Receipts: `proof-work/codegraph-2026-12-06/` (`before_after_cones.json`, `trace_try_attribution.json`, `codegraph_receipt.json`).

## Security layer (`engine/security.py`, 2026-12-06)

Grounded in OWASP Top 10:2025 and the WSTG configuration tests (read through Context7: `/owasp/top10`, `/owasp/wstg`). Every finding carries an OWASP 2025 category and a CWE.

| Layer | Checks |
| --- | --- |
| Code taint (A05) | Sources and sinks per function. Sources: request, handler input, URL, postMessage. Sinks: shell, argv, eval, deserialise, SSRF, `send_file`, `innerHTML`/`insertAdjacentHTML`/`document.write`, navigation. Flows go down the call graph. Sanitiser functions are cut out (the `minimum_node_cut` idea). Z3 encodes reachability as Booleans: UNSAT proves no unsanitised path, SAT comes with a witness path |
| Local patterns | md5/sha1 (A04), `verify=False`, `debug=True`, `mktemp`, broad `except: pass` (A10), secret-named literals, 7 secret token patterns. Secrets are reported by fingerprint, never by value |
| Web surface | HSTS, enforced CSP and its quality, framing, nosniff, Referrer-Policy, Permissions-Policy, COOP, deprecated X-XSS-Protection, version disclosure, cookie flags. Also SRI on third-party scripts, mixed content, inline handlers, CSP in `<meta>`, security.txt, vendored libraries checked against OSV.dev |

Coverage is stated per category. A01, A06, A07 and A09 need a running system, so they are marked `needs_runtime`, never counted clean.

**Precision rules learned on the live site** (each has a control in `proof-work/codegraph-2026-12-06/security/fixtures`):
- An HTML sink whose dynamic parts all pass through an escaper is safe.
- `send_from_directory` is traversal-safe; `send_file` is not.
- `subprocess` without `shell=True` is argument injection (CWE-88, low), whether the argv is a literal or built in a variable.
- Trust boundary: visitor input is remote. The operator's own `sys.argv` is reported as a low `operator-input-flow`.
- A vendored file's version may live in its folder name.

**Controls first.** `security_run.py` refuses to run unless `check_security_fixtures.py` passes 15/15. The vulnerable twins must fire and the safe twins must stay clean. Mutating a safe twin back to its vulnerable form must be caught.

**Known gap.** The JS parser is esprima 4, which stops at ES2017. Files using `...` spread or optional catch are listed as `not_testable_here` (4 of 24 on the site). Installing `acorn` closes this, but it needs the founder's yes for the download.

## Attack graph (Tier 1 security)

`proof-work/codegraph-2026-12-06/security/tier1/attack_graph.py`: attacker -> surfaces -> assets, each edge a threat with its controls, each control measured live (headers, TLS, DoH DNS, Cloudflare and GitHub read APIs, origin, code). Z3 per asset: reach over edges with zero passed controls; UNSAT = every enumerated path stopped. Depth = cheapest path where edge cost = passed controls. A planted no-control asset MUST come out SAT. Unmeasurable = not_testable_here, never passed. The proof is relative to the enumerated threats; never claim "unhackable". Wiki: `docs/wiki/wiki/synthesis/codegraph-networkx-proof.md` is the key artefact page; update its tables after each rerun.
