#!/usr/bin/env python3
"""Select + Start closes the game: reads the pads' evdev nodes directly (no SDL mapping, no grab).

gptokeyb2 does not see the combination on the RG43H / RG52 (Select is both back and guide in the
system's SDL mapping and HOTKEY is empty). Usage: exitwatch.py <game dir> [process name ...]; waits for a process (default: ua_host) whose cwd is
that folder, then sends it SIGTERM (SIGKILL 4 s later) when Select and Start are held together.
Example in a launcher:  python3 exitwatch.py "$GAMEDIR" mygame.aarch64 &

Origin: doster00 ports (Infinitevania, Raider Kid, Olija, Haiku...), generalized for tools/device. License: see CREDITOS.md.
"""
import os
import select
import signal
import struct
import sys
import time

BTN_SELECT, BTN_START = 314, 315
EV_KEY, EV_SYN, SYN_DROPPED = 1, 0, 3
EVENT = struct.Struct("@llHHi")
WORD_BITS = 64 if "64" in os.uname().machine else 32


def has_keys(node, codes):
    try:
        words = open("/sys/class/input/%s/device/capabilities/key" % node).read().split()
    except OSError:
        return False
    bits = 0
    for w in words:                      # most significant word first
        bits = (bits << WORD_BITS) | int(w, 16)
    return all(bits >> c & 1 for c in codes)


def game_pid(gamedir, names):
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            if open("/proc/%s/comm" % p, "rb").read().strip() not in names:
                continue
            if os.path.realpath("/proc/%s/cwd" % p) == gamedir:
                return int(p)
        except OSError:
            pass
    return None


def main():
    gamedir = os.path.realpath(sys.argv[1])
    names = {n.encode()[:15] for n in (sys.argv[2:] or ["ua_host"])}   # comm is truncated to 15 bytes
    pid = None
    for _ in range(120):                 # the launcher starts us just before the game
        pid = game_pid(gamedir, names)
        if pid:
            break
        time.sleep(0.5)
    if not pid:
        return
    pads = []
    for node in sorted(os.listdir("/sys/class/input")):
        if node.startswith("event") and has_keys(node, (BTN_SELECT, BTN_START)):
            try:
                pads.append(open("/dev/input/" + node, "rb", buffering=0))
            except OSError:
                pass
    if not pads:
        print("[exitwatch] no pad with Select and Start", flush=True)
        return
    print("[exitwatch] watching %s for pid %d" % (", ".join(os.path.basename(p.name) for p in pads), pid), flush=True)
    held = {p.fileno(): set() for p in pads}
    while os.path.exists("/proc/%d" % pid):
        ready = select.select(pads, [], [], 1)[0]
        for pad in ready:
            data = pad.read(EVENT.size * 64)
            h = held[pad.fileno()]
            for _, _, kind, code, value in EVENT.iter_unpack(data[:len(data) - len(data) % EVENT.size]):
                if kind == EV_SYN and code == SYN_DROPPED:
                    h.clear()
                elif kind == EV_KEY and code in (BTN_SELECT, BTN_START):
                    if value:
                        h.add(code)
                    else:
                        h.discard(code)
            if len(h) == 2:
                print("[exitwatch] Select + Start: closing the game", flush=True)
                try:
                    os.kill(pid, signal.SIGTERM)
                    for _ in range(40):
                        if not os.path.exists("/proc/%d" % pid):
                            return
                        time.sleep(0.1)
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
                return


if __name__ == "__main__":
    main()
