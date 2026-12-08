#!/bin/bash
# swap comprimida (zram) so durante a sessao. Opcional: se algo falhar, o jogo roda assim mesmo.
# Uso: zram-session.sh start|stop [pasta-do-relatorio]
# Sem DTR_ZRAM_MB: cria 512 MB so se o aparelho nao tiver swap grande.
# Com DTR_ZRAM_MB=N (ex.: 900): AMPLIA o zram0 que o sistema ja tem para N MB durante a sessao (e volta ao tamanho original ao
# sair). O zram comprime ~3:1, entao N MB de swap custam ~N/3 de RAM. Se nao houver zram0, cria um novo.
set -u
# swapon/swapoff/mkswap/zramctl ficam em /usr/sbin, que nao esta no PATH do usuario (e o sudo procura pelo PATH dele)
export PATH="$PATH:/usr/sbin:/sbin"
mode=${1:-}; rep=${2:-.}; req=${DTR_ZRAM_MB:-}; mb=${req:-512}
state="$rep/zram-device"; orig="$rep/zram-orig"
z=/sys/block/zram0
set_zram() {   # $1 = tamanho (ex.: 900M)  $2 = algoritmo (opcional)
  sudo -n swapoff /dev/zram0 2>/dev/null || return 1
  echo 1 | sudo -n tee $z/reset >/dev/null || return 1
  [ -n "${2:-}" ] && echo "$2" | sudo -n tee $z/comp_algorithm >/dev/null 2>&1
  echo "$1" | sudo -n tee $z/disksize >/dev/null || return 1
  sudo -n mkswap /dev/zram0 >/dev/null 2>&1 && sudo -n swapon -p 5 /dev/zram0 2>/dev/null
}
case "$mode" in
 start)
  [ "${DTR_NO_ZRAM:-0}" = 1 ] && exit 0
  if [ -n "$req" ] && [ -e $z/disksize ] && grep -q '^/dev/zram0' /proc/swaps; then
   size=$(cat $z/disksize); algo=$(sed -n 's/.*\[\([^]]*\)\].*/\1/p' $z/comp_algorithm 2>/dev/null)
   if [ "$size" -ge $((mb * 1048576)) ]; then echo "[zram] zram0 ja tem $((size / 1048576))M"; exit 0; fi
   echo "$size $algo" >"$orig"
   if set_zram "${mb}M" "$algo"; then echo "[zram] zram0 ampliado de $((size / 1048576))M para ${mb}M (${algo:-algoritmo padrao})"; exit 0; fi
   set_zram "$size" "$algo" || echo "[zram] ERRO: nao consegui restaurar o zram0 original"
   rm -f "$orig"; echo "[zram] falhou ao ampliar o zram0"; exit 1
  fi
  if [ -z "$req" ] && awk 'NR>1{s+=$3}END{exit !(s>262144)}' /proc/swaps; then echo "[zram] ja existe swap: nada a fazer"; exit 0; fi
  sudo -n modprobe zram 2>/dev/null || true
  dev=$(sudo -n zramctl --find --size "${mb}M" --algorithm lz4 2>/dev/null || sudo -n zramctl --find --size "${mb}M" 2>/dev/null) || { echo "[zram] indisponivel"; exit 1; }
  sudo -n mkswap "$dev" >/dev/null 2>&1 && sudo -n swapon -p 100 "$dev" 2>/dev/null || { sudo -n zramctl --reset "$dev" 2>/dev/null; echo "[zram] falhou ao ativar"; exit 1; }
  echo "$dev" >"$state"; echo "[zram] $dev ${mb}M ativo" ;;
 stop)
  if [ -f "$orig" ]; then
   read -r size algo <"$orig"
   if set_zram "$size" "$algo"; then echo "[zram] zram0 voltou a $((size / 1048576))M"; rm -f "$orig"; else echo "[zram] ERRO: nao consegui restaurar o zram0"; fi
   exit 0
  fi
  [ -f "$state" ] || exit 0
  dev=$(cat "$state"); sudo -n swapoff "$dev" 2>/dev/null; sudo -n zramctl --reset "$dev" 2>/dev/null; rm -f "$state"; echo "[zram] $dev removido" ;;
 *) echo "uso: $0 start|stop [pasta]"; exit 2 ;;
esac
