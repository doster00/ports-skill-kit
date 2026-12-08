# Render preso com CPU sobrando: trocas de alvo e cópias numa Mali de tiles (G31, G52, 450)

- **Escopo:** GPUs Mali de tiles. Medido no NSMBW/vgx no R36S (G31 MP2, GLES 3, 29/11/2026) e pela NextOS em TV box
  (Mali-450 com GLES 2; Mali-G31 MP1 com GLES/Vulkan). O G52 (RG52, RG43H) usa a mesma arquitetura, mas o custo não foi
  medido nele.
- **Como reconhecer:** a thread de render passa a maior parte do tempo dentro da `libmali` (no NSMBW, 75%). O custo
  acompanha o número de trocas de alvo e de cópias, não os pixels: menos resolução rende pouco. No NSMBW, cada cópia
  32x32 do EFB custa ~0,7 ms por qualquer método (quad ou `glCopyTexSubImage2D`), e 20 cópias somam 13–14 ms por quadro.
- **Por quê:** a GPU só desenha cada tile no fim do passe. Sair de um alvo grava cor e profundidade e voltar recarrega.
  O driver só deixa desenhar num FBO depois que a GPU termina o trabalho anterior nele, então render e GPU entram em
  série. O perfil por passe engana, porque joga o custo da cena na resolução do passe. Meça com uma chave que liga e
  desliga em execução.
- **O que rendeu (jogo, antes → depois; números deles, exceto o NSMBW):**
  - Agrupar cópias seguidas sem draw entre elas, numa cena só: NSMBW, +4% no título (`GXV_COPYRUN=1`).
  - Menos voltas ao FBO do quadro: Tomb Raider Legend (Mali-450), 9 voltas de 5–6 ms seguravam ~14 fps.
  - Alvos fora da tela redesenhados 1 vez a cada N quadros: Harry Potter 3, 11,8 → 23,0 fps. Star Fox, mapas a cada
    6 quadros: 16,4 → 20,8. Metroid, cópias pequenas a cada 2 quadros: +0,7 fps. Muda a imagem: validar com o dono.
  - Rodízio de 3 alvos por tamanho, ou anel de 3–4 FBOs, para não reusar uma textura que a GPU ainda lê: Metroid
    17,7 → 20,2; MH Tri +5%.
  - Um FBO por combinação de cor, profundidade e stencil, criado uma vez. Nunca reanexar num FBO vivo: dois clears
    custaram 14 ms. Não ter dois FBOs sobre a mesma textura de cor: o composite do Ratatouille custava ~12 ms.
  - Descartar profundidade e stencil mortos (`glInvalidateFramebuffer`), janela sem profundidade e clear sem recorte:
    MoH +5,7%.
  - Mipmap em textura estática: Rayman Origins, 11–12 → 20 fps. Sem mip, a banda saturava e a CPU dobrava de custo.
  - Sonda barata primeiro: pular todas as cópias pequenas dá o teto do que há a ganhar (Metroid +3,4 fps).
- **O que não rendeu:** ordenar opacos de frente para trás, porque a GPU já descarta pixels encobertos (20,7 × 20,55 ms).
  Também não renderam área de render menor (custo fixo do passe de 0,1–0,5 ms), alvo em RGB565/4444 com pontilhado
  (trama na imagem), FBO por passe e EFB duplo. No NSMBW: `GXV_POOL_MAX`, `GXV_INFLIGHT=3` e `glCopyTexSubImage2D`.
- **Limites:** ~0,7 ms por troca é número do G31 MP2 no NSMBW (o Fable no Mali-450 deu 0,68 ms). Não é constante
  universal: muda com o driver, a resolução e o conteúdo.
- **Fonte:** NSMBW `<ports>/nsmbw-recomp/rg43h/ESTADO-VGX.md` 0.14–0.16; `../ref/nextos-guia-xbox.md`
  cap. 1.5, 8.5; `../ref/nextos-guia-ps2-gc-wii.txt`.
