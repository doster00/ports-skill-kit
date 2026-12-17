# Unity: levar um idioma de uma versão do jogo para outra (sem trocar código)

Caso: Infernax (Switch). O port rápido de terceiros (runtime NextOS T2) só aceita a v0; o PT-BR só existe na atualização v327680
(outro Unity, outro código). Medido e confirmado no RG43H em 13–14/12/2026. Scripts: `<ports>/infernax/scripts/`.

## Quando serve
- O runtime/loader está amarrado a uma versão (tamanhos de segmento, offsets) e o idioma está em **dados**, não em código.
- O jogo carrega a tabela de texto por nome (`Resources.Load("localization/<código>")`; ver container do ResourceManager em
  `globalgamemanagers`). Se o código antigo não oferece o idioma, **escreva o texto novo por cima de uma tabela que ele oferece**
  (no Infernax: `it`). O rótulo no menu continua o antigo.

## Passos
1. `romfs_tool.py list/extract` (romfs.section do T2: nível 3 em `ROMFS_BASE=0x60000`); compare arquivos entre versões.
2. Tabelas: MonoBehaviours em `resources.assets` (nome = código do idioma, array de strings). A ordem muda entre versões:
   case por conteúdo de outras línguas (de+es → 1.827/1.836 exatas), resto por aproximação; frase com de==es = não traduzida,
   mantenha a da versão velha.
3. `make_ptbr.py` grava com UnityPy. **UnityPy usa LZ4HC nível 9 e o bundle cresce ~2,4%**; com nível 12 ficou menor que o original.
4. O T2 só confere o **tamanho** da seção (o hash no log `ROMFS_OPEN` é constante compilada): `romfs_replace.py` regrava o arquivo
   no mesmo offset (precisa ser ≤) e ajusta o tamanho na tabela de arquivos.
5. Idioma salvo: no Infernax, `"language":"<código>"` em `saves/options.666`.

## Armadilhas
- Teste numa cópia separada só por SSH não é o que o usuário abre pelo menu: instale no port do menu (com `.orig`) antes de pedir teste.
- Fonte: confira glifos acentuados por captura (no Infernax o `Ã` saiu certo).
- Resultado contém dados do jogo: uso pessoal, não distribuir.
