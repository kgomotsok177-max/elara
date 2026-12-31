# elara

<!-- SPECKIT-GRAPHIFY START -->
## Spec Kit and Graphify are mandatory for code

This applies to every agent, local or cloud, whenever it writes, changes, refactors or debugs code here. It does not apply to questions or read-only work.

1. **Graphify first.** Use the Graphify MCP server and the `graphify-code-context` skill to find the relevant code, its callers, change impact and linked tests before you design or edit. This repository is `kgomotsok177-max/elara`.
2. **Then Spec Kit.** Follow the `speckit-*` skills in this order: `speckit-specify`, `speckit-plan`, `speckit-tasks`, `speckit-implement`. Continue an existing spec in `specs/` when the work belongs to it. The skills are in `.claude/skills/` and `.agents/skills/`; never run `specify init` here, because `.specify/` already exists.
3. **Be honest about gaps.** If either tool is unavailable, not signed in, or the repository is not indexed, say so and continue with what works. Never claim a step ran when it did not.

The other rules of this repository still apply. A direct instruction from the user takes priority.
<!-- SPECKIT-GRAPHIFY END -->

<!-- ELARA-SKILLS START -->
## ELARA skills

In `.claude/skills/` and `.agents/skills/`. Read the skill's `SKILL.md` before using it.

- `lro-bitshift-optimisation-rust`: speed or size work on integer and bit-level hot paths. Prove the round trip first, then measure.
- `elara-codegraph-networkx`: a code graph with Z3 certificates for orphans, cycles and the cheapest call layer. Needs `networkx` and `z3-solver`. For JavaScript, run `npm install` in its `engine/` once.
- `lekola-bit-shift-arithmetic`: integer log-space arithmetic. Only for kernels already designed that way; it does not ban floating point elsewhere, and the kernels and `C:/` paths it names are not in this repository.

These add to the other rules here and replace none of them. Report only what ran.
<!-- ELARA-SKILLS END -->
