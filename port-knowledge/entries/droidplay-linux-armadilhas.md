# DroidPlay (Switch NVN → Vulkan) no Linux ARM: x18, leituras gigantes, libmali do G31, resolução, navegação

- **Escopo:** Torchlight II 1.0.5 (Switch, NVN) no R36S (RK3326, Mali-G31, dArkOS, 895 MB), DroidPlay `f9c4792d` com os patches Linux do
  Animal Well, 07/12/2026. Projeto: `<ports>/torchlight2` (STATUS.md). Vale para qualquer jogo NVN pelo DroidPlay no Linux
  (Chained Echoes, Absolum, Animal Well).

## x18 corrompido por glibc/libmali → SIGSEGV em `nn::os::GetTlsValue` (+0x1f8)

- **Sintoma:** crash em `sdk+…` logo após `mrs tpidrro_el0` reescrito, `addr=0x1f8`, `x8=0`; `x18` aponta para perto do `sp` do host (ex.: sp−0x1740,
  sempre o mesmo deslocamento). Aparece depois de chamadas NVN que fazem trabalho Vulkan (primeira arena).
- **Causa:** o host usa x18 como ponteiro do bloco de slots (caminho Android). No Android o ABI reserva x18; no Linux, glibc e libmali/malisx2
  não são compilados com `-ffixed-x18` e podem usá-lo como temporário. O host é compilado com `-ffixed-x18`, mas as bibliotecas que ele chama não.
- **Correção:** salvar x18 na entrada `dm_bigstack_enter` (quadro 0xa0 → 0xb0, x18 em +0xa0), recarregar depois de `dm_bigstack_top` e depois da
  implementação, nos dois caminhos; o caminho sem troca de pilha (thread principal, que roda na pilha do host) deixa de ser chamada de cauda.
  Script pronto: `<ports>/torchlight2/src/dmpatch/tl-patches.py` (bloco 2, idempotente). Em HLE próprio que chame `LOG`/glibc e volte ao jogo,
  chame `dm_slots_thread_init()` antes de retornar.
- Funções NVN de gravação de comandos (`nvnCommandBuffer*`) não passam pelo bigstack; se o sintoma voltar, procure ali.

## Jogo lê um arquivo de 1 GB inteiro para o heap → OOM em 1 GB

- Sintoma: RSS sobe ~65 MB/s (ritmo do cartão) sem nada no `DM_FSLOG` (a linha só sai ao fim do `ReadFile`); com pool menor, o jogo acusa
  `Failed to allocate <tamanho do arquivo>`.
- Correção: `DM_READ_MMAP_MB=<n>` (mesmo script, bloco do `hle_fs.c`): leitura ≥ n MB vira `mmap(MAP_PRIVATE|MAP_FIXED)` do arquivo sobre o buffer
  do jogo (páginas limpas, descartáveis pelo kernel), `pread` só nas pontas. Exige buffer e offset com o mesmo resto mod 4096 (no Torchlight: 0/0).
  Equivalente DroidPlay do `CC_ROMFS_MMAP` do Crypt Custodian.

## libmali r13 do R36S trava a GPU com shaders traduzidos → use o malisx2

- Torchlight: primeiro quad de tela cheia com o PS `FIXEDFUNCTIONPS_T0` traduzido → envio de 8–26 s e `VK_ERROR_DEVICE_LOST`. Descartados um a um:
  laço do VS, capacidades GroupNonUniform sem uso, índice fora do cbuf, amostragem de textura. Com o **malisx2 0.6.1** (`VK_ICD_FILENAMES=~/malisx2pkg/icd.json`)
  roda sem travar (e ganha timestamps → `prof_now` funciona). Teste rápido de bisseção: trocar o `.spv` suspeito em `DM_SPV_DIR` por um PS de cor fixa
  (glslangValidator) e ver se a trava some.

## Resolução de jogo que escolhe 1080p/720p pelo modo de operação

- Se o `main` não importa `oe::GetDefaultDisplayResolution`, ele usa `GetOperationMode` e constantes: procure MOVZ `#0x500/#0x2d0` perto de `#0x780/#0x438`
  (script de busca no STATUS do Torchlight) e troque por cortes registrados no `patches.py` do perfil provisório (`CUTS = {build_id: [(off, orig, novo, motivo)]}`,
  bytes originais conferidos pelo `patch_nso`). Gerador pronto: `<ports>/torchlight2/scripts/gen-res-patches.py`. Use com `DM_OPMODE=0`.
  Torchlight: 640x360 manteve a interface correta e dobrou o fps do 720p.
