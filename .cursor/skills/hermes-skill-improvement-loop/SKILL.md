---
name: hermes-skill-improvement-loop
description: >
  Measure → reflect → patch → validate → log → commit. Run after LRO
  optimisation or whenever a skill should learn from measured outcomes
  (Hermes-style), not from guesses.
---

# hermes-skill-improvement-loop

Do not edit a skill from intuition. Close the loop:

1. **Measure** — run the oracle, the competitor table, and the send-time model. Record the witness JSON.
2. **Reflect** — what moved, what did not, what the doctrine forbids claiming.
3. **Patch** — one lever (search order, entropy, classifier, send-score). Not a rewrite.
4. **Validate** — `cargo test --workspace --release`. Roundtrip still holds.
5. **Log** — one entry in `improvement-log.md` using `templates.md`.
6. **Commit** — skill + log + witness together.

If the measurement contradicts a sentence in `lro-bitshift-optimisation-rust`, patch that sentence. Skills that cannot cite a witness are guesses.
