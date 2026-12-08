# Jogo de PC Windows x86-64 com engine própria: recompilação estática no aparelho (modelo do Animal Well PortMaster)

- **Escopo observado:** port PortMaster do Animal Well por "bread" (`github.com/bbbreaddd/animalwell-port`, 7 commits,
  30/11/2026), feito sobre o **Recomp-Framework** da NightSightProductions (MIT, `d519b5a`; alvo original: Apple Silicon).
  Pacote lido em 01/12/2026 (`Downloads/animalwell.zip`, 58 MB); não testado por nós no aparelho.
- **Quando serve:** .exe **x86-64 com engine própria em C/C++** (sem VM/JIT/script), poucas importações Win32 e uma
  camada de render própria do jogo. Animal Well: 1 .exe com assets embutidos, ~1750 funções, D3D12/D3D11, XAudio, XInput.
- **Quando NÃO serve:** Unity Mono, .NET/XNA, GameMaker VM, Java, Lua — o código do jogo nasce em JIT/VM, recompilar
  o .exe não adianta (use pmunity, FNA/Mono, gmloader, etc.). Unity IL2CPP e Unreal seriam em teoria possíveis, mas
  `UnityPlayer.dll`/engine Unreal = dezenas de MB, milhares de funções e centenas de APIs Win32/D3D → fora de escala.

## Como foi feito (peças reaproveitáveis)

1. **Tradução por função, no próprio console** (o binário gerado é derivado do .exe e não pode ser distribuído; por
   isso o pacote leva o **kit**: `aw-translate` (Capstone x86-64 → C, uma função `F_<endereço>(CPU*)` cada), `aw-prepare`
   (shaders), `aw-compile` + clang-17 enxuto e libs estáticas). `first-launch.sh` roda uma vez (~5 min, trabalho em
   `/dev/shm`), confere `cache-id` (sha256 do kit) e **apaga as ferramentas** depois. Usa o `patcher.txt` do PortMaster
   (tela de progresso via LÖVE) quando disponível. O .exe exigido tem **SHA-256 fixo** (Steam build 16245418).
2. **Lista de funções fixa** (`ranges.txt`/`metadata.txt`): limites de cada função obtidos fora do console; o tradutor
   não descobre nada sozinho.
3. **Imagem identidade:** endereço do convidado = endereço do host (PE mapeado na base 0x140000000). Chamadas indiretas
   por tabela (`call_ind`: função alinhada a 16 no .text → 1 load).
4. **Memória x86 (TSO) em ARM:** loads acquire / stores release (LDAPR/STLR) em memória global; pilha e seções só-leitura
   com acesso simples. Sem isso, filas lock-free do jogo quebram. SSE vira vetores do clang (NEON).
5. **Substituição em vez de emulação do SO:** `game_functions.json` mapeia endereços do .exe para C nativo:
   - CRT (memset/memmove/malloc/new, printf/format, TLS, threads) → libc;
   - plataforma (XInput/XAudio/saves/hora) → **SDL2** (`game_platform.cpp`); Vorbis do jogo → stb_vorbis;
   - **renderizador:** as funções-*wrapper* de render do próprio jogo são trocadas por chamadas a um renderizador
     **GLES 3.1** (`game_renderer.cpp`, ~1400 linhas). Nada de D3D/Wine/vkd3d em tempo de execução.
   - funções quentes **decompiladas à mão** ("recovered": frame update, luz, sombras, partículas, vinhas, tiles).
6. **Shaders:** DXBC do jogo → `vkd3d-shader` → SPIR-V → SPIRV-Cross → GLSL ES 3.10, **na preparação**. Por cima,
   GLSL recuperado à mão por família (bloom, composite, fluid, lighting, postprocess) e **3 shaders "compactos"** de
   handheld (543/576/585) com luz simplificada. Cache de program binary GLES.
7. **Perfil handheld como opção do jogo:** "Graphics Quality = Good" (padrão) usa o caminho barato (menos passes de
   luz/bloom/água; bloom removido do scene renderer); "Best" = render completo. Recorte de draw, clear adiado,
   ring de VBO, `AW_SWAP_INTERVAL`, `AW_PROFILE`, `AW_SCREENSHOT_FRAME` para medir.
