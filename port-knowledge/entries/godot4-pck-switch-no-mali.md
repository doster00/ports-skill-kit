# Jogo Godot 4 (inclusive o pck da versão de Switch) no runtime do PortMaster em Mali (GLES3)

- Escopo: Primal Planet 1.0.1 (Switch), Godot 4.4.1, RG43H Pro (RK3562, Mali-G52 libmali g29p1, 2 GB), dArkOS, 09/12/2026.
  Projeto: `<ports>/primalplanet` (STATUS.md, `experiments/2026-12-09-triagem-e-godot.md`).

## Triagem: Switch com RomFS = `project.pck` → não é rota NVN
- Depois de extrair (NSZ → `tools/switch/nsz2nsp.py` → `nx_extract` com o `prod.keys` do usuário), olhe o RomFS antes do ExeFS: se for só um `.pck` com
  magia `GDPC`, o jogo é Godot e o código da Switch não interessa. O cabeçalho dá a versão exata (formato 2 = Godot 4: `major, minor, patch` nos
  uint32 de 8..19; `flags` bit 0 = diretório cifrado). Godot 3 = formato 1.
- Confira no pck: arquivos cifrados (flag 1 por arquivo), `.gdextension`/`.so` (extensão nativa = só se houver build Linux), `.NET`/C# (precisa do runtime `.mono`).
  Leitor mínimo: `<ports>/primalplanet/scripts/pck.py` (`list`, `cat`); identificadores e strings de `.gdc` 4.3+ (tokens zstd):
  `scripts/gdc_ids.py`. Configuração do projeto: `project.binary` (ECFG) — script inline no experimento.
- Vale para qualquer Godot de Switch/PC/Android: o mesmo pck roda no `godot_<versão>.squashfs` do PortMaster (o PortMaster no dArkOS já traz
  4.2.2…4.7.1 em `/roms/tools/PortMaster/libs`). Use a versão **exata** do pck.

## Como rodar (GLES3, sem Vulkan)
```
westonwrap.sh headless noop kiosk crusty_x11egl \
  godot441.aarch64 --main-pack <pck> --display-driver x11 --rendering-driver opengl3_es --audio-driver ALSA --resolution 1024x768 -f
```
- Renderer `mobile` do projeto cai sozinho para o de compatibilidade com `--rendering-driver opengl3_es`. Precisa de root (seatd/Weston): `GODOT_SILENCE_ROOT_WARNING=1`,
  `XDG_DATA_HOME=<pasta do port>/conf` para os saves não irem para `/root`. `SDL_GAMECONTROLLERCONFIG="$sdl_controllerconfig"` (o Godot lê a variável).
- Captura: `kmsgrab` funciona (o crusty apresenta direto no KMS). FPS: `--print-fps` + `stdbuf -oL` (sem isso a saída se perde ao matar o processo).
- Processo aparece como `godot441.aarch6` (comm de 15 caracteres): use esse nome no `pgrep -x` e no `exitwatch.py`.

## Armadilha: texturas só-S3TC → carregamento infinito
- Sintoma: tela "Loading…" eterna (a 60 FPS), log com `No loader found for resource:  (expected type: CompressedTexture2D)` seguido da cena/fase.
- Causa: `.import` exportado só com `path.s3tc=` (`imported_formats: ["s3tc_bptc"]`). O Godot usa `path.<feature>` só se `OS.has_feature(feature)`; no Mali
  `s3tc` é falso → nenhum caminho. (A Switch tem S3TC; o export de Switch/PC pode ter só s3tc.)
- Correção sem reexportar: reescrever no próprio pck `path.s3tc=` → `path=` com o mesmo tamanho; o GLES3 do Godot descomprime BC na CPU quando a GPU não tem.
  Script pronto com backup/reversão: `<ports>/primalplanet/port/primalplanet/pckfix.py <pck> [--check|--revert]` (o MD5 do diretório não é conferido ao carregar).
- Contar antes: `<ports>/primalplanet/scripts/pck_imports.py <pck>` (Primal Planet: 165 de 2.849).

## Desempenho: `override.cfg` ao lado do pck
- O Godot lê `override.cfg` da pasta do `--main-pack`. Pixel art com `stretch/mode=canvas_items` desenha na resolução da janela; com
  `[display] window/stretch/mode="viewport"` desenha na base (320x180) e amplia. Primal Planet na 1.ª fase: ~18 → ~28 FPS, imagem igual (escala inteira).
- Depois disso o limite foi a thread principal (~85% de um A53, GPU 15% a 300 MHz). Ver o STATUS do port para `perfmax`.
- RAM: este jogo pré-carrega 62 personagens (~45 s a 1–2 FPS, RSS 1,45 GB) → no 2 GB o lançador fecha o ES ([launcher-fecha-es](launcher-fecha-es.md)).
