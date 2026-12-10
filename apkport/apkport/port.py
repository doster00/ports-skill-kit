"""Gerar, configurar, validar e empacotar um port no layout do PortMaster."""
import configparser
import json
import os
import re
import shutil
import subprocess
import unicodedata
import zipfile

from . import binfmt

TPL = os.path.join(os.path.dirname(__file__), "templates")
NAME_RX = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
GAME_FILE_RX = re.compile(r"(\.apk|\.xapk|\.apks|\.obb|\.ipa|libil2cpp\.so|libunity\.so|libyoyo\.so|"
                          r"global-metadata\.dat|game\.droid|game\.port|data\.win|\.pck|game\.love)$", re.I)
INI_KEYS = {
    "render": {"width": r"auto|\d{3,4}", "height": r"auto|\d{3,4}", "scale": r"0?\.\d+|1(\.0+)?",
               "aspect": r"auto|\d+:\d+", "fps": r"auto|android|desktop|\d{2,3}"},
    "quality": {"level": r"auto|low|medium|high", "texture_scale": r"1|2|4"},
    "display": {"rotate": r"auto|0|90|270", "mali": r"firmware|bundled", "system_libs": r"auto|0|1"},
    "runtime": {"name": r"[A-Za-z0-9_.-]+"},
}
ROUTE_RUNTIME = {
    "unity": ["runtime/ua_host64"],
    "gamemaker": ["runtime/gmloadernext.aarch64", "runtime/lib"],
    "godot": [], "love": [],
    "so_loader": ["runtime/{name}.aarch64"],
}


def _route_runtime(route, abis):
    """Runtime esperado por rota e ABI: APK so com 32 bits usa ua_host, nao ua_host64."""
    if route == "unity":
        return ["runtime/ua_host"] if "arm64-v8a" not in abis else ["runtime/ua_host64"]
    return ROUTE_RUNTIME.get(route, [])
INI_TEXT = """; apkport.ini - ajustes do port. Edite e abra o jogo de novo. Linhas com ; sao comentarios.

[render]
; resolucao interna. auto = a do painel. Ex.: width = 960 / height = 544
width = {render.width}
height = {render.height}
; fracao do painel (0.25 a 1.0). 0.75 costuma dar ~40% mais desempenho com pouca perda
scale = {render.scale}
; auto = aspecto do painel. Ex.: 16:9 (barras pretas em painel 4:3)
aspect = {render.aspect}
; auto = o do jogo. Ou 30, 60 ...
fps = {render.fps}

[quality]
; auto (pela RAM/SoC) | low | medium | high
level = {quality.level}
; divisor do lado das texturas/sprites: 1 (original), 2 (metade), 4. So nas rotas que suportam (veja README)
texture_scale = {quality.texture_scale}

[display]
; auto | 0 | 90 | 270. auto gira quando o painel fisico e vertical (ex.: RG52 Mini 720x1280)
rotate = {display.rotate}
; firmware = troca o libMali embutido no port pelo do sistema | bundled = usa o embutido
mali = {display.mali}
; auto | 0 | 1. 1 = usa glibc/SDL2/ALSA do sistema em vez das embutidas em libs/
system_libs = {display.system_libs}

[runtime]
; runtime do PortMaster (rotas godot/love). Ex.: frt_3.5.2, love_11.5
name = {runtime.name}
"""
DEFAULTS = {"render.width": "auto", "render.height": "auto", "render.scale": "1.0", "render.aspect": "auto",
            "render.fps": "auto", "quality.level": "auto", "quality.texture_scale": "1",
            "display.rotate": "auto", "display.mali": "firmware", "display.system_libs": "auto",
            "runtime.name": "-"}


def slugify(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "", s.lower())
    return s or "jogo"


def _tpl(name, subs):
    with open(os.path.join(TPL, name), encoding="utf-8") as f:
        t = f.read()
    for k, v in subs.items():
        t = t.replace("@@%s@@" % k, str(v))
    return t


def _write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.chmod(path, mode)


