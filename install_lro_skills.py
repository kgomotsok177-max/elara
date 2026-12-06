#!/usr/bin/env python3
"""Install ELARA LRO skills into Cursor and Claude user-global folders.

Copies the two skills next to this script into:

  ~/.cursor/skills/
  ~/.agents/skills/          (Agents Window + Terminal UI)
  ~/.claude/skills/          (Claude Code / Cursor compatibility)
  ~/.cursor/plugins/local/elara-lro/

On Windows also writes the same folders under %USERPROFILE%.

Usage:
  python install_lro_skills.py
  python install_lro_skills.py --dry-run
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

SKILLS = (
    "lro-bitshift-optimisation-rust",
    "hermes-skill-improvement-loop",
)
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "skills"


def copy_skill(src: Path, dest_root: Path, dry: bool) -> Path:
    dest = dest_root / src.name
    if dry:
        print(f"DRY {src} -> {dest}")
        return dest
    dest_root.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)
    print(f"OK  {dest}")
    return dest


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    home = Path.home()
    targets = [
        home / ".cursor" / "skills",
        home / ".agents" / "skills",
        home / ".claude" / "skills",
        home / ".cursor" / "plugins" / "local" / "elara-lro" / "skills",
    ]
    missing = [n for n in SKILLS if not (SRC / n / "SKILL.md").is_file()]
    if missing:
        print("missing SKILL.md for:", ", ".join(missing), file=sys.stderr)
        return 1
    for dest_root in targets:
        for name in SKILLS:
            copy_skill(SRC / name, dest_root, args.dry_run)
    # Keep plugin manifests next to the local plugin skills.
    plugin_root = home / ".cursor" / "plugins" / "local" / "elara-lro"
    if not args.dry_run:
        plugin_root.mkdir(parents=True, exist_ok=True)
        for rel in (
            "plugin.json",
            ".cursor-plugin/plugin.json",
            ".cursor-plugin/marketplace.json",
            ".claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json",
        ):
            src = ROOT / rel
            if src.is_file():
                out = plugin_root / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, out)
    print("Installed. Cursor: Settings → Agents → Sync Skills for Cloud Agents.")
    print("Claude Code: skills are in ~/.claude/skills/. Claude.ai: upload the zips.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
