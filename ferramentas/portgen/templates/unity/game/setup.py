#!/usr/bin/env python3
"""Prepara @@NAME@@ a partir dos APKs do usuario (chamado pelo launch.sh na primeira execucao).

O jogo da Play Store pode vir em varios APKs (base + splits).
O usuario coloca TODOS dentro desta pasta. Este script:
  - usa so os APKs cujo AndroidManifest e do pacote @@PACKAGE@@ (os outros sao ignorados)
  - confere se juntos formam um jogo Unity/IL2CPP arm64 (libunity, libil2cpp, libmain, global-metadata.dat)
  - le a versao da Unity em libunity.so e escolhe o loader (grava em .loader): este port usa @@LOADER@@
  - extrai lib/arm64-v8a/*.so -> lib/ e assets/ -> assets/
  - monta game-assets-merged.apk: um zip so com os assets/ de todos os APKs (sem compressao). O Unity abre os
    AssetBundles como "jar:file://<apk>!/assets/...", e eles podem estar num asset pack, nao no base.apk
  - grava em .setup-ok os APKs usados; um APK novo ou alterado na pasta refaz a preparacao
Depois de preparado, os APKs originais podem ser apagados (a copia mesclada e as pastas lib/ e assets/ bastam).

Uso:
    python3 setup.py            # prepara (relatorio em setup.log)
    python3 setup.py --check    # sai 0 se ja esta preparado
    python3 setup.py --apk      # mostra o nome do APK mesclado (o launch.sh passa ao adaptador)
    python3 setup.py --loader   # mostra o loader escolhido (o run-native.sh usa)
"""
import glob, json, os, re, shutil, sys, zipfile

PACKAGE = '@@PACKAGE@@'
HERE = os.path.dirname(os.path.abspath(__file__))
MARK = os.path.join(HERE, '.setup-ok')
LOADER_FILE = os.path.join(HERE, '.loader')
MERGED = 'game-assets-merged.apk'   # gerado por este script; nunca e tratado como APK de entrada
# o que todo jogo Unity/IL2CPP Android arm64 precisa ter (somando os APKs)
REQUIRED = [
    'lib/arm64-v8a/libmain.so', 'lib/arm64-v8a/libunity.so', 'lib/arm64-v8a/libil2cpp.so',
    'assets/bin/Data/Managed/Metadata/global-metadata.dat',
]
# arquivos que precisam existir depois de preparado
READY = ('lib/libunity.so', 'lib/libil2cpp.so', 'lib/libmain.so',
         'assets/bin/Data/Managed/Metadata/global-metadata.dat', MERGED)


def unity_version(blob):
    """Versao da Unity gravada em libunity.so (ex.: 2022.3.62f2, 6000.0.62f1, 2019.4.40f1)."""
    found = [m.decode() for m in re.findall(rb'(?<![0-9.])((?:20[12]\d|6000)\.\d+\.\d+[abfp]\d+)', blob)]
    finals = [v for v in found if re.search(r'f\d+$', v)]   # o binario tambem cita versoes alfa antigas
    pool = finals or found
    return max(pool, key=lambda v: [int(x) for x in re.findall(r'\d+', v)]) if pool else ''


def pick_loader(version):
    """Este pacote so traz um loader, escolhido quando o port foi gerado."""
    return '@@LOADER@@'


def stamp(path):
    st = os.stat(path)
    return {'bytes': st.st_size, 'mtime': int(st.st_mtime)}


def real_name(info):
    """Nome do arquivo dentro do zip. APKs guardam nomes nao-ASCII (ex.: chines) em UTF-8 SEM a marca de codificacao;
    o Python os le como cp437 (lixo) e o zip gerado ficaria com o nome errado. Aqui recuperamos o UTF-8 original."""
    if info.flag_bits & 0x800:
        return info.filename
    try:
        return info.filename.encode('cp437').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return info.filename


def apks():
    return sorted({os.path.basename(p) for p in glob.glob(os.path.join(HERE, '*.[aA][pP][kK]'))} - {MERGED})


def load_mark():
    try:
        return json.load(open(MARK))
    except (OSError, ValueError):
        return {}


def check():
    mark = load_mark()
    if not mark.get('apks') or not all(os.path.isfile(os.path.join(HERE, p)) for p in READY):
        return False
    known = dict(mark['apks'])
    known.update(mark.get('ignored', {}))
    # APK novo ou alterado na pasta => refaz. APK que sumiu e normal (o usuario pode apagar os originais).
    return all(n in known and known[n] == stamp(os.path.join(HERE, n)) for n in apks())


if '--check' in sys.argv:
    sys.exit(0 if check() else 1)
if '--apk' in sys.argv:
    print(MERGED if os.path.isfile(os.path.join(HERE, MERGED)) else '')
    sys.exit(0)
if '--loader' in sys.argv:
    try:
        print(open(LOADER_FILE).read().strip())
    except OSError:
        print('@@LOADER@@')
    sys.exit(0)

LOG = open(os.path.join(HERE, 'setup.log'), 'w')


def out(*a):
    s = ' '.join(str(x) for x in a)
    print('  ' + s, flush=True)
    LOG.write(s + '\n')
    LOG.flush()


def die(msg):
    out('ERRO:', msg)
    sys.exit(1)


def is_game_apk(path):
    """True se o AndroidManifest do APK e do pacote do jogo (texto UTF-8 ou UTF-16 dentro do XML binario)."""
    try:
        with zipfile.ZipFile(path) as z:
            data = z.read('AndroidManifest.xml')
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    return PACKAGE.encode('utf-8') in data or PACKAGE.encode('utf-16-le') in data


