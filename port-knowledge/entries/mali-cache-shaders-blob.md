# Abertura lenta por compilação de shaders: cache de blobs do EGL no libmali

- Escopo: jogo Android GLES carregado por loader próprio (sem o EGL do Android) em libmali Linux. Visto no Rush Rally
  Origins, R36S (Mali-G31, `libmali-bifrost-g31-rxp0-gbm.so`, dArkOS Debian 13), 01/12/2026.
- Sintoma: abertura de ~60 s a 5–9 fps em **toda** execução; `top -H` mostra a thread de render a 100% de CPU e o `gdb`
  a coloca dentro do `libGLESv2` (compilador de shaders). Cache de shaders do próprio jogo vazio ou inexistente.
- Causa: no Android o sistema registra no driver um cache de blobs (`EGL_ANDROID_blob_cache`) e os shaders compilados
  persistem entre execuções. Muitos jogos dependem disso (no Rush Rally o cache de programas do build Android é `ret`).
  Fora do Android ninguém registra, então o driver recompila tudo sempre.
- Correção: registrar get/set gravando em disco, logo após criar o primeiro contexto (com ele atual, para ter o display):
  1. `eglGetProcAddress("eglSetBlobCacheFuncsANDROID")`; se vier NULL (caso do libmali g31 do R36S),
  2. `dlsym(libEGL, "egl_register_gles_blob_cache_callbacks")` — mesma assinatura `(EGLDisplay, set, get)`; guarda os
     callbacks no display (+456/+464) e repassa ao GLES. Recusa segundo registro.
  Callbacks no formato Android: `void set(const void*key, long ks, const void*val, long vs)`,
  `long get(const void*key, long ks, void*val, long vs)` (devolve o tamanho; copia só se couber).
- Resultado medido: 1ª execução grava 747 blobs (12 MB); 2ª lê 1632 e o título chega em ~35 s em vez de ~70 s, imagem correta.
- Código: `<ports>/rush-rally-origins/src/shadercache.c` (um arquivo por blob, nome = FNV-64 da chave, chave
  conferida na leitura, escrita via tmp+rename; `RR_SHADERCACHE=0` desliga).
- Não confirmado: outros libmali (RK3562 g29p1/G52). Verifique o símbolo com `nm -D` antes de supor.
