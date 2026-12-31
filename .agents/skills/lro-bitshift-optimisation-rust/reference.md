# Speedup bands and endpoints

## CFD (flow-solve-api) — not send

These bands live on the NASA-ready audit branch of the solver. They compare an integer/bitshift profile path to a GPU DNS / raster estimate model.

| Band | Meaning |
| --- | --- |
| ~480k× | Profile-path speedup vs GPU DNS model |
| ~971×–1261× | Twin metrics vs GPU DNS |

Do not paste these onto an encode. They are not compression ratios.

Twin / benchmark (solver):

- `GET /v1/twin/metrics`
- Oracle-vs-DNS aggregate (see `scripts/run-witness.sh`)

Deploy + static doctrine: ship the integer kernel, keep LBM off unless the twin contract says otherwise, publish the witness JSON next to the binary.

## Elara Send lever 3 — this repo

Frozen V2.8 Ultra Squeeze receipts (`receipts/v28/generic_competitor_benchmark.json`):

| Case | Source | ELZ4 | gzip-9 | xz-9e |
| --- | --- | --- | --- | --- |
| mri_256_u8_uncompressed | 65744 | 14883 | 27373 | 22152 |
| mri_deflate | 29300 | 14900 | 29197 | 29368 |
| cell_deflate | 79166 | 37013 | 79162 | 79240 |
| micro_deflate | 4973 | 3101 | 4966 | 4968 |

ELZ4 on those files is JPEG XL modular (`lro_ma90_mixall` / `lro_mix56_90` / `lro_weighted90`) after bbox crop. `mri_256_u8` is not a stored file: V2.8 synthesises it from `mri_s1045_deflate_predictor.tif` (cast to uint8, uncompressed TIFF). This repo’s default corpus is synthetic. Set `ELARA_CONTROL_DIR` after `scripts/materialise_control.py` to score the real planes without committing pixels.

Integer ctxmix on the TCIA MRI crop (64k grey-pair table + 8×8 block mix + mode-11 hashes, no Lorenzo-before-CM) measures **15902** density vs prior hashed mixer **15970** vs lorenzo2d/zstd **18606** vs JXL archive **14883** (payload 14650). Cell 51004 vs JXL 37013 vs zstd ~78890. Micro 4068 vs JXL 3101. JXL’s MA tree still wins; do not wrap libjxl.

Browser send path (deployed): Gear CDC 1–8 MiB → SHA → catalogue probe → raw or deflate → LRO allocator (max 12) → R2. zstd is unavailable in the browser bundle. Python ELZ4 is not the wire format.

100 GB/s = 100 × 10^9 verified original bytes per second = 800 Gbit/s payload. TARGET, not measured.
