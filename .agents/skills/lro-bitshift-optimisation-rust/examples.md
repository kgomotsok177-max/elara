# Examples

## LBM off

```json
{ "lbm": "off" }
```

Never enable LBM on the send path. There is no lattice.

## Single ChannelGate parse

```text
ELSB \x01  kind  …
```

One magic, one version. `parse_gate` is the only admission. A second header walk is a bug.

## Integer Re

Residual energy and Gear class use shifts only:

```rust
let lo32 = (n >> 4) + (n >> 5) + (n >> 6); // 7/64
rapidity_q16 = (n << 16) / (d + n)
```

No `atanh`, no `log2` of a float, no Reynolds `f64`. Admission compare is `nL·dR − nR·dL` (same order as atanh, no logarithm).

## Witness JSON

`cargo run --release -p lro-bitshift --bin witness` writes `public/witness.json`.

Required fields: `gates.channel_gate`, `gates.lbm`, `gates.integer_re`, per-case `roundtrip_ok`, competitor bytes, send-time cuts, `verdict`.

## Send encode (product)

```rust
let receipt = lro_bitshift::encode(&source_bytes)?;
assert_eq!(lro_bitshift::decode(&receipt.bytes)?, source_bytes);
```

If `receipt.kind == "raw"` the miss was not a plane, or nothing beat the incumbent.

Density search includes `ctxmix` on the oriented crop pixels (64k grey-pair table, 8×8 block mix, mode-11 hashes, JPEG-LS run). Send-speed still prefers zstd-3 when encode time wins at 100 Mbit/s. Do not wrap libjxl.
