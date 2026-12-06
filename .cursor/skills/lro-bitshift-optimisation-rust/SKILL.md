---
name: lro-bitshift-optimisation-rust
description: >
  Oracle-first integer/bitshift LRO stack. Invoke when profiling flow-solve-api,
  beating GPU DNS/raster estimate paths, extending twin/render oracles, or when
  profiling the Elara Send upload cut (flow-solve-api analogue: unique image
  miss → Builtshift representation → witness).
---

# lro-bitshift-optimisation-rust

## Doctrine

Oracle first. Product path, then Dafny-style gates, then Builtshift search, optional LBM, then a witness. Integer rapidity, not `atanh`, on the hot path. 100 GB/s is TARGET, not measured. ~480k× is a CFD profile-path figure against GPU DNS, not a compression ratio.

```
product path → Dafny gates → Builtshift → optional LBM → witnesses
```

## Product paths

| Product | Hot path | Incumbent to beat |
| --- | --- | --- |
| flow-solve-api | twin / render / raster estimate | GPU DNS, float Re, LBM-on |
| Elara Send lever 3 | unique compressible image miss on the **upload** cut | gzip-9, xz-9e, browser deflate; V2.8 ELZ4/JXL as density ceiling |

Send cannot use this stack on the download cut. The recipient receives original bytes. Compression cannot help an incompressible miss. Keep raw.

## Gates (checklist)

1. **ChannelGate** — one magic/version parse. Reject garbage. No second parser.
2. **Integer Re** — wrapping subtract, shifts, popcount/clz. No `f64` in the transform or classifier. Reynolds number, residual energy, and rapidity are integer.
3. **Oracle** — `decode(encode(x)) == x` before any speed claim. No expansion past the incumbent raw source; otherwise store raw.
4. **LBM** — off unless the CFD twin explicitly admits it. Default off.
5. **Witness** — JSON with measured bytes, ns, route, and the competitor table. No anecdote.

## Builtshift

Search only representations that invert exactly:

- Support crop (border-mode background, no threshold).
- Self-inverse orientation (`identity`, `flipx`, `flipy`).
- Modular finite difference: `identity`, `dx`, `dy`, `lorenzo2d` (mask bits, native `lro_native.c` contract).
- Entropy: ctxmix on oriented crop pixels (64k algebraic grey-pair table, 8×8 block mix, mode-11 hashes, JPEG-LS run); zstd-3 (send-speed); zstd-19 / deflate-9 on modular residuals.

Rapidity compare is the send allocator's exact cross-multiply of `n/d` (`nL·dR − nR·dL`). `atanh(n/(d+n))` is monotone in `n/d`; do not evaluate a logarithm. Q16 `(n << 16) / (d + n)` is a magnitude only. Max 12 lanes.

Send-speed score at 100 Mbit/s: `encode_ns + 80 * stored_bytes`. Minimum stored size is not automatically the fastest transfer.

## Anti-patterns

- Quoting 480k× / 971×–1261× as a compression ratio or a send speedup.
- Treating 100 GB/s as measured.
- `atanh` or float predictors in the hot path.
- Encoding incompressible bytes.
- Expecting the recipient to decode.
- Claiming a TCIA/control receipt on a synthetic plane.

## After the run

Attach `hermes-skill-improvement-loop`. Measure → reflect → patch → validate → log → commit.
