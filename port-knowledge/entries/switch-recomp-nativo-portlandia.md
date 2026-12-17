# Switch nativo da NextOS (adaptador PORTLANDIA, caso 20XX): loader por traps + EGL/GL ou NVN → GLES

Família de Switch em console Linux ARM usada pela NextOS (Terminator 2D, Momodora, Mega Man, Animal Well em andamento, 20XX).
**Não é recompilação**: um ELF AArch64 (`loader.c` + `entry.S`) mapeia os NSO originais nos endereços do Switch, deixa o `rtld` do jogo relocar,
troca `svc`/`mrs tpidrro_el0`/`cntvct` por `brk` tratado em `SIGTRAP` (HLE do Horizon e dos serviços IPC) e liga o vídeo ao GLES do firmware
(SDL2/EGL ou fbdev). Fontes publicadas em GPL3 dentro do pacote (`20xx/source/adapter-sources.zip`); cópia guardada em `terceiros/nextos-20xx`.

- Escopo: leitura das fontes em 02/12/2026 (`20XX.zip` de Downloads, título `0100749009844000` base v0). Nada rodou por nós.
  Autor: `testing`, "cierres al entrar en partida"; alvo R36S/R36Max (RK3326). RG43H não é alvo.
- **Limite:** o zip traz `prod.keys`, `title.keys` e o NSP. Não reutilizar nem redistribuir; extrair só código e scripts.
- Estudo completo, lista das 272 funções NVN tratadas e comparação com o nosso host: `<ports>/animal-well/docs/NEXTOS-FONTES-20XX.md`.

## Dois tipos de jogo de Switch, dois custos

| O jogo desenha com | Como reconhecer | O que o adaptador faz | Custo |
|---|---|---|---|
| **OpenGL/EGL da NVIDIA** embutido (20XX) | `subsdk*` com `opengl.nss`, `eglGetProcAddress`, `glDrawElements` | trampolim `ldr x16,#8; br x16` nas entradas EGL/GL exportadas (42 no 20XX, conferidas por opcode e SHA-256 do módulo) + tabela em `eglGetProcAddress`; traduz GL desktop → GLES (DSA, BC na CPU, BGRA, `#version 120` → ESSL 1.00) | baixo: sem tradução de shader binário |
| **NVN** (T2, Momodora, Animal Well) | `nvnBootstrapLoader`, `nvnDeviceGetProcAddress` | veneers por função; builders vão para o SDK original; comandos gravados e repetidos em GLES2 na submissão; shaders Maxwell casados por SHA-256 com GLSL ES pré-traduzido no PC | alto: catálogo de shaders por jogo |

## Receita de desempenho para GPU fraca (RK3326)

- 20XX: render interno 640x360, `XX_FBO_RGB565`, `XX_FRAG_MEDIUMP`, `XX_NO_DISCARD`, `XX_INVALIDATE_FB`, `XX_VATTR_CACHE`, `XX_UNIFORM_CACHE`,
  `XX_TEXTURE_WORKER`, `XX_DISABLE_BLOOM` (remendo de 2 instruções no jogo); GPU max 520 MHz só na sessão (`compat/r36s-gpu-session.sh`).
- Runtime NVN (Animal Well, medido por eles numa Mali-450): passes **só de clear** adiados até a textura ser lida (31 por quadro = 25 ms);
  iterações Jacobi do fluido e do bloom cortáveis; efeitos em meia taxa; apresentação por cópia no fbdev quando o `eglSwapBuffers` espera vsync.
  Ideias aplicáveis a qualquer replay de NVN com muitos passes pequenos, inclusive em Vulkan.

## Padrões de lançador úteis no dArkOS

- `flock` em `reports/session.lock` contra instância dupla; governadores de CPU, GPU (`ff400000.gpu`) e DMC em `performance` só se disponíveis,
  restaurados no `trap`.
- Preparador no console: Python standalone 3.12 + wheels `cryptography`/`lz4` aarch64 com `ld-linux` próprio (`--library-path`); confere hash de
  cada módulo; blocos de 8 MiB retomáveis; barra de progresso em C lendo arquivo de estado; SELECT+START cancela.
- `native-graphics.sh`: no RK3326 sem X/Wayland, aponta `libEGL`/`libGLESv2`/`libgbm` para a `libMali.so` aarch64 instalada via links em `/tmp`.
- `romfs-prefetch.txt`: lista de trechos do RomFS para pré-carregar.

## Para nossos ports Switch

- Animal Well: ver a proposta na seção 8 do estudo (passes só de clear primeiro).
- Reaproveitar código copia a GPL3 para o nosso binário; ideias, não.

Relacionadas: [switch-nso-nativo](switch-nso-nativo.md), [mali-nulldescriptor-texturesize](mali-nulldescriptor-texturesize.md).