8. **Toolchain:** zig-bootstrap clang 20 no host; clang-17 pequeno + `ld.bfd` + libc++ estática no pacote;
   `min_glibc 2.28`, aarch64, depende só de `libGLESv2.so.2`, `libSDL2`, libc.

## Lições para nós

- A diferença decisiva para a nossa rota Switch/box64 do Animal Well (GPU ~48 ms/quadro no RG43H, ~60 passes):
  ele **não reproduz o pipeline original**; reescreve os passes caros e oferece modo reduzido. O gargalo é GPU, não CPU.
- Ponto de corte certo = a **camada de render do jogo**, não a API (D3D12/NVN). Traduzir API fiel herda o custo todo.
- Distribuir o *tradutor + compilador* e gerar no aparelho resolve a regra "executável derivado não se distribui".
- Custo humano alto: mapa de funções, CRT, plataforma e renderizador são **por jogo**. Vale para jogo pequeno com
  engine própria; não é ferramenta genérica.

## Medição: GameMaker YYC (Berserk Boy GOG 1.0.6, 01/12/2026)

Triagem só de leitura com `tools/recomp/pe_triage.py` (Capstone 5 no WSL, ~2 min):

- PE x86-64, `.text` 25 MB; **136.851 funções** pela `.pdata` (23,9 MB de código, 5,7 M instruções). Animal Well: ~1750.
- Código do jogo nomeado no .exe: ~9.000 nomes `gml_*` (2083 Object, 1565 Script, 796 GlobalScript, 4574 RoomCC);
  o resto é runner + CRT.
- 294 importações em 19 DLLs: D3D11 só `D3D11CreateDevice` (o resto por vtable COM), `xinput1_3.dll` por nome,
  áudio sem import direto (COM/`CoCreateInstance`), Media Foundation (vídeo de abertura), WinINet, WS2_32, WINMM joy*,
  GDI+, diálogos. Extensões em DLL ao lado: `video_player.dll`, `execute_shell_simple.dll`.
- ISA: AVX em 17 funções, SSE4.2 `pcmpistri` em 3, x87 em 182, 4 `cpuid` + 2 `xgetbv` → padrão de despacho da
  CRT (memcpy/strlen); se confirmado, somem ao trocar a CRT pela libc. 104 mil chamadas indiretas (tabela `call_ind`).
- Veredito: tecnicamente possível, mas ~80× o Animal Well. Compilar no aparelho (kit à la bread) é inviável em 2 GB/A53;
  só serviria compilado no PC, para uso próprio, sem distribuir. Custo humano dominado por substituir o runner
  (D3D11 via COM, áudio, entrada, vídeo) sem símbolos. Não iniciado.

## Medição 2: fronteira jogo × runner no Crypt Custodian (GOG 1.1, 01/12/2026)

`tools/recomp/yyc_scan.py`: liga cada string `gml_*` à função (a tabela do YYC guarda `{nome, função}`, ponteiro
de função 8 bytes após o nome) e mede o que esse código chama fora dele.

- .exe x86-64 36 MB, 69.620 funções, 26,2 MB de código. **7.656 funções `gml_*` = 19,5 MB = 74% do código.**
- Chamadas diretas que saem do código do jogo: ~499 mil, para **apenas 254 funções**: 107 também usadas pelo
  runner (19 KB no total) e 147 só pelo jogo (auxiliares/templates gerados pelo YYC, 18 KB, traduzíveis junto).
  90% das chamadas caem em 29 alvos, 99% em 91.
- Indiretas: 48.928, **todas `call [reg+0x8]` ou `[reg+0x10]`**: métodos virtuais de objetos do runner (hipótese:
  `InternalGetYYVarRef`/`…L` de `CInstance`). Nenhuma por ponteiro global. Atenção: o vtable do MSVC tem 1 slot de
  destrutor e o do Itanium (Android/clang) tem 2 → os índices mudam; é corrigível no tradutor se confirmado.
