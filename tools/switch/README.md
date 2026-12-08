# Ferramentas para ports de Nintendo Switch

Rota e decisões: [port-knowledge/entries/switch-nso-nativo.md](../../port-knowledge/entries/switch-nso-nativo.md).

## swpkg.py — triagem sem decifrar

Python 3.8+, sem dependências. Só lê; nunca grava no pacote do usuário.

| Comando | Entrada | Mostra |
|---|---|---|
| `python swpkg.py nsp <arq.nsp> [--hash]` | NSP (PFS0) | arquivos internos, tipo/versão/base do `.cnmt.xml`, geração de chave, tamanho e SHA-256 de cada NCA contra o manifesto |
| `python swpkg.py exefs <pasta>` | ExeFS já extraído (`main`, `sdk`, `subsdk*`, `rtld`, `main.npdm`) | título, pilha da thread principal, tipo de espaço de endereços, **serviços do Horizon pedidos** (lista SAC), resumo de cada NSO e imports que nenhum módulo exporta (o host precisa fornecer) |
| `python swpkg.py nso <arq> [--imports] [--out pasta]` | um NSO | build-id (identifica a versão), tamanho de text/ro/data/**bss**, conferência dos hashes, MOD0, imports agrupados por namespace (`nn::fs`, `nn::hid`, `nvn`…); `--out` grava os segmentos descomprimidos para análise |

Todos aceitam `--json` para guardar a saída no experimento do port.

## nsz2nsp.py — NSZ → NSP sem chaves

`python3 -I nsz2nsp.py <entrada.nsz> <saida.nsp>` (Python 3.14+ por `compression.zstd`, e `cryptography`; roda no WSL).
O NCZ guarda as seções já decifradas com a chave/contador AES-CTR de cada uma; o script descomprime e recifra, gerando o
NCA original. Confira sempre com `swpkg.py nsp <saida.nsp> --hash` (SHA-256 contra o `.cnmt.xml`). Primeiro uso: Crypt Custodian.

## De onde vem o ExeFS

Os NCAs de um NSP/XCI são cifrados. **A base não decifra pacotes e não usa chaves baixadas da internet** (mesma regra
de [proteção e licença](../../port-knowledge/entries/protecao-e-licenca.md); o APK com download de chaves foi recusado em 24/11/2026).
Caminhos aceitos, todos a partir do console do próprio usuário com o jogo comprado:

- dump do ExeFS/RomFS direto no Switch (ex.: nxdumptool, opção de extrair ExeFS e RomFS do título instalado, com a atualização aplicada);
- chaves extraídas do próprio console (ex.: Lockpick_RCM) usadas pelo usuário, na máquina dele, com a ferramenta que preferir.

O agente recebe só a pasta já extraída. Coloque em `<ports>/<port>/gamedata/exefs/` e `gamedata/romfs/`
(nunca no pacote final) e rode `swpkg.py exefs` antes de qualquer outra coisa: o build-id do `main` é o que diz se o
perfil/runtime escolhido é da mesma versão.

## nvn_extract_src.py e nvn_glslc_to_gles.py — shaders NVN com fonte embutido

Quando o `.NVN`/`.bnsh` foi compilado com depuração (magic GLSLC `0x19866891`, texto `#MSDB: (...:SOURCE_FILE)"`),
o fonte GLSL original está dentro dele. Não traduza SASS/Maxwell: extraia e gere GLSL ES.

- `python -I nvn_extract_src.py <pasta .NVN> <saída>`: fonte + includes, assembly NVvp/NVfp (`#var`) e `!!SPA` por programa, `index.json`.
- `python -I nvn_glslc_to_gles.py <pasta .NVN> <include GLES> <nome do include original> <nvn_shader_sources.h> [--fixups x.py] [--work pasta]`:
  troca o include de plataforma, pré-processa (cpp no WSL), valida (glslangValidator) e gera o catálogo GLSL ES 3.20 com a
  identidade sha256(código)+sha256(controle) usada pelo carregador T2/NextOS. Locais de atributo vêm do `#var ATTRn`.
- Origem: port Torchlight II (Switch) de doster00, 07/12/2026. Lição: `port-knowledge/entries/nvn-shaders-fonte-embutido.md`.
