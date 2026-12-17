#!/usr/bin/env python3
"""portgen: generates the structure of an Android game port for dArkOS handhelds (RG52 Mini, RG43, R36S).

    portgen.py inspect <apk|pasta> [--json]     shows engine, version, package, splits and protections
    portgen.py new [<apk|pasta>] [opcoes]       asks the questions and generates the port
    portgen.py check <pasta-do-port>            checks a generated port
    portgen.py pack <pasta-do-port> [saida.zip] zip for distribution, without game files

Without questions (scripts and agents): portgen.py new <apk|pasta> --yes --name "Nome" --dev "Estudio"
See README.md. Uses only the Python 3 standard library.
"""
import argparse, json, os, re, shutil, stat, struct, subprocess, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, 'templates')
TARGETS = {
    'rg52': 'RG52 Mini (RK3562, 2 GB, 1280x720)',
    'rg43': 'RG43V (RK3562, 1 GB, 1024x768)',
    'r36s': 'R36S (RK3326, ~1 GB, 640x480)',
}
ENGINE_LIBS = (
    ('unity', 'libunity.so'), ('gamemaker', 'libyoyo.so'), ('godot', 'libgodot_android.so'),
    ('unreal', 'libUE4.so'), ('unreal', 'libUnreal.so'), ('cocos2d', 'libcocos2djs.so'), ('cocos2d', 'libcocos2dcpp.so'),
)
# Protection and modified-APK signals block the port: the user must supply an original, unmodified copy.
# Never work around a protection (policy: port-knowledge/entries/protection-and-licensing.md).
BLOCK_LIBS = {
    'libpairipcore.so': 'PairIP (Google Play protection): not supported; use an unprotected build from the publisher',
    'libAPKVISION.so': 'modified APK (third-party repack marker): supply an original copy',
    'libstub.so': 'possibly modified APK (repack marker): supply an original copy',
}
WARN_LIBS = {
}
BLOCK_DEX = {
    b'com/pairip': 'PairIP (Google Play protection): not supported; use an unprotected build from the publisher',
}
WARN_DEX = {
    b'com/google/android/vending/licensing': 'Google Play licensing library (LVL): if the game stops at a license check, stop the port',
    b'AntiPiracy': 'anti-piracy class: if the game stops at a check, stop the port',
}
BURST = 'lib_burst_generated.so'


