---
name: ports
description: Criar projetos de port e diagnosticar jogos Android, PC, Switch ou emulação em consoles Linux ARM (R36S, RG43H, RG43V, RG52 Mini e afins). Use para loaders, compatibilidade gráfica, memória e desempenho de jogos. Para firmware, use darkos-aislpc.
---

# Ports Linux ARM

**Raiz da base: `<kit>`** (o `instalar.py` escreve aqui o caminho do kit). Todo caminho relativo nesta skill parte dela, não da pasta atual nem da pasta da skill
(a skill também é carregada globalmente, por junção, em qualquer projeto). Regras e receitas gerais: `<kit>/AGENTS.md`. Créditos: `<kit>/CREDITOS.md`.

Resolva a fase atual com evidência reproduzível, preservando o jogo do usuário.

## Ciclo

1. **Já existe?** Procure o jogo em `port-knowledge/PORTS.md` e, se houver tempo, um port de terceiros (PortMaster, NextOS).
   Port pronto de terceiros encerra ou muda a nossa rota (Animal Well, 02/12/2026); estude-o só lendo e dê crédito.
2. **Projeto.** Novo: `port-template/new-port.py <destino>`. Existente: preserve a estrutura e leia o `STATUS.md`
   (modelo em `tools/handheld/STATUS.template.md`). Anote backend, origem dos dados, aparelho, firmware e objetivo observável.
   Sintoma conhecido: `port-knowledge/INDEX.md` primeiro.
3. **Rota** (`port-knowledge/ROUTES.md`), em resumo:
   - APK: `<kit>/apkport/AGENTS.md`; **sempre** `analyze` e `plan` antes de escolher ferramenta, com o `.xapk`/`.apks` inteiro
     (o APK base sozinho não tem as `.so` e sai "java-only"). A rota de Unity depende da ABI: só `armeabi-v7a` → pmunity
     (`ua_host` armv7); com `arm64-v8a` → portgen (`unity6-gles3`/`dtr-loader`), pmunity como reserva. `blocked`: mostre
     blockers/alternatives e pare essa rota, sem `--force`. PairIP/licensecheck é **aviso**, não bloqueio (distribuímos só a estrutura).
   - Unity de PC: pmunity (`port check` → doador → `port new`); armadilhas em `entries/unity-pmunity-armadilhas.md`.
   - Switch: `tools/switch/swpkg.py` (build-id, bss, serviços, imports). OpenGL → runtime NextOS/20XX; NVN → carregador
     T2 (NVN→GLES, preferido no R36S) ou DroidPlay (NVN→Vulkan). Antes de traduzir shader, procure o fonte embutido no `.NVN`
     (`tools/switch/nvn_extract_src.py`). Entrada: `entries/switch-nso-nativo.md`.
   - PC nativo sem rota box64/Wine: `tools/recomp/pe_triage.py` e `entries/recomp-estatica-pc-x86-64.md` antes de prometer algo.
   - GameMaker: `data.win` sem CODE = YYC → gmloader inviável (`tools/recomp/yyc_scan.py`).
4. **Antes de adaptar um backend**, confira arquitetura, símbolos glibc, API gráfica e recursos efetivamente suportados.
   Versão Vulkan não prova suporte a cada feature. Não anuncie recursos inexistentes nem retorne sucesso fictício de stubs.
5. **Loader, uma fase por vez:** relocações → construtores → JNI_OnLoad → criação → primeiro frame → áudio → controle → saves.
6. **Uma variável por experimento.** Preserve referência funcional (`.orig`/`.before-*`), identifique o binário por hash/build-id
   e confira a cópia realmente executada. Não substitua `.so` com o jogo rodando.
7. **Feche a fase:** estado com evidência, limitações e próximo teste. Lição que vale para outro port vai para
   `port-knowledge/entries/` + `INDEX.md` na mesma sessão. Para APK, conclua os `todo`, valide e só depois empacote;
   outros backends precisam de validação equivalente (layout, licenças, ausência de dados do jogo; `entries/pacote-entrega-checklist.md`).

## Lições que mudam a decisão (nov–dez/2026)

- **Imagem só por captura ou pelo usuário.** 60 fps, áudio e `eglSwapBuffers` não provam imagem: no UnMetal a GL de função fixa
  dava tela preta a 60 fps (`entries/switch-gl-funcao-fixa.md`). Converta capturas cruas com `tools/device/raw2png.py`.
- **Teste por SSH ≠ jogo aberto pelo menu.** O ES ocupa 100–230 MB; no limite de 1 GB o jogo só cabe se o launcher fechar o ES
  e religá-lo ao sair (`entries/launcher-fecha-es.md`). Meça a RAM do jogo lançado do jeito do usuário.
- **Memória da GPU não aparece como anon.** No Mali ela vem como `file-rss`; cada RenderTexture custa ~173 KB de malloc do driver.
  Meça com `gpu_memory`/`mem_profile` e `tools/gpu/vkmemlog/` antes de culpar o heap do jogo (`entries/memoria-1gb.md`).
- **R36S esquenta.** Passa de 80 °C em ~2 min com a GPU cheia e a guarda do `port_clocks.py` recua para 400 MHz; compare com o
  mesmo estado térmico e registre a temperatura (`entries/gpu-por-draw-shaders-do-jogo.md`, `entries/achar-o-teto-e-medir.md`).