- ISA: AVX em 18 funções, `pcmpistri` em 2, `cpuid`/`xgetbv` presentes → provável CRT.
- Runner: `Runner\VC_Runner\...`; `data.win` bytecode 17, GEN8 2.0.0.0, chunks com PSEM/PSYS/FEAT/FEDS →
  GameMaker ~2023–2024 (versão exata não fixada).
- **Implicação (hipótese a provar):** traduzir só o código `gml_*` + auxiliares e ligá-lo a um runner ARM da mesma
  versão (o `libyoyo.so` usado pelo gmloader-next) teria fronteira pequena: ~107 funções + 2 métodos virtuais.
  Gráficos/som/controle/data.win ficariam com o gmloader. Riscos: layout de `RValue`/`CInstance`/`YYObjectBase`
  MSVC × clang, convenção de chamada Win64 × AAPCS64 (pontes geradas), versão exata do runner. Runner ARM:
  não há nenhum `libyoyo.so` na máquina (23/11); fonte legítima = runtime da mesma versão baixado pela IDE
  GameMaker do próprio usuário (exportação Android), nunca APK de terceiros.

## Medição 3: runtime oficial GameMaker 2026.1.1.30 com módulo Android (IDE LTS do usuário, 01/12/2026)

Cache: `C:/ProgramData/GameMakerStudio2-LTS2026/Cache/runtimes/runtime-<versão>/`. O módulo Android é baixado ao
escolher Android como destino num projeto (a tela "Feeds de Runtime" só lista versões). Scripts: `tools/recomp/`.

- `yyc/include/YYGML.h`, `YYRValue.h`…: cabeçalhos oficiais da fronteira YYC (RValue, YYVAR, `YYGMLFuncs`,
  `SLLVMVars`, `InitLLVM`). `CInstanceBase` = destrutor virtual + `InternalGetYYVarRef` + `…L` → no MSVC +0x8/+0x10
  (bate com as 48.928 indiretas do Crypt Custodian); no clang/Itanium +0x10/+0x18. **Hipótese confirmada.**
- `yyc/android/arm64-v8a/lib/libyoyo.a` (28,7 MB, 1098 objetos): runner YYC ARM64 estático, define `g_pLLVMVars`
  e espera `InitLLVM(SLLVMVars*)` do código do jogo → é o que a IDE liga ao C++ gerado no export Android YYC.
  `yyc/android/Template/jni/Android.mk` mostra a ligação.
- `android/runner/.../arm64-v8a/libyoyo.so` (VM, o tipo usado pelo gmloader-next): exporta 25.044 símbolos, as
  mesmas 158 funções de API dos cabeçalhos que o `.a` e 2267 funções nativas `F_*`; não exporta `g_pLLVMVars`.
- **Rota proposta:** traduzir as funções `gml_*` + auxiliares + tabelas (`SLLVMVars`, `YYGMLFuncs`, YYVARs) do .exe,
  gerar pontes Win64→AAPCS64 e corrigir índices de vtable, ligar com o `libyoyo.a` da **mesma versão** → um
  `libyoyo.so` YYC Android → gmloader-next (como no Well Dweller). Tudo no PC do jogador; distribuímos só ferramenta.
- Pendente: versão exata do runner do jogo (a IDE LTS 2026 só lista 2026.x; jogo é ~2023–2024) e layout de
  RValue/YYObjectBase entre MSVC e clang (conferir com os cabeçalhos).

## Verificar antes de reutilizar

- Engine do jogo (passo 3 do AGENTS.md); 64 bits; poucas DLLs (`objdump -p`/imports); presença de anti-tamper/DRM
  (Steamworks com checagem → parar). Versão exata do .exe tem de ser fixada (hash).
- Recomp-Framework suporta GP+MMX+SSE até 4.1 e x87 parcial; sem SSE4.2 string, AVX → conferir com Capstone.
- Fonte: `<ports>/animal-well/STATUS.md` (seção "Port PortMaster de terceiros"), repositórios citados acima.
