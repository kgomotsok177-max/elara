# ELARA plugins (Cursor + Claude + Codex)

**Full catalog:** [PLUGINS.md](./PLUGINS.md) — all official ELARA plugin repos, install paths, and slash commands.

**New consolidated bundle (2026-12):** [elara-bitshift-codegraph](https://github.com/kgomotsok177-max/elara-bitshift-codegraph) (bit-shift + codegraph engine + LRO commands + fleet installer).

---

# ELARA LRO skills (this repository)

Three skills, one plugin:

| Skill | When |
| --- | --- |
| `lro-bitshift-optimisation-rust` | Integer LRO on Elara Send lever 3 or flow-solve-api |
| `hermes-skill-improvement-loop` | After an LRO run: measure → patch → log → commit |
| `elara-codegraph-networkx` | AST → NetworkX → Z3 (connected, orphans, call DAG, Markov CK, LRO min) |

## Cursor — every session, every repo, every Cloud Agent

1. **This repository as a marketplace**
   - Cursor: **Customize → From GitHub Repository**
   - Paste `https://github.com/kgomotsok177-max/elara`
   - Install **elara-lro** at **user** scope (not one project)
2. **Sync to Cloud Agents**
   - **Settings → Agents → Context and Tools → Sync Skills for Cloud Agents**
   - Confirm. New Cloud Agents you start then load these skills even on empty repos.
3. Optional on a laptop: `python install_lro_skills.py`

Hosted Cloud Agents load plugins installed on your Cursor account, plus skills synced from `~/.cursor/skills/`. They do not see a laptop-only folder until you sync.

## Claude Code — every repo on that machine

```bash
python install_lro_skills.py
```

or:

```bash
mkdir -p ~/.claude/skills
cp -R skills/lro-bitshift-optimisation-rust ~/.claude/skills/
cp -R skills/hermes-skill-improvement-loop ~/.claude/skills/
```

Marketplace:

```text
claude plugin marketplace add kgomotsok177-max/elara
claude plugin install elara-lro
```

## Claude.ai

Upload each zip under **Settings → Capabilities → Skills** (one zip per skill). Do not combine them.

## Elara Send cloud agents

The same folders are also committed under `elara-send` as `.cursor/skills/` and `.claude/skills/`, which Cloud Agents load from the checkout.
