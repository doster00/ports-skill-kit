# Shaders NVN: o `.NVN`/GLSLC muitas vezes guarda o fonte GLSL original; gere GLSL ES dele em vez de traduzir SASS

- **Escopo observado:** Torchlight II Switch (SDK NVN 8.2, Ogre 1.7, `PROGRAMS/*.NVN`) no R36S (Mali-G31 r13p0, GLES 3.2),
  carregador NextOS/T2 (fonte GPL3 do 20XX). 07/12/2026. Port `<ports>/torchlight2-nx`, fase C.
- **Como reconhecer:** o arquivo de shader começa com o magic GLSLC `0x19866891` e tem texto legível. Procure por
  `#MSDB: (…:SOURCE_FILE)"` e `INCLUDED_FILE` (fonte e includes completos, com escapes C), `!!NVvp5.0`/`!!NVfp5.0`
  (assembly NV_gpu_program5 com `#var nome : $vin.ATTRn` e `buffer[b][offset]`) e `!!SPA` (Maxwell). Lista rápida:
  `python -I <ports>/torchlight2-nx/scripts/nvn_extract_src.py <pasta> <saída>`.
- **Receita (scripts prontos no port):**
  1. `scripts/nvn_glslc_to_gles.py <pasta .NVN> <include GLES> <nome do include original> <saída .h> --fixups <arq>`:
     troca o include de plataforma do jogo (no TL2, `Include_Switch.console`, GLSL 430) por um equivalente GLSL ES
     (`src/tl2/shaders/Include_Switch_gles.console`), pré-processa com `cpp -P -undef` no WSL (o `##` dos macros some),
     valida cada estágio e cada par VS/PS ligado com `glslangValidator -l` e escreve o catálogo no contrato do T2
     (`nvn_shader_sources[]` + `nvn_megaman_shader_bindings[]`).
  2. Identidade em runtime = sha256 do controle + sha256 do código, iguais aos bytes do arquivo: seção GPU_CODE
     (cabeçalho a 0x90 = tamanho/offset da seção; a 0xc0 = controle rel., tamanho do controle, tamanho do código, código rel.).
     Controle 0x850 no SDK 8.x; `+0x20` = tamanho do controle, `+0x704` = tamanho do código.
  3. Atributos: o GLSLC escolhe `ATTRn` sozinho (no TL2, em ordem **alfabética** do nome) e o motor usa a reflexão; use
     os locais do `#var` com `glBindAttribLocation`. Varyings: mesmo nome nos dois estágios (`v_<semântica>`).
  4. Constantes: mantenha os blocos `std140` (layout idêntico ao NVN) e copie, antes do draw, a faixa que o jogo ligou
     em `BindUniformBuffer(s)` no mesmo índice para um UBO (`src/tl2/tl2_ubo.h`, reflexão por `glGetActiveUniformBlockiv`).
     O caminho uniform-por-uniform do T2 não tem `ivec4`/struct/array, e o FFP do Ogre usa todos.
  5. GLSL 430→ES: só conversões implícitas int→float (`max(0,…)`, `x * 2`, `1-a`, `> 0`) e `;;` depois de macro.
     O glslang para no primeiro erro por arquivo: itere com a lista de correções (`src/tl2/shaders/fixups.py`).
- **Armadilhas medidas no mesmo port (valem para outros jogos NVN no T2):**
  - Handle de textura montado pelo próprio jogo no formato do NVN real (`textura` bits 0–19, `sampler` 20–31, palavra
    alta 0), e não pelo `GetTextureHandle` do T2 (`textura | sampler<<32`): `NVN_RENDER_DESCRIPTOR_INVALID` com
    detalhe ≥ 0x100000. Normalize ao gravar o BindTexture (patch 27 de `scripts/patch_stage.py`).
  - **Vermelho vira azul:** RGBA8 + swizzle `4,3,2,5` (BGRA) no TextureBuilder. O decode block-linear do T2
    (`megaman_blocklinear_rgba8_decode`) não aplica swizzle; os outros caminhos aplicam. Correção: `src/tl2/tl2_swizzle.h`
    depois de cada decode block-linear (patch 29). Diagnóstico: imprimir swizzle/layout por textura (patch 28).
  - GLES 3 já limita mip por `GL_TEXTURE_MAX_LEVEL`; a parada `ZERO_MIP_WRAPPER_DISABLED_PARTIAL` do T2 é falso alarme ali.
  - O embrulho R8 do Zero/ZX só reescreve `#version 100`; com GLSL ES 3 desligue-o (`zero_r8_wrapper=0`).
- **Limites:** arquivos com contêiner cifrado no disco (no TL2, POST* e `skin*_c`) não têm hash conhecido offline;
  alguns ainda têm o fonte em claro (POSTFXAAVS, POSTUPSAMPLEADDPS): gere o GLSL e case pelo hash que o pendente imprime
  em runtime. Compute (`skin*_c`) não tem caminho no T2. Shaders sem `#MSDB` (compilados sem depuração) caem na rota
  antiga (identidade + GLSL à mão, ou tradução do NVasm, que é bem mais simples que SASS).
- **Resultado:** 53 programas gerados e validados offline; no R36S a tela título depois da abertura sai com imagem e cores
  certas no readback (sonda c4, `captures/frames/c4-frame960.png`), 1.442 quadros em 120 s sem parada.
- **Ferramentas de apoio:** `scripts/ppm2png.py` (dump `nvn-frame-ppm-*.bin.gz` do T2 → PNG, sem PIL); comandos para o
  WSL sempre via arquivo `.sh` (o gerador já faz isso; ver [armadilhas Windows/WSL](armadilhas-windows-wsl.md)).
- **Fonte:** `<ports>/torchlight2-nx/STATUS.md` (fase C), logs `captures/logs/c1..c4.log`.
