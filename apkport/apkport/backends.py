"""Backends: quem de fato gera o port para cada rota.

O apkport nao reimplementa os geradores que ja funcionam. Ele escolhe, na ordem de tentativa, entre:

  portgen-unity      portgen (moldes dArkOS): unity6-gles3 (Unity 2022+ IL2CPP) ou dtr-loader (ate 2021)
  portgen-gamemaker  portgen: gmloader-next
  pmunity-apk        portmaster-unity, rota D (o player Android do proprio jogo via ua_host/ua_host64)
  apkport            o scaffold do proprio apkport (Godot, LOVE, loader .so; e Unity/GameMaker sem as ferramentas acima)

Onde estao as ferramentas: --tool NOME=PASTA, variavel APKPORT_<NOME> (PORTGEN, PMUNITY) ou
~/.config/apkport/tools.json ({"portgen": "...", "pmunity": "..."}).
"""
import json
import os
import re
import subprocess
import sys

TOOL_FILES = {"portgen": "portgen.py", "pmunity": os.path.join("convert", "pmunity")}

# Ajustes que cada backend aceita. As correcoes do catalogo (fixes.json) so usam estas chaves.
KNOBS = {
    "portgen-unity": {
        "fps": "30 ou 60 (padrao 30)",
        "zram": "MB de zram durante a sessao (jogo maior que a RAM)",
        "swap_ab": "troca A e B",
        "bool_safe": "bool.Parse nao lanca excecao (diagnostico de save que trava)",
        "input_ids": "Input System novo que ignora o controle",
        "noop": "metodos void a neutralizar, Classe::Metodo:nparams[,...]",
        "load_libs": "bibliotecas extras a carregar",
        "flag_files": "arquivos de opcao na pasta do jogo: fps60, cutscenes, pro, lowmem, cursor, shots",
    },
    "portgen-gamemaker": {
        "fps": "30 ou 60",
        "zram": "MB de zram durante a sessao",
    },
    "pmunity-apk": {
        "abi": "arm64-v8a ou armeabi-v7a (player escolhido)",
        "il2cpp": "Mono 32 bits compilado para IL2CPP arm64 (player.il2cpp)",
    },
    "apkport": {
        "ini": "chaves do conf/apkport.ini (render.*, quality.*, display.*)",
    },
}


def load_tools(explicit=None):
    """Pastas das ferramentas externas, sem adivinhar caminhos pessoais."""
    tools = {}
    cfg = os.path.join(os.path.expanduser("~"), ".config", "apkport", "tools.json")
    if os.path.isfile(cfg):
        with open(cfg, encoding="utf-8") as f:
            tools.update(json.load(f))
    for name in TOOL_FILES:
        env = os.environ.get("APKPORT_" + name.upper())
        if env:
            tools[name] = env
    tools.update(explicit or {})
    found = {}
    for name, path in tools.items():
        if name in TOOL_FILES and path:
            path = os.path.abspath(os.path.expanduser(path))
            found[name] = {"path": path, "ok": os.path.exists(os.path.join(path, TOOL_FILES[name]))}
    return found


def _unity_major(v):
    m = re.match(r"(\d+)\.", v or "")
    return int(m.group(1)) if m else None


