# Muitas RenderTextures estouram a RAM pelo malloc do driver Mali (GLES)

- Escopo: R36S (RK3326, Mali-G31, libmali-bifrost-g31 gbm, dArkOS Debian 13), Unity 2020.3 Mono rodando por pmunity/ua_host;
  medido no Olija em 06/12/2026. Outros drivers Mali/GLES tendem ao mesmo, mas o valor por framebuffer pode mudar.
- Sintoma: OOM numa troca de cena enquanto o jogo segue desenhando quadros; heap do Mono e alocador da Unity não crescem;
  a zram enche a ~25–50 MB/s e o que vai para lá comprime ~3,8:1.
- Medição que separa (ua_host): `UA_MEM_LEDGER=1` + `UA_DUMP_TEXTURES=req` + arquivo `census.req` a cada 5–10 s
  durante a subida. A linha `[mem] malloc: ... in use` sobe junto com `RenderTexture N (N created)` do censo.
  Olija: malloc 50 → 709 MB com 129 → 3929 RenderTextures ≈ **173 KB de malloc por RenderTexture** (o FBO de cada uma),
  além da textura em si na GPU (`/sys/kernel/debug/mali0/gpu_memory`).
- Causa típica: motor que cria uma RenderTexture por imagem (ex.: "flip" de PNG desenhando numa RT) ou um pool que
  guarda RTs em vez de destruí-las (Olija: `MGLWrap.deleteTexture` empilha RTs para reaproveitar e nunca as solta).
- Correção (sem mudar a imagem): depois do desenho na RT, `new Texture2D(w, h, RGBA32, false)` + `Apply(false, true)`
  (sem cópia na CPU) + `Graphics.CopyTexture(rt, tex)` + `rt.Release()` + `DestroyImmediate(rt)`. Conferir antes
  `SystemInfo.copyTextureSupport & RTToTexture`. Quem lê pixels da RT (ReadPixels) fica de fora.
  Olija: malloc ficou em 33–60 MB com 5.775 texturas; jogo passou a troca e rodou 420 s sem OOM, imagem igual.
- Pronto para copiar: patch Cecil `OlijaBake` em `<ports>/olija/patch/olija-input.cs` (item g).
- Também ajudou no mesmo motor: `DestroyImmediate` no Texture2D intermediário (o `Destroy` só solta no fim do quadro).
