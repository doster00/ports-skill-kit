# Testar no console por SSH sem atrapalhar

## Teste que se restaura sozinho (regra)

**Todo teste tem limite de tempo próprio e restaura o EmulationStation sozinho,
no próprio console, mesmo se o SSH ou o túnel caírem.** Nunca dependa do SSH
para trazer o menu de volta. Lance desacoplado (`systemd-run` com `timeout`),
com a restauração do ES garantida no console (launcher que relança o ES ao sair
ou unidade com `ExecStopPost` religando o ES). Verifique a restauração depois
de saída limpa **e** depois de timeout forçado. Arquivo vazio `keepes` na pasta
do port desliga o fechar/reabrir do ES. Detalhe e casos medidos:
`entries/teste-auto-restauracao.md`.

## Meça o gargalo antes de trocar configuração

Nomeie o gargalo com números (tempo por quadro e sua divisão, RAM, RSS, thread
que satura, temperatura) antes de mudar qualquer ajuste; uma variável por vez,
contra a última configuração estável. Lentidão que não muda com a resolução não
é custo de render. Ver `entries/teste-auto-restauracao.md`.

## Antes
- Pergunte se o console está livre (o usuário pode estar jogando). Nunca reinicie o ES sem avisar.
- Do Windows: `plink`/`pscp` (PuTTY) ou `paramiko` em Python; do WSL: `ssh`/`sshpass`. Scripts longos vão em arquivo `.sh`
  copiado para o aparelho e executado lá. O SFTP pode não enxergar `/roms`: use `cat > arquivo` pelo SSH.
- Copiar jogo grande: o usuário prefere tirar o cartão e copiar pelo PC (partição `EASYROMS`, pasta `ports/`).

## Rodar o jogo
- Pare o ES antes (`sudo systemctl stop emulationstation`), lance com `setsid nohup bash "<launcher>.sh" >/tmp/x.log 2>&1 </dev/null &`
  e tenha **limite de tempo** no script (mate o jogo sozinho). No fim: mate o jogo, `sudo systemctl start emulationstation`,
  `amixer -q sset Master 0` (ou `Playback`) e de novo alguns segundos depois.
- **Tela preta ao religar o ES** (RG43H, 09/12/2026): o journal do ES mostra `Could not queue pageflip: -16` sem parar. Causa: um jogo em modo legado de troca de quadros (drmModePageFlip, por exemplo o SDL3 com o atomic recusado) foi morto com `kill -9` enquanto havia uma troca pendente, e o ES subiu logo depois. Para corrigir, pare o ES, espere ~5 s e religue. Para evitar, encerre o jogo com `kill` (TERM), espere ele sair e só então religue o ES. Também evite `pkill -f <padrão>` quando o padrão aparece na própria linha de comando do SSH: o comando mata a própria sessão. Use `'[W]iiCompiled'` ou um script em arquivo.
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
- **Injeção cega abre outro jogo pelo ES.** Se o ES voltar durante o teste (um `systemctl start` atrasado do teste
  anterior), os toques de A injetados escolhem um port no menu: no Pipistrello (13/12/2026) isso abriu o Bo e matou o
  teste por OOM. O injetor deve ignorar toques com `emulationstatio` ativo
  (`<ports>/pipistrello/scripts/inject.py`). Navegação por tempo também desanda quando o jogo carrega mais
  devagar: prefira só "confirmar" no título e confira por captura onde chegou.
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

## Encerrar o teste sem estragar o zram (09/12/2026)

- Launchers do portgen ampliam o zram0 na sessão (`lowmem`/`DTR_ZRAM_MB`) e o devolvem no fim; o `swapoff` com ~600 MB em swap
  leva tempo. Matar o grupo do launcher (`kill -TERM -$LP` + KILL 4 s depois) interrompeu isso e deixou o R36S **sem swap**
  (Minishoot). Mande TERM só no PID do jogo (`reports/game.pid`), espere o launcher sair e confira `/proc/swaps` no fim.
  Roteiro pronto: `<ports>/minishoot/scripts/r36s-teste.sh`. O `zram-session.sh` do portgen agora tolera `stop` repetido.

## /tmp é RAM: limpe as pastas de teste (09/12/2026)

- No dArkOS o `/tmp` é tmpfs (~985 MB no RG43H). Dumps, capturas e smaps de testes deixados lá comem RAM e empurram o jogo para o swap/OOM. No Absolum, 716 MB de `/tmp/absolum-test.*` causaram OOM em toda rodada; limpo, o jogo rodou 330 s sem OOM.
- Ao fim de cada teste: traga o que importa e `rm -rf /tmp/<port>-test.*`. Antes de medir RAM: `df -h /tmp` e `free -m` (swap usado sem jogo rodando = suspeita).
- `swapoff`/`mkswap` ficam em `/sbin`: com `sudo -n` use o caminho completo.
