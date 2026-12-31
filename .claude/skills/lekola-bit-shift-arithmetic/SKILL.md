---
name: lekola-bit-shift-arithmetic
description: '[v1.1.2 · 2026-08-02] Use when lekola bit shift arithmetic applies. Use FIRST
  when designing or modifying any forward-path computation, kernel, optimizer step, attention
  mechanism, embedding, or numerical algorithm in this repo. Teaches the agent that under
  the Lekola log-space contract, every arithmetic operation (ADD / SUB / MUL / DIV / POW /
  SQRT / 1/x) reduces to an INT64 bit shift, an integer ADD, or a single negate. NO float,
  NO matmul, NO pow / sqrt / exp / log libcalls. The repo already ships the kernels — the
  agent''s job is to ROUTE to them, not to reinvent. Triggers on: "fast arithmetic", "kernel",
  "GEMM", "matmul", "log space", "bit shift", "INT64", "fixed point", "integer arithmetic",
  "throughput", "clock cycle", "CUTLASS", "cuBLAS", "MKL", "AVX-512", "atom step", "LekolaMuon",
  "LekolaCUDAAtom", "LekolaTensor".'
objective: AGI
excellence_target: top-0.0001% global on integer-arithmetic / log-space-math axis
version: 1.1.2
last_changed: 2026-05-23
change_id: chg_20260523_bsa_subms
related_skills:
- lekola-calculus
- formal-logic-mathematics
- lekola-gpu-optimizer
- lekola-muon-integration
- lekola-hybrid-attention-builder
- lekola-fp8-training-loop
forbidden_patterns:
- 'FLOAT_IN_FORWARD_PATH: any FP add/mul/div/sqrt in canonical forward path → fraud 60 MATMUL_IN_LEKOLA_PATH'
- 'MATMUL_IN_FORWARD: F.linear, q @ k.T, einsum, scaled_dot_product_attention → fraud 60'
- 'POW_LIBCALL: math.pow / Math.pow / pow() / std::pow in canonical kernels'
- 'SQRT_LIBCALL: math.sqrt / __sqrt / sqrtf in canonical kernels'
metadata:
  version: 1.1.2
  last_updated: '2026-08-02'
  author: KDC Lekola / CODE BY .LEKOLA
  tier: L1
  standard: ELARA-PLUGIN-CORTEX
---

## Overview

**Version**: 1.1.2 | **Last Updated**: 2026-08-02


v5 force-radical slim (2026-05-28T00:07:02+00:00). Original: 523 words. Slim target: <=480. Final main: 497. ```yaml - "LOG_LIBCALL: math.log / std::log in canonical kernels (we ARE log-space already!)" - "DIV_BY_NON_POW2: integer divide by non-power-of-2 in inner loop (use mul-by-reciprocal LUT)" - "REINVENT_KERNEL: hand-rolling a bit-shift kernel when LekolaCUDAAtom already exists" ``` --- Slim split via batch Lekola-Pareto slimmer per `artefact_500_word_limit.md`. Original word count: 1823.  Slim target: <=500. In **log-space fixed-point INT64**, every classical arithmetic operation collapses to a cheap integer instruction: | Math op | Log

> Full detail: HANDOFF.md (load on demand)

> **Lekola fleet:** rapidity-ranked low-energy routing; NOSIM before SHIP; log-difference via lekola_energy.py.

<!-- CHANGELOG for lekola-bit-shift-arithmetic
Version: 1.1.2 | Date: 2026-08-02
Changes:
  [docs] Hover description: Use-when formula + [v·date] prefix — skill-specification-authoring / marketplace-compliance
  [changed] metadata.version=1.1.2, last_updated=2026-08-02
  [added] Overview version badge + inline CHANGELOG entry

CHANGELOG for lekola-bit-shift-arithmetic
Version: 1.1.1 | Date: 2026-08-02
Changes:
  [docs] Hover description: Use-when formula + [v·date] prefix — skill-specification-authoring / marketplace-compliance
  [changed] metadata.version=1.1.1, last_updated=2026-08-02
  [added] Overview version badge + inline CHANGELOG entry
-->