def candidates(report, tools):
    """Lista ordenada de tentativas para este APK. Cada item: backend, variante, motivo e se a
    ferramenta esta disponivel. A primeira disponivel e a escolhida pelo `generate --backend auto`."""
    eng = report["engine"]["id"]
    abi = report.get("abi_selected")
    blockers = [f for f in report["flags"] if f["level"] == "blocker"]
    out = []

    def add(backend, variant, why, needs=None):
        ok = True if needs is None else bool(tools.get(needs, {}).get("ok"))
        out.append({"backend": backend, "variant": variant, "why": why, "tool": needs, "available": ok})

    if blockers:
        return out
    if eng == "unity":
        u = report.get("unity", {})
        major = _unity_major(u.get("version"))
        if u.get("backend") == "il2cpp" and abi == "arm64-v8a":
            if major and major >= 2022:
                add("portgen-unity", "unity6-gles3", "Unity %s IL2CPP: molde testado no dArkOS (RG52)" % u.get("version"), "portgen")
                add("pmunity-apk", "arm64-v8a", "player Android do jogo via ua_host64", "pmunity")
            else:
                add("pmunity-apk", "arm64-v8a", "Unity %s IL2CPP: player do jogo via ua_host64" % u.get("version"), "pmunity")
                add("portgen-unity", "dtr-loader", "dtr-loader (experimental: pacote de outro jogo gravado)", "portgen")
        elif u.get("backend") == "mono":
            add("pmunity-apk", "armeabi-v7a", "Unity Mono: player armv7 do jogo (precisa de userland armhf)", "pmunity")
            add("pmunity-apk", "il2cpp-arm64", "Unity Mono compilado para IL2CPP arm64 (sistemas so 64 bits)", "pmunity")
        add("apkport", "unity-ua_host", "scaffold apkport com ua_host do portmaster-unity (binario fornecido a mao)")
    elif eng == "gamemaker":
        g = report.get("gamemaker", {})
        if g.get("yyc"):
            add("apkport", "gamemaker-yyc", "YYC: so o scaffold manual (sem patch de bytecode)")
        else:
            add("portgen-gamemaker", "gmloadernext", "GameMaker VM: gmloader-next", "portgen")
            add("apkport", "gamemaker", "scaffold apkport com gmloader-next fornecido a mao")
    elif eng in ("godot", "love"):
        add("apkport", eng, "runtime do PortMaster")
    elif eng in ("native-activity", "native-jni", "sdl", "cocos2dx", "unreal", "defold", "solar2d", "haxe-lime"):
        add("apkport", "so_loader", "loader .so proprio: ha codigo C a escrever (needs-work)")
    return out


def pick(report, tools, wanted="auto"):
    cands = candidates(report, tools)
    if wanted != "auto":
        bk, _, var = wanted.partition(":")
        for c in cands:
            if c["backend"] == bk and (not var or c["variant"] == var):
                return c, cands
        raise ValueError("backend %s nao se aplica a este APK (opcoes: %s)" % (
            wanted, ", ".join("%s:%s" % (c["backend"], c["variant"]) for c in cands) or "nenhuma"))
    for c in cands:
        if c["available"]:
            return c, cands
    raise ValueError("nenhum backend disponivel para este APK (%s). Tentativas: %s" % (
        report["engine"]["id"], "; ".join("%s:%s (%s)" % (c["backend"], c["variant"],
                                                          "ok" if c["available"] else "ferramenta %s ausente" % c["tool"])
                                         for c in cands) or "nenhuma rota"))


def _slug(s):
    return re.sub(r"[^a-z0-9]", "", s.lower()) or "jogo"


def generate_portgen(cand, report, src, out, title, slug, knobs, tools, targets="rg52", dev=None):
    """Chama `portgen new --yes` e devolve onde ficou o port."""
    pg = os.path.join(tools["portgen"]["path"], "portgen.py")
    cmd = [sys.executable, pg, "new", src, "--yes", "--name", title, "--slug", _slug(slug),
           "--dev", dev or "detentores de direitos do jogo", "--targets", targets,
           "--fps", str(knobs.get("fps", 30)), "--out", out]
    if knobs.get("zram"):
        cmd += ["--zram", str(knobs["zram"])]
    for k in ("swap_ab", "bool_safe", "input_ids"):
        if knobs.get(k):
            cmd.append("--" + k.replace("_", "-"))
    if cand["backend"] == "portgen-unity":
        cmd += ["--noop", knobs.get("noop") or "-", "--load-libs",
                knobs.get("load_libs") or " ".join(report.get("unity", {}).get("load_libs", [])) or "-"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Gerado em: (.+)", p.stdout)
    if p.returncode not in (0, 1) or not m:
        raise RuntimeError("portgen falhou (codigo %d): %s" % (p.returncode, (p.stderr or p.stdout)[-800:]))
    port = m.group(1).strip()
    game = os.path.join(port, _slug(slug))
    for flag in knobs.get("flag_files", []):
        if flag in ("fps60", "cutscenes", "pro", "lowmem", "cursor", "shots"):
            open(os.path.join(game, flag), "w").close()
    problems = re.findall(r"PROBLEMA: (.+)", p.stdout)
    return {"backend": cand["backend"], "variant": cand["variant"], "port_dir": port, "game_dir": game,
            "launcher": os.path.join(port, title + ".sh"), "problems": problems, "knobs": knobs,
            # run-console.sh para o frontend, roda o jogo e devolve o frontend (o mesmo caminho do menu)
            "run_cmd": "bash ./run-console.sh 0", "data_dir": None, "log_file": "launch.log",
            "stdout": p.stdout[-2000:]}