def scaffold(report, plan, out, name=None, title=None, porter="apkport", runtime_dir=None, force=False):
    if plan["status"] == "blocked" and not force:
        why = "; ".join(b["message"] for b in plan["blockers"]) or "engine sem rota (%s)" % plan["engine"]
        raise RuntimeError("plano bloqueado: " + why)
    route = plan["route"]
    title = title or report["manifest"].get("label") or plan["game"]
    name = name or slugify(title)
    if not NAME_RX.match(name):
        raise ValueError("portname invalido (minusculas/numeros, comecando por letra ou numero): " + name)
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    script = re.sub(r"[^A-Za-z0-9 .'-]", "", ascii_title).strip() or name.capitalize()
    if not re.search(r"[A-Z]", script):
        script = script[:1].upper() + script[1:]
    root = os.path.join(out, name)
    game = os.path.join(root, name)
    if os.path.exists(root):
        if not force:
            raise FileExistsError(root + " ja existe (use --force)")
    os.makedirs(game, exist_ok=True)
    m = report["manifest"]
    abis = [a for a in ("arm64-v8a", "armeabi-v7a") if a in report["abis"]]
    subs = {"PORTNAME": name, "SCRIPT": script + ".sh", "ROUTE": route, "TITLE": title.replace('"', ""),
            "PACKAGE": m.get("package") or "", "SHA256": report["input"].get("sha256") or "",
            "ABIS": " ".join(abis)}

    _write(os.path.join(root, script + ".sh"), _tpl("launcher.sh", subs), 0o755)
    _write(os.path.join(game, "tools", "apkport-env.sh"), _tpl("apkport-env.sh", subs), 0o755)
    _write(os.path.join(game, "tools", "setup-from-apk.sh"), _tpl("setup-from-apk.sh", subs), 0o755)

    d = dict(DEFAULTS)
    d.update(plan.get("defaults", {}))
    if route == "godot":
        d["runtime.name"] = {4: "godot4-VERIFICAR", 3: "frt_3.5.2", 2: "frt_2.1.6"}.get(report.get("godot", {}).get("major"), "frt_3.5.2")
    elif route == "love":
        d["runtime.name"] = "love_11.5"
    ini = INI_TEXT
    for k, v in d.items():
        ini = ini.replace("{%s}" % k, v)
    _write(os.path.join(game, "conf", "apkport.ini"), ini)
    _write(os.path.join(game, "gamedata", "COLOQUE_SEU_APK_AQUI.txt"),
           "Copie para esta pasta o APK (ou XAPK, ou base.apk + splits + .obb) da SUA copia de %s.\n"
           "Pacote esperado: %s  versao: %s (%s)\n" % (title, m.get("package"), m.get("version_name"), m.get("version_code")))
    _write(os.path.join(game, name + ".gptk"),
           "# gptokeyb: sem mapeamentos, so o atalho de saida (SELECT+START).\n"
           "# O controle chega ao jogo como gamepad SDL. Para jogo de teclado/toque, mapeie aqui (ex.: a = enter).\n")
    os.makedirs(os.path.join(game, "runtime"), exist_ok=True)
    os.makedirs(os.path.join(game, "libs"), exist_ok=True)
    os.makedirs(os.path.join(game, "licenses"), exist_ok=True)

    if route == "unity":
        u = report.get("unity", {})
        pkg = {"package": m.get("package"), "apk": "base.apk", "version_code": m.get("version_code"),
               "version_name": m.get("version_name"), "min_sdk": m.get("min_sdk"), "target_sdk": m.get("target_sdk"),
               "meta_data": {k: (str(v).lower() if isinstance(v, bool) else str(v)) for k, v in m.get("meta_data", {}).items()},
               "abi": "@ABI@", "backend": u.get("backend"), "unity_version": u.get("version"), "source": "apk"}
        _write(os.path.join(game, "tools", "android_package.json.in"), json.dumps(pkg, indent=1) + "\n")
    elif route == "gamemaker":
        gm = {"save_dir": "saves", "apk_path": "game.port", "show_cursor": False, "disable_controller": False,
              "disable_depth": False, "disable_extensions": True, "disable_joystick": False,
              "disable_rumble": False, "rumble_scale": 4.0, "disable_texhack": False}
        _write(os.path.join(game, "gmloader.json"), json.dumps(gm, indent=4) + "\n")
    elif route == "so_loader":
        os.makedirs(os.path.join(root, "runtime-src"), exist_ok=True)
        shutil.copy(os.path.join(TPL, "apkport_cfg.h"), os.path.join(root, "runtime-src", "apkport_cfg.h"))

    copied = []
    if runtime_dir and os.path.isdir(runtime_dir):
        for f in sorted(os.listdir(runtime_dir)):
            src = os.path.join(runtime_dir, f)
            dst = os.path.join(game, "runtime", f)
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
            copied.append(f)
    missing = [p.format(name=name) for p in _route_runtime(route, abis)
               if not os.path.exists(os.path.join(game, p.format(name=name)))]

    arch = ["aarch64"] if "arm64-v8a" in abis or route in ("godot", "love") else ["armhf"]
    rt = None
    if route in ("godot", "love"):
        rt = d["runtime.name"] + ".squashfs"
    port_json = {
        "version": 2, "name": name + ".zip", "items": [script + ".sh", name], "items_opt": None,
        "attr": {"title": title, "porter": [porter],
                 "desc": "%s (build Android) rodando nativamente em Linux ARM. Rota: %s." % (title, route),
                 "inst": "Requer a sua propria copia do jogo para Android. Copie o APK/XAPK para ports/%s/gamedata e abra o port; a primeira abertura instala." % name,
                 "genres": ["other"], "image": {}, "rtr": False, "exp": True, "runtime": rt,
                 "reqs": [] if "aarch64" in arch else ["armhf"], "arch": arch}}
    _write(os.path.join(root, "port.json"), json.dumps(port_json, indent=4, ensure_ascii=False) + "\n")
    _write(os.path.join(root, "gameinfo.xml"),
           '<?xml version="1.0" encoding="utf-8"?>\n<gameList>\n  <game>\n    <path>./%s.sh</path>\n    <name>%s</name>\n'
           '    <desc>%s</desc>\n    <developer></developer>\n    <publisher></publisher>\n    <genre>Other</genre>\n'
           '    <image>./%s/screenshot.png</image>\n  </game>\n</gameList>\n'
           % (script, _xml(title), _xml(port_json["attr"]["desc"]), name))
    _write(os.path.join(root, "README.md"), _readme(title, name, plan, missing))
    todo = _todo(report, plan, name, missing)
    _write(os.path.join(root, "PORT_PLAN.json"),
           json.dumps({"plan": plan, "analysis": report, "todo": todo,
                       "runtime_files": _route_runtime(route, abis)}, indent=1, ensure_ascii=False) + "\n")
    return {"port_dir": root, "portname": name, "script": script + ".sh", "route": route,
            "runtime_copied": copied, "runtime_missing": missing, "todo": todo}


