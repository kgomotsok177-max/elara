# ELARA plugin catalog

Install hub for **Cursor**, **Claude Code**, **Codex**, and **Claude.ai**.  
**CODE BY .LEKOLA — ELARA-CORTEX**

---

## Quick install (this machine)

```powershell
git clone https://github.com/kgomotsok177-max/elara-bitshift-codegraph.git
cd elara-bitshift-codegraph
python scripts/install_fleet.py --global --claude-settings --codex-config
```

Reload **Cursor** · restart **Claude Code** · restart **Codex**.

---

## Published plugins

| Plugin | Repository | Surfaces | What it gives you |
| --- | --- | --- | --- |
| **elara-bitshift-codegraph** | [elara-bitshift-codegraph](https://github.com/kgomotsok177-max/elara-bitshift-codegraph) | Cursor, Claude, Codex | `lekola-bit-shift-arithmetic`, `elara-codegraph-networkx`, `lro-bitshift-optimisation-rust` + `/lro` commands; fleet installer |
| **elara-lro** (this repo) | [elara](https://github.com/kgomotsok177-max/elara) | Cursor, Claude, Cloud Agents | LRO bitshift, Hermes loop, codegraph skills (legacy bundle); `install_lro_skills.py` |
| **speckit-plugin** | [speckit-plugin](https://github.com/kgomotsok177-max/speckit-plugin) | Claude | GitHub Spec Kit as Claude plugin |
| **elara-writer-qa** | [elara-writer-qa](https://github.com/kgomotsok177-max/elara-writer-qa) | Claude, Gemini CLI | Shakespeare QA / evidence-backed writing MCP |

**Recommended:** prefer **elara-bitshift-codegraph** for the full bit-shift + codegraph + LRO command set and the maintained Python engine (`cli.py --self-test`).

---

## Cursor

### Marketplace from GitHub (user scope)

1. **Customize → Plugins → Add from GitHub**
2. Install each repository as its own plugin (user scope, not a single project):
   - `https://github.com/kgomotsok177-max/elara-bitshift-codegraph`
   - `https://github.com/kgomotsok177-max/elara` → plugin **elara-lro**
3. **Settings → Agents → Sync Skills for Cloud Agents** (optional, for Cloud Agents).

### Local plugins (Windows)

After `install_fleet.py --global`, this path is populated:

`%USERPROFILE%\.cursor\plugins\local\elara-bitshift-codegraph`

Slash commands (user scope): `%USERPROFILE%\.cursor\commands\`

| Command |
| --- |
| `/lekola-bit-shift-arithmetic` |
| `/elara-codegraph-networkx` |
| `/lro-bitshift-optimisation-rust` |
| `/lro` |

---

## Claude Code

```text
/plugin marketplace add kgomotsok177-max/elara-bitshift-codegraph
/plugin install elara-bitshift-codegraph@elara-bitshift-codegraph
```

Also available:

```text
/plugin marketplace add kgomotsok177-max/elara
/plugin install elara-lro
```

Fleet script also registers marketplaces in `~/.claude/settings.json` when you run `install_fleet.py --claude-settings`.

---

## Codex

Run fleet install (writes `~/.agents/skills/` and appends a local marketplace block to `~/.codex/config.toml`), then restart Codex.

---

## ElaraOne / Elara Send cloud agents

Commit `.claude/skills/`, `.cursor/skills/`, and `.agents/skills/` into product repos (see `elara-bitshift-codegraph` → `scripts/propagate_github_repos.md`), or sync from **elara-send** checkouts that already embed skills.

---

## Maintainer

Add a row to the table above when a new plugin repo ships; bump `.cursor-plugin/marketplace.json` and `.claude-plugin/marketplace.json` in this repo when the LRO bundle changes.