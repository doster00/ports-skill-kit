#!/usr/bin/env python3
"""Prepara @@NAME@@ a partir dos arquivos do usuario (chamado pelo launch.sh na primeira execucao).

O usuario coloca na pasta do port os APKs do jogo e, se existir, o OBB. Este script acha neles:
  - lib/arm64-v8a/libyoyo.so (runner do GameMaker)
  - assets/game.droid (dados do jogo)
e junta tudo no game.port (zip SEM compressao): o GMLoader-Next le o runner e os dados desse arquivo.

Uso:
    python3 setup.py            # prepara (relatorio em setup.log)
    python3 setup.py --check    # sai 0 se ja esta preparado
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
    """Nome do arquivo dentro do zip. APKs guardam nomes nao-ASCII (ex.: chines) em UTF-8 SEM a marca de codificacao;
    o Python os le como cp437 (lixo) e o zip gerado ficaria com o nome errado. Aqui recuperamos o UTF-8 original."""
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
    # arquivo novo ou alterado refaz; arquivo que sumiu e normal (o usuario pode apagar os originais)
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
    out('ERRO:', msg)
    sys.exit(1)


paths = sources()
if not paths:
    die('nenhum APK/OBB encontrado. Copie os arquivos do jogo para %s e abra o jogo de novo.' % HERE)
zips, members = {}, {}
for p in paths:
    try:
        z = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        out('ignorado (nao e um zip valido):', os.path.basename(p))
        continue
    zips[p] = z
    for i in z.infolist():
        i.filename = real_name(i)
        if not i.is_dir() and (i.filename == RUNNER or i.filename.startswith('assets/')):
            members.setdefault(i.filename, (p, i))
if RUNNER not in members:
    die('nenhum arquivo tem %s (so 32 bits, ou nao e um jogo GameMaker).' % RUNNER)
if DATA not in members:
    die('nenhum arquivo tem %s (falta o OBB do jogo?).' % DATA)
need = sum(i.file_size for _, i in members.values())
free = shutil.disk_usage(HERE).free
if free < need + 64 * 1024 * 1024:
    die('espaco insuficiente no cartao: precisa de %.0f MB livres, tem %.0f MB.' % (need / 1e6 + 64, free / 1e6))
out('montando game.port (%.0f MB, sem compressao; pode levar alguns minutos)...' % (need / 1e6))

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
out('pronto! abrindo o jogo...')
