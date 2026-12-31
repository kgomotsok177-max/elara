# Codegraph reference

## Proof boundary

```
X = X_ast × X_call × X_cfg
attack: I ∧ Γ_gateway ∧ F_graph ∧ ¬C_expected
```

Imported callees (`external::*`) are gateways. Their bodies are not recursively
represented. A full certificate is `complete: true` only when every Z3 gate
returns `ok` and no semantic gap is open.

## Why Chapman–Kolmogorov is not a second float check

For a time-homogeneous kernel `P = N D⁻¹` with integer `N` and positive row
sums, `P^{n+m} = P^n P^m` is associativity of matrix multiply over rationals.
The engine proves the kernel is stochastic. It does not re-simulate loops.
Empirical traces, when present, check `P2 == P1 @ P1` in integers.

## LRO weight

Send-speed score at 100 Mbit/s is `encode_ns + 80 * stored_bytes`. The static
proxy is `stmt_count + 80 * io_ops + locals`. Q16 rapidity `(n << 16) / (d + n)`
is a magnitude. Ordering uses the exact cross-multiply.

## Languages

| Lang | Parser |
| --- | --- |
| Python | `ast` |
| Rust | brace/fn walk (optional `codegraph-extract` syn dump) |
| TypeScript | function/const walk |

Comments are stripped. Strings are not an AST in the TS/Rust walks, so a residual
false call inside a string is a known gap and is listed in the witness if a
fixture detects it.

## Out of scope

- rustc / LLVM correctness
- Whole CPython / Node stdlib
- 100 GB/s as a measured line
- Oracle `decode(encode(x))==x` (that is `lro-bitshift` tests)
