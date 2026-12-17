# Unity 6 (APK) aborta com "Overflow in memory allocator" logo após ler campo String nulo da fake JNI

**Sintoma:** `E/Unity: Overflow in memory allocator.` → SIGTRAP (ou SIGSEGV em memcpy da libc) antes do 1.º frame,
logo depois de `[fj] read of unknown field android/os/Build.SOC_MODEL` (ou outro `Ljava/lang/String;` "value 0/null").

**Causa (Apple Knight 2, Unity 6000.5.4f1 armv7, 08/12/2026):** a libunity converte a String Java em UTF-16 e aloca
`len*2`; com objeto nulo o tamanho vira ≈0xFFFFFFFF e `MemoryManager::Allocate` cai em `WarnAdditionOverflow`
(MemoryManager.cpp). Simbolização: string "Overflow in memory allocator." + "WarnAdditionOverflow" referenciadas pela
função do frame do rastro (capstone sobre a libunity do APK; a libunity não tem símbolos).

**Correção:** dar valor aos campos estáticos novos do `android/os/Build` (API 31+) em `runtime/jni/up_android.c` do pmunity:
```c
fj_static_string(B, "SOC_MODEL", "RK3326");
fj_static_string(B, "SOC_MANUFACTURER", "Rockchip");
```
Campos `Configuration.*Dp` e `getMaximumWindowMetrics` nulos **não** impediram o frame nesse jogo.
Regra geral: com aborto logo após "read of unknown field ... String", preencha esse campo antes de suspeitar de outro.
Scripts: `<ports>/appleknight2/scripts/{fj-patch-soc.sh,fj-build.sh,r36s-cycle.sh}`.


## Integer.parseInt devolve 0 (Stranger Things 1984, 16/12/2026)
O fake JNI do dtr-loader não trata `java/lang/Integer.parseInt(String)` e devolve 0. O FMOD do Unity lê
`AudioManager.getProperty(OUTPUT_SAMPLE_RATE/FRAMES_PER_BUFFER)` e passa por parseInt: com 0 ele cria engine+mix OpenSL e
desiste com erro 60 (FMOD_ERR_OUTPUT_INIT) sem chamar CreateAudioPlayer. Sintoma no log verboso: `jni: unhandled ... parseInt -> 0`.
Correção: gancho em CallStaticIntMethod/V/A (índices 129–131) no adaptador —
`<ports>/strangerthings1984/experiments/adapter-mid/dtr-adapter.c` (`parse_int`, `my_scall_int*`). Vale para
qualquer port dtr/fakejni que leia número de string Java (procure `unhandled` com `parseInt`/`valueOf` no log).
