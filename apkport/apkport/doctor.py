"""Le um log (log.txt / patchlog.txt) e aponta causas conhecidas com a correcao."""
import re

SIGNATURES = [
    ("armhf-missing", r"ld-linux-armhf\.so\.3.*(No such file|not found)|cannot execute: required file not found|userland armhf",
     "O binario/player e 32 bits e o firmware nao tem userland armhf.",
     ["Use o player arm64-v8a do APK (ua_host64), se existir", "Unity Mono: `pmunity apk --target arm64 --il2cpp`",
      "Ou um firmware com libs armhf"]),
    ("elf-class", r"wrong ELF class|ELFCLASS(32|64)|Exec format error",
     "Mistura de 32 e 64 bits entre loader e bibliotecas.",
     ["Confira `abi` em android_package.json e as libs em lib/ / libs/", "Rode `apkport validate` (auditoria de arquitetura)"]),
    ("glibc-old", r"version `?GLIBC(XX)?_([0-9.]+)'? not found",
     "O binario foi compilado contra uma glibc mais nova que a do firmware.",
     ["Recompilar com sysroot glibc <= 2.30 (Debian bullseye/buster)", "Ou display.system_libs=0 e embutir as libs certas em libs/"]),
    ("missing-lib", r"error while loading shared libraries: (\S+?):|cannot open shared object file|dlopen failed: library \"?([^\" ]+)",
     "Biblioteca nao encontrada.",
     ["Se for lib do Android (libandroid, liblog, libOpenSLES...): falta o shim no loader",
      "Se for do sistema (SDL2, ALSA...): embutir em libs/ ou instalar no firmware"]),
    ("missing-symbol", r"(cannot locate symbol|undefined symbol:?|unresolved import|UNKNOWN import|symbol lookup error.*undefined symbol:?)\s*\"?([A-Za-z_][\w@.]*)",
     "O jogo importa um simbolo que o loader nao fornece.",
     ["Adicionar o simbolo a tabela de imports (passthrough para a glibc, wrapper bionic->glibc ou stub com log)",
      "Stub que devolve sucesso inventado esconde o problema: comece com log + valor neutro"]),
    ("mali-egl", r"eglInitialize.*fail|EGL_BAD_\w+|eglCreate(Window)?Surface.*(fail|error)|Could not (initialize|create) (OpenGL|EGL|GLES)|failed to (create|get) (EGL|egl)|libMali|mali.*(mismatch|incompatible|kernel driver)|DDK.*version|Couldn't find matching (render|EGL)",
     "Falha de EGL/Mali: o libMali embutido no port nao combina com o driver do kernel deste aparelho.",
     ["conf/apkport.ini: display.mali = firmware (troca o libMali embutido pelo do sistema)",
      "Confira na linha [apkport] do log se `mali=` achou o blob do firmware (ex.: libmali-bifrost-g52-g29p1.so no rk3562)",
      "Se o port embute libEGL/libGLES proprios, eles tambem saem do caminho com mali=firmware"]),
    ("sdl-video", r"No available video device|Could not initialize SDL|SDL_Init.*fail|kmsdrm.*(not available|fail)|Couldn't create window",
     "O SDL nao conseguiu abrir o video (KMSDRM/Wayland/fbdev).",
     ["display.system_libs = 1 (usar o SDL2 do firmware, que conhece o painel e a rotacao)", "Unity: testar UA_DISPLAY=sdl ou fbdev em port.env"]),
    ("audio", r"ALSA lib|Couldn't open audio|No such audio device|snd_pcm_open|OpenSL.*(fail|error)|audio.*(init|open).*fail",
     "Sem dispositivo de audio.",
     ["display.system_libs = 1 (ALSA/SDL2 do sistema)", "Testar SDL_AUDIODRIVER=alsa (ou pulseaudio/pipewire conforme o firmware) em port.env",
      "Loader proprio: conferir o shim de OpenSL ES (callback de buffer e taxa de amostragem)"]),
    ("java-class", r"UNKNOWN class (\S+)|FindClass.*?([\w/$.]+).*(not found|failed)|NoClassDefFoundError|ClassNotFoundException",
     "O jogo chamou uma classe Java que nao existe no loader (Play Services, billing, ads, analytics...).",
     ["Normalmente e inofensivo (equivale a um telefone sem Play Services)",
      "Se o jogo trava esperando resposta: implementar essa classe/metodo no fake JNI do adapter"]),
    ("jni-method", r"(GetMethodID|GetStaticMethodID|CallObjectMethod|Call\w+Method).*?(unknown|unimplemented|not found|missing)",
     "Metodo JNI nao implementado no fake JNI.",
     ["Registrar o metodo com a assinatura pedida e devolver o valor que o Android real devolveria"]),
    ("il2cpp-metadata", r"global-metadata\.dat|il2cpp.*(metadata|initialize).*(fail|invalid|mismatch)|Metadata.*version",
     "Problema com o global-metadata.dat do IL2CPP.",
     ["Conferir se o APK esta completo (splits/asset packs/OBB)", "Metadata criptografada: so o libil2cpp do proprio jogo sabe ler; nao troque o libil2cpp"]),
    ("obb-data", r"\.obb.*(not found|missing|No such)|Unable to (open|mount).*obb|Failed to (read|load) (data|level|scene)|data\.unity3d.*(not found|fail)|Could not open file .*assets/bin/Data",
     "Dados do jogo ausentes (OBB ou asset pack).",
     ["Fornecer o .xapk/.apks completo ou o main.<versionCode>.<package>.obb em gamedata/", "Apagar .installed e instalar de novo"]),
    ("pairip", r"pairip|license ?check|LicenseClient|com\.android\.vending\.licensing",
     "Protecao de licenca (pairip/LVL) ativa.",
     ["Procurar uma build do jogo sem essa protecao (outra loja do proprio dono)"]),
    ("shader", r"(shader|program).{0,40}(compile|link).{0,20}(error|fail)|GLSL.*error|ERROR: 0:\d+|unsupported shader version|Vulkan",
     "Shader recusado pelo driver ou build so Vulkan.",
     ["O alvo e GLES 3.x (Mali Bifrost): builds so-Vulkan nao rodam", "Conferir #version e extensoes usadas; hooks de glShaderSource no adapter podem corrigir"]),
    ("gms-extn", r"EXTN|extension.*(init|load).*fail|Netflix|GooglePlayServices(Extension)?",
     "GameMaker: extensao nativa de loja travando no carregamento do chunk EXTN.",
     ["gmloader.json: \"disable_extensions\": true", "Nao remover a extensao com UndertaleModTool em jogo YYC (corrompe)",
      "Alternativa: usar o data.win da versao Windows do jogo que voce possui"]),
    ("gms-data", r"(game\.droid|data\.win|game\.unx).*(not found|No such)|Unable to find game data",
     "GameMaker: arquivo de dados nao encontrado dentro do APK/game.port.",
     ["Conferir \"apk_path\" no gmloader.json e se o APK tem assets/game.droid"]),
    ("oom", r"Out of memory|oom-kill|Killed process|std::bad_alloc|Cannot allocate memory|mmap.*failed|Could not allocate memory",
     "Falta de memoria.",
     ["conf/apkport.ini: render.scale = 0.75 (ou 0.5), quality.level = low, quality.texture_scale = 2",
      "Ativar/aumentar swap ou zram no firmware"]),
    ("perm", r"Permission denied",
     "Sem permissao de execucao/escrita (cartao exFAT nao guarda +x).",
     ["O launcher faz chmod no binario principal; confira os auxiliares em runtime/ e tools/"]),
    ("readonly-links", r"(symlink|ln:).*(Operation not permitted|Function not implemented)|failed to create symbolic link",
     "O cartao (exFAT/FAT) nao aceita links simbolicos.",
     ["Criar links em /tmp (tmpfs), como faz apkport_libs, nunca dentro de ports/"]),
    ("segfault", r"Segmentation fault|SIGSEGV|signal 11|Bus error|SIGBUS|SIGILL|Illegal instruction",
     "Crash nativo.",
     ["Veja a ULTIMA linha util antes do crash: ela diz a fase (relocacao, construtor, JNI_OnLoad, primeiro frame, audio)",
      "Crash logo apos criar o contexto GL: suspeite do Mali (display.mali=firmware)",
      "Crash em memcpy/pthread: wrapper bionic->glibc faltando (pthread_mutex_t/attr tem tamanhos diferentes)",
      "Rode com gdb no aparelho se houver: `gdb --args <binario>` e `bt`"]),
]
SYMPTOMS = {
    "tela-deitada": ("Imagem deitada/girada (painel fisico vertical, ex.: RG52 Mini 720x1280).",
                     ["display.rotate = auto e display.system_libs = 1 (glibc/SDL2/ALSA do sistema)", "Se continuar: display.rotate = 90 ou 270"]),
    "sem-som": ("Jogo abre sem som.", ["display.system_libs = 1", "SDL_AUDIODRIVER=alsa em port.env", "FMOD/Wwise: conferir se os .so ARM e os bancos (.bank/.bnk) foram instalados"]),
    "sem-controle": ("Botoes nao respondem.", ["Conferir SDL_GAMECONTROLLERCONFIG no log", "Jogo de toque: mapear ponteiro (Unity: UA_POINTER) ou teclas no .gptk",
                                              "Loader proprio: enviar KeyEvent/MotionEvent Android a partir do SDL GameController"]),
    "ui-desalinhada": ("Elementos de UI maiores/menores que o resto (ex.: contorno do seletor).",
                       ["Costuma ser aspecto/escala: fixar render.aspect no aspecto para o qual o jogo foi feito (ex.: 16:9)", "Testar render.scale = 1.0"]),
    "lento": ("Desempenho baixo.", ["render.scale = 0.75 ou 0.5", "quality.level = low", "render.fps = 30", "Unity: ver linhas UA_FPS no log para saber se o limite e GPU ou CPU"]),
    "tela-preta": ("Tela preta com o processo vivo.", ["Mali errado: display.mali = firmware", "Unity com Frame Pacing: nao desligar o Swappy em builds importadas",
                                                      "Conferir se o render size nao e maior que o painel"]),
}


