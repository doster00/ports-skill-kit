# Tela preta com pipelines Vulkan falhando na Mali-G52

Em um teste histórico de RDR no RG52 Mini, em novembro de 2026, havia contagem de apresentações, mas a captura de imagem era preta. A instrumentação registrou falhas `-3` durante a criação de pipelines. A validação apontou `RuntimeDescriptorArray`, `UPDATE_AFTER_BIND` e `PARTIALLY_BOUND`. O driver testado anunciava Vulkan 1.3, mas reportava `descriptorIndexing=false` e `runtimeDescriptorArray=false`.

Em um caso semelhante, confira a captura visual, os erros de criação de pipelines e os recursos e limites que o jogo pede comparados com os que o dispositivo expõe. A versão Vulkan, por si só, não confirma esses recursos. Se a API permite apresentar quadros, ainda pode faltar trabalho de desenho válido. A correção depende de um caminho gráfico compatível ou de suporte real aos recursos usados. Baixar a resolução não fornece os recursos ausentes.

**D3D12 (vkd3d): o tradutor genérico não decide sozinho.** Em 30/11/2026, no RG43H (libmali g29p1, `descriptorIndexing=false`),
o **vkd3d upstream 1.2** (o do Wine, pacote Debian trixie, não o VKD3D-Proton) criou o dispositivo D3D12, a root signature
do Animal Well, heaps visíveis de 4096 descritores e as 45 PSOs com os shaders reais do jogo (DXBC SM5.0), sem erro. Ele
avisa que faltam recursos do nível 11_0 (depthClamp, clip distance, multiViewport) e segue. Antes de declarar "D3D12
inviável", leia os shaders e a root signature do jogo (`ROUTES.md`, linha D3D12) e teste o vkd3d upstream. Ressalva: o
vkd3d cria o pipeline Vulkan só no primeiro desenho, então PSO aceita não prova que o driver compila tudo.

A NextOS achou a mesma parede no Mali-G31 do TV box S4 e contornou-a regenerando os shaders com vetores fixos de 16 texturas e 3 conjuntos de descritores (ver [vulkan-mali-g31-driver.md](vulkan-mali-g31-driver.md)). Essa observação vale para o driver e build medidos. Outras telas pretas e outros aparelhos exigem seu próprio teste. O experimento não entregou um port funcional. Fonte no workspace comum: [RDR-RETOMADA.md](../../RDR-RETOMADA.md), seção “Bloqueio confirmado depois da instrumentação”.
