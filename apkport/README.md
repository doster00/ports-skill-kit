# apkport

Ferramenta de linha de comando para portar jogos Android (APK) para consoles portáteis Linux ARM com
RK3326, RK3562 ou RK3566 (dArkOS e demais firmwares com PortMaster). Feita para ser dirigida por uma IA:
todo comando tem saída JSON, e o guia do agente está em [AGENTS.md](AGENTS.md).

Só precisa de Python 3.8+. Não inclui nenhum jogo nem nenhum loader.

## O que faz

| comando | para quê |
|---|---|
| `analyze` | lê o APK/XAPK: engine, ABIs, manifesto, bibliotecas, middleware, dependências Java, bloqueios |
| `plan` | escolhe a rota (Unity, GameMaker, Godot, LÖVE, loader `.so`) e lista os passos para o console |
| `scaffold` | gera o port no layout do PortMaster, com instalação a partir do APK do jogador |
| `config` | muda resolução, escala, FPS, qualidade, Mali e rotação no `conf/apkport.ini` |
| `validate` | confere regras do PortMaster, scripts, arquitetura e glibc dos binários, e se há arquivo do jogo |
| `pack` | gera o `.zip` do port |
| `doctor` | lê o `log.txt` do aparelho e aponta causa e correção |
| `devices`, `routes` | perfis de console e detalhes de cada rota |

## Exemplo

```sh
python -m apkport plan meujogo.apk --device rk3562
python -m apkport scaffold meujogo.apk --out work --name meujogo --title "Meu Jogo" \
       --device rk3562 --runtime-dir ~/runtimes/unity
python -m apkport config work/meujogo render.scale=0.75 quality.level=low
python -m apkport validate work/meujogo && python -m apkport pack work/meujogo
```

No aparelho: descompacte o zip em `ports/`, copie o seu APK para `ports/meujogo/gamedata/` e abra o
jogo. Se algo falhar, traga `ports/meujogo/log.txt` e rode `python -m apkport doctor log.txt`.

## Limites

- A ferramenta orquestra; quem executa o jogo é o backend de cada rota, que você precisa obter
  (links no AGENTS.md). Jogos nativos sem engine conhecida exigem escrever um loader em C.
- Resolução e qualidade só mudam onde o backend permite; a tabela está no AGENTS.md e no README de
  cada port gerado.
- libGDX, Flutter, HTML5, RPG Maker MV, AIR e jogos só em Java não têm rota a partir do APK.
- Testada com APKs reais (LÖVE 11.5, Shattered Pixel Dungeon) e APKs sintéticos de cada engine, e o
  launcher gerado foi executado num PortMaster simulado. Nenhum port foi testado num console.
