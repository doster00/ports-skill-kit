"""Ciclo no aparelho por SSH: probe, deploy, run (com capturas), stop, collect.

Precisa de `ssh` e `scp` no PATH; com senha, tambem de `sshpass` (Linux/WSL). Nada e gravado no
console fora da pasta do port e de /tmp/apkport-run. O APK do jogador vai para a pasta do port,
como o backend pede, e nunca entra no zip.

Niveis de uma tentativa (so o que da para ver de fora; menu e jogavel quem confirma e uma pessoa):
  nao-abriu   o processo acabou antes de qualquer imagem
  sem-imagem  todas as capturas sairam pretas (processo vivo ou nao)
  imagem      alguma captura tem conteudo (pode ser a tela de preparo: confira o PNG)
  caiu        teve imagem e depois o processo acabou antes do tempo
"""
import os
import shlex
import subprocess
import time

HERE = os.path.dirname(__file__)
HELPER = os.path.join(HERE, "templates", "apkport-remote.sh")
REMOTE_HELPER = "/tmp/apkport-remote.sh"
RUN_DIR = "/tmp/apkport-run"


class Device:
    """Console por SSH. `local` roda tudo nesta maquina (teste do ciclo sem aparelho)."""

    def __init__(self, target, password=None, port=22, timeout=10):
        self.local = target == "local"
        if "@" not in target and not self.local:
            target = "ark@" + target
        self.target, self.password, self.port, self.timeout = target, password, port, timeout
        self.opts = ["-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                     "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=%d" % timeout]
        self._helper_sent = False

    def _wrap(self, cmd):
        return (["sshpass", "-p", self.password] + cmd) if self.password else cmd

    def ssh(self, command, check=True, timeout=120):
        if self.local:
            cmd = ["bash", "-c", command]
        else:
            cmd = self._wrap(["ssh", "-p", str(self.port)] + self.opts + [self.target, command])
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if check and p.returncode == 255 and not self.local:
            raise RuntimeError("SSH falhou para %s: %s" % (self.target, p.stderr.strip()[-300:]))
        return p

    def put(self, local, remote, recursive=False, timeout=1800):
        if self.local:
            cmd = ["cp"] + (["-r"] if recursive else []) + [local, remote]
        else:
            cmd = self._wrap(["scp", "-P", str(self.port)] + self.opts + (["-r"] if recursive else []) +
                             [local, "%s:%s" % (self.target, remote)])
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if p.returncode:
            raise RuntimeError("scp de %s falhou: %s" % (local, p.stderr.strip()[-300:]))

    def get(self, remote, local, timeout=300):
        if self.local:
            return subprocess.run(["cp", remote, local], capture_output=True).returncode == 0
        cmd = self._wrap(["scp", "-P", str(self.port)] + self.opts + ["%s:%s" % (self.target, remote), local])
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0

    def helper(self, *args, timeout=120):
        if not self._helper_sent:
            self.put(HELPER, REMOTE_HELPER)
            self.ssh("sed -i 's/\\r$//' %s && chmod +x %s" % (REMOTE_HELPER, REMOTE_HELPER))
            self._helper_sent = True
        p = self.ssh(" ".join([REMOTE_HELPER] + [shlex.quote(a) for a in args]), timeout=timeout)
        out = {}
        for line in p.stdout.splitlines():
            k, sep, v = line.partition("=")
            if sep:
                out[k.strip()] = v.strip()
        out["_rc"] = p.returncode
        out["_raw"] = p.stdout[-2000:]
        return out


def probe(dev):
    return dev.helper("probe")


def deploy(dev, gen, apks, ports_dir=None, data_dir=None, force=False):
    """Copia o port gerado e os APKs do jogador. Nas tentativas seguintes pula o APK se ja estiver la
    com o mesmo tamanho. Nunca sobrescreve um port que o apkport nao criou (sem a marca .apkport),
    e ao trocar de backend limpa a pasta do port no console, menos os APK/OBB."""
    info = probe(dev)
    ports_dir = ports_dir or os.environ.get("APKPORT_PORTS_DIR") or info.get("ports_dir") or "/roms/ports"
    port_dir = gen["port_dir"]
    game = os.path.basename(gen["game_dir"].rstrip("/\\"))
    remote_game = "%s/%s" % (ports_dir, game)
    mark = "%s:%s" % (gen.get("backend"), gen.get("variant"))
    q = shlex.quote(remote_game)
    p = dev.ssh("if [ -d %s ]; then cat %s/.apkport 2>/dev/null || echo SEM-MARCA; else echo NOVO; fi" % (q, q), check=False)
    state = p.stdout.strip()
    if state == "SEM-MARCA" and not force:
        raise RuntimeError("%s ja existe no console e nao foi criado pelo apkport; use outro --name ou --force" % remote_game)
    if state not in ("NOVO", "SEM-MARCA", mark):
        # outro backend: tira o que e do port antigo, guarda os dados do jogador
        dev.ssh("find %s -mindepth 1 -maxdepth 1 ! -iname '*.apk' ! -iname '*.obb' ! -name gamedata -exec rm -rf {} +" % q,
                check=False)
    # Como o PortMaster instala: so o launcher e a pasta do jogo vao para ports/; port.json e
    # gameinfo.xml ficam dentro da pasta do jogo; PORT_PLAN.json e README.md ficam no PC.
    for entry in sorted(os.listdir(port_dir)):
        src = os.path.join(port_dir, entry)
        if entry == game:
            dev.put(src, ports_dir + "/", recursive=True)
        elif entry.endswith(".sh"):
            dev.put(src, ports_dir + "/")
    for meta in ("port.json", "gameinfo.xml"):
        if os.path.isfile(os.path.join(port_dir, meta)):
            dev.put(os.path.join(port_dir, meta), remote_game + "/")
    dev.ssh("printf '%%s\\n' %s > %s/.apkport" % (shlex.quote(mark), q), check=False)
    data = remote_game + ("/" + data_dir if data_dir else "")
    dev.ssh("mkdir -p %s" % shlex.quote(data))
    copied = []
    for a in apks:
        name = os.path.basename(a)
        size = os.path.getsize(a)
        p = dev.ssh("stat -c %%s %s 2>/dev/null" % shlex.quote(data + "/" + name), check=False)
        if p.stdout.strip() == str(size):
            continue
        dev.put(a, data + "/")
        copied.append(name)
    # exFAT perde o bit de execucao
    dev.ssh("chmod +x %s/*.sh 2>/dev/null; chmod +x %s/*.sh 2>/dev/null; true" % (shlex.quote(ports_dir), shlex.quote(remote_game)),
            check=False)
    return {"ports_dir": ports_dir, "game_dir": remote_game, "data_dir": data, "apks_copied": copied, "probe": info}


def _gray_stats(path):
    with open(path, "rb") as f:
        b = f.read()
    if not b:
        return None
    n = len(b)
    mean = sum(b) / n
    lit = sum(1 for x in b if x > 24) / n
    var = sum((x - mean) ** 2 for x in b) / n
    return {"mean": round(mean, 1), "lit": round(lit, 3), "std": round(var ** 0.5, 1)}


def run(dev, remote_game, cmd, local_dir, timeout=180, shots_at=(20, 45, 90, 150), poll=5):
    """Abre o jogo, tira capturas nos segundos pedidos, para no tempo limite ou quando o processo
    acaba, e devolve o nivel e as evidencias (PNG e logs copiados para local_dir)."""
    os.makedirs(local_dir, exist_ok=True)
    st = dev.helper("start", remote_game, "bash", "-c", cmd)
    if st.get("erro"):
        raise RuntimeError(st["erro"])
    t0 = time.time()
    shots, samples, pending = [], [], sorted(shots_at)
    died_at = None
    while True:
        el = time.time() - t0
        s = dev.helper("status")
        samples.append({"t": int(el), "alive": s.get("alive") == "1", "rss_mb": s.get("rss_mb"),
                        "game": s.get("game_comm"), "mem_avail_mb": s.get("mem_avail_mb")})
        if s.get("alive") != "1":
            died_at = int(el)
            break
        if pending and el >= pending[0]:
            name = "shot-%03d" % int(el)
            r = dev.helper("shot", name, timeout=60)
            item = {"t": int(el), "result": r.get("shot")}
            png, gray = os.path.join(local_dir, name + ".png"), os.path.join(local_dir, name + ".gray")
            if r.get("shot", "").startswith("/") and dev.get(RUN_DIR + "/" + name + ".png", png) \
                    and dev.get(RUN_DIR + "/" + name + ".gray", gray):
                item.update({"png": png, "stats": _gray_stats(gray)})
            shots.append(item)
            pending.pop(0)
        if el >= timeout:
            break
        time.sleep(poll)
    final = dev.helper("status")
    dev.helper("stop", timeout=60)
    c = dev.helper("collect", remote_game)
    log = os.path.join(local_dir, "collect.txt")
    dev.get(c.get("collect", RUN_DIR + "/collect.txt"), log)
    lit = [x for x in shots if x.get("stats") and x["stats"]["lit"] >= 0.02]
    if lit and died_at is not None and died_at < timeout:
        level = "caiu"
    elif lit:
        level = "imagem"
    elif died_at is not None and not shots:
        level = "nao-abriu"
    else:
        level = "sem-imagem"
    return {"level": level, "died_at": died_at, "exit": final.get("exit"), "elapsed": int(time.time() - t0),
            "shots": shots, "samples": samples[-12:], "log": log,
            "peak_rss_mb": max([int(x["rss_mb"]) for x in samples if x.get("rss_mb")] or [0]),
            "min_mem_avail_mb": min([int(x["mem_avail_mb"]) for x in samples if x.get("mem_avail_mb")] or [0])}