def fail(msg, code=1):
    print('ERROR: ' + msg, file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- reading the APK

def parse_axml(data):
    """Reads the binary AndroidManifest. Returns a dict with package, version, split e permissions."""
    info = {'package': '', 'version': '', 'split': '', 'permissions': []}
    if len(data) < 8:
        return info
    pos, strings = struct.unpack_from('<H', data, 2)[0], []
    while pos + 8 <= len(data):
        kind, head, size = struct.unpack_from('<HHI', data, pos)
        if size < 8:
            break
        if kind == 0x0001:
            strings = _string_pool(data, pos, head)
        elif kind == 0x0102 and strings:
            name, attrs = _element(data, pos, strings)
            if name == 'manifest':
                info['package'] = attrs.get('package', '')
                info['version'] = attrs.get('versionName', '')
                info['split'] = attrs.get('split', '')
            elif name == 'uses-permission' and attrs.get('name'):
                info['permissions'].append(attrs['name'])
        pos += size
    return info


def _string_pool(data, pos, head):
    count, _, flags, start = struct.unpack_from('<IIII', data, pos + 8)
    utf8, base, out = bool(flags & 0x100), pos + start, []
    for n in range(count):
        p = base + struct.unpack_from('<I', data, pos + head + n * 4)[0]
        if utf8:
            p += 2 if data[p] & 0x80 else 1
            size = data[p]
            if size & 0x80:
                size = ((size & 0x7f) << 8) | data[p + 1]
                p += 1
            p += 1
            out.append(data[p:p + size].decode('utf-8', 'replace'))
        else:
            size = struct.unpack_from('<H', data, p)[0]
            p += 2
            if size & 0x8000:
                size = ((size & 0x7fff) << 16) | struct.unpack_from('<H', data, p)[0]
                p += 2
            out.append(data[p:p + size * 2].decode('utf-16-le', 'replace'))
    return out


def _element(data, pos, strings):
    name_i, = struct.unpack_from('<I', data, pos + 20)
    start, size, count = struct.unpack_from('<HHH', data, pos + 24)
    attrs = {}
    for n in range(count):
        a = pos + 16 + start + n * size
        key, raw = struct.unpack_from('<II', data, a + 4)
        kind = data[a + 15]
        value, = struct.unpack_from('<I', data, a + 16)
        if raw != 0xffffffff and raw < len(strings):
            text = strings[raw]
        elif kind == 3 and value < len(strings):
            text = strings[value]
        else:
            text = ''
        if key < len(strings):
            attrs[strings[key]] = text
    return (strings[name_i] if name_i < len(strings) else ''), attrs


def unity_version(blob):
    found = [m.decode() for m in re.findall(rb'(?<![0-9.])((?:20[12]\d|6000)\.\d+\.\d+[abfp]\d+)', blob)]
    pool = [v for v in found if re.search(r'f\d+$', v)] or found
    return max(pool, key=lambda v: [int(x) for x in re.findall(r'\d+', v)]) if pool else ''


def collect_files(path):
    if os.path.isfile(path):
        return [path]
    if not os.path.isdir(path):
        fail('not found: %s' % path)
    return sorted(os.path.join(path, f) for f in os.listdir(path) if f.lower().endswith(('.apk', '.obb')))


def inspect(path):
    """Returns a report with everything that can be learned without running the game."""
    r = {'source': os.path.abspath(path), 'package': '', 'version': '', 'engine': 'unknown', 'engine_version': '',
         'scripting': '', 'apks': [], 'obbs': [], 'ignored': [], 'native_libs': [], 'arm64': False, 'game_data': False,
         'size_mb': 0, 'blockers': [], 'warnings': [], 'load_libs': ''}
    files = collect_files(path)
    if not files:
        fail('no .apk or .obb in %s' % path)
    manifests, opened = {}, {}
    for f in files:
        if f.lower().endswith('.obb'):
            r['obbs'].append(os.path.basename(f))
            continue
        try:
            z = zipfile.ZipFile(f)
            manifests[f] = parse_axml(z.read('AndroidManifest.xml'))
            opened[f] = z
        except (OSError, KeyError, zipfile.BadZipFile, struct.error, IndexError) as e:
            r['ignored'].append('%s (%s)' % (os.path.basename(f), e.__class__.__name__))
    if not manifests:
        fail('no valid APK in %s' % path)
    packages = [m['package'] for m in manifests.values() if m['package']]
    if not packages:
        fail('could not read the package name from AndroidManifest')
    base = [m for m in manifests.values() if m['package'] and not m['split']]
    r['package'] = (base[0] if base else manifests[next(iter(manifests))])['package'] or max(set(packages), key=packages.count)
    r['version'] = base[0]['version'] if base else ''
    names, permissions = {}, []
    for f, m in manifests.items():
        if m['package'] != r['package']:
            r['ignored'].append('%s (package %s)' % (os.path.basename(f), m['package']))
            continue
        r['apks'].append(os.path.basename(f))
        r['size_mb'] += os.path.getsize(f) // 1000000
        permissions += m['permissions']
        for n in opened[f].namelist():
            names.setdefault(n, f)
    libs64 = sorted(os.path.basename(n) for n in names if n.startswith('lib/arm64-v8a/') and n.endswith('.so'))
    libs_all = {os.path.basename(n) for n in names if n.startswith('lib/') and n.endswith('.so')}
    r['native_libs'], r['arm64'] = libs64, bool(libs64)

    for lib, why in BLOCK_LIBS.items():
        if lib in libs_all:
            r['blockers'].append('%s: %s' % (lib, why))
    for lib, why in WARN_LIBS.items():
        if lib in libs_all:
            r['warnings'].append('%s: %s' % (lib, why))
    for n, f in names.items():
        if re.fullmatch(r'classes\d*\.dex', n):
            try:
                blob = opened[f].read(n)
            except (zipfile.BadZipFile, RuntimeError, OSError, EOFError) as e:
                r['blockers'].append('%s: corrupted or altered file (%s); use the original APK, fully downloaded' % (n, e))
                continue
            for sig, why in BLOCK_DEX.items():
                if sig in blob and why not in ' '.join(r['blockers']):
                    r['blockers'].append('%s: %s' % (n, why))
            for sig, why in WARN_DEX.items():
                if sig in blob and why not in ' '.join(r['warnings']):
                    r['warnings'].append('%s em %s' % (why, n))
    if any(re.search(r'(?i)(^|[-_.])(mod|mods|modded|cracked|patched|repack)([-_.]|$)', a) for a in r['apks']):
        r['blockers'].append('file name indicates a modified APK; supply an original copy')
    if 'com.android.vending.CHECK_LICENSE' in permissions:
        r['warnings'].append('the manifest requests CHECK_LICENSE: if the game stops at a license check, stop the port (do not work around it)')

    for engine, lib in ENGINE_LIBS:
        if lib in libs_all:
            r['engine'] = engine
            break
    if r['engine'] == 'unity':
        # The version and scripting may be only in the 32-bit split
        # (APKs with only armeabi-v7a): look in both ABIs, arm64 first.
        for _abi in ('arm64-v8a', 'armeabi-v7a'):
            key = 'lib/%s/libunity.so' % _abi
            if key in names:
                r['engine_version'] = unity_version(opened[names[key]].read(key))
                break
        if 'libil2cpp.so' in libs64 or 'libil2cpp.so' in libs_all:
            r['scripting'] = 'il2cpp'
        elif 'libmono.so' in libs_all or 'libmonobdwgc-2.0.so' in libs_all or 'libmonosgen-2.0.so' in libs_all:
            r['scripting'] = 'mono'
        r['game_data'] = 'assets/bin/Data/Managed/Metadata/global-metadata.dat' in names
        if BURST in libs64 or BURST in libs_all:
            r['load_libs'] = BURST
        if r['obbs']:
            r['warnings'].append('Unity with OBB: the generated setup.py only reads APKs; the OBB data will not be used')
    elif r['engine'] == 'gamemaker':
        r['game_data'] = 'assets/game.droid' in names
        for o in r['obbs']:
            try:
                r['game_data'] = r['game_data'] or 'assets/game.droid' in zipfile.ZipFile(os.path.join(path, o)).namelist()
            except (OSError, zipfile.BadZipFile):
                r['ignored'].append('%s (invalid OBB)' % o)
    for z in opened.values():
        z.close()
    return r


def support(r):
    """Returns (template, loader, warnings) or (None, None, reason)."""
    if r['blockers']:
        return None, None, 'protection detected or unreadable APK: no port is generated from this APK'
    if not r['arm64']:
        return None, None, 'no arm64 libraries (lib/arm64-v8a): the loaders only run 64-bit'
    if r['engine'] == 'gamemaker':
        if not r['game_data']:
            return None, None, 'assets/game.droid not found: is the game OBB missing from the folder?'
        return 'gamemaker', 'gmloadernext', ''
    if r['engine'] == 'unity':
        if r['scripting'] != 'il2cpp':
            return None, None, 'Unity without IL2CPP (%s): the templates only handle IL2CPP' % (r['scripting'] or 'unknown')
        if not r['game_data']:
            return None, None, 'Unity data missing: check that all splits are in the folder'
        m = re.match(r'(\d+)\.', r['engine_version'])
        if not m:
            return None, None, 'could not read the Unity version'
        if int(m.group(1)) >= 2022:
            return 'unity', 'unity6-gles3', ''
        return 'unity', 'dtr-loader', 'Old Unity: dtr-loader has another game\'s package name hardcoded, with no known patch (experimental)'
    return None, None, 'engine %s has no template yet' % r['engine']


def show(r):
    print('Package:  %s  (version %s)' % (r['package'], r['version'] or '?'))
    print('Engine:   %s %s %s' % (r['engine'], r['engine_version'], r['scripting']))
    print('APKs:     %s  (%d MB)' % (', '.join(r['apks']), r['size_mb']))
    if r['obbs']:
        print('OBBs:     ' + ', '.join(r['obbs']))
    print('arm64:    %s   game data: %s' % ('yes' if r['arm64'] else 'NO', 'yes' if r['game_data'] else 'NO'))
    print('Libs:     %d native%s' % (len(r['native_libs']), ('; load: ' + r['load_libs']) if r['load_libs'] else ''))
    for x in r['ignored']:
        print('Ignored:  ' + x)
    for x in r['warnings']:
        print('WARNING:  ' + x)
    for x in r['blockers']:
        print('BLOCKER:  ' + x)
    template, loader, note = support(r)
    if template:
        print('Verdict:  can generate (template %s, loader %s)' % (template, loader))
        if note:
            print('WARNING:  ' + note)
    else:
        print('Verdict:  cannot generate. ' + note)


# ---------------------------------------------------------------- generation

def slugify(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


def title_from_package(package):
    words = re.findall(r'[A-Za-z][a-z0-9]*', package.split('.')[-1])
    return ' '.join(w.capitalize() for w in words) or package


def ask(question, default='', choices=None):
    while True:
        hint = ' [%s]' % default if default != '' else ''
        try:
            value = input('%s%s: ' % (question, hint)).strip()
        except EOFError:
            value = ''
        value = value or default
        if not value:
            print('  please answer')
        elif choices and not all(v in choices for v in re.split(r'[, ]+', value)):
            print('  options: ' + ', '.join(choices))
        else:
            return value


def gather(a, r, loader):
    """Combines flags, answers and defaults. With --yes it asks nothing."""
    answers = {}
    if a.answers:
        answers = json.load(open(a.answers, encoding='utf-8'))
    def field(key, question, default, choices=None):
        flag = getattr(a, key, None)
        if flag not in (None, ''):
            return flag
        if key in answers:
            return answers[key]
        return default if a.yes else ask(question, default, choices)
    name = field('name', 'Game name in the menu', title_from_package(r['package']))
    if name.startswith('.') or re.search(r'[/\\]|[\x00-\x1f]', name):
        fail('invalid name (becomes a file name): %s' % name)
    c = {'name': name}
    c['slug'] = field('slug', 'Port folder (lowercase, no spaces)', slugify(name))
    if not re.fullmatch(r'[a-z0-9]+', c['slug']):
        fail('invalid folder name: %s' % c['slug'])
    c['dev'] = field('dev', 'Studio or rights holder', 'the game\'s rights holders')
    c['targets'] = re.split(r'[, ]+', field('targets', 'Devices (rg52, rg43, r36s)', 'rg52', list(TARGETS)))
    for t in c['targets']:
        if t not in TARGETS:
            fail('unknown device: %s' % t)
    c['fps'] = int(field('fps', 'Default FPS (30 or 60)', '30', ['30', '60']))
    if c['fps'] not in (30, 60):
        fail('FPS must be 30 or 60')
    c['load_libs'] = r['load_libs']
    c['input_ids'] = '1' if (getattr(a, 'input_ids', False) or answers.get('input_ids') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['bool_safe'] = '1' if (getattr(a, 'bool_safe', False) or answers.get('bool_safe') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['zram'] = str(a.zram) if getattr(a, 'zram', None) else str(answers.get('zram', ''))
    if c['zram'] and not c['zram'].isdigit():
        fail('--zram must be a number of MB')
    c['swap_ab'] = '1' if (getattr(a, 'swap_ab', False) or answers.get('swap_ab') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['noop'] = ''
    if loader != 'gmloadernext':
        c['noop'] = field('noop', 'Void methods to neutralize, Class::Method:nparams (empty = none)', '-')
        c['noop'] = '' if c['noop'] == '-' else c['noop']
        if not re.fullmatch(r'[A-Za-z0-9_.:,<>+-]*', c['noop']):
            fail('invalid method list (use letters, digits and _ . : , < > + -)')
    if loader != 'gmloadernext':
        c['load_libs'] = field('load_libs', 'Extra libraries to load (empty = none)', r['load_libs'] or '-')
        c['load_libs'] = '' if c['load_libs'] == '-' else c['load_libs']
        if not re.fullmatch(r'[A-Za-z0-9_.+ -]*', c['load_libs']):
            fail('invalid library list')
    return c


def fill(text, c, r, loader):
    # the name goes inside printf/quotes in the scripts: % and quotes would break the line
    safe = c['name'].replace('%', '%%').replace("'", '').replace('"', '').replace('\\', '')
    values = {
        '@@NAME@@': safe, '@@SLUG@@': c['slug'], '@@PACKAGE@@': r['package'], '@@LOADER@@': loader,
        '@@FPS@@': str(c['fps']), '@@FRAME_US@@': str(1000000 // c['fps']), '@@LOAD_LIBS@@': c['load_libs'], '@@NOOP@@': c.get('noop', ''), '@@INPUT_IDS@@': c.get('input_ids', '0'), '@@BOOL_SAFE@@': c.get('bool_safe', '0'), '@@SWAP_AB@@': c.get('swap_ab', '0'), '@@ZRAM@@': c.get('zram', ''),
    }
    for k, v in values.items():
        text = text.replace(k, v)
    return text


TEXT_NAMES = ('launch.sh', 'setup.py', 'backup-saves.py', 'run-console.sh', 'launcher.sh', 'patch-yoyo.py')


def copy_template(src, dst, c, r, loader):
    for base, dirs, files in os.walk(src):
        rel = os.path.relpath(base, src)
        os.makedirs(os.path.normpath(os.path.join(dst, rel)), exist_ok=True)
        for f in files:
            s, d = os.path.join(base, f), os.path.normpath(os.path.join(dst, rel, f))
            if f in TEXT_NAMES and rel == '.':
                write_text(d, fill(open(s, encoding='utf-8', newline='').read(), c, r, loader))
            else:
                shutil.copyfile(s, d)


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def readme(c, r, loader):
    devices = '\n'.join('  - ' + TARGETS[t] for t in c['targets'])
    files = '\n'.join('     ' + n for n in r['apks'] + r['obbs'])
    low = ''
    if any(t in c['targets'] for t in ('rg43', 'r36s')):
        low = '\nMemory: devices with ~1 GB may not cope. See reports/memory-live.log if the game closes by itself.\n'
    return """%s - port for dArkOS
*** GENERATED BY PORTGEN AND NOT TESTED ON A DEVICE. Update this notice after testing. ***
The game is NOT included in this package: use the files from your own original Android copy.

Target devices:
%s
%s
INSTALLATION
1) Copy "%s.sh" and the "%s" folder to roms/ports (the .sh goes next to the folder).
2) Put the game files INSIDE roms/ports/%s/, with whatever names they have:
%s
   Version used when generating: %s (package %s).
3) Open "%s" from the Ports menu. The first time, the port prepares the data and the screen may stay BLACK for several minutes.
   Do not power off.

CONTROLS
 SELECT+START exits.

IF SOMETHING GOES WRONG
 Send: %s/launch.log, setup.log and reports/menu-dispatch.log.

Loader: %s. Licenses and notices: licenses/NOTICE.md
""" % (c['name'], devices, low, c['name'], c['slug'], c['slug'], files, r['version'] or '?', r['package'], c['name'], c['slug'], loader)


NOTICE_COMMON = """
## Scripts (GPL-3.0-only)
The scripts in this port are adapted from the `nextos_ports_android` project.

## controls/gamecontrollerdb.txt
SDL_GameControllerDB mapping database (zlib), https://github.com/mdqinc/SDL_GameControllerDB

## AI use
This port was generated by portgen, which was built with help from Claude (Anthropic), and is marked as not tested on a device.
"""

NOTICE_UNITY = """
## %(loader)s (loader; license to be confirmed with the NextOS project)
Android/Unity loader from the NextOS project. %(patch)s This project has not read the loader source code; confirm the
license and source code in the original repository before redistributing.

## libdtr-adapter.so (GPL-3.0-or-later)
LD_PRELOAD adapter for ports of this kind; source code in `adapter/dtr-adapter.c`.
The binary was built from this source: `gcc -w -O2 -fPIC -shared -nostdlib -o libdtr-adapter.so adapter/dtr-adapter.c`
License text: `GPL-3.0.txt`.

## runtime/ (system libraries, unmodified)
Copied from an R36 Max firmware (glibc 2.30); list and sha256 in `runtime/manifest.json`.
glibc, alsa-lib e libudev: LGPL-2.1-or-later. libstdc++ e libgcc_s: GPL-3.0 com GCC Runtime Library Exception.
SDL2 e zlib: zlib. libdrm: MIT.
"""

NOTICE_GM = """
## gmloadernext.aarch64 (GPL-2.0)
GMLoader-Next de JohnnyonFlame (https://github.com/JohnnyonFlame/gmloader-next). Unmodified binary.
License: `LICENSE.gmloader.md`.

## lib/ (GMLoader-Next support libraries, unmodified)
libc++_shared.so, libcompiler_rt.so, libm.so, libcrypto.so.1.1, libzip.so.4. Licenses in this folder.
"""


def notice(c, r, loader):
    head = """# Notices and licenses

## Game
%s, its files, libraries, art, music and saves belong to %s. **No game file is in this package**:
the user supplies the files from their own original Android copy. This project is not affiliated with or endorsed by them.
""" % (c['name'], c['dev'])
    if loader == 'gmloadernext':
        return head + NOTICE_GM + NOTICE_COMMON
    patch = ('**Modification:** the package name stored in the binary was changed to `%s`; see `licenses/patch-package.py`.' % r['package']
             if loader == 'unity6-gles3' else 'Unmodified.')
    return head + NOTICE_UNITY % {'loader': loader, 'patch': patch} + NOTICE_COMMON


def generate(c, r, template, loader, out):
    root = os.path.join(out, c['name'])
    port = os.path.join(root, 'port')
    if os.path.exists(root):
        fail('already exists: %s (use another --out or delete it first)' % root)
    game = os.path.join(port, c['slug'])
    os.makedirs(game)
    t = os.path.join(TEMPLATES, template)
    copy_template(os.path.join(t, 'game'), game, c, r, loader)
    write_text(os.path.join(port, c['name'] + '.sh'),
               fill(open(os.path.join(t, 'launcher.sh'), encoding='utf-8', newline='').read(), c, r, loader))
    if template == 'unity':
        if loader == 'unity6-gles3':
            subprocess.run([sys.executable, '-I', os.path.join(game, 'licenses', 'patch-package.py'),
                            os.path.join(t, 'loaders', 'unity6-gles3.orig'), os.path.join(game, 'unity6-gles3'), r['package']],
                           check=True, stdout=subprocess.DEVNULL)
        else:
            shutil.copyfile(os.path.join(t, 'loaders', loader), os.path.join(game, loader))
    else:
        write_text(os.path.join(game, 'gmloader.json'), json.dumps({
            'save_dir': 'save', 'apk_path': 'game.port', 'show_cursor': False, 'disable_controller': False,
            'disable_depth': False, 'force_platform': 'os_android'}, indent=4) + '\n')
    write_text(os.path.join(game, 'LEIA-ME.txt'), readme(c, r, loader))
    write_text(os.path.join(game, 'licenses', 'NOTICE.md'), notice(c, r, loader))
    write_text(os.path.join(root, 'portgen.json'), json.dumps({
        'answers': c, 'template': template, 'loader': loader, 'package': r['package'], 'game_version': r['version'],
        'engine': r['engine'], 'engine_version': r['engine_version'], 'apks': r['apks'], 'obbs': r['obbs'],
        'warnings': r['warnings'], 'tested_on_device': False}, indent=2, ensure_ascii=False) + '\n')
    return port


def cmd_new(a):
    if not a.source:
        if a.yes:
            fail('with --yes, give the APK or the folder')
        a.source = ask('APK or folder with the APKs')
    r = inspect(a.source)
    show(r)
    template, loader, note = support(r)
    if not template:
        sys.exit(2)
    if r['warnings'] and not a.yes and ask('Continue despite the warnings? (y/n)', 'n', ['y', 'n']) != 'y':
        sys.exit(1)
    c = gather(a, r, loader)
    port = generate(c, r, template, loader, a.out)
    if a.with_apks:
        src = a.source if os.path.isdir(a.source) else os.path.dirname(a.source) or '.'
        for n in r['apks'] + r['obbs']:
            shutil.copyfile(os.path.join(src, n), os.path.join(port, c['slug'], n))
    problems = check(port)
    print('\nGenerated in: ' + port)
    for p in problems:
        print('PROBLEM: ' + p)
    print('Next step: copy "%s.sh" and "%s/" to /roms/ports, with the game files inside %s/,' % (c['name'], c['slug'], c['slug']))
    print('open it from the Ports menu and read %s/launch.log. The port has NOT been tested on a device.' % c['slug'])
    sys.exit(1 if problems else 0)


# ---------------------------------------------------------------- check and pack

GAME_PATHS = ('assets/', 'lib/')


def find_game(port):
    """Returns (game folder, launcher name)."""
    if not os.path.isdir(port):
        fail('not found: %s' % port)
    launchers = [f for f in os.listdir(port) if f.endswith('.sh')]
    dirs = [d for d in os.listdir(port) if os.path.isdir(os.path.join(port, d))]
    if len(launchers) != 1 or len(dirs) != 1:
        fail('expected one .sh and one folder in %s (use the port/ folder)' % port)
    return dirs[0], launchers[0]


def is_game_file(rel, gm):
    low = rel.lower()
    if low.endswith(('.apk', '.obb', '.port')):
        return True
    parts = rel.split('/')
    if len(parts) > 2 and parts[1] == 'assets':
        return True
    if len(parts) > 2 and parts[1] == 'lib':
        return (not gm) or parts[-1] == 'libyoyo.so'
    return False


def check(port):
    slug, launcher = find_game(port)
    game = os.path.join(port, slug)
    gm = os.path.exists(os.path.join(game, 'gmloadernext.aarch64'))
    problems = []
    need = ['launch.sh', 'run-console.sh', 'recover.sh', 'setup.py', 'licenses/NOTICE.md', 'LEIA-ME.txt']
    need += ['gmloadernext.aarch64', 'gmloader.json', 'exit-watch'] if gm else ['run-native.sh', 'libdtr-adapter.so', 'runtime/ld-linux-aarch64.so.1']
    if not gm and not any(os.path.exists(os.path.join(game, l)) for l in ('unity6-gles3', 'dtr-loader')):
        problems.append('loader missing')
    for n in need:
        if not os.path.exists(os.path.join(game, n)):
            problems.append('missing ' + n)
    texts = [os.path.join(port, launcher)]
    for base, dirs, files in os.walk(game):
        dirs[:] = [d for d in dirs if d not in ('assets', 'lib', 'runtime', 'reports', 'home', 'controls')]
        texts += [os.path.join(base, f) for f in files if f.endswith(('.sh', '.py', '.json', '.txt', '.md'))]
    for p in texts:
        blob = open(p, 'rb').read()
        rel = os.path.relpath(p, port)
        if b'@@' in blob and not rel.endswith('.md'):
            problems.append('unfilled placeholder in ' + rel)
        if b'\r' in blob and p.endswith(('.sh', '.py')):
            problems.append('CRLF in ' + rel)
        if p.endswith('.sh') and shutil.which('bash') and subprocess.run(['bash', '-n', p], capture_output=True).returncode:
            problems.append('syntax error in ' + rel)
        if p.endswith('.py'):
            try:
                compile(blob, p, 'exec')
            except SyntaxError as e:
                problems.append('syntax error in %s: %s' % (rel, e))
    return problems


def cmd_check(a):
    problems = check(a.port)
    for p in problems:
        print('PROBLEM: ' + p)
    print('ok' if not problems else '%d problem(s)' % len(problems))
    sys.exit(1 if problems else 0)


def cmd_pack(a):
    problems = check(a.port)
    if problems:
        fail('fix these before packing: ' + '; '.join(problems))
    slug, launcher = find_game(a.port)
    gm = os.path.exists(os.path.join(a.port, slug, 'gmloadernext.aarch64'))
    out = a.zip or os.path.join(os.path.dirname(os.path.abspath(a.port)), slug + '-port.zip')
    skipped, runtime = [], ('reports', 'home', 'userdata', 'save', '.runtime')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(a.port):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(base, f)
                rel = os.path.relpath(full, a.port).replace(os.sep, '/')
                parts = rel.split('/')
                if is_game_file(rel, gm) or (len(parts) > 2 and parts[1] in runtime) or f in ('.setup-ok', '.loader', 'launch.log', 'setup.log', 'latest-session'):
                    skipped.append(rel)
                    continue
                info = zipfile.ZipInfo.from_file(full, rel)
                run = f.endswith('.sh') or f in ('ld-linux-aarch64.so.1', 'unity6-gles3', 'dtr-loader', 'gmloadernext.aarch64', 'exit-watch')
                info.external_attr = (stat.S_IFREG | (0o755 if run else 0o644)) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(full, 'rb') as h:
                    z.writestr(info, h.read())
    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        count = len(z.namelist())
    if bad:
        fail('corrupted zip at ' + bad)
    print('%s: %d files, %.1f MB; left out: %d' % (out, count, os.path.getsize(out) / 1e6, len(skipped)))


def main():
    p = argparse.ArgumentParser(description='Generates Android game ports for dArkOS.')
    s = p.add_subparsers(dest='cmd', required=True)
    i = s.add_parser('inspect', help='shows what the APK contains')
    i.add_argument('source')
    i.add_argument('--json', action='store_true')
    n = s.add_parser('new', help='generates a port')
    n.add_argument('source', nargs='?')
    n.add_argument('--out', default=os.path.dirname(HERE), help='folder in which to create <Name>/port')
    n.add_argument('--yes', action='store_true', help='no questions: uses flags, --answers and defaults')
    n.add_argument('--answers', help='JSON file with the answers')
    n.add_argument('--name')
    n.add_argument('--slug')
    n.add_argument('--dev')
    n.add_argument('--targets', help='e.g. rg52,r36s')
    n.add_argument('--fps')
    n.add_argument('--load-libs', dest='load_libs', help='use - for none')
    n.add_argument('--input-ids', dest='input_ids', action='store_true', help='game with the new Input System that ignores the controller')
    n.add_argument('--bool-safe', dest='bool_safe', action='store_true', help='bool.Parse does not throw (save that blocks initialization)')
    n.add_argument('--zram', help='MB of zram during the session, for a game larger than RAM (e.g. 900)')
    n.add_argument('--swap-ab', dest='swap_ab', action='store_true', help='swaps buttons A and B (Nintendo layout)')
    n.add_argument('--noop', help='void methods to neutralize: Class::Method:nparams[,...] (use - for none)')
    n.add_argument('--with-apks', action='store_true', help='copies the APKs into the folder (personal use; pack never includes them)')
    c = s.add_parser('check', help='checks a port')
    c.add_argument('port')
    k = s.add_parser('pack', help='zip without game files')
    k.add_argument('port')
    k.add_argument('zip', nargs='?')
    a = p.parse_args()
    if a.cmd == 'inspect':
        r = inspect(a.source)
        if a.json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
        else:
            show(r)
        sys.exit(0 if support(r)[0] else 2)
    {'new': cmd_new, 'check': cmd_check, 'pack': cmd_pack}[a.cmd](a)


if __name__ == '__main__':
    main()
