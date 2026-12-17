#!/bin/bash
# Fix PortMaster - doster00
# Finds broken port.json files in /roms/ports (no "attr", an item with an empty name, invalid JSON)
# that make PortMaster close with KeyError: 'attr'. Moves each one to
# /roms/ports/.portjson-quarantine (the game still opens through its .sh).
# To undo: move the file back to the port folder.
# Copy it to /roms/tools and run it from the Tools menu.

TTY=/dev/tty1
[ -w "$TTY" ] || TTY=/dev/stdout
printf "\033c" > "$TTY" 2>/dev/null
echo "Checking port.json files in /roms/ports..." > "$TTY"

python3 - > "$TTY" 2>&1 <<'EOF'
import json, os, glob, shutil, time
base = "/roms/ports"
quar = os.path.join(base, ".portjson-quarantine", time.strftime("%Y%m%d-%H%M%S"))
bad = []
for f in sorted(glob.glob(base + "/*/port.json") + glob.glob(base + "/*.port.json")):
    reason = None
    try:
        with open(f, encoding="utf-8", errors="replace") as h:
            info = json.load(h)
        if not isinstance(info, dict):
            reason = "not a JSON object"
        elif not isinstance(info.get("attr"), dict):
            reason = "no attr block"
        elif not isinstance(info.get("items", []), list) or any(not str(i).strip() for i in info.get("items", [])):
            reason = "items with an empty name"
    except Exception as e:
        reason = "invalid JSON (%s)" % e.__class__.__name__
    if reason:
        bad.append((f, reason))

if not bad:
    print("No problematic port.json found.")
else:
    os.makedirs(quar, exist_ok=True)
    for f, reason in bad:
        rel = os.path.relpath(f, base).replace("/", "__")
        shutil.move(f, os.path.join(quar, rel))
        print("Removed: %s (%s)" % (os.path.relpath(f, base), reason))
    print("\nCopies in: %s" % quar)
    print("The games still open through their .sh; they only disappear from the PortMaster list.")
EOF

sync
echo "" > "$TTY"
echo "Done. Open PortMaster again." > "$TTY"
sleep 6
printf "\033c" > "$TTY" 2>/dev/null