def diagnose(text, symptoms=()):
    lines = text.splitlines()
    found = []
    for code, rx, cause, fixes in SIGNATURES:
        c = re.compile(rx, re.I)
        hits = [(i + 1, ln.strip()[:240]) for i, ln in enumerate(lines) if c.search(ln)]
        if hits:
            details = sorted({g for _, ln in hits for g in (c.search(ln).groups() or ()) if g and len(g) > 2 and not g.lower().startswith(("cannot", "undefined", "unresolved", "unknown", "symbol", "get", "call"))})[:25]
            found.append({"code": code, "cause": cause, "fixes": fixes, "count": len(hits),
                          "first_line": hits[0][0], "evidence": [h[1] for h in hits[:3]], "details": details})
    found.sort(key=lambda f: (f["code"] == "segfault", f["first_line"]))
    sym = [{"code": s, "cause": SYMPTOMS[s][0], "fixes": SYMPTOMS[s][1]} for s in symptoms if s in SYMPTOMS]
    env = next((ln.strip() for ln in lines if ln.startswith("[apkport]") and "soc=" in ln), None)
    tail = [ln.rstrip()[:240] for ln in lines[-12:]]
    return {"tool": "apkport", "schema": 1, "environment": env, "findings": found, "symptoms": sym,
            "known_symptoms": sorted(SYMPTOMS), "log_tail": tail,
            "summary": ("nenhuma assinatura conhecida; leia log_tail" if not found and not sym
                        else "; ".join(f["code"] for f in found + sym))}
