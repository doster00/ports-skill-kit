# RK3562 (RG52/RG43): charges little or stops charging on dArkOS

Scope: AISLPC RK3562 with rk817 PMIC and, in newer revisions, a HUSB311 Type-C controller (I2C2 @0x4e).
Source: mamaich/dArkOS_rg52mini, commit `b86c72a800` (2026-11-22), kernel `70524fc`; `docs/KNOWN-ISSUES.md`,
"Some chargers stopped charging a second after the plug". Surveyed on 2026-12-03, no test of ours.

## Symptom
Hours on the charger and almost no charge: it shows "charging" for a moment and goes back to "Discharging"
with the cable connected (`ac`/`usb` online 0, input limit 450 mA).

## Cause (up to 1.11)
The HUSB311 tries PD with the charger; each attempt toggles `EXTCON_USB`, and `rk817_charge_discnt_evt_worker()`
zeroed the charger type (a dedicated charger has no USB data, so `EXTCON_USB` is always 0).

## Fix (dArkOS RG52 1.12 and 1.13; `drivers/power/supply/rk817_charger.c`)
- only turns charging off if the PMIC no longer sees VBUS; with VBUS, re-evaluates 0.5 s later;
- VBUS without a BC type after 4 reads → charges as DC at 1.5 A (lcdyk0517 fallback);
- a powered hub (console as sink) no longer receives the console's 5 V boost;
- re-evaluates 1.5 s after a PD source hard reset.

## What still charges little (expected)
- PC port or a charger the BC sees as a PC: "USB", 450 mA. While playing (~700–800 mA) it barely rises.
- Console turned on with a powered hub already attached: does not charge until the hub is replugged (not fixed).
- The notes' recommendation: plug in the charger with the console awake.

## Diagnosis
`cat /sys/class/power_supply/*/online` and `current_now` with the charger connected;
`/sys/kernel/debug/regmap/0-0020/registers`: 0xE5 bits 0-2 = input limit
(450, 80, 850, 1500, 1750, 2000, 2500, 3000 mA); 0xB4 bit 1 = boost, bit 2 = OTG switch.

## Relation to our devices
- RG43V (board v14): charging bug with a card (our notes: `rg43v-charging-bug`); on Arch-R the HUSB311 did not even respond.
  It may be the same mechanism or another; not tested.
- The RG43H 1.13 build came from mamaich's master: it should contain `70524fc`, not checked.
