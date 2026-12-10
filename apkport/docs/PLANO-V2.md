# apkport v2: do APK ao port testado

Objetivo: `apkport auto <jogo.apk> --device <ssh>` lê o APK, escolhe o backend, gera o port, instala
no console, abre, lê o resultado, aplica as correções conhecidas e tenta de novo. No fim entrega um
relatório: "rodou com estes ajustes" ou "parou aqui, com este log, e isto é novo".

Não é um port automático garantido. É a tentativa e erro automatizada, com um catálogo de
correções que cresce a cada jogo.

## De onde vem cada peça

| Peça | Hoje | No v2 |
|---|---|---|
| Inventário do APK | apkport `analyze` + portgen `inspect` (bloqueios, assinaturas no dex, Burst, OBB) | um só, com as famílias de runtime do NextOS |
| Unity IL2CPP 2022+ | portgen, molde `unity6-gles3` (testado no RG52) | backend `portgen-unity` |
| Unity IL2CPP até 2021 | portgen, `dtr-loader` (experimental) | backend `portgen-unity`, depois do pmunity |
| Unity Mono / APK em geral | pmunity rota D (`pmunity apk`, armhf/arm64, Mono→IL2CPP) | backend `pmunity-apk` |
| GameMaker VM | portgen, molde `gamemaker` (gmloader-next) | backend `portgen-gamemaker` |
| Godot, LÖVE | apkport, runtimes do PortMaster | sem mudança |
| Launcher, ini, sonda, `gamedata/`, validate, pack | apkport | sem mudança, com a identidade do APK por conteúdo |
| Diagnóstico de log | apkport `doctor` | vira catálogo `data/fixes.json` |
| Ciclo no aparelho | não existe | `deploy`, `run`, `auto` |

## Rotas e backends, em ordem de tentativa

| Inventário | 1ª tentativa | depois |
|---|---|---|
| Unity IL2CPP ≥ 2022, arm64 | portgen `unity6-gles3` | pmunity apk arm64 |
| Unity IL2CPP ≤ 2021, arm64 | pmunity apk arm64 | portgen `dtr-loader` |
| Unity Mono (armeabi-v7a) | pmunity apk armhf (precisa de userland armhf) | pmunity `--il2cpp` (arm64) |
| GameMaker VM | portgen gamemaker | — |
| GameMaker YYC | bloqueado (sem bytecode) | — |
| Godot / LÖVE | runtime do PortMaster | — |
| Mono Android (Xamarin/MonoGame), Ren'Py, Haxe/Lime, Cocos2d-x, nativo | sem backend automático: o relatório diz que precisa de loader próprio e aponta referência (port NextOS do mesmo jogo ou da mesma engine, se houver) | — |
| libGDX, Flutter, HTML5, só Java | sem rota | — |

## O ciclo no aparelho (`auto`)

1. `deploy`: copia o port para `ports/` e o APK para `gamedata/` por SSH. Não grava nada fora da pasta
   do port.
2. `run`: abre pelo launcher com tempo limite, e enquanto roda colhe `log.txt`, memória, se o processo
   segue vivo e uma captura de tela.
3. Classifica a tentativa em níveis:
   - `nao-abriu`: o processo morreu antes de criar a janela.
   - `sem-imagem`: o processo está vivo, mas a captura sai preta.
   - `imagem`: a captura mostra algo.
   - `menu` e `jogavel`: só você confirma.

   Processo vivo ou áudio tocando não conta como imagem.
4. `doctor` procura no log as assinaturas de `fixes.json`. Se uma bater, aplica o ajuste e volta ao
   passo 2. Se nenhuma bater, passa ao próximo backend. Se não houver próximo, para e relata.
5. Cada tentativa fica registrada em `PORT_PLAN.json` (backend, ajustes, nível, trecho do log).

## Catálogos

- `data/fixes.json`: assinatura → ajuste, com o port que provou a correção. A semente sai dos ports já
  feitos: `--noop` em serviço do Google Play que lança exceção a cada quadro, `bool-safe`,
  `lowmem` + zram, `swap-ab`, Mali do firmware, rotação, libs do sistema, `getBytes` do PlayerPrefs...
- `data/references.json`: jogos já portados (os nossos, os do NextOS e os do pmunity `games.md`), com
  engine, versão e ajustes. Serve para "a mesma versão do Unity já rodou com X".

## O que aprendemos com o NextOS

- Identificar o APK pelo conteúdo (pacote, versão, hash das libs principais), não pelo nome do
  arquivo.
- Separar níveis de evidência: compilou, abriu, imagem, menu, jogável. Só declarar o que foi visto.
- Decidir pelo que foi medido no aparelho (SoC, GLES, armhf, RAM), não pelo nome do modelo.
- Auditar todo ELF do pacote (glibc ≤ 2.30, `PT_INTERP`, ABI) antes de entregar. O apkport já faz isso.
- Universal quer dizer uma arquitetura comum. O que é específico de um jogo continua no adaptador
  daquele jogo, e é desligado por padrão.

## Fases

1. **Fusão**: inventário único e backends `portgen-unity` e `portgen-gamemaker` dentro do apkport.
   O portgen continua funcionando sozinho até o v2 estar testado.
2. **Ciclo SSH**: `deploy`, `run` e os níveis.
3. **Catálogos**: `fixes.json` e `references.json`, e o `doctor` aplicando correções.
4. **pmunity**: backend `pmunity-apk` (rota D), chamando o pmunity do usuário.
5. **Teste real** com um jogo já portado à mão, para comparar com o resultado conhecido.

## Limites

- Nada de jogo vai para o git ou para o zip (APK, OBB, `libil2cpp.so`, `game.droid`...).
- PairIP e licença do Google Play aparecem como aviso. A ferramenta não os usa como parada automática
  (a regra antiga de parar o port foi revogada em 10/12/2026); o sinal é registrado e o caminho técnico
  é avaliado pelos méritos dele.
- Correções específicas de um jogo (patch de assembly, Cecil, shader) não viram regra automática.
  Elas entram em `references.json` como referência para um humano.
