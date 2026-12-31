# HANDOFF — SKILL.md (v5 force-radical detail)

v5 force-radical slim (2026-05-28T00:07:02+00:00).
Original: 523 words. Slim target: <=480. Final main: 497.

## Full YAML metadata overflow

```yaml
  - "LOG_LIBCALL: math.log / std::log in canonical kernels (we ARE log-space already!)"
  - "DIV_BY_NON_POW2: integer divide by non-power-of-2 in inner loop (use mul-by-reciprocal LUT)"
  - "REINVENT_KERNEL: hand-rolling a bit-shift kernel when LekolaCUDAAtom already exists"
```

## Full head overflow



## All H2 sections (verbatim)



---

## Previous HANDOFF (preserved)

# HANDOFF — SKILL.md (full detail)

Slim split via batch Lekola-Pareto slimmer per `artefact_500_word_limit.md`.
Original word count: 1823.  Slim target: <=500.

## The core identity (this is why the whole architecture works)

In **log-space fixed-point INT64**, every classical arithmetic operation
collapses to a cheap integer instruction:

| Math op | Log-space identity | INT64 instruction | Latency (x86 Skylake) | Latency (NVIDIA Ampere) |
|---|---|---|---|---|
| `a × b` | `log(a) + log(b)` | `IADD` | **1 cycle** | **4 cycles, 64/SM** |
| `a / b` | `log(a) − log(b)` | `ISUB` | **1 cycle** | **4 cycles, 64/SM** |
| `aⁿ` (integer n) | `n · log(a)` | `IMUL` (cheap) | **3 cycles** | 4 cycles |
| `√a` | `log(a) / 2` | `ISHR a, 1` | **1 cycle** | **4 cycles** |
| `ⁿ√a` (n = 2ᵏ) | `log(a) >> k` | `ISHR a, k` | **1 cycle** | **4 cycles** |
| `1/a` | `−log(a)` | `NEG` | **1 cycle** | **4 cycles** |
| `a²` | `2 · log(a)` | `ISHL a, 1` | **1 cycle** | **4 cycles** |



## The clock-cycle gap (why it matters)

### x86-64 Skylake / Ice Lake (Intel intrinsics + uops.info)

| Op | Latency (cycles) | Reciprocal throughput |
|---|---|---|
| **SHL / SHR** (imm) | **1** | 0.5 |
| **AND / OR / XOR** | 1 | 0.25 |
| **ADD / SUB** | 1 | 0.25 |
| **NEG** | 1 | 0.5 |
| IMUL (r64) | 3-4 | 1 |
| **IDIV (r64)** | **20-40** | ~24 |
| ADDPD (FP add SIMD) | 4 | 0.5 |
| MULPD (FP mul SIMD) | 4 | 0.5 |
| **DIVPD (FP div)** | **14-25** | 8-16 |
| **SQRTPD** | **14-25** | 8-16 |
| **`pow`** (libm) | **50-200** | (libcall) |
| **`exp` / `log`** (libm) | **30-60** | (libcall) |

**Speed-up for log-space INT64 vs FP64:**

| Task | FP path | Lekola log path | **Speed-up** |
|---|---|---|---|
| 1 multiply | MULPD ≈ 4 c | IADD ≈ 1 c | **4×** |
| 1 divide | DIVPD ≈ 20 c | ISUB ≈ 1 c | **20×** |
| 1 sqrt | SQRTPD ≈ 20 c | ISHR ≈ 1 c | **20×** |
| 1 power | pow() ≈ 100 c | IMUL ≈ 3 c | **30-100×** |
| 1 inverse | DIVPD ≈ 20 c | NEG ≈ 1 c | **20×** |

### NVIDIA Ampere/Ada/Hopper SM (per-SM, full warp = 32 threads)

| Op | Throughput (ops/cycle/SM) |
|---|---|
| FFMA (the workhorse for matmul) | 64 (SM_80, FP32) |
| **IADD32 / ISHL / ISHR** | **64** (same as FFMA!) |
| IMUL32 | 64 (SM_89/SM_90 only; older slower) |
| **IDIV32** | **emulated via shifts ≈ 4-30 cycles** |
| FDIV32 | emulated, ≈ 16-30 cycles |
| FSQRT32 | emulated, ≈ 8-20 cycles |
| DFMA (FP64) | 32 (H100), 2 (consumer Ampere) |
| LDG (L1 hit) | 20-40 cycles latency |

