# APK mesclado acima de 2 GiB: o Unity não lê ZIP64

**Escopo:** jogos Unity de APK pela rota `portgen` (`unity6-gles3`/`dtr-loader`), cujo `setup.py` monta
`game-assets-merged.apk` com o `zipfile` do Python. Vale para qualquer zip que o Unity abra como `jar:file://…!/assets`.
Descoberto no Dave the Diver (14/12/2026, RG43H, Unity 6000.0.78f1, APK de 3,5 GB).

## Sintoma
SIGSEGV em `libunity.so` logo depois do `Device Model …` no log (a linha `PlayerInitEngineNoGraphics OK` vem antes).
Endereço de falha pequeno (0xb0): o Unity lê "Company Name" das PlayerSettings, que vieram nulas porque o
`assets/bin/Data/data.unity3d` não foi achado no APK.

## Causa
O `zipfile` usa ZIP64 em toda entrada com deslocamento acima de 2 GiB (`ZIP64_LIMIT = 2**31 - 1`): o campo de 32 bits
fica `0xFFFFFFFF` e o valor real vai para o bloco extra 0x0001, mais um registro ZIP64 no fim. O leitor de APK do Unity
não entende ZIP64, então tudo depois de 2 GiB some. No Dave the Diver eram 1.368 de 4.010 entradas, incluindo o `data.unity3d`.
Os APKs do Android não usam ZIP64 até 4 GiB: o original tinha o `data.unity3d` a 3,0 GB e funcionava.

## Como conferir
```
python3 -c "import zipfile,struct;z=zipfile.ZipFile('game-assets-merged.apk');print(sum(1 for i in z.infolist() if i.header_offset>2**31))"
tail -c 200 game-assets-merged.apk | grep -c -a $'PK\x06\x07'   # 1 = tem localizador ZIP64
```

## Correção (pronta)
`drop_zip64()` em `ferramentas/portgen/templates/unity/game/setup.py` (original em `setup.py.before-zip64`).
Ela reescreve só o diretório central com campos de 32 bits e tira o bloco 0x0001 e os registros ZIP64. Só age se o arquivo tem
menos de 4 GiB. Roda no fim do setup, e o `--check` também a chama, então uma instalação antiga se corrige sozinha em menos de 1 s,
sem extrair de novo. Testada num zip sintético de 2,2 GB e no APK de 3,46 GB do Dave the Diver.
Ports gerados antes de 14/12/2026 precisam do `setup.py` novo (troque os `@@…@@` como o portgen faz).

## Limite
Acima de 4 GiB, nem o Android aceita APK. Se a soma dos assets passar de 4 GiB, seria preciso dividir em mais de um
zip (o Unity aceita OBB/asset packs separados), o que ainda não foi feito.
