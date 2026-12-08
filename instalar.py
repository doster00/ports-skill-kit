#!/usr/bin/env python3
"""Instala a skill `ports` deste kit no Claude Code (~/.claude/skills/ports) e/ou no Codex (~/.codex/skills/ports).

Uso: python instalar.py [--claude] [--codex] [--forcar]
Sem opção, instala nos dois que existirem. Escreve o caminho absoluto do kit dentro do SKILL.md (a skill lê a base daqui).
Uma skill `ports` já instalada só é trocada com --forcar (a anterior vira ports.bak).
"""
import os
import shutil
import sys

KIT = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
ORIGEM = os.path.join(KIT, "skills", "ports")


def instalar(base, forcar):
    destino = os.path.join(base, "skills", "ports")
    if os.path.exists(destino):
        if not forcar:
            print(f"já existe: {destino} (use --forcar)")
            return
        bak = destino + ".bak"
        if os.path.exists(bak):
            shutil.rmtree(bak)
        os.rename(destino, bak)
    shutil.copytree(ORIGEM, destino)
    skill = os.path.join(destino, "SKILL.md")
    texto = open(skill, encoding="utf-8").read().replace("<kit>", KIT)
    open(skill, "w", encoding="utf-8", newline="\n").write(texto)
    print(f"instalada: {destino} (base em {KIT})")


def main():
    args = set(sys.argv[1:])
    alvos = [a for a in ("--claude", "--codex") if a in args] or ["--claude", "--codex"]
    casa = os.path.expanduser("~")
    for alvo in alvos:
        base = os.path.join(casa, ".claude" if alvo == "--claude" else ".codex")
        if alvo not in args and not os.path.isdir(base):
            continue
        instalar(base, "--forcar" in args)


if __name__ == "__main__":
    main()
