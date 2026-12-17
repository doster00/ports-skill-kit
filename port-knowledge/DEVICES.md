# Handhelds

Hardware facts are stable; **IP, host key and firmware change** (the PC may switch between networks).
Before using an IP, check it with `ping`/SSH and, if the host key changed, ask the user to confirm.
Default dArkOS login: user `ark` (the system's default password; do not write it to files, and change it on your own device). Python on the device: `python3`.

## Which ones the owner has (updated 2026-11-29)

Record the devices you own and their current addresses in your own notes (not in this shared file). Example layout:

| Console | Status |
|---|---|
| RG43H Pro (2 GB) | main device for testing |
| RG43V Pro (~963 MB) | available |
| R36S (~1 GB) | available |
| RG52 Mini (2 GB) | sold on 2026-11-25; do not plan tests on it |

## Hardware

| Console | SoC / CPU | GPU / driver | RAM | Screen | Notes |
|---|---|---|---|---|---|
| RG52 Mini | RK3562, 4× A53 2 GHz | Mali-G52, libmali g29p1 (aarch64), g13p0 (armhf); Vulkan 1.3 | 2 GB | **portrait** DSI panel 720x1280, logical 1280x720 | system SDL2 and Vulkan (layer DARKOS_rotate) rotate; static SDL3 does not (`entries/rg52mini-sdl3-kmsdrm-rotation.md`) |
| RG43H Pro | RK3562 | Mali-G52; 1 GHz with `perfoc on` in our 1.13 | 2 GB (some 1 GB) | 1024x768 4:3, landscape | the RG43H dArkOS is our own build (OTA in the doster00 fork); NPU active in 1.13. Owner's unit: Wi-Fi/BT **AIC8800D80** (SDIO c8a1:0182), not RK915. Arch-R 3.2.0 (RG43V image) runs with its own DTB without `invert-absx/absy` (`Claude-contexto/projetos/ArchR-RK3562/rg43h-dtb/`, 2026-12-14) |
| RG43V Pro | RK3562, v14 board (Wi-Fi/BT AIC8800D80) | Mali-G52 | 963 MB | 1024x768 4:3 | left analog stick inverted relative to the H (`left-stick-invert` in the DTB); charging bug with a card inserted |
| R36S | RK3326, 4× A35 ~1.3 GHz (1368 MHz possible) | Mali-G31 (1 core), libmali r13: Vulkan 1.0.108 **without WSI** or timestamps; malisx2 gives 1.1 + KHR_display (`entries/vulkan-mali-g31-driver.md`); GPU limited to 400 MHz (up to 600) | ~1 GB (895 MB) | 640x480 4:3 | identifies itself as "RG351MP rotated", `ANALOG_STICKS=2`; kmsgrab cannot capture it; heats up >80 °C and drops to 1008 MHz |

## Quirks that already cost hours

- Volume control: R36S `Playback`; RG43V/RG52 `Master` (sometimes `Playback`). When restarting ES, leave it at 30% (user request, 2026-12-01).
- The PortMaster map on the RG52 has `guide:b8` and `back:b8` (duplicated Select): gptokeyb2 does not recognize Select+Start → `entries/select-start-exit.md`.
- RG52/RG43 have two analog sticks, but PortMaster reports `ANALOG_STICKS=0` on the RG52.
- RG52, upright panel: PortMaster's `device_info.txt` swaps W/H, so `DISPLAY_WIDTH x DISPLAY_HEIGHT` = 1280x720. The `VK_LAYER_DARKOS_rotate` layer also intercepts `VK_KHR_display` (`CreateDisplayPlaneSurface`, `GetDisplayProps`): a Vulkan front end going straight to the panel should rotate, but in Absolum it came out sideways on the RG52 (report of 2026-12-09, cause not determined): do not depend on it, see `entries/rg52mini-sdl3-kmsdrm-rotation.md`. Reading via DRM/dumb buffer does not rotate (verified in the layer's strings, 2026-12-09, Absolum).
- The RG43H SDL map may be positional for A/B and follow labels for X/Y. Once the d-pad is confirmed, decide the fix for each pair from the evdev codes. In Well Dweller the measured result was `swap-ab=0 swap-xy=1`.
- `rk3562-joystick` (evdev, RG43H): `BTN_EAST` 305 = right button (Switch/Nintendo A), `BTN_SOUTH` 304 = bottom, `BTN_NORTH` 307 = top,
  `BTN_WEST` 308 = left; L/R 310/311, L2/R2 312/313, Select 314, Start 315, d-pad 544–547, analog axes 0/1 and 3/4
  (confirmed in Animal Well, 2026-12-01). Do not infer the position from the gamecontrollerdb order.
- The `rk3562-joystick` driver re-sends the real state right after an injected event → a short injection vanishes; hold it, re-sending every 8 ms.
- The ROM partition is **exFAT**: no symlinks, no `+x`, `rm -rf` can leave "Directory not empty", and swap on a loop file **froze the R36S**.
- The RG52 suspended with the screen off (SSH disappears); wake the screen before concluding it crashed.
- glibc 2.41 (Debian 13) refuses a `.so` with an executable stack: `GLIBC_TUNABLES=glibc.rtld.execstack=2`.

Measured profile of one unit: `python3 tools/handheld/handheld.py probe` on the device → save it to `<port>/devices/<console>/probe.json`.