cands = apks()
if not cands:
    die('nenhum APK encontrado. Copie os APKs do jogo para a pasta roms/ports/@@SLUG@@/ e abra o jogo de novo.')

used, ignored = [], {}
for name in cands:
    path = os.path.join(HERE, name)
    ok = is_game_apk(path)
    if ok is None:
        out('ignorado (nao e um APK valido):', name)
        ignored[name] = stamp(path)
    elif not ok:
        out('ignorado (nao e do pacote %s):' % PACKAGE, name)
        ignored[name] = stamp(path)
    else:
        used.append(name)
if not used:
    die('nenhum APK desta pasta e do %s (veja o setup.log).' % PACKAGE)
# base primeiro, depois o resto em ordem alfabetica (so importa para mensagens; nao ha nomes repetidos)
used.sort(key=lambda n: (n != 'base.apk', n))
out('APKs do jogo:', ', '.join('%s (%.0f MB)' % (n, os.path.getsize(os.path.join(HERE, n)) / 1e6) for n in used))

zips = {n: zipfile.ZipFile(os.path.join(HERE, n)) for n in used}
members = {}   # caminho dentro do APK -> (nome do apk, ZipInfo)
for n in used:
    for i in zips[n].infolist():
        if i.is_dir():
            continue
        i.filename = real_name(i)
        if (i.filename.startswith('lib/arm64-v8a/') and i.filename.endswith('.so')) or i.filename.startswith('assets/'):
            members.setdefault(i.filename, (n, i))
missing = [p for p in REQUIRED if p not in members]
if missing:
    die('faltam arquivos do jogo nos APKs desta pasta: %s\n  (confira se todos os APKs estao aqui)' % ', '.join(missing))

lib_name = members['lib/arm64-v8a/libunity.so'][0]
unity_ver = unity_version(zips[lib_name].read('lib/arm64-v8a/libunity.so'))
loader = pick_loader(unity_ver)
out('Unity %s -> loader %s' % (unity_ver or 'desconhecida', loader))
if not unity_ver:
    out('aviso: nao consegui ler a versao da Unity; usando o loader padrao (%s).' % loader)

libs = [m for p, m in members.items() if p.startswith('lib/')]
assets = [m for p, m in members.items() if p.startswith('assets/')]
size_libs = sum(i.file_size for _, i in libs)
size_assets = sum(i.file_size for _, i in assets)
need = size_libs + 2 * size_assets + 64 * 1024 * 1024    # assets extraidos + a copia mesclada
free = shutil.disk_usage(HERE).free
if free < need:
    die('espaco insuficiente no cartao: precisa de %.0f MB livres, tem %.0f MB.' % (need / 1e6, free / 1e6))

tmp_lib, tmp_assets = os.path.join(HERE, 'lib.new'), os.path.join(HERE, 'assets.new')
tmp_merged = os.path.join(HERE, MERGED + '.new')
for d in (tmp_lib, tmp_assets):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
if os.path.exists(tmp_merged):
    os.remove(tmp_merged)

total = size_libs + size_assets
out('extraindo %.0f MB (pode levar alguns minutos)...' % (total / 1e6))
done = last = 0


def progress(n):
    global done, last
    done += n
    pct = int(done * 100 / max(total, 1))
    if pct >= last + 10:
        last = pct - pct % 10
        out('  %3d%%' % last)


for apk_name, i in libs:
    dest = os.path.join(tmp_lib, os.path.basename(i.filename))
    with zips[apk_name].open(i) as s, open(dest, 'wb') as d:
        shutil.copyfileobj(s, d, 1024 * 1024)
    progress(i.file_size)

# assets: grava no disco e, na mesma leitura, no zip mesclado (sem compressao)
with zipfile.ZipFile(tmp_merged, 'w', zipfile.ZIP_STORED, allowZip64=True) as zm:
    for apk_name, i in assets:
        rel = os.path.normpath(i.filename[len('assets/'):])
        if rel.startswith('..') or os.path.isabs(rel):
            continue
        dest = os.path.join(tmp_assets, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        zi = zipfile.ZipInfo(i.filename, i.date_time)
        zi.compress_type = zipfile.ZIP_STORED
        zi.file_size = i.file_size
        with zips[apk_name].open(i) as s, open(dest, 'wb') as d, zm.open(zi, 'w', force_zip64=False) as zo:
            while True:
                buf = s.read(1024 * 1024)
                if not buf:
                    break
                d.write(buf)
                zo.write(buf)
        progress(i.file_size)
for z in zips.values():
    z.close()

# troca no fim: nada fica pela metade se faltar energia
for name, tmp in (('lib', tmp_lib), ('assets', tmp_assets)):
    final = os.path.join(HERE, name)
    shutil.rmtree(final, ignore_errors=True)
    os.rename(tmp, final)
final_merged = os.path.join(HERE, MERGED)
if os.path.exists(final_merged):
    os.remove(final_merged)
os.rename(tmp_merged, final_merged)

for name in ignored:
    out('aviso: outro APK na pasta foi ignorado:', name)
for d in ('reports', 'home', 'userdata'):
    os.makedirs(os.path.join(HERE, d), exist_ok=True)
open(LOADER_FILE, 'w').write(loader + '\n')
json.dump({'apks': {n: stamp(os.path.join(HERE, n)) for n in used}, 'ignored': ignored}, open(MARK, 'w'))
out('pronto! (os APKs originais ja podem ser apagados desta pasta) abrindo o jogo...')