- **Custo de GPU fica em poucos draws.** Opções globais (mediump, RGB565, invalidate) costumam não mudar nada; meça por draw e
  alivie o shader pesado do próprio jogo. Resolução interna reduzida (ex.: `ZERO_RENDER_SCALE`) foi o maior ganho no Infernax.
- **Engasgo em Unity:** meça quadro a quadro (`UA_FRAME_LOG` + `tools/device/framesum.py`) antes de culpar o JIT; o amostrador
  exagera o JIT em paradas globais do GC (`entries/jitwarm-probe-cctor-mono6.md`).
- **Ports de terceiros podem mexer no sistema** (zram, swappiness, volume, matar pm_finish): leia o launcher antes de rodar
  (`entries/bender-port-builder.md`). Ideias deles entram com crédito no `STATUS.md` e na entrada.
- **Orientação do painel em todo port:** RG52 = retrato 720x1280. SDL3 estático, EGL/GBM/DRM próprio e front Vulkan próprio
  não giram: o launcher precisa detectar retrato e aplicar o giro da rota (Torchlight 1 saiu de pé no RG52, 15/12/2026).
  Item obrigatório em `entries/pacote-entrega-checklist.md`; detalhes em `entries/rg52mini-sdl3-kmsdrm-rotation.md`.
- **Calor no RK3562 também:** GPU caindo 900→300 MHz com `min=max` mudando sozinho é o `power_allocator` (trip 75 °C), não daemon.
  Teto de CPU no launcher (`scaling_max_freq`, restaurado no `trap EXIT`) devolve orçamento à GPU: Death's Door 1608 MHz,
  Ninja Gaiden CPU 1416 + GPU 700 (`entries/teto-cpu-orcamento-termico.md`).
- **APK Unity no dtr-loader renderiza na tela cheia:** `Screen.SetResolution` é ignorado; se `DTR_RES` não muda o fps, confira o
  viewport real e use escala de render (`entries/apk-unity-escala-de-render.md`).
- **dtr-loader, serviços e libs extras:** sem som com FMOD → módulo `libOpenSLES.so` (`entries/dtr-loader-opensles.md`); lib extra
  (Wwise) com SIGSEGV em 0 → `load_sles()`/`load_aasset()` antes do `DTR_LOAD_LIBS` (`entries/dtr-lib-nativa-opensl-aasset.md`);
  splash Crunchyroll/Firebase/Netflix NGP novo → `DTR_NOOP=Classe::metodo:n=V`, sem tocar no APK
  (`entries/dtr-splash-servico-fmod-init.md`, `entries/unity2021-loader-unity6-gles3.md`, `entries/netflix-ngp-sdk-novo.md`).
- **Unity 6 "Overflow in memory allocator"** logo após campo String nulo da fake JNI: dê valor aos campos novos de `android/os/Build`
  (`entries/fakejni-string-nula-overflow.md`).
- **Switch SDK 19 (Unity 2022) no T2:** paradas em ordem (audren REV15, `hwopus`, MSAA…) em `entries/t2-nvn-sdk19-unity2022.md`;
  OpenGL NVIDIA no runtime NextOS em `entries/switch-opengl-runtime-nextos.md`.
- **Select+Start morto:** `guide` duplicado no mapa ou gptokeyb2 ausente; `tools/device/exitwatch.py <pasta> <processo>` lê o evdev.
- **Windows:** `.sh` gravado pelo Python no Windows sai com CRLF e quebra no console; use `newline="\n"` (`entries/armadilhas-windows-wsl.md`).

## Referências sob demanda

- Catálogo: `port-knowledge/PORTS.md`. Engine → rota: `port-knowledge/ROUTES.md`. Consoles: `port-knowledge/DEVICES.md`.
  Teste remoto (parar ES, captura, volume, injeção): `port-knowledge/TESTE-NO-CONSOLE.md`.
- Ferramentas prontas (nossas e de terceiros, com créditos): `tools/README.md`; resumo em `entries/ferramentas.md`.
- Desempenho: [performance.md](references/performance.md) — meça antes de alterar.
- APK: `<kit>/apkport/AGENTS.md` e `python -m apkport routes --json`.

## Invariantes

- Somente jogo/APK/dados fornecidos pelo usuário; nunca baixar jogo nem distribuir conteúdo dele (inclui assets que vêm em zip de terceiros).
- Não contornar DRM, licença ou ativação online; respeite bloqueios do plano e registre avisos de proteção.
- Perfis são padrões; logs do aparelho são evidência. Sem aparelho: declare não testado. Processo vivo não prova imagem.
- Distribuição ArkOS genérica exige glibc ≤ 2.30; um build que funciona no dArkOS recente não demonstra essa compatibilidade.
- Cartão exFAT não preserva executabilidade/symlinks; launcher faz chmod e links do port ficam em `/tmp`. Swap em arquivo no exFAT travou o R36S.
- Não prometa ajuste que o backend não implementa, nem chame redução de CPU de ganho sem conferir frames e correção visual.
- Código de terceiros: respeite a licença (GPL3 da NextOS, GPL2 do gmloader) e credite o autor em todo pacote que o reaproveite.
