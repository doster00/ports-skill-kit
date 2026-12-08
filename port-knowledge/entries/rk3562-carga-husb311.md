# RK3562 (RG52/RG43): carrega pouco ou para de carregar no dArkOS

Escopo: AISLPC RK3562 com PMIC rk817 e, nas revisões novas, controlador Type-C HUSB311 (I2C2 @0x4e).
Fonte: mamaich/dArkOS_rg52mini, commit `b86c72a800` (22/11/2026), kernel `70524fc`; `docs/KNOWN-ISSUES.md`,
"Some chargers stopped charging a second after the plug". Levantado em 03/12/2026, sem teste nosso.

## Sintoma
Horas no carregador e quase nada de carga: mostra "carregando" por um instante e volta a "Discharging"
com o cabo ligado (`ac`/`usb` online 0, limite de entrada 450 mA).

## Causa (até a 1.11)
O HUSB311 tenta PD com o carregador; cada tentativa alterna `EXTCON_USB`, e `rk817_charge_discnt_evt_worker()`
zerava o tipo de carregador (carregador dedicado não tem dados USB, então `EXTCON_USB` é sempre 0).

## Correção (dArkOS RG52 1.12 e 1.13; `drivers/power/supply/rk817_charger.c`)
- só desliga a carga se o PMIC não vê mais VBUS; com VBUS, reavalia 0,5 s depois;
- VBUS sem tipo BC após 4 leituras → carrega como DC a 1,5 A (fallback do lcdyk0517);
- hub com fonte (console como sink) não recebe mais o boost de 5 V do console;
- reavalia 1,5 s após hard reset de fonte PD.

## O que continua carregando pouco (esperado)
- Porta de PC ou carregador que o BC vê como PC: "USB", 450 mA. Jogando (~700–800 mA) quase não sobe.
- Console ligado já com hub com fonte: não carrega até replugar o hub (não corrigido).
- Recomendação das notas: ligar o carregador com o console acordado.

## Diagnóstico
`cat /sys/class/power_supply/*/online` e `current_now` com o carregador ligado;
`/sys/kernel/debug/regmap/0-0020/registers`: 0xE5 bits 0-2 = limite de entrada
(450, 80, 850, 1500, 1750, 2000, 2500, 3000 mA); 0xB4 bit 1 = boost, bit 2 = chave OTG.

## Relação com nossos aparelhos
- RG43V (placa v14): bug de carga com cartão (memória `rg43v-charging-bug`); no Arch-R o HUSB311 nem respondia.
  Pode ser o mesmo mecanismo ou outro; não testado.
- Build RG43H 1.13 saiu do master do mamaich: deve conter `70524fc`, não conferido.
