#!/usr/bin/env python3
"""portgen: gera a estrutura de um port de jogo Android para os portateis dArkOS (RG52 Mini, RG43, R36S).

    portgen.py inspect <apk|pasta> [--json]     mostra motor, versao, pacote, splits e protecoes
    portgen.py new [<apk|pasta>] [opcoes]       faz as perguntas e gera o port
    portgen.py check <pasta-do-port>            confere um port gerado
    portgen.py pack <pasta-do-port> [saida.zip] zip para distribuir, sem arquivos do jogo

Sem perguntas (scripts e agentes): portgen.py new <apk|pasta> --yes --name "Nome" --dev "Estudio"
Veja README.md. So usa a biblioteca padrao do Python 3.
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
# Sinais de protecao sao avisos, nao bloqueio (regra antiga revogada em 10/12/2026).
# Indicadores de repack, por si so, sao avisos.
BLOCK_LIBS = {
}
WARN_LIBS = {
    'libpairipcore.so': 'PairIP (protecao do Google Play)',
    'libAPKVISION.so': 'repack de terceiros (APKVISION)',
    'libstub.so': 'possivel repack de terceiros (libstub)',
}
BLOCK_DEX = {}
WARN_DEX = {
    b'com/pairip': 'PairIP (protecao do Google Play)',
    b'com/google/android/vending/licensing': 'biblioteca de licenca do Google Play (LVL)',
    b'AntiPiracy': 'classe anti-pirataria',
}
BURST = 'lib_burst_generated.so'


def fail(msg, code=1):
    print('ERRO: ' + msg, file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- leitura do APK

def parse_axml(data):
    """Le o AndroidManifest binario. Devolve dict com package, version, split e permissions."""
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
        fail('nao achei: %s' % path)
    return sorted(os.path.join(path, f) for f in os.listdir(path) if f.lower().endswith(('.apk', '.obb')))


def inspect(path):
    """Devolve um relatorio com tudo que da para saber sem rodar o jogo."""
    r = {'source': os.path.abspath(path), 'package': '', 'version': '', 'engine': 'desconhecido', 'engine_version': '',
         'scripting': '', 'apks': [], 'obbs': [], 'ignored': [], 'native_libs': [], 'arm64': False, 'game_data': False,
         'size_mb': 0, 'blockers': [], 'warnings': [], 'load_libs': ''}
    files = collect_files(path)
    if not files:
        fail('nenhum .apk ou .obb em %s' % path)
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
        fail('nenhum APK valido em %s' % path)
    packages = [m['package'] for m in manifests.values() if m['package']]
    if not packages:
        fail('nao consegui ler o nome do pacote no AndroidManifest')
    base = [m for m in manifests.values() if m['package'] and not m['split']]
    r['package'] = (base[0] if base else manifests[next(iter(manifests))])['package'] or max(set(packages), key=packages.count)
    r['version'] = base[0]['version'] if base else ''
    names, permissions = {}, []
    for f, m in manifests.items():
        if m['package'] != r['package']:
            r['ignored'].append('%s (pacote %s)' % (os.path.basename(f), m['package']))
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
                r['blockers'].append('%s: arquivo corrompido ou alterado (%s); use o APK original, baixado inteiro' % (n, e))
                continue
            for sig, why in BLOCK_DEX.items():
                if sig in blob and why not in ' '.join(r['blockers']):
                    r['blockers'].append('%s: %s' % (n, why))
            for sig, why in WARN_DEX.items():
                if sig in blob and why not in ' '.join(r['warnings']):
                    r['warnings'].append('%s em %s' % (why, n))
    if any(re.search(r'(?i)(^|[-_.])(mod|mods|modded|cracked|apkvision)([-_.]|$)', a) for a in r['apks']):
        r['warnings'].append('nome de arquivo indica APK modificado; confirme a reproducao com uma copia original')
    if 'com.android.vending.CHECK_LICENSE' in permissions:
        r['warnings'].append('o manifest pede CHECK_LICENSE: se o jogo parar em verificacao de licenca, registre o sinal e avalie o caminho tecnico (a regra antiga de parar o port foi revogada em 10/12/2026)')

    for engine, lib in ENGINE_LIBS:
        if lib in libs_all:
            r['engine'] = engine
            break
    if r['engine'] == 'unity':
        # A versao e o scripting podem estar so no split de 32 bits
        # (APKs so com armeabi-v7a): procurar nas duas ABIs, arm64 primeiro.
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
            r['warnings'].append('Unity com OBB: o setup.py gerado so le APKs; os dados do OBB nao serao usados')
    elif r['engine'] == 'gamemaker':
        r['game_data'] = 'assets/game.droid' in names
        for o in r['obbs']:
            try:
                r['game_data'] = r['game_data'] or 'assets/game.droid' in zipfile.ZipFile(os.path.join(path, o)).namelist()
            except (OSError, zipfile.BadZipFile):
                r['ignored'].append('%s (OBB invalido)' % o)
    for z in opened.values():
        z.close()
    return r


def support(r):
    """Devolve (template, loader, avisos) ou (None, None, motivo)."""
    if r['blockers']:
        return None, None, 'protecao detectada ou APK ilegivel: nao gero port deste APK'
    if not r['arm64']:
        return None, None, 'sem bibliotecas arm64 (lib/arm64-v8a): os loaders so rodam 64 bits'
    if r['engine'] == 'gamemaker':
        if not r['game_data']:
            return None, None, 'nao achei assets/game.droid: falta o OBB do jogo na pasta?'
        return 'gamemaker', 'gmloadernext', ''
    if r['engine'] == 'unity':
        if r['scripting'] != 'il2cpp':
            return None, None, 'Unity sem IL2CPP (%s): os moldes so tratam IL2CPP' % (r['scripting'] or 'desconhecido')
        if not r['game_data']:
            return None, None, 'faltam dados do Unity: confira se todos os splits estao na pasta'
        m = re.match(r'(\d+)\.', r['engine_version'])
        if not m:
            return None, None, 'nao consegui ler a versao do Unity'
        if int(m.group(1)) >= 2022:
            return 'unity', 'unity6-gles3', ''
        return 'unity', 'dtr-loader', 'Unity antigo: dtr-loader tem o pacote de outro jogo fixo, sem patch conhecido (experimental)'
    return None, None, 'motor %s ainda nao tem molde' % r['engine']


def show(r):
    print('Pacote:   %s  (versao %s)' % (r['package'], r['version'] or '?'))
    print('Motor:    %s %s %s' % (r['engine'], r['engine_version'], r['scripting']))
    print('APKs:     %s  (%d MB)' % (', '.join(r['apks']), r['size_mb']))
    if r['obbs']:
        print('OBBs:     ' + ', '.join(r['obbs']))
    print('arm64:    %s   dados do jogo: %s' % ('sim' if r['arm64'] else 'NAO', 'sim' if r['game_data'] else 'NAO'))
    print('Libs:     %d nativas%s' % (len(r['native_libs']), ('; carregar: ' + r['load_libs']) if r['load_libs'] else ''))
    for x in r['ignored']:
        print('Ignorado: ' + x)
    for x in r['warnings']:
        print('AVISO:    ' + x)
    for x in r['blockers']:
        print('BLOQUEIO: ' + x)
    template, loader, note = support(r)
    if template:
        print('Veredito: da para gerar (molde %s, loader %s)' % (template, loader))
        if note:
            print('AVISO:    ' + note)
    else:
        print('Veredito: nao da para gerar. ' + note)


# ---------------------------------------------------------------- geracao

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
            print('  responda, por favor')
        elif choices and not all(v in choices for v in re.split(r'[, ]+', value)):
            print('  opcoes: ' + ', '.join(choices))
        else:
            return value


def gather(a, r, loader):
    """Junta flags, respostas e padroes. Com --yes nao pergunta nada."""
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
    name = field('name', 'Nome do jogo no menu', title_from_package(r['package']))
    if name.startswith('.') or re.search(r'[/\\]|[\x00-\x1f]', name):
        fail('nome invalido (vira nome de arquivo): %s' % name)
    c = {'name': name}
    c['slug'] = field('slug', 'Pasta do port (minusculas, sem espaco)', slugify(name))
    if not re.fullmatch(r'[a-z0-9]+', c['slug']):
        fail('nome de pasta invalido: %s' % c['slug'])
    c['dev'] = field('dev', 'Estudio ou dono dos direitos', 'detentores de direitos do jogo')
    c['targets'] = re.split(r'[, ]+', field('targets', 'Aparelhos (rg52, rg43, r36s)', 'rg52', list(TARGETS)))
    for t in c['targets']:
        if t not in TARGETS:
            fail('aparelho desconhecido: %s' % t)
    c['fps'] = int(field('fps', 'FPS padrao (30 ou 60)', '30', ['30', '60']))
    if c['fps'] not in (30, 60):
        fail('FPS deve ser 30 ou 60')
    c['load_libs'] = r['load_libs']
    c['input_ids'] = '1' if (getattr(a, 'input_ids', False) or answers.get('input_ids') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['bool_safe'] = '1' if (getattr(a, 'bool_safe', False) or answers.get('bool_safe') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['zram'] = str(a.zram) if getattr(a, 'zram', None) else str(answers.get('zram', ''))
    if c['zram'] and not c['zram'].isdigit():
        fail('--zram deve ser um numero de MB')
    c['swap_ab'] = '1' if (getattr(a, 'swap_ab', False) or answers.get('swap_ab') in (True, '1', 1)) and loader != 'gmloadernext' else '0'
    c['noop'] = ''
    if loader != 'gmloadernext':
        c['noop'] = field('noop', 'Metodos void para neutralizar, Classe::Metodo:nparams (vazio = nenhum)', '-')
        c['noop'] = '' if c['noop'] == '-' else c['noop']
        if not re.fullmatch(r'[A-Za-z0-9_.:,<>+-]*', c['noop']):
            fail('lista de metodos invalida (use letras, numeros e _ . : , < > + -)')
    if loader != 'gmloadernext':
        c['load_libs'] = field('load_libs', 'Bibliotecas extras para carregar (vazio = nenhuma)', r['load_libs'] or '-')
        c['load_libs'] = '' if c['load_libs'] == '-' else c['load_libs']
        if not re.fullmatch(r'[A-Za-z0-9_.+ -]*', c['load_libs']):
            fail('lista de bibliotecas invalida')
    return c


def fill(text, c, r, loader):
    # o nome vai dentro de printf/aspas nos scripts: % e aspas quebrariam a linha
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
        low = '\nMemoria: aparelhos de ~1 GB podem nao aguentar. Veja reports/memory-live.log se o jogo fechar sozinho.\n'
    return """%s - port para dArkOS
