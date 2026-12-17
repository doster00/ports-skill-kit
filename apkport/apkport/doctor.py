"""Read a log (log.txt / patchlog.txt) and point out known causes with the fix."""
import re

SIGNATURES = [
    ("armhf-missing", r"ld-linux-armhf\.so\.3.*(No such file|not found)|cannot execute: required file not found|userland armhf",
     "The binary/player is 32-bit and the firmware has no armhf userland.",
     ["Use the APK's arm64-v8a player (ua_host64), if there is one", "Unity Mono: `pmunity apk --target arm64 --il2cpp`",
      "Or a firmware with armhf libs"]),
    ("elf-class", r"wrong ELF class|ELFCLASS(32|64)|Exec format error",
     "32-bit and 64-bit mix between loader and libraries.",
     ["Check `abi` in android_package.json and the libs in lib/ / libs/", "Run `apkport validate` (architecture audit)"]),
    ("glibc-old", r"version `?GLIBC(XX)?_([0-9.]+)'? not found",
     "The binary was built against a newer glibc than the firmware has.",
     ["Rebuild with a glibc <= 2.30 sysroot (Debian bullseye/buster)", "Or display.system_libs=0 and bundle the right libs in libs/"]),
    ("missing-lib", r"error while loading shared libraries: (\S+?):|cannot open shared object file|dlopen failed: library \"?([^\" ]+)",
     "Library not found.",
     ["If it is an Android lib (libandroid, liblog, libOpenSLES...): the loader is missing the shim",
      "If it is a system lib (SDL2, ALSA...): bundle it in libs/ or install it in the firmware"]),
    ("missing-symbol", r"(cannot locate symbol|undefined symbol:?|unresolved import|UNKNOWN import|symbol lookup error.*undefined symbol:?)\s*\"?([A-Za-z_][\w@.]*)",
     "The game imports a symbol the loader does not provide.",
     ["Add the symbol to the import table (passthrough to glibc, bionic->glibc wrapper or a stub with logging)",
      "A stub that returns made-up success hides the problem: start with a log + a neutral value"]),
    ("mali-egl", r"eglInitialize.*fail|EGL_BAD_\w+|eglCreate(Window)?Surface.*(fail|error)|Could not (initialize|create) (OpenGL|EGL|GLES)|failed to (create|get) (EGL|egl)|libMali|mali.*(mismatch|incompatible|kernel driver)|DDK.*version|Couldn't find matching (render|EGL)",
     "EGL/Mali failure: the libMali bundled in the port does not match this device's kernel driver.",
     ["conf/apkport.ini: display.mali = firmware (replaces the bundled libMali with the system one)",
      "Check the [apkport] line of the log to see whether `mali=` found the firmware blob (e.g. libmali-bifrost-g52-g29p1.so on rk3562)",
      "If the port bundles its own libEGL/libGLES, they are also bypassed with mali=firmware"]),
    ("sdl-video", r"No available video device|Could not initialize SDL|SDL_Init.*fail|kmsdrm.*(not available|fail)|Couldn't create window",
     "SDL could not open video (KMSDRM/Wayland/fbdev).",
     ["display.system_libs = 1 (use the firmware SDL2, which knows the panel and rotation)", "Unity: try UA_DISPLAY=sdl or fbdev in port.env"]),
    ("audio", r"ALSA lib|Couldn't open audio|No such audio device|snd_pcm_open|OpenSL.*(fail|error)|audio.*(init|open).*fail",
     "No audio device.",
     ["display.system_libs = 1 (system ALSA/SDL2)", "Try SDL_AUDIODRIVER=alsa (or pulseaudio/pipewire depending on the firmware) in port.env",
      "Own loader: check the OpenSL ES shim (buffer callback and sample rate)"]),
    ("java-class", r"UNKNOWN class (\S+)|FindClass.*?([\w/$.]+).*(not found|failed)|NoClassDefFoundError|ClassNotFoundException",
     "The game called a Java class that does not exist in the loader (Play Services, billing, ads, analytics...).",
     ["Usually harmless (same as a phone without Play Services)",
      "If the game hangs waiting for a reply: implement that class/method in the adapter's fake JNI"]),
    ("jni-method", r"(GetMethodID|GetStaticMethodID|CallObjectMethod|Call\w+Method).*?(unknown|unimplemented|not found|missing)",
     "JNI method not implemented in the fake JNI.",
     ["Register the method with the requested signature and return the value real Android would return"]),
    ("il2cpp-metadata", r"global-metadata\.dat|il2cpp.*(metadata|initialize).*(fail|invalid|mismatch)|Metadata.*version",
     "Problem with the IL2CPP global-metadata.dat.",
     ["Check that the APK is complete (splits/asset packs/OBB)", "Encrypted metadata: only the game's own libil2cpp can read it; do not swap libil2cpp"]),
    ("obb-data", r"\.obb.*(not found|missing|No such)|Unable to (open|mount).*obb|Failed to (read|load) (data|level|scene)|data\.unity3d.*(not found|fail)|Could not open file .*assets/bin/Data",
     "Game data missing (OBB or asset pack).",
     ["Provide the complete .xapk/.apks or main.<versionCode>.<package>.obb in gamedata/", "Delete .installed and install again"]),
    ("pairip", r"pairip|license ?check|LicenseClient|com\.android\.vending\.licensing",
     "License protection (pairip/LVL) is active.",
     ["Stop. Ask for an unprotected build of the game from the publisher; do not work around the protection"]),
    ("shader", r"(shader|program).{0,40}(compile|link).{0,20}(error|fail)|GLSL.*error|ERROR: 0:\d+|unsupported shader version|Vulkan",
     "Shader rejected by the driver, or a Vulkan-only build.",
     ["The target is GLES 3.x (Mali Bifrost): Vulkan-only builds do not run", "Check #version and the extensions used; glShaderSource hooks in the adapter may fix it"]),
    ("gms-extn", r"EXTN|extension.*(init|load).*fail|Netflix|GooglePlayServices(Extension)?",
     "GameMaker: a native store extension is hanging while the EXTN chunk loads.",
     ["gmloader.json: \"disable_extensions\": true", "Do not remove the extension with UndertaleModTool in a YYC game (corrupts it)"]),
    ("gms-data", r"(game\.droid|data\.win|game\.unx).*(not found|No such)|Unable to find game data",
     "GameMaker: data file not found inside the APK/game.port.",
     ["Check \"apk_path\" in gmloader.json and that the APK has assets/game.droid"]),
    ("oom", r"Out of memory|oom-kill|Killed process|std::bad_alloc|Cannot allocate memory|mmap.*failed|Could not allocate memory",
     "Out of memory.",
     ["conf/apkport.ini: render.scale = 0.75 (ou 0.5), quality.level = low, quality.texture_scale = 2",
      "Enable/increase swap or zram in the firmware"]),
    ("perm", r"Permission denied",
     "No execute/write permission (an exFAT card does not keep +x).",
     ["The launcher chmods the main binary; check the helpers in runtime/ and tools/"]),
    ("readonly-links", r"(symlink|ln:).*(Operation not permitted|Function not implemented)|failed to create symbolic link",
     "The card (exFAT/FAT) does not support symlinks.",
     ["Create links in /tmp (tmpfs), as apkport_libs does, never inside ports/"]),
    ("segfault", r"Segmentation fault|SIGSEGV|signal 11|Bus error|SIGBUS|SIGILL|Illegal instruction",
     "Native crash.",
     ["Look at the LAST useful line before the crash: it tells the phase (relocation, constructor, JNI_OnLoad, first frame, audio)",
      "Crash right after creating the GL context: suspect Mali (display.mali=firmware)",
      "Crash in memcpy/pthread: missing bionic->glibc wrapper (pthread_mutex_t/attr have different sizes)",
      "Run under gdb on the device if available: `gdb --args <binary>` then `bt`"]),
]
SYMPTOMS = {
    "tela-deitada": ("Image sideways/rotated (physical panel is portrait, e.g. RG52 Mini 720x1280).",
                     ["display.rotate = auto e display.system_libs = 1 (glibc/SDL2/ALSA do sistema)", "If it persists: display.rotate = 90 or 270"]),
    "sem-som": ("Game opens without sound.", ["display.system_libs = 1", "SDL_AUDIODRIVER=alsa in port.env", "FMOD/Wwise: check that the ARM .so files and the banks (.bank/.bnk) were installed"]),
    "sem-controle": ("Buttons do not respond.", ["Check SDL_GAMECONTROLLERCONFIG in the log", "Touch game: map the pointer (Unity: UA_POINTER) or keys in the .gptk",
                                              "Own loader: send Android KeyEvent/MotionEvent from the SDL GameController"]),
    "ui-desalinhada": ("UI elements larger/smaller than the rest (e.g. the selector outline).",
                       ["Usually aspect/scale: set render.aspect to the aspect the game was made for (e.g. 16:9)", "Try render.scale = 1.0"]),
    "lento": ("Low performance.", ["render.scale = 0.75 or 0.5", "quality.level = low", "render.fps = 30", "Unity: see the UA_FPS lines in the log to tell whether the limit is GPU or CPU"]),
    "tela-preta": ("Black screen with the process alive.", ["Wrong Mali: display.mali = firmware", "Unity with Frame Pacing: do not turn Swappy off in imported builds",
                                                      "Check that the render size is not larger than the panel"]),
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
            "summary": ("no known signature; read log_tail" if not found and not sym
                        else "; ".join(f["code"] for f in found + sym))}
