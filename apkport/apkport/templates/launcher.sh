#!/bin/bash
# PORTMASTER: @@PORTNAME@@.zip, @@SCRIPT@@
# Gerado por apkport (rota: @@ROUTE@@). Ajustes do jogador: ports/@@PORTNAME@@/conf/apkport.ini

XDG_DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}

if [ -d "/opt/system/Tools/PortMaster/" ]; then
  controlfolder="/opt/system/Tools/PortMaster"
elif [ -d "/opt/tools/PortMaster/" ]; then
  controlfolder="/opt/tools/PortMaster"
elif [ -d "$XDG_DATA_HOME/PortMaster/" ]; then
  controlfolder="$XDG_DATA_HOME/PortMaster"
else
  controlfolder="/roms/ports/PortMaster"
fi

source $controlfolder/control.txt
[ -f "${controlfolder}/mod_${CFW_NAME}.txt" ] && source "${controlfolder}/mod_${CFW_NAME}.txt"
get_controls

GAMEDIR="/$directory/ports/@@PORTNAME@@"
ROUTE="@@ROUTE@@"
TITLE="@@TITLE@@"
cd "$GAMEDIR" || exit 1

mv -f "$GAMEDIR/log.txt" "$GAMEDIR/log.prev.txt" 2>/dev/null
> "$GAMEDIR/log.txt" && exec > >(tee "$GAMEDIR/log.txt") 2>&1

mkdir -p "$GAMEDIR/conf" "$GAMEDIR/saves"
export XDG_CONFIG_HOME="$GAMEDIR/conf"
export XDG_DATA_HOME="$GAMEDIR/saves"
export SDL_GAMECONTROLLERCONFIG="${SDL_GAMECONTROLLERCONFIG:-$sdl_controllerconfig}"
export GAMEDIR DEVICE_ARCH controlfolder ESUDO

# ---- console (SoC, painel, Mali, armhf) + conf/apkport.ini -> variaveis APKPORT_*
export APKPORT_INI="$GAMEDIR/conf/apkport.ini"
source "$GAMEDIR/tools/apkport-env.sh"
apkport_probe
apkport_load_config
apkport_libs
echo "[apkport] $TITLE | rota=$ROUTE | $CFW_NAME em $DEVICE_NAME | soc=$APKPORT_SOC painel=${APKPORT_PANEL_W}x${APKPORT_PANEL_H} fisico=$APKPORT_PHYS rot=$APKPORT_ROTATED | render=${APKPORT_RENDER_W}x${APKPORT_RENDER_H} escala=$APKPORT_RENDER_SCALE fps=$APKPORT_FPS | qualidade=$APKPORT_QUALITY tex=1/$APKPORT_TEXTURE_SCALE | mali=${APKPORT_MALI:-nenhum} armhf=$APKPORT_ARMHF ram=${APKPORT_RAM_MB}MB glibc=$APKPORT_GLIBC"

# ---- primeira execucao: instalar a partir da copia do jogador (gamedata/)
if [ ! -f "$GAMEDIR/.installed" ]; then
  $ESUDO chmod +x "$GAMEDIR/tools/setup-from-apk.sh"
  if [ -f "$controlfolder/utils/patcher.txt" ]; then
    export PATCHER_FILE="$GAMEDIR/tools/setup-from-apk.sh"
    export PATCHER_GAME="$TITLE"
    export PATCHER_TIME="alguns minutos, uma vez"
    source "$controlfolder/utils/patcher.txt"
  else
    bash "$GAMEDIR/tools/setup-from-apk.sh"
  fi
  if [ ! -f "$GAMEDIR/.installed" ]; then
    pm_message "$TITLE ainda nao foi instalado: coloque o seu APK em ports/@@PORTNAME@@/gamedata e abra de novo (veja patchlog.txt)."
    sleep 8
    pm_finish
    exit 1
  fi
fi

