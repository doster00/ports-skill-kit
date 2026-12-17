# Save falha: pasta de destino não existe (loader de app iOS/Android)

**Escopo:** loaders que rodam binário de iOS/Android (hdloader do Hades; vale para so_loader/apkport em geral).
**Visto em:** Hades, 09/12/2026, log de usuário no R36S com instalação nova.

## Sintoma
Nada salva. O jogo grava um temporário (`<arq>_<UUID>`) e o `rename`/move para a pasta do perfil falha com
`No such file or directory`; o jogo diz `Failed to save`. Parece permissão, mas não é: o `fopen(wb)` do temporário funciona.

## Causa
O jogo só cria a pasta do perfil no caminho de 1ª execução. Quando as preferências (NSUserDefaults/SharedPreferences) dizem
que o perfil já existe mas a pasta de saves sumiu (apagada, cópia parcial), ele vai direto ao destino e o move falha.
No Hades: instalação nova pura funcionava; `defaults` mantido + `Documents` apagada reproduziu o erro (09/12/2026).

## Correção
1. Lançador: `mkdir -p` da pasta de saves antes de abrir (efeito imediato, sem recompilar).
2. Loader: no hook de `rename`, se falhar e a pasta de destino não existir, criar as pastas e repetir
   (`<ports>/hades-port/src/libc_extra.cpp`, `p_rename`).

## Para não repetir
Teste com a pasta de dados vazia **e** com só os saves apagados (preferências mantidas); use uma pasta de dados à parte
(no Hades: `files=files-teste` num hd.cfg de teste) para não tocar nos saves do usuário.
Distinguir: `Permission denied`/`EACCES` = permissão; `ENOENT` no destino = pasta ausente; `EXDEV` = mover entre sistemas de arquivos.