**On NVIDIA the ratio of integer-shift to FFMA is 1:1** — they cost the same.
The Lekola wins are:

1. **No matmul** = no Tensor Core dependency; every workload uses ALU + shared
   memory only. Portable from GTX 1650 to H100 without re-tuning.
2. **No FDIV / FSQRT** = no 16-30 cycle bubbles in the pipeline.
3. **No `pow` / `exp`** = no software-emulated transcendentals.
4. **No FP precision drift** = bit-exact reproducibility across runs and
   hardware. INT64 has 9.2 quintillion-step dynamic range — sufficient for
   any LLM-scale computation.



## NVIDIA libraries to know about (and route around when not bit-shift)

| Library | What it does | Lekola compatibility |
|---|---|---|
| **CUTLASS** | Templated GEMM | Has `Tile<T,I,J>` integer modes; usable for `int8/int16/int32` GEMM IF integer GEMM is needed — but our forward path has NO matmul, so we route **AROUND** it via `LekolaCUDAAtom.step_fused()`. |
| **cuBLAS / cuBLASLt** | BLAS Lvl 1/2/3 | `cublasGemmEx` for low-prec; FORBIDDEN in canonical Lekola forward (matmul). Allowed in non-forward utility (e.g. one-time projection setup). |
| **cuSPARSE** | Sparse BLAS | OK for offline graph manipulation; not used in canon forward. |
| **TensorRT INT8/INT4** | Quantized inference | Uses INT8 GEMM via CUTLASS; matmul-based; FORBIDDEN in canonical Lekola path. |
| **CUDA cooperative groups** | Block-/warp-level sync primitives | USED in `LekolaCUDAAtom.step_fused` to fan out k_alpha shifts across a warp; canon-compliant. |
| **cuRAND** | RNG | OK for sampling; not in critical bit-shift path. |
| **NVPTX SHF / SHFL** | Warp shuffle (cheap shift across lanes) | **HEAVILY USED** in our atom kernel for the `>> k_alpha` step across thread-aligned lanes. |



## Intel libraries to know about

| Library | What it does | Lekola compatibility |
|---|---|---|
| **MKL** | BLAS / LAPACK | FORBIDDEN in canonical forward. OK for one-shot offline math (covariance estimation, etc.). |
| **AVX-512 VPSHLDQ / VPSHRDQ** | 512-bit variable shifts on packed 64-bit ints | **USED** when we run Lekola CPU-fallback or AVX vectorised log-space sums. |
| **VNNI (AVX-512_VNNI)** | INT8/INT16 fused multiply-accumulate | Only relevant if we ever quantise an embedding pre-projection; not in canon forward. |
| **AMX** (Sapphire Rapids+) | Tile matmul | FORBIDDEN in canonical forward (matmul). |
| **IPP** | Intel Performance Primitives | OK for offline post-processing (e.g. dashboard rendering, JPEG output). |
| **TBB** | Threading building blocks | OK for orchestration; not in inner kernel. |



## Repo assets — we ALREADY HAVE these (do not reinvent)

