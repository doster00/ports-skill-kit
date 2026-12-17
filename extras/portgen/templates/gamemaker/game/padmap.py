#!/usr/bin/env python3
"""Controller mapping for devices that are not in controls/gamecontrollerdb.txt.

Prints (one per line) the SDL_GAMECONTROLLERCONFIG lines for each built-in controller of the device (/proc/bus/input/devices,
with js*) whose GUID is not yet in the database. Uses the same layout as Rockchip consoles with a built-in joystick (the RG52mini one:
evdev buttons in the kernel default order, axes ABS_X/Y, ABS_Z, ABS_RX/RY, ABS_RZ). launch.sh exports the result.
Usage: python3 padmap.py controls/gamecontrollerdb.txt
"""
import re, struct, sys

TEMPLATE = ('a:b1,b:b0,x:b2,y:b3,back:b8,guide:b10,start:b9,leftstick:b11,rightstick:b12,leftshoulder:b4,rightshoulder:b5,'
            'dpup:b13,dpdown:b14,dpleft:b15,dpright:b16,leftx:a0,lefty:a1,rightx:a3,righty:a4,lefttrigger:a2,righttrigger:a5,'
            'platform:Linux,')


def crc16(data, crc=0):
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def guid(bus, vendor, product, version, name):
    raw = name.encode('utf-8', 'replace')
    g = struct.pack('<HH', bus, crc16(raw))
    if vendor and product:
        g += struct.pack('<HHHHHH', vendor, 0, product, 0, version, 0)
    else:
        g += raw[:11].ljust(11, b'\0') + b'\0'
    return g.hex()


def main():
    known = set()
    try:
        for line in open(sys.argv[1], errors='replace'):
            if line[:1] != '#' and ',' in line:
                known.add(line.split(',', 1)[0].strip().lower())
    except OSError:
        pass
    try:
        text = open('/proc/bus/input/devices').read()
    except OSError:
        return
    for block in text.split('\n\n'):
        m = re.search(r'Bus=([0-9a-f]+) Vendor=([0-9a-f]+) Product=([0-9a-f]+) Version=([0-9a-f]+)', block, re.I)
        n = re.search(r'N: Name="(.*)"', block)
        h = re.search(r'H: Handlers=(.*)', block)
        if not (m and n and h) or not re.search(r'\bjs\d+\b', h.group(1)):
            continue
        g = guid(*[int(x, 16) for x in m.groups()], n.group(1))
        if g not in known:
            print('%s,%s,%s' % (g, n.group(1), TEMPLATE))


if __name__ == '__main__':
    main()
