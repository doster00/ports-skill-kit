# Consoles

Fatos de hardware são estáveis; **IP, chave de host e firmware mudam** (o PC alterna entre as redes $CONSOLE_IP e $CONSOLE_IP).
Antes de usar um IP, confira com `ping`/SSH e, se a chave de host mudou, peça confirmação ao usuário.
Login padrão do dArkOS: usuário `ark` (senha padrão do sistema; não grave em arquivos). Python no aparelho: `python3`.

## Quais o usuário tem (atualizado em 29/11/2026)

| Console | Situação | Último IP visto |
|---|---|---|
| RG43H Pro (2 GB) | **tem**, principal para testes | $CONSOLE_IP (13/12 e 16/12, confirmado por SSH e modelo) / $CONSOLE_IP (12/12) / $CONSOLE_IP (30/11) / $CONSOLE_IP |
| RG43V Pro (~963 MB) | tem | $CONSOLE_IP / $CONSOLE_IP |
| R36S (~1 GB) | tem | $CONSOLE_IP / $CONSOLE_IP / $CONSOLE_IP |
| RG52 Mini (2 GB) | **vendido em 25/11** — não planeje testes nele | — |

## Hardware

| Console | SoC / CPU | GPU / driver | RAM | Tela | Notas |
|---|---|---|---|---|---|
| RG52 Mini | RK3562, 4× A53 2 GHz | Mali-G52, libmali g29p1 (aarch64), g13p0 (armhf); Vulkan 1.3 | 2 GB | painel DSI **retrato 720x1280**, lógico 1280x720 | SDL2 do sistema e Vulkan (layer DARKOS_rotate) giram; SDL3 estático não gira (`entries/rg52mini-sdl3-kmsdrm-rotation.md`) |
| RG43H Pro | RK3562 | Mali-G52; 1 GHz com `perfoc on` no nosso 1.13 | 2 GB (alguns 1 GB) | 1024x768 4:3, paisagem | dArkOS RG43H é build nosso (OTA no fork doster00); NPU ativa no 1.13. Unidade do doster00: Wi-Fi/BT **AIC8800D80** (SDIO c8a1:0182), não RK915. Arch-R 3.2.0 (imagem RG43V) roda com DTB próprio sem `invert-absx/absy` (`Claude-contexto/projetos/ArchR-RK3562/rg43h-dtb/`, 14/12/2026) |
| RG43V Pro | RK3562, placa v14 (Wi-Fi/BT AIC8800D80) | Mali-G52 | 963 MB | 1024x768 4:3 | analógico esquerdo invertido em relação ao H (`left-stick-invert` no DTB); bug de carga com cartão |
| R36S | RK3326, 4× A35 ~1,3 GHz (1368 MHz possível) | Mali-G31 (1 núcleo), libmali r13: Vulkan 1.0.108 **sem WSI** nem timestamps; malisx2 dá 1.1 + KHR_display (`entries/vulkan-mali-g31-driver.md`); GPU limitada a 400 MHz (até 600) | ~1 GB (895 MB) | 640x480 4:3 | se identifica como "RG351MP rotated", `ANALOG_STICKS=2`; kmsgrab não captura; aquece >80 °C e cai para 1008 MHz |

## Peculiaridades que já custaram horas

- Controle de volume: R36S `Playback`; RG43V/RG52 `Master` (às vezes `Playback`). Ao religar o ES deixe em 30% (pedido do usuário, 01/12/2026).
- Mapa do PortMaster no RG52 traz `guide:b8` e `back:b8` (Select duplicado): o gptokeyb2 não reconhece Select+Start → `entries/select-start-saida.md`.
- RG52/RG43 têm dois analógicos, mas o PortMaster dá `ANALOG_STICKS=0` no RG52.
- RG52, painel em pé: o `device_info.txt` do PortMaster troca W/H, então `DISPLAY_WIDTH x DISPLAY_HEIGHT` = 1280x720. A camada `VK_LAYER_DARKOS_rotate` também intercepta `VK_KHR_display` (`CreateDisplayPlaneSurface`, `GetDisplayProps`): um front Vulkan direto no painel deveria girar, mas no Absolum saiu deitado no RG52 (relato de 09/12/2026, causa não apurada): não dependa dela, ver `entries/rg52mini-sdl3-kmsdrm-rotation.md`. Leitura por DRM/dumb buffer não gira (verificado nas strings da camada, 09/12/2026, Absolum).
- O mapa SDL do RG43H pode ser posicional para A/B e seguir rótulos para X/Y. Com o direcional confirmado, decida a correção de cada par pelos códigos evdev. No Well Dweller, o resultado medido foi `swap-ab=0 swap-xy=1`.
- `rk3562-joystick` (evdev, RG43H): `BTN_EAST` 305 = botão da direita (A do Switch/Nintendo), `BTN_SOUTH` 304 = baixo, `BTN_NORTH` 307 = cima,
  `BTN_WEST` 308 = esquerda; L/R 310/311, L2/R2 312/313, Select 314, Start 315, direcional 544–547, analógicos eixos 0/1 e 3/4
  (confirmado no Animal Well, 01/12/2026). Não deduza a posição pela ordem do gamecontrollerdb.
- Driver `rk3562-joystick` reenvia o estado real logo após um evento injetado → injeção curta some; segure reenviando a cada 8 ms.
- Partição de ROMs é **exFAT**: sem symlink, sem `+x`, `rm -rf` pode deixar "Directory not empty", swap em arquivo de loop **travou o R36S**.
- RG52 suspendia com a tela apagada (SSH some); acordar a tela antes de concluir que caiu.
- glibc 2.41 (Debian 13) recusa `.so` com pilha executável: `GLIBC_TUNABLES=glibc.rtld.execstack=2`.

Perfil medido de uma unidade: `python3 tools/handheld/handheld.py probe` no aparelho → guarde em `<port>/devices/<console>/probe.json`.
