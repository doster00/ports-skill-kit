# Port oficial PortMaster via pmunity — o padrão dos ports do wild1walker

Fonte: zips oficiais `cuphead.zip` (versão 2026.11.01.2) e `hollowknight.zip` do PortMaster, só lidos em 15/12/2026.
Autor: **wild1walker** (pmunity, MIT). Use como molde e dê crédito; não copie dados de jogo.

## O que eles mostram que é aceito no PortMaster

- **Runtime da Unity no zip:** os APKs doadores (`donor/donor-<versão>-<mono|il2cpp>-<abi>.apk`) vão no pacote. São
  "jogos" de pong feitos com Unity Personal; a justificativa está em `licenses/LICENSE.unity-donor.txt` (Made-with-Unity,
  termos da Unity). O setup nunca baixa o player. O HK confere o player por sha256 (`PLAYER_SHA256` no `setup.env`).
- **Nada do jogo:** `gamedata/PUT_GAME_FILES_HERE.txt`; o setup monta o jogo no aparelho e apaga os instaladores
  (`keep_installers=0` no `setup.txt`).
- **Steam:** não há stub nem emulador. As lojas aparecem só no `port.json`/README, e o README avisa "Steam's
  achievements and cloud saves are not available". O Cuphead troca a checagem de DLC da Steam por patch de código
  (`--steam-dlc`), aplicado no setup.
- **Versões do jogo:** só as que o runtime aceita, com o motivo. O Cuphead aceita **só o macOS 1.3.4** ("Windows não
  funciona: shaders só Direct3D") e ensina `download_depot` pelo console da Steam. O HK aceita só a versão Linux (instalador da GOG ou pasta da Steam).
  Ou seja: exigir a versão Linux ou macOS é aceito.
- **Patch no jogo:** asmpatch/Cecil roda no setup (`ASMPATCH=...` no `setup.env`); nunca vai dll modificada.

## Estrutura do pacote

`<Port>.sh` + `<pasta>/` com `port.json` (porter, `store`, `availability: "paid"`, `arch: ["aarch64"]`, HK com
`min_glibc: "2.30"`), `gameinfo.xml`, `cover.jpg`, `screenshot.jpg`, **`<pasta>.md`** (Notes / Controls / Compile, com link
do código-fonte), `version.txt` (Cuphead), `licenses/` com um arquivo por componente, `setup/` (`pmu` estático aarch64,
`patchscript`, `setup.env`, `questions.lua`), `setup.txt` (respostas para PortMaster antigo), `port.env` (opções editáveis,
cada uma com `[ -n "${VAR+x}" ] || export`).

## Launcher (o que fazem)

- `control.txt` → `PORT_32BIT=Y` **antes** do `mod_${CFW_NAME}.txt` (muOS/ROCKNIX/Knulli acertam o som de 32 bits) → `get_controls`.
- **Duas rotas:** `ua_host` armhf (doador mono-armv7) e **`ua_host64`** (doador il2cpp-arm64 + Mono aarch64 em
  `setup/mono64/`) para firmware sem armhf. Uma vez montada, a rota fica fixa (`.setup_done`/`.setup_done64`, `gamedata/.setup*`).
  O HK exige armhf com glibc ≥ 2.35 para a rota 32. Por isso o `port.json` diz só `aarch64`, sem `reqs: armhf`.
- Setup pelo `utils/patcher.txt` do PortMaster (`PATCHER_FILE/GAME/TIME/QUESTIONS`), retomável passo a passo
  (`mark`), falha com `PATCH_FAIL_MSG:`; `pm_show_error`/`pm_message` em caso de erro.
- Mudanças no sistema só **temporárias e revertidas**: `/dev/vpu_service` aberto ao grupo video com `trap` que restaura;
  CPU em `performance` só durante o setup (`cpu.txt`: guarda e restaura, recua perto da temperatura crítica);
  inibe o modo ocioso do muOS via `/run/muos/idle_game_inhibit` próprio do muOS. Nada de zram, swap ou volume.
- `$GPTOKEYB`/`$GPTOKEYB2` só para a tecla de sair; o pad vai ao jogo como `UA_PAD_NAME="Xbox Wireless Controller"`.
  muOS no layout Retro: o HK troca A/B e X/Y de volta no `SDL_GAMECONTROLLERCONFIG`.
- dArkOS com kernel < 5.6 (RK3326): o som de 32 bits vai pelo `aplay` de 64 bits (`ANDROID_SLES_OUTPUT=pipe`), no Cuphead.
- Perguntas na 1.ª execução (`questions.lua`, que lê `DISPLAY_WIDTH/HEIGHT`): qualidade de textura, proporção (só onde
  a tela não é 16:9), letras dos botões; respostas em `aspect.txt`/`buttons.txt`, editáveis depois.
- `log.txt` por `tee` com cabeçalho (versão, CFW, aparelho, tela, rota). README diz em quais CFWs foi testado.

## Como aplicar aos nossos ports pmunity

Monster Sanctuary (15/12/2026): o zip já segue o modelo (doador, `pmu`, patcher, `licenses/`), mas faltam:
rota 64 bits (`ua_host64` + doador il2cpp-arm64 2018.4.30f1 + mono64; hoje recusa sistema sem armhf e o `port.json`
pede `reqs: armhf`), `store` e `availability: paid`, `cover.jpg`/`screenshot.jpg`, `monstersanctuary.md` no lugar do
README, `questions.lua` (proporção, botões), `PORT_32BIT` antes do mod, `min_glibc`, testes em mais CFWs, `pmu`/`ua_host`
de release rastreável e o `cp15fix.so` (Arch-R) com fonte e licença. Mesma lista vale para Moonlighter, Haiku, GK.