*** GERADO PELO PORTGEN E NAO TESTADO EM APARELHO. Atualize este aviso depois de testar. ***
O jogo NAO vem neste pacote: use os arquivos da sua propria copia Android.

Aparelhos previstos:
%s
%s
INSTALACAO
1) Copie "%s.sh" e a pasta "%s" para roms/ports (o .sh fica ao lado da pasta).
2) Coloque DENTRO de roms/ports/%s/ os arquivos do jogo, com os nomes que tiverem:
%s
   Versao usada ao gerar: %s (pacote %s).
3) Abra "%s" no menu Ports. Na primeira vez o port prepara os dados e a tela pode ficar PRETA por varios minutos.
   Nao desligue.

CONTROLES
 SELECT+START sai.

SE DER PROBLEMA
 Envie: %s/launch.log, setup.log e reports/menu-dispatch.log.

Loader: %s. Licencas e avisos: licenses/NOTICE.md
""" % (c['name'], devices, low, c['name'], c['slug'], c['slug'], files, r['version'] or '?', r['package'], c['name'], c['slug'], loader)


NOTICE_COMMON = """
## Scripts (GPL-3.0-only)
Os scripts deste port sao adaptados do projeto `nextos_ports_android`.

## controls/gamecontrollerdb.txt
Banco de mapeamentos SDL_GameControllerDB (zlib), https://github.com/mdqinc/SDL_GameControllerDB

