# apkport: instruções para agentes de IA

Você está portando um jogo Android (APK) para um console portátil Linux ARM (RK3326, RK3562, RK3566;
dArkOS, ArkOS, ROCKNIX, muOS e outros com PortMaster). `apkport` é a porta de entrada: ele inventaria o
APK, escolhe a rota, gera o port no layout do PortMaster, valida e diagnostica logs. Ele **não** é um
loader: quem roda o jogo é o backend da rota (tabela abaixo).

Todo comando aceita `--json` e devolve um único objeto em stdout. Erro: `{"error": "...", "type": "..."}`
e código de saída diferente de 0. Só precisa de Python 3.8+ (sem dependências).

## Fluxo automático (v2)

O apkport chama os geradores que já existem (portgen, pmunity) como backends, instala no console por
SSH, abre, captura a tela e aplica as correções de `data/fixes.json`. Plano e limites em
[docs/PLANO-V2.md](docs/PLANO-V2.md). Rode no Linux/WSL: precisa de `ssh`, `scp` e, com senha, `sshpass`.

```sh
python -m apkport backends <jogo.apk> --tool portgen=<pasta> --tool pmunity=<pasta>   # quem gera, em ordem
python -m apkport probe --device-ssh ark@<ip> --password ark                      # o que o console tem
python -m apkport auto <jogo.apk> --out work/<jogo> --device-ssh ark@<ip> --password ark \
       --tool portgen=<pasta> --title "Nome" --name <slug> --json                   # o ciclo inteiro
python -m apkport generate <jogo.apk> --out work/<jogo> --backend portgen-unity --set zram=900   # uma geração
python -m apkport try work/<jogo> --device-ssh ark@<ip> --password ark            # instala e abre a última
```

- `auto` para no nível `imagem`. **Abra os PNGs de `evidencias/`**: a imagem pode ser a tela de preparo do
  APK, não o jogo. Menu e gameplay só o usuário confirma; sem isso, diga "abre e desenha", não "funciona".
- `sem-imagem` e `nao-abriu` com o processo vivo ou o áudio tocando não provam vídeo.
- As `suggestions` são decisões humanas (neutralizar método, `bool_safe`, patch do jogo): mostre ao usuário,
  não aplique sozinho.
- `deploy` recusa uma pasta do console que o apkport não criou (marca `.apkport`). Não use `--force`
  sem o usuário confirmar que a pasta pode ser apagada.
- Teste sem aparelho: `--device-ssh local` com `APKPORT_PORTS_DIR=/tmp/fake-ports`.
- Correção nova provada num jogo: acrescente a `data/fixes.json` com `source`, e `auto: true` só se for
  segura e reversível.

## Fluxo manual

```sh
python -m apkport analyze <jogo.apk|.xapk|pasta> --json        # 1. inventário (somente leitura)
python -m apkport plan    <jogo.apk> --device rk3562 --json    # 2. rota, passos, bloqueios, ajustes
python -m apkport scaffold <jogo.apk> --out work/ --name <portname> --title "Nome" \
       --device rk3562 --runtime-dir <binários do backend> --json   # 3. gera work/<portname>/
python -m apkport config  work/<portname> render.scale=0.75 quality.level=low --json   # 4. ajustes
python -m apkport validate work/<portname> --json              # 5. regras do PortMaster + ELF + scripts
python -m apkport pack     work/<portname> --json              # 6. work/<portname>.zip (sem o jogo)
python -m apkport doctor   log.txt --symptom sem-som --json    # 7. depois do teste no aparelho
```

Leia `status` do `plan` antes de continuar:

| status | o que fazer |
|---|---|
| `ready` | siga `steps` na ordem |
| `needs-work` | rota `so_loader`: há código C a escrever; siga `steps` e `main_lib.imports_android` do `analyze` |
| `blocked` | **pare** e mostre `blockers` e `alternatives` ao usuário. Não use `--force` para contornar |

