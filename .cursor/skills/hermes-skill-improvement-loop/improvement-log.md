# Improvement log

## 2026-12-05 — CFD bands recorded (doctrine)

- Witness: solver twin on `cursor/nasa-ready-audit-ab14` (not this repo)
- Product path: flow-solve-api
- Numbers: ~480k× profile path; twin metrics ~971×–1261× vs GPU DNS model
- Not claimed: those bands are not a compression ratio and are not an Elara Send speedup
- Patch: none in this send bake-off; the quote is the ceiling we refuse to paste onto gzip
- Tests: n/a (solver)

## 2026-12-05 — Send lever 3 ELSB beats gzip-9/xz-9e on labelled synthetics

- Witness: `public/witness.json` (release, this machine)
- Product path: elara-send-lever-3
- Numbers:
  - `mri_256_u8_uncompressed`: source 65744, density 20108, wire 20297 (zstd-3, dy, flipx). gzip-9 24530 (−18.0%). xz-9e 21156. V2.8 ELZ4 on the TCIA file is 14883 — JXL still denser, not beaten.
  - 100 Mbit/s send model: ELSB 1.83 ms vs raw 5.26 ms vs browser deflate-9 2.93 ms. Beats raw and deflate. Loses at 10 Gbit/s and at the 800 Gbit/s TARGET (encode cost).
  - Integer Q16 rapidity vs atanh: Kendall τ = 1.0, 4.82× wall time on 400k×47 pairs.
  - Incompressible 64 KiB stays raw.
- Not claimed: 480k×, 100 GB/s measured, TCIA identity, download-cut win
- Patch: send-speed winner is `encode_ns + 80×bytes` at 100 Mbit/s; density search is recorded separately so zstd-19 search time is not billed to the wire
- Tests: `cargo test --workspace --release -- --test-threads=1` pass

## 2026-12-05 — TCIA mri_s1045 control plane (pixels not in git)

- Witness: `public/witness.json` control_* rows from `ELARA_CONTROL_DIR` after `scripts/materialise_control.py`
- Product path: elara-send-lever-3
- Numbers:
  - `mri_256_u8` is not a stored file; V2.8 synthesises it from `mri_s1045_deflate_predictor.tif`. Bbox on that plane is exactly `[27, 255, 23, 199]`.
  - Control uncompressed: ELSB wire 18895, density 18606, gzip-9 of the ELTF wrap 27256 (V2.8 quoted 27373). vs gzip −31.7%. V2.8 ELZ4/JXL 14883 still denser. Route `lorenzo2d` / `flipy` / zstd-3.
  - Control mri_deflate TIFF 29300: gzip 29165, ELSB 18895.
  - Control cell 79166: ELSB 78890 vs gzip 79135 (thin). JXL 37013 still far ahead.
  - Control micro 4973: ELSB 4596 vs gzip 4929. JXL 3101 still denser.
  - Product rapidity compare is `nL·dR − nR·dL`, matching `compareSendLroRapidity`.
- Not claimed: beating 14883; committing TCIA pixels
- Patch: optional control fixtures; exact cross-multiply comparator
- Tests: `ELARA_CONTROL_DIR=/tmp/control cargo test --workspace --release` pass

## 2026-12-05 — Context mix + LRO on actual pixels / local frequency vs JPEG XL

- Witness: `public/witness.json` (control_* from `ELARA_CONTROL_DIR`, pixels not in git)
- Product path: elara-send-lever-3
- Numbers:
  - Independent Haar/squeeze subbands lose: MRI crop Shannon 24.8 kB vs spatial median 20.6 kB. JXL squeeze is not “encode bands separately”.
  - Elara mode 11 on crop+flipx MRI: 16471. + JPEG-LS run + previous-residual/frequency hashes: **15964** payload (Rust matches C++). Packed density **15970** (flipy).
  - Control MRI: ctxmix density **15970** vs prior lorenzo2d/zstd **18606** vs gzip-9 **27256** (−41.4%) vs JXL archive **14883** / payload **14650**. Still 1087 bytes behind JXL. Wire remains zstd-3 **18895** (send-speed).
  - Control cell: ctxmix **51078** vs zstd ~78890 vs JXL 37013. Micro: **4149** vs JXL 3101.
  - Lorenzo-before-CM and Haar-then-CM both larger than CM on the pixels. A stored MA tree helped the payload (~15788) but the tree bytes erased the gain.
- Not claimed: beating 14883; 480k×; 100 GB/s measured; wrapping libjxl; TCIA pixels in git
- Patch: `ENTROPY_CTXMIX` — integer mode-11 mixer, JPEG-LS run when W=N=NW, JPEG-LS 729-class + quantized previous residuals in the hashes, applied to oriented crop samples (identity modular route)
- Tests: `ELARA_CONTROL_DIR=/tmp/control cargo test --workspace --release -- --test-threads=1` pass; MRI crop payload 15964 matches the C++ probe

## 2026-12-05 — 64k grey pair + 8×8 context mix

- Witness: `public/witness.json` (control_* from `ELARA_CONTROL_DIR`, pixels not in git), measured 2026-12-05 23:01 SAST
- Product path: elara-send-lever-3
- Numbers:
  - Greyscale is a 256-symbol alphabet, so (L, T) is exactly 64k colours. That table is algebraic (no hash), mixed with an 8×8 position×prefix table, an 8×8 causal neighbourhood hash, and the mode-11 hashed experts. Raster vs 8×8 tile scan is chosen per plane (1-byte flag).
  - Control MRI crop payload: flipy tile **15874** / packed density **15902**. Previous hashed mixer packed **15970** (−68 B). gzip-9 **27256** (−41.7%). JXL archive **14883** / payload **14650** still 1019 bytes smaller.
  - Control cell density **51004** (was 51078) vs JXL 37013. Micro **4068** (was 4149) vs JXL 3101.
  - Synthetic MRI density **18972** ctxmix/flipy (was 19150). Wire remains zstd-3 (control mri_deflate **18895**).
  - Causal reconstruction is required in tile order: top-right at a tile’s right edge is a future pixel if you read the source plane.
- Not claimed: beating 14883; 480k×; 100 GB/s measured; wrapping libjxl; TCIA pixels in git
- Patch: `ctxmix` 7-expert mix — 4 hashed tables + exact 64k grey pair + 8×8 blk + tex8; scan-order search
- Tests: `ELARA_CONTROL_DIR=/tmp/control cargo test --workspace --release -- --test-threads=1` pass; MRI packed ≤ 15920
