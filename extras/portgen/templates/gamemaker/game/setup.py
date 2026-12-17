#!/usr/bin/env python3
"""Prepares @@NAME@@ from the user's files (called by launch.sh on the first run).

The user puts the game APKs (and the OBB, if any) in the port folder. This script finds in them:
  - lib/arm64-v8a/libyoyo.so (GameMaker runner)
  - assets/game.droid (game data)
and packs everything into game.port (UNCOMPRESSED zip): GMLoader-Next reads the runner and the data from that file.

Usage:
    python3 setup.py            # prepare (report in setup.log)
    python3 setup.py --check    # exits 0 if already prepared
"""
import glob, json, os, shutil, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = os.path.join(HERE, '.setup-ok')
OUT = os.path.join(HERE, 'game.port')
RUNNER = 'lib/arm64-v8a/libyoyo.so'
DATA = 'assets/game.droid'


def stamp(path):
    st = os.stat(path)
    return {'bytes': st.st_size, 'mtime': int(st.st_mtime)}


def real_name(info):
    """Name of the file inside the zip. APKs store non-ASCII names (e.g. Chinese) in UTF-8 WITHOUT the encoding flag;
    Python reads them as cp437 (garbage) and the generated zip would get the wrong name. Here we recover the original UTF-8."""
    if info.flag_bits & 0x800:
        return info.filename
    try:
        return info.filename.encode('cp437').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return info.filename


def sources():
    found = []
    for ext in ('apk', 'APK', 'obb', 'OBB'):
        found += glob.glob(os.path.join(HERE, '*.' + ext))
    return sorted(set(found))


def check():
    try:
        mark = json.load(open(MARK))
    except (OSError, ValueError):
        return False
    if not os.path.isfile(OUT) or mark.get('out', {}).get('bytes') != os.path.getsize(OUT):
        return False
    known = mark.get('sources', {})
    # a new or changed file triggers a rebuild; a missing file is normal (the user may delete the originals)
    return bool(known) and all(known.get(os.path.basename(p)) == stamp(p) for p in sources())


if '--check' in sys.argv:
    sys.exit(0 if check() else 1)

LOG = open(os.path.join(HERE, 'setup.log'), 'w')


def out(*a):
    s = ' '.join(str(x) for x in a)
    print('  ' + s, flush=True)
    LOG.write(s + '\n')
    LOG.flush()


def die(msg):
    out('ERROR:', msg)
    sys.exit(1)


paths = sources()
if not paths:
    die('no APK/OBB found. Copy the game files to %s and open the game again.' % HERE)
zips, members = {}, {}
for p in paths:
    try:
        z = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        out('ignored (not a valid zip):', os.path.basename(p))
        continue
    zips[p] = z
    for i in z.infolist():
        i.filename = real_name(i)
        if not i.is_dir() and (i.filename == RUNNER or i.filename.startswith('assets/')):
            members.setdefault(i.filename, (p, i))
if RUNNER not in members:
    die('no file contains %s (32-bit only, or not a GameMaker game).' % RUNNER)
if DATA not in members:
    die('no file contains %s (is the game OBB missing?).' % DATA)
need = sum(i.file_size for _, i in members.values())
free = shutil.disk_usage(HERE).free
if free < need + 64 * 1024 * 1024:
    die('not enough space on the card: needs %.0f MB free, has %.0f MB.' % (need / 1e6 + 64, free / 1e6))
out('building game.port (%.0f MB, uncompressed; may take a few minutes)...' % (need / 1e6))

done = last = 0
tmp = OUT + '.new'
with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_STORED, allowZip64=True) as dst:
    for name, (p, i) in members.items():
        with zips[p].open(i) as s, dst.open(zipfile.ZipInfo(name), 'w', force_zip64=True) as d:
            shutil.copyfileobj(s, d, 1024 * 1024)
        done += i.file_size
        pct = int(done * 100 / max(need, 1))
        if pct >= last + 10:
            last = pct - pct % 10
            out('  %3d%%' % last)
for z in zips.values():
    z.close()
os.replace(tmp, OUT)
for d in ('reports', 'home', 'save'):
    os.makedirs(os.path.join(HERE, d), exist_ok=True)
json.dump({'sources': {os.path.basename(p): stamp(p) for p in paths}, 'out': {'bytes': os.path.getsize(OUT)}}, open(MARK, 'w'))
out('done! opening the game...')
