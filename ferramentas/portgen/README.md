# portgen

Gera a estrutura de um port de jogo Android para portáteis com dArkOS (RG52 Mini, RG43V, R36S).
Lê os APKs, descobre o motor e a versão, faz poucas perguntas e monta a pasta pronta para copiar para `/roms/ports`.

Só usa a biblioteca padrão do Python 3. No Windows, o `portgen.cmd` roda pelo WSL.

## Uso

```
portgen inspect <apk|pasta>            o que o APK tem e se dá para gerar
portgen new <apk|pasta>                faz as perguntas e gera o port
portgen check <pasta>/port             confere scripts, marcadores e arquivos obrigatórios
portgen pack <pasta>/port [saida.zip]  zip para distribuir, sem arquivos do jogo
```

Passe a pasta com todos os APKs quando o jogo vier em splits.

O port sai em `<--out>/<Nome>/port/`, com `<Nome>.sh` e a pasta do jogo. `<Nome>/portgen.json` guarda as respostas.

## Sem perguntas

Para scripts e agentes:

```
portgen new <apk|pasta> --yes --name "Nome" --dev "Estudio" --targets rg52,r36s --fps 30 --out <pasta>
```

Também aceita `--answers respostas.json`, com as chaves `name`, `slug`, `dev`, `targets`, `fps` e `load_libs`.
Com `--yes`, o que faltar usa o padrão. `--with-apks` copia os APKs para a pasta, para teste pessoal; o `pack` nunca os inclui.

Saídas: `0` deu certo, `1` erro ou problema no `check`, `2` o APK não pode ser portado. `inspect --json` dá o relatório completo.

## O que ele trata

| Jogo | Molde | Loader | Estado |
|---|---|---|---|
| Unity 2022+ IL2CPP | `unity` | `unity6-gles3`, com o pacote do jogo gravado | testado |
| Unity até 2021 IL2CPP | `unity` | `dtr-loader` | experimental: o pacote gravado nele não é trocado |
| GameMaker (`libyoyo.so`) | `gamemaker` | GMLoader-Next | gerado, ainda sem teste em aparelho |

Unity com Mono, jogos só de 32 bits e outros motores são recusados.

## Proteções

PairIP, `CHECK_LICENSE` e bibliotecas de licença aparecem como **avisos**, não
como bloqueio: nem todo jogo as usa de verdade, e o lado Java/dex não roda no
loader. Se o jogo parar numa verificação de licença, registre o sinal exato
(ver `port-knowledge/entries/protecao-e-licenca.md`) e avalie o caminho técnico
pelos méritos dele — a regra antiga de parar o port foi revogada pelo dono do
kit em 10/12/2026. Nomes de APK modificado e bibliotecas associadas a repacks
aparecem como avisos para identificar a origem durante o teste.

## Depois de gerar

Todo port sai marcado como não testado, no `LEIA-ME.txt` e no `portgen.json`. Atualize os dois depois de testar.

Na primeira abertura a tela fica preta enquanto os dados são extraídos.
Para diagnosticar pelo SSH, rode dentro da pasta do port: `DTR_VERBOSE=1 bash ./run-console.sh 0`.

Opções por arquivo vazio na pasta do jogo Unity: `fps60`, `cutscenes`, `pro`, `lowmem`, `cursor` (analógico move um ponteiro e A toca na tela), `shots` (capturas em `reports/shots`).

## Adaptador

`libdtr-adapter.so` é compilado de `adapter/dtr-adapter.c`, no aparelho:

```
gcc -w -O2 -fPIC -shared -nostdlib -o libdtr-adapter.so adapter/dtr-adapter.c
```

Variáveis úteis: `DTR_DUMP_INST=Ns.Classe` imprime os campos de um objeto vivo. `DTR_SET_INST=Ns.Classe::campo=valor:atraso` grava um campo.
`DTR_SHADER_PREFIX=Estudio/` troca shaders próprios do jogo que não desenham.
`DTR_NOOP=Classe::Metodo:nparams` neutraliza um método `void` (vira `ret`); no `portgen`, `--noop`. Serve quando o jogo trava chamando um serviço que
não existe aqui, como a inicialização das compras do Google Play: o log mostra a mesma exceção a cada quadro e o jogo cai para poucos fps.
O adaptador implementa `String.getBytes(charset)`, que o loader não tem: sem ela todo texto do PlayerPrefs volta vazio e o jogo quebra da segunda abertura em diante (`DTR_NO_STRBYTES=1` desliga).
`DTR_BOOL_SAFE=1` (no `portgen`, `--bool-safe`) faz `bool.Parse` não lançar exceção e registra o texto em `[dtr/bool]`. É diagnóstico, não conserto: mascara a causa.
`--zram 900` amplia o zram do sistema durante a sessão e devolve o tamanho original ao sair. O jogo pode ficar lento nos primeiros minutos, enquanto a memória fria vai para o swap.
`--swap-ab` troca os botões A e B (`ST_SWAP_AB` do loader). `DTR_KEYTRACE=1` registra as teclas que o jogo lê; `DTR_AXISTRACE=1` registra os eixos que ele pede; `DTR_AXISMAP=de:para,...` responde um eixo no lugar de outro (gatilhos).
`DTR_TEXTURE_LIMIT=N` reduz a resolução das texturas com mipmaps (1 = metade); jogo 2D costuma não ter mipmaps, então meça antes de contar com isso.
`DTR_INPUT_IDS=1` (no `portgen`, `--input-ids`) faz `InputManager.getInputDeviceIds()` devolver os controles que o loader publica. Serve para jogo com Input System novo
cujo controle não responde: com `ST_JNILOG=1 ST_VERBOSE=1` o log mostra `unhandled ...InputManager.getInputDeviceIds()`.