- **Unity de Switch (Minishoot 1.0.6, 09/12/2026):** o down res só pega em **modo dock**. A função de resolução faz `GetOperationMode==1 → mov #0x780/#0x438`
  (dois ramos, 4 MOVZ); `DM_DISPLAY_W/H` não tem efeito porque não há o import. Trocar só as constantes do dock e rodar com `DM_OPMODE=1`.
  Gerador: `<ports>/minishootadventure/scripts/gen-res-patches.py`. 960x540 no RG43H: título de 25 → 60 fps, interface certa.

## `patch_nso`: tabela de saltos com a base copiada

- `assert tgt, 'jump table …'` em `adrp x18; add x18; mov xC,x18; ldrsw x18,[x18,xI,lsl #2]; add x18,x18,xC; br x18` com `cmp wI,#N … b.hi` alguns stores antes:
  detector `jump_base_copied` no mesmo script (bloco 1), tentado só depois de todos os outros.

## Navegar menus de jogo por SSH

- Script cronometrado (`DM_KEYS`) desalinha porque a carga varia de 20–30 s entre execuções. Use `DM_CTL=<arquivo>` e acrescente linhas `A~0.3`, `Down~0.3`,
  `shot <png>`; olhe a captura e decida o próximo passo. Ajudante: `<ports>/torchlight2/scripts/r36s-tlk.sh <nome> <espera> <teclas…>`.
  Itens desabilitados de menu não são pulados; depois de `B` o cursor volta ao topo.
- Perfil por passe (só com driver que tem timestamps, ex.: malisx2): `DM_CTL=<arquivo>` e criar `prof_now` na mesma pasta.

## Limite medido no R36S

- Torchlight II: heap anônimo do jogo ~560 MB no menu e >1,3 GB ao carregar a fase; OOM mesmo com zram extra de 1,5 GB (taxa ~2,6:1). Jogo de Switch
  feito para 3+ GB precisa de corte de memória no próprio jogo (ou console de 2 GB) antes de qualquer otimização de fps.

## Mali-G31 (Vulkan 1.0): SIGSEGV na libmali com pixel shaders que usam subgrupo

- Sintoma (Minishoot Switch, Unity 2022.3, R36S, 09/12/2026): `CRASH sig=11 ... libmali.so+0x83cd3c` na thread "NVN queue repla" ao montar um pipeline,
  logo depois de `[RED] ... módulo SPIR-V 0x10300 com instruções de subgrupo: vai ao driver 1.0 como veio`. O log de início mostra
  `subgroup operations in stages 0x7fffffff (0 of them)`.
- Causa: no Vulkan 1.0 não existe `VkPhysicalDeviceSubgroupProperties`; o host fica com `g_sg_stages = ALL` e não aciona o `spv_limits`,
  que já sabe reescrever (pixel shader: lanes do quad 2x2 pelo `FragCoord` e `OpGroupNonUniformShuffle` por derivadas finas; outros estágios: uma lane).
  Unity 2022 usa SHFL+FSWZADD (derivadas) em URP Particles/Unlit, TMP SDF, UI: 68 de 4.858 módulos no Minishoot. Infernax/CE (2020.3) não tinham.
- Correção: `DM_VK_SG_STAGES=<máscara>` (0 no G31) via patch idempotente `<ports>/minishootadventure/src/dmpatch/ms-patches.py`
  (aplicado pelo `build-nvn.sh` do port; sem a variável o host age igual). Conferir no log: `the GPU runs subgroup operations in stages 0 only`.
- Achar os módulos: `spirv-dis X.spv | grep OpGroupNonUniform` (a capacidade declarada sozinha não conta) e cruzar o hash com `build/nvn/map.tsv`.
- Minishoot também bate no muro de memória do R36S (heap do Unity >1,6 GB só nos objetos globais, antes do título; zram deflate 4,6:1 não basta).
  `SMAPS=` em `<ports>/minishootadventure/scripts/r36s-boot.sh` + `smaps.awk` separam heap anônimo de GPU/arquivos em segundos escolhidos.