run_game() {
  case "$ROUTE" in
    unity)
      ABI=$(sed -n 's/^ *"abi": *"\([^"]*\)".*/\1/p' "$GAMEDIR/android_package.json" 2>/dev/null | head -1)
      if [ "$ABI" = "arm64-v8a" ]; then UA_HOST=ua_host64; else UA_HOST=ua_host; fi
      if [ "$UA_HOST" = ua_host ] && [ "$APKPORT_ARMHF" != 1 ]; then
        pm_message "$TITLE foi instalado com o player 32 bits e este sistema nao tem userland armhf."; sleep 8; return 1
      fi
      [ -x "$GAMEDIR/runtime/$UA_HOST" ] || $ESUDO chmod +x "$GAMEDIR/runtime/$UA_HOST"
      if [ "${APKPORT_RENDER_W}x${APKPORT_RENDER_H}" != "${APKPORT_PANEL_W}x${APKPORT_PANEL_H}" ]; then
        export UA_RENDER_SIZE="${APKPORT_RENDER_W}x${APKPORT_RENDER_H}"
      fi
      [ "$APKPORT_ASPECT" != auto ] && export UA_ASPECT="$APKPORT_ASPECT"
      [ "$APKPORT_FPS" != auto ] && export UA_FRAME_RATE="$APKPORT_FPS"
      case "$APKPORT_QUALITY" in
        low)    export UA_QUALITY="msaa=0,pixel_lights=1,shadows=1,shadow_cascades=1,anisotropic=0,soft_particles=0" ;;
        medium) export UA_QUALITY="msaa=0,pixel_lights=2,shadow_cascades=2" ;;
        high)   export UA_QUALITY=off ;;
      esac
      export UA_FPS=${UA_FPS:-10}
      [ -f "$GAMEDIR/port.env" ] && source "$GAMEDIR/port.env"
      $GPTOKEYB "$UA_HOST" -c "$GAMEDIR/@@PORTNAME@@.gptk" &
      pm_platform_helper "$GAMEDIR/runtime/$UA_HOST"
      if [ "$UA_HOST" = ua_host ]; then
        LD_LIBRARY_PATH="/lib32:/usr/lib32:/usr/lib/arm-linux-gnueabihf${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$GAMEDIR/runtime/ua_host" "$GAMEDIR"
      else
        "$GAMEDIR/runtime/ua_host64" "$GAMEDIR"
      fi
      ;;
    gamemaker)
      $ESUDO chmod +x "$GAMEDIR/runtime/gmloadernext.aarch64"
      export LD_LIBRARY_PATH="$GAMEDIR/runtime/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      $GPTOKEYB "gmloadernext.aarch64" -c "$GAMEDIR/@@PORTNAME@@.gptk" &
      pm_platform_helper "$GAMEDIR/runtime/gmloadernext.aarch64"
      "$GAMEDIR/runtime/gmloadernext.aarch64" -c "$GAMEDIR/gmloader.json"
      ;;
    godot)
      runtime="$(cfg runtime name frt_3.5.2)"
      if [ ! -f "$controlfolder/libs/${runtime}.squashfs" ]; then
        $ESUDO $controlfolder/harbourmaster --quiet --no-check runtime_check "${runtime}.squashfs"
      fi
      godot_dir="$HOME/godot"
      godot_file="$controlfolder/libs/${runtime}.squashfs"
      $ESUDO mkdir -p "$godot_dir"
      $ESUDO umount "$godot_file" 2>/dev/null || true
      $ESUDO mount "$godot_file" "$godot_dir"
      PATH="$godot_dir:$PATH"
      export FRT_NO_EXIT_SHORTCUTS=FRT_NO_EXIT_SHORTCUTS
      $GPTOKEYB "$runtime" -c "$GAMEDIR/@@PORTNAME@@.gptk" &
      pm_platform_helper "$godot_dir/$runtime"
      if [ -f "$GAMEDIR/game/game.pck" ]; then
        "$runtime" $GODOT_OPTS --resolution "${APKPORT_RENDER_W}x${APKPORT_RENDER_H}" --main-pack "$GAMEDIR/game/game.pck"
      else
        "$runtime" $GODOT_OPTS --resolution "${APKPORT_RENDER_W}x${APKPORT_RENDER_H}" --path "$GAMEDIR/game"
      fi
      $ESUDO umount "$godot_dir"
      ;;
    love)
      source "$controlfolder/runtimes/$(cfg runtime name love_11.5)/love.txt"
      $GPTOKEYB "$LOVE_GPTK" &
      pm_platform_helper "$LOVE_BINARY"
      $LOVE_RUN "$GAMEDIR/game/game.love"
      ;;
    so_loader)
      BIN="$GAMEDIR/runtime/@@PORTNAME@@.${DEVICE_ARCH:-aarch64}"
      $ESUDO chmod +x "$BIN"
      $GPTOKEYB "@@PORTNAME@@.${DEVICE_ARCH:-aarch64}" -c "$GAMEDIR/@@PORTNAME@@.gptk" &
      pm_platform_helper "$BIN"
      "$BIN"
      ;;
    *)
      echo "[apkport] rota desconhecida: $ROUTE"; return 1 ;;
  esac
}

run_game
echo "[apkport] o jogo terminou (codigo $?)"
apkport_cleanup
pm_finish
