#!/bin/bash
# Corrigir PortMaster - doster00
# Acha port.json quebrado em /roms/ports (sem "attr", item com nome vazio, JSON invalido)
# que faz o PortMaster fechar com KeyError: 'attr'. Move cada um para
# /roms/ports/.portjson-quarentena (o jogo continua abrindo pelo .sh).
# Para desfazer: mova o arquivo de volta para a pasta do port.
# Copie para /roms/tools e rode pelo menu Ferramentas.

TTY=/dev/tty1
[ -w "$TTY" ] || TTY=/dev/stdout
printf "\033c" > "$TTY" 2>/dev/null
echo "Verificando port.json em /roms/ports..." > "$TTY"

python3 - > "$TTY" 2>&1 <<'EOF'
import json, os, glob, shutil, time
base = "/roms/ports"
quar = os.path.join(base, ".portjson-quarentena", time.strftime("%Y%m%d-%H%M%S"))
ruins = []
for f in sorted(glob.glob(base + "/*/port.json") + glob.glob(base + "/*.port.json")):
    motivo = None
    try:
        with open(f, encoding="utf-8", errors="replace") as h:
            info = json.load(h)
        if not isinstance(info, dict):
            motivo = "nao e um objeto JSON"
        elif not isinstance(info.get("attr"), dict):
            motivo = "sem bloco attr"
        elif not isinstance(info.get("items", []), list) or any(not str(i).strip() for i in info.get("items", [])):
            motivo = "items com nome vazio"
    except Exception as e:
        motivo = "JSON invalido (%s)" % e.__class__.__name__
    if motivo:
        ruins.append((f, motivo))

if not ruins:
    print("Nenhum port.json com problema.")
else:
    os.makedirs(quar, exist_ok=True)
    for f, motivo in ruins:
        rel = os.path.relpath(f, base).replace("/", "__")
        shutil.move(f, os.path.join(quar, rel))
        print("Removido: %s (%s)" % (os.path.relpath(f, base), motivo))
    print("\nCopias em: %s" % quar)
    print("Os jogos continuam abrindo pelo .sh; so somem da lista do PortMaster.")
EOF

sync
echo "" > "$TTY"
echo "Pronto. Abra o PortMaster de novo." > "$TTY"
sleep 6
printf "\033c" > "$TTY" 2>/dev/null