def _xml(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _todo(report, plan, name, missing):
    t = []
    for p in missing:
        t.append({"id": "runtime", "do": "Colocar %s em %s/ (fonte: %s)" % (p, name, plan.get("backend_source"))})
    t.append({"id": "screenshot", "do": "Adicionar screenshot.png (ou .jpg) 4:3 na raiz do port, tirado no aparelho"})
    t.append({"id": "metadata", "do": "Revisar port.json (genres, desc, porter) e gameinfo.xml"})
    t.append({"id": "licenses", "do": "Por em %s/licenses/ a licenca de cada binario de runtime distribuido" % name})
    if plan["route"] == "so_loader":
        t.append({"id": "loader", "do": "Compilar o loader do jogo como runtime/%s.aarch64 lendo runtime-src/apkport_cfg.h" % name})
    if plan["route"] == "godot":
        t.append({"id": "godot-version", "do": "Conferir a versao exata do Godot do jogo e ajustar [runtime] name no apkport.ini e 'runtime' no port.json"})
    for w in plan["warnings"]:
        t.append({"id": "warn:" + w["code"], "do": w["message"]})
    t.append({"id": "device-test", "do": "Testar no aparelho; em falha rodar `apkport doctor <log.txt>`"})
    return t


def _readme(title, name, plan, missing):
    knobs = "\n".join("| `%s` | %s |" % kv for kv in plan.get("knobs", {}).items())
    return """## Notes

%s para consoles portateis Linux ARM (RK3326 / RK3562 / RK3566), a partir da build Android.
Este port NAO contem arquivos do jogo: voce precisa da sua propria copia.

Rota: `%s` (%s)

## Instalacao

1. Copie o conteudo do zip para a pasta `ports/` do cartao.
2. Copie o seu APK (ou XAPK; ou `base.apk` + splits + `.obb`) para `ports/%s/gamedata/`.
3. Abra o jogo pelo menu Ports. A primeira abertura instala (log em `ports/%s/patchlog.txt`).

## Ajustes (resolucao e qualidade)

Edite `ports/%s/conf/apkport.ini`:

| ajuste | efeito nesta rota |
|---|---|
%s

- `display.mali = firmware`: se o port embutir um `libMali.so` em `libs/`, ele e trocado pelo Mali do firmware.
- `display.rotate = auto`: em painel fisico vertical usa glibc/SDL2/ALSA do sistema para a imagem sair em paisagem.

Diagnostico: `ports/%s/log.txt` (a primeira linha `[apkport]` mostra SoC, painel, render e Mali usados).

## Thanks

Gerado com apkport. Runtime: %s.
""" % (title, plan["route"], plan.get("backend") or "-", name, name, name, knobs or "| - | - |", name,
       plan.get("backend_source") or "-")


# ------------------------------------------------------------------ config --
def _find_game_dir(port_dir):
    port_dir = os.path.abspath(port_dir)
    n = os.path.basename(port_dir.rstrip("/"))
    for cand in (os.path.join(port_dir, n), port_dir):
        if os.path.isfile(os.path.join(cand, "conf", "apkport.ini")):
            return cand
    raise FileNotFoundError("conf/apkport.ini nao encontrado em " + port_dir)


def config_get(port_dir):
    ini = os.path.join(_find_game_dir(port_dir), "conf", "apkport.ini")
    cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    cp.read(ini, encoding="utf-8")
    return {"%s.%s" % (s, k): v for s in cp.sections() for k, v in cp[s].items()}


def config_set(port_dir, pairs):
    """Altera chaves preservando os comentarios do arquivo."""
    ini = os.path.join(_find_game_dir(port_dir), "conf", "apkport.ini")
    with open(ini, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for key, val in pairs.items():
        sec, _, k = key.partition(".")
        rx = INI_KEYS.get(sec, {}).get(k)
        if not rx:
            raise KeyError("chave desconhecida: %s (validas: %s)" % (
                key, ", ".join("%s.%s" % (s, x) for s in INI_KEYS for x in INI_KEYS[s])))
        if not re.fullmatch(rx, val):
            raise ValueError("valor invalido para %s: %r (aceita: %s)" % (key, val, rx))
        cur, done = None, False
        for i, ln in enumerate(lines):
            st = ln.strip()
            if st.startswith("["):
                cur = st.strip("[]")
            elif cur == sec and re.match(r"\s*%s\s*=" % re.escape(k), ln):
                lines[i] = "%s = %s" % (k, val)
                done = True
                break
        if not done:
            raise KeyError("%s nao esta no apkport.ini" % key)
    with open(ini, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return config_get(port_dir)


# ---------------------------------------------------------------- validate --
def validate(port_dir, max_glibc="2.30"):
    root = os.path.abspath(port_dir)
    name = os.path.basename(root.rstrip("/"))
    issues = []

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "message": msg})

    if not NAME_RX.match(name):
        add("error", "portname", "nome da pasta do port invalido: " + name)
    for f in ("port.json", "README.md", "gameinfo.xml"):
        if not os.path.isfile(os.path.join(root, f)):
            add("error", "missing", "falta " + f)
    if not any(os.path.isfile(os.path.join(root, "screenshot." + e)) for e in ("png", "jpg")):
        add("warn", "screenshot", "falta screenshot.png/jpg (obrigatorio para enviar ao PortMaster)")
    scripts = [f for f in os.listdir(root) if f.endswith(".sh")] if os.path.isdir(root) else []
    if len(scripts) != 1:
        add("error", "script", "deve haver exatamente um script .sh na raiz (ha %d)" % len(scripts))
    elif not re.search(r"[A-Z]", scripts[0]):
        add("warn", "script-name", "o script deve ter maiusculas (ex.: 'Port Name.sh')")
    if not os.path.isdir(os.path.join(root, name)):
        add("error", "portdir", "falta a pasta %s/%s" % (name, name))
    pj = None
    try:
        with open(os.path.join(root, "port.json"), encoding="utf-8") as f:
            pj = json.load(f)
    except Exception as e:  # noqa: BLE001
        if os.path.isfile(os.path.join(root, "port.json")):
            add("error", "port.json", "JSON invalido: %s" % e)
    if pj:
        if pj.get("version") != 2:
            add("error", "port.json", "version deve ser 2")
        if pj.get("name") != name + ".zip":
            add("error", "port.json", "name deve ser %s.zip" % name)
        items = pj.get("items") or []
        if scripts and scripts[0] not in items or name not in [i.rstrip("/") for i in items]:
            add("error", "port.json", "items deve listar o script e a pasta do port")
        a = pj.get("attr", {})
        for k in ("title", "porter", "desc", "inst", "genres", "arch"):
            if not a.get(k):
                add("error", "port.json", "attr.%s vazio" % k)
        if not isinstance(a.get("rtr"), bool):
            add("error", "port.json", "attr.rtr deve ser booleano")

    elf_files = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if rel.startswith(os.path.join(name, "gamedata")):
                if GAME_FILE_RX.search(f):
                    add("error", "game-files", "arquivo do jogo dentro do port (nao distribuir): " + rel)
                continue
            if GAME_FILE_RX.search(f):
                add("error", "game-files", "arquivo do jogo dentro do port (nao distribuir): " + rel)
            if f.endswith(".sh"):
                r = subprocess.run(["bash", "-n", p], capture_output=True, text=True)
                if r.returncode:
                    add("error", "shell", "%s: %s" % (rel, r.stderr.strip()[:300]))
                with open(p, "rb") as fh:
                    if b"\r\n" in fh.read():
                        add("error", "crlf", rel + " tem fim de linha CRLF (quebra no aparelho)")
            else:
                with open(p, "rb") as fh:
                    head = fh.read(4)
                if head == b"\x7fELF" and os.path.getsize(p) < 300 * 1024 * 1024:
                    elf_files.append((rel, p))
    for rel, p in elf_files:
        with open(p, "rb") as fh:
            buf = fh.read()
        e = binfmt.parse_elf(buf, want_symbols=False)
        if e.get("machine") not in ("aarch64", "arm"):
            add("error", "elf-arch", "%s e %s (precisa ser aarch64/arm)" % (rel, e.get("machine")))
        g = binfmt.max_glibc(buf)
        if g and tuple(map(int, g.split("."))) > tuple(map(int, max_glibc.split("."))):
            add("warn", "glibc", "%s pede GLIBC_%s (> %s): nao abre em firmwares antigos (ArkOS = 2.30)" % (rel, g, max_glibc))
        if re.match(r"libmali|libMali", os.path.basename(rel)):
            add("warn", "bundled-mali", rel + ": Mali embutido; mantenha display.mali=firmware para o aparelho usar o dele")
    plan_file = os.path.join(root, "PORT_PLAN.json")
    if os.path.isfile(plan_file):
        with open(plan_file, encoding="utf-8") as f:
            pl = json.load(f)
        route = pl["plan"]["route"]
        # "runtime_files" no PORT_PLAN.json substitui o padrao da rota (ex.: loader de 32 bits
        # com outro nome, como o fifa14-host + libfifa14.so)
        for p in pl.get("runtime_files") or ROUTE_RUNTIME.get(route, []):
            p = p.format(name=name)
            if not os.path.exists(os.path.join(root, name, p)):
                add("error", "runtime", "falta %s/%s (rota %s)" % (name, p, route))
    ok = not any(i["level"] == "error" for i in issues)
    return {"port_dir": root, "ok": ok, "errors": sum(i["level"] == "error" for i in issues),
            "warnings": sum(i["level"] == "warn" for i in issues), "issues": issues}


def pack(port_dir, out_zip=None, force=False):
    root = os.path.abspath(port_dir)
    name = os.path.basename(root.rstrip("/"))
    v = validate(root)
    if not v["ok"] and not force:
        raise RuntimeError("validacao falhou (%d erros); corrija ou use --force" % v["errors"])
    out_zip = out_zip or os.path.join(os.path.dirname(root), name + ".zip")
    skip_top = {"PORT_PLAN.json", "runtime-src"}
    n = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for d, dirs, files in os.walk(root):
            rel_d = os.path.relpath(d, root)
            if rel_d == ".":
                dirs[:] = [x for x in dirs if x not in skip_top]
            for f in sorted(files):
                rel = os.path.normpath(os.path.join(rel_d, f))
                if rel in skip_top or f in ("log.txt", "log.prev.txt", "patchlog.txt", ".installed"):
                    continue
                if rel.startswith(os.path.join(name, "gamedata")) and GAME_FILE_RX.search(f):
                    continue
                # layout instalado: script + <name>/ na raiz; metadados (port.json, README...) dentro de <name>/
                arc = rel if (rel_d != "." or f.endswith(".sh")) else os.path.join(name, f)
                zi = zipfile.ZipInfo.from_file(os.path.join(d, f), arc)
                zi.compress_type = zipfile.ZIP_DEFLATED
                if f.endswith(".sh") or "runtime" in rel.split(os.sep):
                    zi.external_attr = (0o755 | 0o100000) << 16
                with open(os.path.join(d, f), "rb") as fh:
                    z.writestr(zi, fh.read())
                n += 1
    return {"zip": out_zip, "files": n, "size_kb": os.path.getsize(out_zip) // 1024, "validation": v}
