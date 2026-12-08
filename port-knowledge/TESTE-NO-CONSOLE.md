# Testar no console por SSH sem atrapalhar

## Antes
- Pergunte se o console está livre (o usuário pode estar jogando). Nunca reinicie o ES sem avisar.
- Do Windows: `plink`/`pscp` (PuTTY) ou `paramiko` em Python; do WSL: `ssh`/`sshpass`. Scripts longos vão em arquivo `.sh`
  copiado para o aparelho e executado lá. O SFTP pode não enxergar `/roms`: use `cat > arquivo` pelo SSH.
- Copiar jogo grande: o usuário prefere tirar o cartão e copiar pelo PC (partição `EASYROMS`, pasta `ports/`).

## Rodar o jogo
- Pare o ES antes (`sudo systemctl stop emulationstation`), lance com `setsid nohup bash "<launcher>.sh" >/tmp/x.log 2>&1 </dev/null &`
  e tenha **limite de tempo** no script (mate o jogo sozinho). No fim: mate o jogo, `sudo systemctl start emulationstation`,
  `amixer -q sset Master 0` (ou `Playback`) e de novo alguns segundos depois.
- Dentro de um launcher do ES, `systemctl stop emulationstation` mata o próprio launcher (mesmo cgroup): use `systemd-run --no-block`.
- Launchers que chamam `perfmax` deixam a CPU no máximo se forem mortos: rode `sudo perfnorm`.
- Lançar por SSH com o ES rodando pode dar erro de pageflip e ES preto.

## Não se derrube
- `pkill -f <padrão>` e `pgrep -f` casam com a própria linha do SSH e derrubam a sessão. Use `pgrep -x nome`, colchetes
  (`'[u]a_host'`) ou lista de PIDs via `ps -eo pid,args`.
- `pm_gptokeyb_finish` faz `pkill -9 -f gptokeyb`: derruba sessão cujo comando contenha "gptokeyb".
- Nunca sobrescreva no lugar um `.sh` que está rodando: grave em temporário e `mv`.

## Ver a tela
- RK3562: `sudo ffmpeg -f kmsgrab -i - -vf hwdownload,format=bgr0 -frames:v 1 -f rawvideo -pix_fmt rgb24 x.rgb`
  (`format=bgra` em alguns jogos; no RG52 o físico é 720x1280, gire 270°).
- R36S e modos `wsi=fake`: kmsgrab não serve; o port precisa de captura própria (ex.: `touch /tmp/hdshot.now` no Hades,
  `shot.req` no ua_host do pmunity, `capture.req` nos adaptadores NextOS).
  (Confirmado de novo em 06/12 com o DroidPlay no R36S: "Failed to get framebuffer". **Leia esta seção antes de planejar a captura.**)
- Captura não substitui o usuário: corte de painel, cor e fluidez são confirmados por ele.

## Botões
- Injeção por `/dev/input/eventN` com python-evdev funciona para navegar, mas **não valide mapa de botões por injeção**
  (código 304 não é necessariamente o botão físico de baixo). Quem confirma o mapa é o usuário.
- Segure reenviando a cada 8 ms por ~0,35 s (o driver devolve o estado real).
- **R36S ("GO-Super Gamepad") não tem BTN_START/BTN_SELECT**: START = `BTN_TRIGGER_HAPPY2` (b13), SELECT = `BTN_TRIGGER_HAPPY1`
  (b12) no `gamecontrollerdb.txt` do PortMaster. Injetar `BTN_START` não faz nada, e um script de teste que roda o binário
  sem `source control.txt; get_controls` deixa o SDL com mapa interno sem START (UnMetal 07/12: START físico nunca virou
  botão no jogo). Injetor pronto: `<ports>/unmetal/dist/test/inject.py`; run-test com `get_controls` e `AGG_VOL`
  no mesmo diretório.
- Som "mudo" no teste: confira antes o volume (nossos run-test zeram o Master ao religar o ES) e se o renderizador gera
  amostras não nulas, antes de mexer no áudio. "Não nulo" não basta: meça o pico (UnMetal: `host-peak` em
  `src/nextos/native/audren_host.h`). R36S: `Playback` vai de 0 a 237 e 30% ainda soa quase mudo; o jogo aberto pelo ES
  herda o volume que o teste deixou.

## Medir
- `tools/handheld/handheld.py collect --pid <PID do jogo>`; leia `summary.json` primeiro.
- Logs do pmunity: linhas `[fps] ... rss N MB` no `log.txt` do port.
- Temperatura muda o resultado (RG52 throttle >75 °C): compare frio com frio, mesma cena.