## Uso de IA
Este port foi gerado pelo portgen, feito com ajuda do Claude (Anthropic), e esta marcado como nao testado em aparelho.
"""

NOTICE_UNITY = """
## %(loader)s (loader; licenca a confirmar com o projeto NextOS)
Loader Android/Unity do projeto NextOS. %(patch)s O codigo-fonte do loader nao foi lido por este projeto; confirme a
licenca e o codigo-fonte no repositorio original antes de redistribuir. Procedencia: so use codigo de runtime
distribuido pelo autor/fonte oficial; codigo que so existe dentro de um port de terceiro e descartado
(ver a regra de procedencia no kit, `port-knowledge/entries/procedencia-codigo.md`).

## libdtr-adapter.so (GPL-3.0-or-later)
Adaptador LD_PRELOAD para ports deste tipo; codigo-fonte em `adapter/dtr-adapter.c`.
O binario foi compilado deste fonte: `gcc -w -O2 -fPIC -shared -nostdlib -o libdtr-adapter.so adapter/dtr-adapter.c`
Texto da licenca: `GPL-3.0.txt`.

## runtime/ (bibliotecas de sistema, sem modificacao)
Copiadas de um firmware R36 Max (glibc 2.30); lista e sha256 em `runtime/manifest.json`.
glibc, alsa-lib e libudev: LGPL-2.1-or-later. libstdc++ e libgcc_s: GPL-3.0 com GCC Runtime Library Exception.
SDL2 e zlib: zlib. libdrm: MIT.
"""

NOTICE_GM = """
## gmloadernext.aarch64 (GPL-2.0)
GMLoader-Next de JohnnyonFlame (https://github.com/JohnnyonFlame/gmloader-next). Binario sem modificacao.
Licenca: `LICENSE.gmloader.md`.

## lib/ (bibliotecas de apoio do GMLoader-Next, sem modificacao)
libc++_shared.so, libcompiler_rt.so, libm.so, libcrypto.so.1.1, libzip.so.4. Licencas nesta pasta.
"""


def notice(c, r, loader):
    head = """# Avisos e licencas

## Jogo
%s, seus arquivos, bibliotecas, arte, musica e saves pertencem a %s. **Nenhum arquivo do jogo esta neste pacote**:
o usuario fornece os arquivos da propria copia Android. Este projeto nao e afiliado nem endossado por eles.
""" % (c['name'], c['dev'])
    if loader == 'gmloadernext':
        return head + NOTICE_GM + NOTICE_COMMON
    patch = ('**Modificacao:** o nome do pacote gravado no binario foi trocado para `%s`; ver `licenses/patch-package.py`.' % r['package']
             if loader == 'unity6-gles3' else 'Sem modificacao.')
    return head + NOTICE_UNITY % {'loader': loader, 'patch': patch} + NOTICE_COMMON


def generate(c, r, template, loader, out):
    root = os.path.join(out, c['name'])
    port = os.path.join(root, 'port')
    if os.path.exists(root):
        fail('ja existe: %s (use outro --out ou apague antes)' % root)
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
            fail('com --yes informe o APK ou a pasta')
        a.source = ask('APK ou pasta com os APKs')
    r = inspect(a.source)
    show(r)
    template, loader, note = support(r)
    if not template:
        sys.exit(2)
    if r['warnings'] and not a.yes and ask('Continuar mesmo com os avisos? (s/n)', 'n', ['s', 'n']) != 's':
        sys.exit(1)
    c = gather(a, r, loader)
    port = generate(c, r, template, loader, a.out)
    if a.with_apks:
        src = a.source if os.path.isdir(a.source) else os.path.dirname(a.source) or '.'
        for n in r['apks'] + r['obbs']:
            shutil.copyfile(os.path.join(src, n), os.path.join(port, c['slug'], n))
    problems = check(port)
    print('\nGerado em: ' + port)
    for p in problems:
        print('PROBLEMA: ' + p)
    print('Proximo passo: copie "%s.sh" e "%s/" para /roms/ports, com os arquivos do jogo dentro de %s/,' % (c['name'], c['slug'], c['slug']))
    print('abra pelo menu Ports e leia %s/launch.log. O port NAO foi testado em aparelho.' % c['slug'])
    sys.exit(1 if problems else 0)


# ---------------------------------------------------------------- check e pack

GAME_PATHS = ('assets/', 'lib/')


def find_game(port):
    """Devolve (pasta do jogo, nome do launcher)."""
    if not os.path.isdir(port):
        fail('nao achei: %s' % port)
    launchers = [f for f in os.listdir(port) if f.endswith('.sh')]
    dirs = [d for d in os.listdir(port) if os.path.isdir(os.path.join(port, d))]
    if len(launchers) != 1 or len(dirs) != 1:
        fail('esperava um .sh e uma pasta em %s (use a pasta port/)' % port)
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
        problems.append('falta o loader')
    for n in need:
        if not os.path.exists(os.path.join(game, n)):
            problems.append('falta ' + n)
    texts = [os.path.join(port, launcher)]
    for base, dirs, files in os.walk(game):
        dirs[:] = [d for d in dirs if d not in ('assets', 'lib', 'runtime', 'reports', 'home', 'controls')]
        texts += [os.path.join(base, f) for f in files if f.endswith(('.sh', '.py', '.json', '.txt', '.md'))]
    for p in texts:
        blob = open(p, 'rb').read()
        rel = os.path.relpath(p, port)
        if b'@@' in blob and not rel.endswith('.md'):
            problems.append('marcador nao preenchido em ' + rel)
        if b'\r' in blob and p.endswith(('.sh', '.py')):
            problems.append('CRLF em ' + rel)
        if p.endswith('.sh') and shutil.which('bash') and subprocess.run(['bash', '-n', p], capture_output=True).returncode:
            problems.append('erro de sintaxe em ' + rel)
        if p.endswith('.py'):
            try:
                compile(blob, p, 'exec')
            except SyntaxError as e:
                problems.append('erro de sintaxe em %s: %s' % (rel, e))
    return problems


def cmd_check(a):
    problems = check(a.port)
    for p in problems:
        print('PROBLEMA: ' + p)
    print('ok' if not problems else '%d problema(s)' % len(problems))
    sys.exit(1 if problems else 0)


def cmd_pack(a):
    problems = check(a.port)
    if problems:
        fail('corrija antes de empacotar: ' + '; '.join(problems))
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
        fail('zip corrompido em ' + bad)
    print('%s: %d arquivos, %.1f MB; deixados de fora: %d' % (out, count, os.path.getsize(out) / 1e6, len(skipped)))


def main():
    p = argparse.ArgumentParser(description='Gera ports de jogos Android para dArkOS.')
    s = p.add_subparsers(dest='cmd', required=True)
    i = s.add_parser('inspect', help='mostra o que o APK tem')
    i.add_argument('source')
    i.add_argument('--json', action='store_true')
    n = s.add_parser('new', help='gera um port')
    n.add_argument('source', nargs='?')
    n.add_argument('--out', default=os.path.dirname(HERE), help='pasta onde criar <Nome>/port')
    n.add_argument('--yes', action='store_true', help='nao pergunta: usa flags, --answers e padroes')
    n.add_argument('--answers', help='JSON com as respostas')
    n.add_argument('--name')
    n.add_argument('--slug')
    n.add_argument('--dev')
    n.add_argument('--targets', help='ex.: rg52,r36s')
    n.add_argument('--fps')
    n.add_argument('--load-libs', dest='load_libs', help='use - para nenhuma')
    n.add_argument('--input-ids', dest='input_ids', action='store_true', help='jogo com Input System novo que ignora o controle')
    n.add_argument('--bool-safe', dest='bool_safe', action='store_true', help='bool.Parse nao lanca excecao (save que trava a inicializacao)')
    n.add_argument('--zram', help='MB de zram durante a sessao, para jogo maior que a RAM (ex.: 900)')
    n.add_argument('--swap-ab', dest='swap_ab', action='store_true', help='troca os botoes A e B (layout Nintendo)')
    n.add_argument('--noop', help='metodos void a neutralizar: Classe::Metodo:nparams[,...] (use - para nenhum)')
    n.add_argument('--with-apks', action='store_true', help='copia os APKs para a pasta (uso pessoal; pack nunca os inclui)')
    c = s.add_parser('check', help='confere um port')
    c.add_argument('port')
    k = s.add_parser('pack', help='zip sem arquivos do jogo')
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
