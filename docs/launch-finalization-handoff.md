# Launch Finalization Handoff (Source of Truth)

## Purpose

This document finalizes the current work state and provides an unambiguous SDLC handoff so the next agent can continue without guessing.

## Scope and intent

- Deep review is required before any deployment fixes.
- Hostinger changes come after review findings are resolved.
- This handoff captures what is **verified**, what is **not verified**, and what remains to ship.

## Current state (local vs external)

### Locally verifiable in this repository snapshot

- This repository snapshot is minimal and currently does not contain the referenced application code paths.
- The local git history here does not include commit `19586cfd` at handoff creation time.

### Clipboard-reported external facts (must be re-validated in target repo/session)

1. **CI status (reported):** Commit `19586cfd` had successful GitHub CI run `36241579022` on:
   - `pytest`
   - `container`
   - `gates`
   - `regression-gate`
2. **Resume helper state (reported):** original helper preserved as `907d70cc...` at capture time.
3. **Private container state (reported):** private production container still stopped.
4. **Tooling constraint (reported):** no Hostinger MCP server connected in that session; helper scripts/VPS path planned.

### Explicit non-facts (not yet proven / not yet complete)

The following were explicitly stated as incomplete and must not be assumed done:

- Artifact download and digest verification for the CI run are **not** complete.
- Stopped-database copy probe is **not** wired into the pre-start check.
- Private production container has **not** been restarted by the reported flow.
- Public sites are still down.
- DNS changes have not been made.
- Inbox delivery and physical device call evidence are not proven by this step.

## Root issue currently blocking resume

The stopped database check fails because SQLite probe logic expects journal sidecars that are often absent after clean shutdown (for example, WAL/journal sidecar files). A hand-typed success condition is explicitly disallowed because it can reintroduce launch-gate failures.

## Required implementation direction

Implement and verify this sequence:

1. Make a **private copy** of the DB files for probe use.
2. Compute inventory from files actually present (including absent sidecars).
3. Attach this copy-based inventory only to the **pre-start probe** path.
4. Keep original production data handling unchanged for normal runtime.
5. Re-run CI and capture evidence after wiring.

## Deep-review pass tracking

Six review scopes were defined:

1. Control flow
2. Call contracts
3. Data and security
4. Proof assumptions
5. Runtime and resources
6. Tests and gaps

Known interruption: tests-and-gaps pass disconnected before reporting and was to be restarted.

### Pass identifiers captured in the clipboard

- `PASS_A`: `4f96dff9-8ed3-4d79-b052-378d4ce61c25`
- `PASS_B`: `0cb193b1-e74e-47dc-856d-3e86db9a1eae`
- `PASS_C`: `44a5cac4-2fac-4282-a9e3-70493aa10512`
- `PASS_D`: `12a8f994-d6cc-466d-bf60-503cc86b9ff1`
- `PASS_E`: `e47d1988-b9fb-43ec-bb03-cfed463b0224`
- `PASS_F`: `1c0e18a0-ff52-4a7d-bfde-2929eb2841e1`

Workspace path in the captured script:

- `C:\Users\user\.cursor\projects\c-ai-elara-cortex-hostinger\agent-transcripts\d03ad4d2-6dba-49c9-9980-5a1ddb95857d\subagents`

### Pass execution state at handoff capture

| Scope | Status at capture | Notes |
| --- | --- | --- |
| Control flow | Unknown (under check) | Included in "checking the other five passes." |
| Call contracts | Unknown (under check) | Included in "checking the other five passes." |
| Data and security | Unknown (under check) | Included in "checking the other five passes." |
| Proof assumptions | Unknown (under check) | Included in "checking the other five passes." |
| Runtime and resources | Unknown (under check) | Included in "checking the other five passes." |
| Tests and gaps | Failed/disconnected | Must be restarted before release decisions. |

Important: PASS_A..PASS_F IDs were captured, but the clipboard text does not map each ID to a scope. The next agent must map ID-to-scope from the transcript artifacts before using any single pass result as authoritative.

## Evidence quality policy

Do not mark release-ready without all required receipts below:

1. CI success for the final commit.
2. Artifact retrieval and digest verification for release-gate evidence.
3. Explicit stopped-database probe evidence showing inventory computation from actual files.
4. Container resume/start evidence on the private stage.
5. Deployment evidence for public site recovery (if in current release scope).

## Next-agent execution checklist

Follow these steps in order:

1. Refresh live repository state and confirm branch/commit being released.
2. Validate that referenced commit/run IDs exist in the active repository/session before using them as release evidence.
3. Re-run or complete deep bug review passes, including tests-and-gaps.
4. Implement the stopped-database copy probe wiring in pre-start checks.
5. Add or update tests:
   - sidecar-absent inventory behavior
   - resume path using computed inventory
6. Run full CI on the new commit.
7. Download artifacts and verify digests.
8. Resume private stage container and capture logs.
9. Only after all above succeed, continue Hostinger deployment actions.
10. Record final release receipt in a dedicated `release-receipt` document.

## Out-of-scope assumptions to avoid

- "CI green" alone is not a release receipt.
- "Probe passes locally" without evidence capture is not sufficient.
- A resume helper being unchanged is not equivalent to launch completion.
- Assuming Hostinger deployment can proceed before deep review closure.

## Handoff clarity contract

When updating this work, always maintain:

- one section listing what is done (with proof),
- one section listing what is not done (with blockers),
- one deterministic next-step checklist.

This contract is intended to prevent future agent confusion and drift.