## Rotas

| engine detectada | rota | backend (não incluso) | esforço |
|---|---|---|---|
| Unity (IL2CPP ou Mono) | `unity` | portmaster-unity: `ua_host64` / `ua_host` | baixo |
| GameMaker (VM ou YYC) | `gamemaker` | gmloader-next: `gmloadernext.aarch64` + `lib/` | baixo |
| Godot 2/3/4 | `godot` | runtime `frt_*` do PortMaster | baixo |
| LÖVE | `love` | runtime `love_11.5` do PortMaster | baixo |
| NativeActivity, SDL, Cocos2d-x, Unreal, Defold, Solar2D, JNI | `so_loader` | loader próprio (base NextOS: so_util + shims) | alto |
| libGDX, Flutter, HTML5, RPG Maker MV, AIR, Xamarin, Ren'Py, só Java | `unsupported` | nenhum | — |

`python -m apkport routes --json` traz, por rota, os comandos exatos do backend e o que cada ajuste faz.

## Ajustes de resolução e qualidade

Ficam em `<portname>/<portname>/conf/apkport.ini`; o jogador edita no cartão, você usa `apkport config`.
O launcher lê o arquivo a cada abertura e exporta `APKPORT_*`; cada rota traduz para o backend.

| chave | valores | unity | godot | so_loader | gamemaker / love |
|---|---|---|---|---|---|
| `render.width/height` | `auto`, pixels | `UA_RENDER_SIZE` | `--resolution` | `APKPORT_RENDER_W/H` | sem efeito |
| `render.scale` | 0.25 a 1.0 | idem | idem | `APKPORT_RENDER_SCALE` | sem efeito |
| `render.aspect` | `auto`, `16:9` | `UA_ASPECT` | — | adapter | sem efeito |
| `render.fps` | `auto`, número | `UA_FRAME_RATE` | — | `APKPORT_FPS` | sem efeito |
| `quality.level` | `auto`, `low`, `medium`, `high` | `UA_QUALITY` (tetos de MSAA, luzes, sombras) | — | `APKPORT_QUALITY` | sem efeito |
| `quality.texture_scale` | 1, 2, 4 | sem efeito | — | hook de `glTexImage2D` (`apkport_cfg.h`) | sem efeito |
| `display.mali` | `firmware`, `bundled` | todas as rotas | | | |
| `display.rotate` | `auto`, 0, 90, 270 | todas as rotas | | | |
| `display.system_libs` | `auto`, 0, 1 | todas as rotas | | | |

Não prometa ao usuário um ajuste marcado "sem efeito" na rota do jogo.

## Regras

1. **Nunca distribua arquivos do jogo.** APK, OBB, `libil2cpp.so`, `libunity.so`, `libyoyo.so`,
   `global-metadata.dat`, `game.droid`, `.pck`, `game.love` só entram pelo `gamedata/` do jogador.
   `validate` acusa e `pack` deixa de fora.
2. **Use só o APK que o usuário forneceu.** Não baixe APKs. `pairip`/LVL aparecem como aviso no
   `analyze`: o lado Java não roda no port; a responsabilidade pelo uso do APK é de quem o fornece.
   A regra antiga de parar o port numa verificação de licença foi revogada pelo dono do kit em
   10/12/2026 — o sinal é registrado e o caminho técnico é avaliado pelos méritos dele. A regra
   primária é fazer todo o esforço possível para o jogo rodar.
3. **Perfis de console são padrões, não medidas.** O que vale é a linha `[apkport]` do `log.txt` no
   aparelho (SoC, painel físico e lógico, Mali achado, armhf, RAM, glibc). Peça esse log ao usuário.
4. **Não invente sucesso.** Processo vivo ou áudio tocando não prova vídeo. Sem log do aparelho, diga
   "não testado". Import desconhecido vira stub com log, nunca retorno de sucesso inventado.
