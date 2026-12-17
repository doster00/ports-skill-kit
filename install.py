#!/usr/bin/env python3
"""Install this kit's `ports` skill into Claude Code (~/.claude/skills/ports) and/or Codex (~/.codex/skills/ports).

Usage: python install.py [--claude] [--codex] [--force]
With no option, installs into whichever of the two exists. Writes the kit's absolute path into SKILL.md (the skill reads
the knowledge base from here). An installed `ports` skill is replaced only with --force (the previous one becomes ports.bak).
"""
import os
import shutil
import sys

KIT = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
SOURCE = os.path.join(KIT, "skills", "ports")


def install(base, force):
    target = os.path.join(base, "skills", "ports")
    if os.path.exists(target):
        if not force:
            print(f"already exists: {target} (use --force)")
            return
        bak = target + ".bak"
        if os.path.exists(bak):
            shutil.rmtree(bak)
        os.rename(target, bak)
    shutil.copytree(SOURCE, target)
    skill = os.path.join(target, "SKILL.md")
    text = open(skill, encoding="utf-8").read().replace("<kit>", KIT)
    open(skill, "w", encoding="utf-8", newline="\n").write(text)
    print(f"installed: {target} (knowledge base at {KIT})")


def main():
    args = set(sys.argv[1:])
    targets = [a for a in ("--claude", "--codex") if a in args] or ["--claude", "--codex"]
    home = os.path.expanduser("~")
    for t in targets:
        base = os.path.join(home, ".claude" if t == "--claude" else ".codex")
        if t not in args and not os.path.isdir(base):
            continue
        install(base, "--force" in args)


if __name__ == "__main__":
    main()