| Asset | Path | Purpose |
|---|---|---|
| **LekolaCUDAAtom** | [`C:/LekolaCUDA311/lekola_cuda_atom.py`](file:///c:/LekolaCUDA311/lekola_cuda_atom.py) | INT64 bit-shift atom-step CUDA kernel (cupy RawKernel); `state_log += LUT[((drive_log >> k_alpha) >> 7) + half] << k_alpha`. ALL ops are integer ALU. |
| **lekola_mul_atom** | [`test_llm/gmc/lekola_mul_atom.py`](test_llm/gmc/lekola_mul_atom.py) | Multiplicative atom step in log-space. |
| **LekolaMuon** | [`test_llm/gmc/lekola_muon.py`](test_llm/gmc/lekola_muon.py) | Hessian-free Muon optimizer in INT64 log-space; weight update = NEG-then-ADD. |
| **LekolaTensor** | (in graph_oop) | Wraps `nn.Parameter` for canon-compliance gate; bare `nn.Parameter` is fraud 36 COVERAGE_LEAK. |
| **LekolaContextAttention** | [`test_llm/gmc/lekola_context_attention.py`](test_llm/gmc/lekola_context_attention.py) | Bit-shift attention (no q@k.T). |
| **LekolaHybridAttention** | [`test_llm/gmc/lekola_hybrid_attention.py`](test_llm/gmc/lekola_hybrid_attention.py) | 3:1 Lekola : standard mix per `lekola-hybrid-attention-builder`. |
| **lekola_optimal_attention** | [`test_llm/gmc/lekola_optimal_attention.py`](test_llm/gmc/lekola_optimal_attention.py) | NOTE: contains matmul violations per `architectural_coherence.md` — DO NOT use without first auditing for `F.linear` / `@`. |
| **Backend selector** | [`test_llm/gmc/lekola_backend_selector.py`](test_llm/gmc/lekola_backend_selector.py) | Picks `cuda_int64_native` / Triton / CPU AVX based on hardware probe; canon §93. |
| **Bit-shift audit** | [`test_llm/gmc/lekola_bitshift_audit.py`](test_llm/gmc/lekola_bitshift_audit.py) | Static analyzer that scans Python files for forbidden FP/matmul ops in forward path. |
| **CEGAR fast-closure** | [`test_llm/gmc/lekola_cegar_fast.py`](test_llm/gmc/lekola_cegar_fast.py) | Per-train-step LNBC bound check (canon §73). |
| **Alignment harness** | [`test_llm/gmc/lekola_alignment.py`](test_llm/gmc/lekola_alignment.py) | Verifies log-space layout alignment. |
| **Canon spec** | [`test_llm/gmc/lekola_canon_spec.py`](test_llm/gmc/lekola_canon_spec.py) | Pydantic CanonRunSpec + DerivedLekolaConfig single-source-of-truth. |



## Routing decision table

When the agent encounters a numerical operation:

```
op =  multiply  →  LekolaCUDAAtom.step_fused()  (NEVER F.linear or @)
op =  divide    →  ISUB on log-state  (NEVER FDIV or torch.div)
op =  power     →  IMUL on log-state  (NEVER torch.pow or **)
op =  sqrt      →  ISHR by 1          (NEVER torch.sqrt)
op =  attention →  LekolaContextAttention or LekolaHybridAttention
                   (NEVER scaled_dot_product_attention)
op =  optimizer →  LekolaMuon         (NEVER torch.optim.AdamW in canon path)
op =  GEMM      →  REJECT — there is no matmul in Lekola canon forward
```



## Pre-flight checklist (before writing any kernel-touching code)

```
[ ] Read C:/LekolaCUDA311/lekola_cuda_atom.py to understand the canonical step
[ ] Read test_llm/gmc/lekola_canon_spec.py for the Pydantic gate signatures
[ ] Run lekola_bitshift_audit.py against any new file before commit
[ ] Verify no F.linear, no @, no einsum-matmul, no scaled_dot_product_attention
[ ] Verify no math.pow / torch.pow (use IMUL on log-state instead)
[ ] Verify no math.sqrt / torch.sqrt (use ISHR by 1)
[ ] Verify no math.log / torch.log inside forward path (we ARE log-space)
[ ] Backend selector chose cuda_int64_native (or AVX-512 fallback)
```



## Why this matters for AIQ

Direct AIQ uplift:
- **A2 C (code)**: every new kernel passes `lekola_bitshift_audit.py` cleanly
- **A3 M (math)**: log-space identities are mathematically certified
- **A8 Zr (Z3 routing)**: integer arithmetic is fully decidable in QF_LIA
- **A14 Hc (hallucination)**: deterministic INT64 = bit-exact reproducibility =
  zero confabulation in numerical claims
- **A16 De (debug efficiency)**: bit-exact INT64 traces are easier to diff
  than FP runs (no `1.0000001 vs 1.0000003` chasing)



## Comparator (top-of-class)

- **NVIDIA**: H100 + CUTLASS-INT8 GEMM → 3 PFLOPS INT8 (matmul-based; we win
  on portability + determinism)
- **Intel**: Sapphire Rapids + AMX → 1.5 PFLOPS BF16 (matmul-based; not
  determinism-portable)
- **Lekola canon**: GTX 1650 + INT64 atom step → ≤ 500 ms/step at canonical
  config (R = 4, B = 32, after `torch.compile` per `performance_floor.md`).
  Wins on portability across consumer-to-datacenter GPUs without re-tune.



## Cross-link

This skill consumes the canon defined in:
- `c:/Users/user/.claude/skills/lekola-calculus/SKILL.md` §1 (log-difference law)
- `c:/ELARA-CORTEX-LLM/.claude/rules/architectural_coherence.md` (ZERO MATMUL)
- `c:/ELARA-CORTEX-LLM/.claude/rules/performance_floor.md` (torch.compile + R cap)