5. **Links simbólicos só em `/tmp`.** O cartão é exFAT. Binários perdem `+x`: o launcher faz `chmod`.
6. **glibc ≤ 2.30** para binários que você compilar (ArkOS). `validate` avisa.
7. **Ordem de depuração de um loader:** relocações → construtores → `JNI_OnLoad` → criação →
   primeiro frame → áudio → controle → saves. Resolva uma fase por vez, com o log de cada tentativa.

## Correções já conhecidas (use antes de investigar)

| sintoma | correção |
|---|---|
| Port de terceiros abre e cai em EGL, ou tela preta, em RK3562 | `display.mali = firmware`: troca o `libMali.so` embutido pelo do firmware (ex.: `libmali-bifrost-g52-g29p1.so`) |
| Imagem deitada no RG52 Mini (painel 720x1280) | `display.rotate = auto` + `display.system_libs = 1`: glibc/SDL2/ALSA do sistema |
| GameMaker cai ao processar o chunk `EXTN` | `"disable_extensions": true` no `gmloader.json` (padrão gerado) |
| GameMaker YYC (`gamemaker.yyc = true`) | pular dump de texturas e patches de bytecode; não editar com UndertaleModTool |
| Unity Mono (só armeabi-v7a) em firmware sem armhf | `pmunity apk --target arm64 --il2cpp` |
| Sem som | `display.system_libs = 1`; `SDL_AUDIODRIVER=alsa` em `port.env` |

`doctor` reconhece essas e outras assinaturas no log. Sintomas visuais que não aparecem em log entram
por `--symptom`: `tela-deitada`, `tela-preta`, `sem-som`, `sem-controle`, `ui-desalinhada`, `lento`.

## O que o `scaffold` gera

```
<portname>/
  Nome do Jogo.sh            launcher (sonda o console, lê o ini, instala na 1ª vez, chama o backend)
  port.json  README.md  gameinfo.xml         metadados do PortMaster (falta screenshot.png)
  PORT_PLAN.json             plano + análise + lista `todo` (não vai no zip): seu estado de trabalho
  runtime-src/apkport_cfg.h  só so_loader: lê APKPORT_* e reduz texturas
  <portname>/
    conf/apkport.ini         ajustes
    tools/apkport-env.sh     sonda + config (`bash tools/apkport-env.sh --json` no aparelho)
    tools/setup-from-apk.sh  instalação a partir do APK do jogador; `tools/post-setup.sh` é seu, opcional
    gamedata/                o jogador põe o APK aqui
    runtime/                 binários do backend (você fornece)
    libs/                    bibliotecas extras do port
    licenses/                licença de cada binário distribuído
```

Depois do `scaffold`, percorra `todo` do JSON de saída até esvaziar, rode `validate`, e só então `pack`.

## Onde obter os backends

- portmaster-unity: https://github.com/wild1walker/portmaster-unity (`runtime/build.sh`, `ARCH=arm64`).
  Qual gerador de Unity: siga o `plan`. APK só `armeabi-v7a` (Mono ou IL2CPP) → pmunity (`ua_host` armv7, tag
  `last-armhf`); IL2CPP com `arm64-v8a` → portgen (`unity6-gles3` ≥2022, `dtr-loader` ≤2021), pmunity como reserva.
  Passe sempre o `.xapk`/`.apks` inteiro: o APK base sozinho não traz as `.so`.
  Para gerar pelo pmunity use `pmunity port new <nome> --data <apk>` e o `apkport` para
  análise, validação e diagnóstico; ou copie `ua_host64` para `runtime/` e use o launcher do `apkport`.
- gmloader-next: https://github.com/JohnnyonFlame/gmloader-next
- Base de loaders `.so` (NextOS): https://github.com/OlhaGatito/AI-Port-Arm e https://github.com/NextOs-Ports
- Runtimes Godot/LÖVE: baixados pelo próprio PortMaster no aparelho.

Leia a licença de cada um antes de redistribuir binários.
