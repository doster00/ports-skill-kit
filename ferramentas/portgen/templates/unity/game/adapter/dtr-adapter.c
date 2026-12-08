/* dtr-adapter: LD_PRELOAD para o unity2017-loader (NextOS/GPL-3).
 * Faz o loader carregar libfmod.so / libfmodstudio.so como modulos (o loader so conhece 3),
 * para System.loadLibrary("fmod") e dlsym(FMOD5_*) funcionarem.
 * Gancho: o loader imprime "[sc] modulos carregados, %d relocacoes sem resolver" (ou "[st] modules loaded...") logo depois de
 * carregar/relocar libmain/libunity/libil2cpp (via __fprintf_chk, que passa pela PLT).
 * Depois de "[sc] JNI_OnLoad(libmain.so)" (a JavaVM ja existe) chama o JNI_OnLoad do libfmod.so: sem ele o FMOD
 * nao tem JavaVM e Studio::System::initialize falha com ERR_INTERNAL (inclusive em modo sem som).
 * Tambem faz org/fmod/FMOD.checkInit() devolver true (o FMOD.init(context) do Java nao existe aqui).
 * Build: gcc -O2 -fPIC -shared -nostdlib dtr-adapter.c -o libdtr-adapter.so
 *    ou: clang --target=aarch64-linux-gnu -O2 -fPIC -shared -nostdlib -fuse-ld=lld dtr-adapter.c -o libdtr-adapter.so */
typedef struct _FILE FILE;
typedef __builtin_va_list va_list;
extern void *dlsym(void *, const char *);
extern char *getcwd(char *, unsigned long);
extern char *getenv(const char *);
extern int kill(int, int);
extern int getpid(void);
extern int open(const char *, int, ...);
extern long write(int, const void *, unsigned long);
extern int close(int);
extern void *malloc(unsigned long);
extern int dprintf(int, const char *, ...);
extern int snprintf(char *, unsigned long, const char *, ...);
extern int access(const char *, int);
extern int mprotect(void *, unsigned long, int);
extern int __vfprintf_chk(FILE *, int, const char *, va_list);
/* exportadas pelo loader (weak: o unity6-gles3 pode nao ter as sc_jni_*) */
extern void *nx_load(const char *path, const char *name);
extern void *nx_find_mod(const char *name);
extern int nx_relocate(void *mod);
extern void *nx_lookup_in(void *mod, const char *name);
extern void *sc_jni_vm(void) __attribute__((weak));
extern void *sc_jni_env(void) __attribute__((weak));
extern void *st_jni_vm(void) __attribute__((weak));   /* unity6-gles3 */
extern void *st_jni_env(void) __attribute__((weak));
static void *jni_vm_(void) { return sc_jni_vm ? sc_jni_vm() : (st_jni_vm ? st_jni_vm() : 0); }
static void *jni_env_(void) { return sc_jni_env ? sc_jni_env() : (st_jni_env ? st_jni_env() : 0); }

#define RTLD_NEXT ((void *)-1L)
static const char HOOK_FMT[] = "[sc] modulos carregados, %d relocacoes sem resolver\n";      /* unity2017-loader */
static const char HOOK_FMT_ST[] = "[st] modules loaded, %d relocations unresolved\n";          /* unity6-gles3 */
static const char HOOK_VM[] = "[sc] JNI_OnLoad(libmain.so)";                                  /* prefixo */

static void *fmod_mod;
static int same(const char *a, const char *b);
static int prefix(const char *s, const char *p);

/* ---- troca o endereco de um simbolo exportado por um modulo do loader (o dlsym do loader passa a devolver o nosso).
 * Layout do modulo (nx_lookup_in): +576 base, +600 dynsym, +608 dynstr, +624 nsyms; endereco = base + st_value */
typedef struct { unsigned int name; unsigned char info, other; unsigned short shndx; unsigned long value, size; } elf_sym;

static void *override_symbol(void *mod, const char *name, void *repl)
{
    char *m = (char *)mod;
    elf_sym *syms = *(elf_sym **)(m + 600);
    const char *str = *(const char **)(m + 608);
    unsigned long base = *(unsigned long *)(m + 576), n = *(unsigned long *)(m + 624), i, lo;
    void *orig = nx_lookup_in(mod, name);
    if (!orig || !syms || !str) return 0;
    for (i = 1; i < n; i++) {
        if (!syms[i].shndx || !same(str + syms[i].name, name)) continue;
        lo = (unsigned long)&syms[i] & ~4095UL;
        if (mprotect((void *)lo, 8192, 3) != 0) { dprintf(2, "[dtr/adapter] mprotect dynsym falhou\n"); return 0; }
        syms[i].value = (unsigned long)repl - base;
        dprintf(2, "[dtr/adapter] %s: %p -> %p\n", name, orig, nx_lookup_in(mod, name));
        return orig;
    }
    return 0;
}

/* FMODUnity pede os bancos em "file:///android_asset/X" (lido pelo AAssetManager, que nao existe aqui):
 * redireciona para <pasta>/assets/X, onde o setup.py extraiu os .bank */
static int (*real_load_bank_file)(void *, const char *, unsigned int, void **);
static char assets_dir[1100];

static int my_load_bank_file(void *sys, const char *file, unsigned int flags, void **bank)
{
    static const char pre[] = "file:///android_asset/";
    char path[1400]; int r;
    if (file && prefix(file, pre) && assets_dir[0]) {
        snprintf(path, sizeof path, "%s/%s", assets_dir, file + sizeof pre - 1);
        r = real_load_bank_file(sys, path, flags, bank);
        dprintf(2, "[dtr/fmod] LoadBankFile(%s) -> %d\n", path, r);
        return r;
    }
    return real_load_bank_file(sys, file, flags, bank);
}

static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }
static int prefix(const char *s, const char *p) { while (*p && *s == *p) { s++; p++; } return !*p; }

static void load_extra(void)
{
    static const char *const libs[] = { "libfmod.so", "libfmodstudio.so", "libfmodL.so", "libfmodstudioL.so", 0 };
    char dir[1024], path[1200];
    void *mods[4], *studio_mod = 0; int n = 0, i, unresolved;
    if (getenv("DTR_NO_FMOD")) return;
    if (!getcwd(dir, sizeof dir)) return;
    for (i = 0; libs[i]; i++) {
        /* so as versoes de release por padrao (as "L" sao de log e nao sao usadas) */
        if (i >= 2 && !getenv("DTR_FMOD_LOGGING")) break;
        snprintf(path, sizeof path, "%s/lib/%s", dir, libs[i]);
        if (access(path, 4) != 0) { dprintf(2, "[dtr/adapter] %s ausente\n", path); continue; }
        if (nx_find_mod(libs[i])) { dprintf(2, "[dtr/adapter] %s ja carregado\n", libs[i]); continue; }
        void *m = nx_load(path, libs[i]);
        dprintf(2, "[dtr/adapter] nx_load(%s) -> %p\n", libs[i], m);
        if (m) mods[n++] = m;
        if (m && i == 0) fmod_mod = m;
        if (m && i == 1) studio_mod = m;
    }
    /* relocar depois de carregar todos (fmodstudio depende de fmod) */
    for (i = 0; i < n; i++) {
        unresolved = nx_relocate(mods[i]);
        dprintf(2, "[dtr/adapter] relocate %p -> %d sem resolver\n", mods[i], unresolved);
    }
    if (studio_mod && !getenv("DTR_NO_BANK_REDIRECT")) {
        snprintf(assets_dir, sizeof assets_dir, "%s/assets", dir);
        real_load_bank_file = (int (*)(void *, const char *, unsigned int, void **))
            override_symbol(studio_mod, "FMOD_Studio_System_LoadBankFile", (void *)my_load_bank_file);
    }
    {   /* DTR_LOAD_LIBS=a.so,b.so: outras bibliotecas do jogo (ex.: Firebase, EOS) como modulos do loader. Sem isso o P/Invoke
         * dessas bibliotecas levanta EntryPointNotFoundException (ex.: 'FirebaseCppApp-12_6_0'); carregadas, as chamadas nativas
         * falham de forma normal (codigo de erro) em vez de derrubar o construtor estatico do jogo. */
        const char *el = getenv("DTR_LOAD_LIBS"); void *xm[16]; int xn = 0, k;
        if (el && *el) {
            char name[200]; int j = 0, e;
            for (e = 0; ; e++) {
                if (el[e] == ',' || el[e] == 0) {
                    name[j] = 0;
                    if (j) {
                        snprintf(path, sizeof path, "%s/lib/%s", dir, name);
                        if (access(path, 4) != 0) dprintf(2, "[dtr/adapter] %s ausente\n", path);
                        else if (nx_find_mod(name)) dprintf(2, "[dtr/adapter] %s ja carregado\n", name);
                        else { void *m = nx_load(path, name); dprintf(2, "[dtr/adapter] nx_load(%s) -> %p\n", name, m); if (m && xn < 16) xm[xn++] = m; }
                    }
                    j = 0; if (!el[e]) break;
                } else if (j < 199) name[j++] = el[e];
            }
            for (k = 0; k < xn; k++) dprintf(2, "[dtr/adapter] relocate %p -> %d sem resolver\n", xm[k], nx_relocate(xm[k]));
        }
    }
}

/* ---- ganchos na tabela JNI (JNINativeInterface):
 *  org/fmod/FMOD.checkInit()Z -> true
 *  getPackageCodePath / ApplicationInfo.sourceDir -> o APK (o loader devolve "" e o Unity monta "jar:file://!/assets",
 *    entao os bancos do FMOD dao 404). APK: DTR_APK=/caminho ou o primeiro *.apk da pasta. Desligar: DTR_NO_APK_PATH=1
 *  org/fmod/AudioDevice.init/write (saida AudioTrack do FMOD) -> fila de audio do SDL. Desligar: DTR_NO_FMOD_AUDIO=1 */
enum {
    J_GET_METHOD_ID = 33, J_CALL_OBJ = 34, J_CALL_OBJ_V = 35, J_CALL_OBJ_A = 36, J_CALL_BOOL = 37, J_CALL_BOOL_V = 38, J_CALL_BOOL_A = 39,
    J_CALL_INT = 49, J_CALL_INT_V = 50, J_CALL_INT_A = 51, J_CALL_VOID = 61, J_CALL_VOID_V = 62, J_CALL_VOID_A = 63,
    J_GET_FIELD_ID = 94, J_GET_OBJECT_FIELD = 95,
    J_GET_STATIC_METHOD_ID = 113, J_CALL_STATIC_BOOL = 117, J_CALL_STATIC_BOOL_V = 118, J_CALL_STATIC_BOOL_A = 119,
    J_NEW_STRING_UTF = 167, J_GET_BYTE_ARRAY_ELEMENTS = 184, J_RELEASE_BYTE_ARRAY_ELEMENTS = 192,
    J_TABLE_END = 200
};
typedef void *(*get_mid_t)(void *, void *, const char *, const char *);
typedef unsigned char (*call_bool_v_t)(void *, void *, void *, va_list);
typedef unsigned char (*call_bool_a_t)(void *, void *, void *, const void *);
typedef void (*call_void_v_t)(void *, void *, void *, va_list);
typedef void (*call_void_a_t)(void *, void *, void *, const void *);
typedef void *(*get_obj_field_t)(void *, void *, void *);
typedef void *(*new_string_t)(void *, const char *);
typedef signed char *(*get_bytes_t)(void *, void *, unsigned char *);
typedef void (*release_bytes_t)(void *, void *, signed char *, int);
static get_mid_t real_get_mid, real_get_static_mid, real_get_fid;
static call_bool_v_t real_call_bool_v, real_call_static_bool_v;
static call_bool_a_t real_call_bool_a, real_call_static_bool_a;
static call_void_v_t real_call_void_v;
static call_void_a_t real_call_void_a;
static get_obj_field_t real_get_obj_field;
typedef void *(*call_obj_v_t)(void *, void *, void *, va_list);
typedef void *(*call_obj_a_t)(void *, void *, void *, const void *);
static call_obj_v_t real_call_obj_v;
static call_obj_a_t real_call_obj_a;
typedef void *(*find_class_t)(void *, const char *);
static find_class_t real_find_class;
static void *act_thread_mid, *act_thread_cls, *app_mid, *loadclass_mid, *loader_mid, *appctx_mid;
static void *my_find_class(void *env, const char *name)
{
    void *r = real_find_class(env, name);
    if (name && same(name, "android/app/ActivityThread")) act_thread_cls = r;
    dprintf(2, "[dtr/jni] FindClass(%s) -> %p\n", name ? name : "(null)", r);
    return r;
}
static void *checkinit_mid, *ad_init_mid, *ad_write_mid, *srcdir_fid, *pubsrcdir_fid;
static void *codepath_mids[8];
static int n_codepath_mids;
/* KeyEvent.getKeyCode: DTR_KEYMAP="de:para,de:para" troca keycodes Android antes do Unity ver.
 * Ex.: DTR_KEYMAP=103:96 faz o RB (BUTTON_R1) virar A (BUTTON_A). Padrao: sem troca.
 * DTR_KEYTRACE=1 registra cada keycode lido ("[dtr/key] keycode N") */
typedef int (*call_int_v_t)(void *, void *, void *, va_list);
typedef int (*call_int_a_t)(void *, void *, void *, const void *);
static call_int_v_t real_call_int_v;
static call_int_a_t real_call_int_a;
static void *keycode_mid;
/* MotionEvent.getAxisValue(eixo): DTR_AXISTRACE=1 registra cada eixo que o jogo pede e o valor ("[dtr/axis]"); DTR_AXISMAP="de:para,..."
 * responde o eixo "para" quando o jogo pede o eixo "de" (ex.: 23:17,22:18 = BRAKE/GAS leem os gatilhos LTRIGGER/RTRIGGER). */
typedef float (*call_float_v_t)(void *, void *, void *, va_list);
typedef float (*call_float_a_t)(void *, void *, void *, const void *);
static call_float_v_t real_call_float_v; static call_float_a_t real_call_float_a;
static void *axis_mid, *axis_mid2; static int axis_trace, axis_map[8][2], n_axis_map; static unsigned long axis_seen, axis_nonzero;
/* DTR_INPUT_IDS=1: android.hardware.input.InputManager.getInputDeviceIds() devolve {0,1}. O loader publica a tela de toque (id 0) e o
 * gamepad (id 1), mas nao implementa essa chamada (devolve nulo): o Input System do Unity pergunta por ela, nao ve controle algum e
 * ignora os botoes. Desligado por padrao (outros jogos leem o controle por outro caminho). */
/* String.getBytes(charset): o Unity le cada texto do PlayerPrefs por ela e o loader nao a implementa (devolve nulo). Sem isto todo
 * texto salvo volta vazio: a 1a abertura funciona (save vazio) e as seguintes quebram ao ler o save. DTR_NO_STRBYTES=1 desliga. */
static void *strbytes_mid;
static void *inputids_mid, *inputdev_mid;
static int want_input_ids;
static int keytrace, last_key = -1, keymap[16][2], n_keymap;

static void parse_keymap(void)
{
    const char *s = getenv("DTR_KEYMAP");
    while (s && *s && n_keymap < 16) {
        int a = 0, b = 0;
        while (*s >= '0' && *s <= '9') a = a * 10 + *s++ - '0';
        if (*s++ != ':') break;
        while (*s >= '0' && *s <= '9') b = b * 10 + *s++ - '0';
        keymap[n_keymap][0] = a; keymap[n_keymap][1] = b; n_keymap++;
        dprintf(2, "[dtr/key] keycode %d -> %d\n", a, b);
        if (*s == ',') s++;
    }
}

static int log_key(void *mid, int r)
{
    int i;
    if (!mid || mid != keycode_mid) return r;
    if (keytrace && (r != last_key || getenv("DTR_KEYTRACE")[0] == '2')) { last_key = r; dprintf(2, "[dtr/key] keycode %d\n", r); }
    for (i = 0; i < n_keymap; i++) if (keymap[i][0] == r) return keymap[i][1];
    return r;
}

static int my_call_int(void *env, void *obj, void *mid, ...)
{
    va_list ap; int r;
    __builtin_va_start(ap, mid);
    r = real_call_int_v(env, obj, mid, ap);
    __builtin_va_end(ap);
    return log_key(mid, r);
}

static int my_call_int_v(void *env, void *obj, void *mid, va_list ap) { return log_key(mid, real_call_int_v(env, obj, mid, ap)); }
static int my_call_int_a(void *env, void *obj, void *mid, const void *a) { return log_key(mid, real_call_int_a(env, obj, mid, a)); }
static char apk_path[1200];

/* ---- saida de audio: SDL2 (ja carregado pelo loader) */
typedef struct { int freq; unsigned short format; unsigned char channels, silence; unsigned short samples, padding;
                 unsigned int size; void *callback, *userdata; } sdl_spec;
static unsigned int sdl_dev;
static int ad_bytes_per_sec;
static int (*p_SDL_QueueAudio)(unsigned int, const void *, unsigned int);
static unsigned int (*p_SDL_GetQueuedAudioSize)(unsigned int);
static void (*p_SDL_Delay)(unsigned int);

static unsigned char ad_init(int channels, int rate, int a3, int a4)
{
    int (*init_sub)(unsigned int); unsigned int (*open)(const char *, int, const sdl_spec *, sdl_spec *, int);
    void (*pause)(unsigned int, int); const char *(*err)(void);
    sdl_spec want = { 0 };
    dprintf(2, "[dtr/audio] AudioDevice.init(%d, %d, %d, %d)\n", channels, rate, a3, a4);
    if (sdl_dev) return 1;
    init_sub = (int (*)(unsigned int))dlsym(0, "SDL_InitSubSystem");
    open = (unsigned int (*)(const char *, int, const sdl_spec *, sdl_spec *, int))dlsym(0, "SDL_OpenAudioDevice");
    pause = (void (*)(unsigned int, int))dlsym(0, "SDL_PauseAudioDevice");
    err = (const char *(*)(void))dlsym(0, "SDL_GetError");
    p_SDL_QueueAudio = (int (*)(unsigned int, const void *, unsigned int))dlsym(0, "SDL_QueueAudio");
    p_SDL_GetQueuedAudioSize = (unsigned int (*)(unsigned int))dlsym(0, "SDL_GetQueuedAudioSize");
    p_SDL_Delay = (void (*)(unsigned int))dlsym(0, "SDL_Delay");
    if (!init_sub || !open || !pause || !p_SDL_QueueAudio || !p_SDL_GetQueuedAudioSize || !p_SDL_Delay) {
        dprintf(2, "[dtr/audio] SDL2 nao encontrado\n"); return 0;
    }
    if (init_sub(0x10) != 0) { dprintf(2, "[dtr/audio] SDL_InitSubSystem(audio): %s\n", err ? err() : "?"); return 0; }
    want.freq = rate > 0 ? rate : 48000;
    want.format = 0x8010; /* AUDIO_S16LSB: o AudioTrack do FMOD usa PCM 16 bits */
    want.channels = channels > 0 ? channels : 2;
    want.samples = 1024;
    sdl_dev = open(0, 0, &want, 0, 0);
    if (!sdl_dev) { dprintf(2, "[dtr/audio] SDL_OpenAudioDevice: %s\n", err ? err() : "?"); return 0; }
    ad_bytes_per_sec = want.freq * want.channels * 2;
    pause(sdl_dev, 0);
    dprintf(2, "[dtr/audio] SDL aberto: dev %u, %d Hz, %d canais\n", sdl_dev, want.freq, want.channels);
    return 1;
}

static void ad_write(void *env, void *arr, int len)
{
    void **tab = *(void ***)env;
    signed char *p;
    if (!sdl_dev || !arr || len <= 0) return;
    p = ((get_bytes_t)tab[J_GET_BYTE_ARRAY_ELEMENTS])(env, arr, 0);
    if (!p) return;
    /* o AudioTrack.write bloqueia; o FMOD depende disso para o ritmo da mixagem: segura ~60 ms na fila */
    while (p_SDL_GetQueuedAudioSize(sdl_dev) > (unsigned int)(ad_bytes_per_sec / 16)) p_SDL_Delay(2);
    p_SDL_QueueAudio(sdl_dev, p, (unsigned int)len);
    ((release_bytes_t)tab[J_RELEASE_BYTE_ARRAY_ELEMENTS])(env, arr, p, 2 /* JNI_ABORT */);
}

static float axis_value(void *env, void *obj, void *mid, int axis, float v)
{
    int i;
    for (i = 0; i < n_axis_map; i++) if (axis_map[i][0] == axis) {
        long arg[2] = { axis_map[i][1], 0 };   /* jvalue[0] = eixo, jvalue[1] = ponteiro 0 */
        v = real_call_float_a(env, obj, mid, arg);
        break;
    }
    if (axis_trace && axis >= 0 && axis < 64) {
        if (!((axis_seen >> axis) & 1UL)) { axis_seen |= 1UL << axis; dprintf(2, "[dtr/axis] jogo pede o eixo %d\n", axis); }
        if (v != 0.0f && !((axis_nonzero >> axis) & 1UL)) { axis_nonzero |= 1UL << axis; dprintf(2, "[dtr/axis] eixo %d com valor %f\n", axis, (double)v); }
        {   /* maximo e minimo de cada eixo: registra quando muda por mais de 0,1 */
            static float mx[64], mn[64];
            if (v > mx[axis] + 0.1f) { mx[axis] = v; dprintf(2, "[dtr/axis] eixo %d maximo %f\n", axis, (double)v); }
            if (v < mn[axis] - 0.1f) { mn[axis] = v; dprintf(2, "[dtr/axis] eixo %d minimo %f\n", axis, (double)v); }
        }
    }
    return v;
}
static float my_call_float_v(void *env, void *obj, void *mid, va_list ap)
{
    float v = real_call_float_v(env, obj, mid, ap);
    if (mid && (mid == axis_mid || mid == axis_mid2)) { va_list cp; int axis; __builtin_va_copy(cp, ap); axis = __builtin_va_arg(cp, int); __builtin_va_end(cp); v = axis_value(env, obj, mid, axis, v); }
    return v;
}
static float my_call_float(void *env, void *obj, void *mid, ...)
{
    va_list ap; float v;
    __builtin_va_start(ap, mid);
    v = my_call_float_v(env, obj, mid, ap);
    __builtin_va_end(ap);
    return v;
}
static float my_call_float_a(void *env, void *obj, void *mid, const void *args)
{
    float v = real_call_float_a(env, obj, mid, args);
    if (mid && (mid == axis_mid || mid == axis_mid2) && args) v = axis_value(env, obj, mid, *(const int *)args, v);
    return v;
}

static void *my_get_method_id(void *env, void *cls, const char *name, const char *sig)
{
    void *mid = real_get_mid(env, cls, name, sig);
    if (real_find_class != 0) dprintf(2, "[dtr/jni] GetMethodID(%s %s) -> %p\n", name, sig, mid);
    if (same(name, "getApplication")) app_mid = mid;
    else if (same(name, "getClassLoader")) loader_mid = mid;
    else if (same(name, "getApplicationContext")) appctx_mid = mid;
    else if (same(name, "loadClass") && same(sig, "(Ljava/lang/String;)Ljava/lang/Class;")) loadclass_mid = mid;
    if (same(name, "init") && same(sig, "(IIII)Z")) ad_init_mid = mid;
    else if (same(name, "write") && same(sig, "([BI)V")) ad_write_mid = mid;
    else if (same(name, "getKeyCode") && same(sig, "()I")) keycode_mid = mid;
    else if (same(name, "getAxisValue") && (same(sig, "(I)F") || same(sig, "(II)F")) && (axis_trace || n_axis_map)) {
        if (same(sig, "(I)F")) axis_mid = mid; else axis_mid2 = mid;
        if (axis_trace) dprintf(2, "[dtr/axis] GetMethodID(getAxisValue %s)\n", sig);
    }
    else if (same(name, "getBytes") && same(sig, "(Ljava/lang/String;)[B") && !getenv("DTR_NO_STRBYTES")) strbytes_mid = mid;
    else if (same(name, "getInputDeviceIds") && same(sig, "()[I")) inputids_mid = mid;
    else if (same(name, "getInputDevice") && same(sig, "(I)Landroid/view/InputDevice;")) inputdev_mid = mid;
    else if (apk_path[0] && same(sig, "()Ljava/lang/String;") &&
             (same(name, "getPackageCodePath") || same(name, "getPackageResourcePath")) && n_codepath_mids < 8)
        codepath_mids[n_codepath_mids++] = mid;
    return mid;
}

static int is_codepath(void *mid)
{
    int i;
    for (i = 0; mid && i < n_codepath_mids; i++) if (codepath_mids[i] == mid) return 1;
    return 0;
}

static void *apk_string(void *env)
{
    dprintf(2, "[dtr/adapter] getPackageCodePath -> %s\n", apk_path);
    return ((new_string_t)(*(void ***)env)[J_NEW_STRING_UTF])(env, apk_path);
}

static void *string_bytes(void *env, void *str)
{
    void **t = *(void ***)env; const char *c; void *arr; int n = 0; static int logged;
    if (!str) return 0;
    c = ((const char *(*)(void *, void *, void *))t[169])(env, str, 0);                              /* GetStringUTFChars */
    if (!c) return 0;
    while (c[n]) n++;
    arr = ((void *(*)(void *, int))t[176])(env, n);                                                  /* NewByteArray */
    if (arr && n) ((void (*)(void *, void *, int, int, const void *))t[208])(env, arr, 0, n, c);     /* SetByteArrayRegion */
    if (logged < 3) { logged++; dprintf(2, "[dtr/jni] String.getBytes -> %d bytes (%p)\n", n, arr); }
    ((void (*)(void *, void *, const char *))t[170])(env, str, c);                                   /* ReleaseStringUTFChars */
    return arr;
}

static void *input_ids(void *env)
{
    void **t = *(void ***)env; int ids[2] = {0, 1}; static int logged;
    void *arr = ((void *(*)(void *, int))t[179])(env, 2);                                           /* NewIntArray */
    if (arr) ((void (*)(void *, void *, int, int, const int *))t[211])(env, arr, 0, 2, ids);        /* SetIntArrayRegion */
    if (!logged) { logged = 1; dprintf(2, "[dtr/input] InputManager.getInputDeviceIds() -> {0,1} (%p)\n", arr); }
    return arr;
}

/* InputManager.getInputDevice(id): o loader so implementa a versao estatica InputDevice.getDevice(id); repassa para ela */
static void *input_device(void *env, int id)
{
    void **t = *(void ***)env; static void *cls, *smid; void *r = 0; static int logged;
    if (!cls) cls = ((find_class_t)t[6])(env, "android/view/InputDevice");
    if (cls && !smid && real_get_static_mid) smid = real_get_static_mid(env, cls, "getDevice", "(I)Landroid/view/InputDevice;");
    if (cls && smid) r = ((void *(*)(void *, void *, void *, ...))t[114])(env, cls, smid, id);          /* CallStaticObjectMethod */
    if (logged < 3) { logged++; dprintf(2, "[dtr/input] InputManager.getInputDevice(%d) -> %p\n", id, r); }
    return r;
}

static void *my_call_obj_v(void *env, void *obj, void *mid, va_list ap);
static void *my_call_obj(void *env, void *obj, void *mid, ...)
{
    va_list ap; void *r;
    if (is_codepath(mid)) return apk_string(env);
    if (mid && mid == strbytes_mid) return string_bytes(env, obj);
    if (want_input_ids && mid && mid == inputids_mid) return input_ids(env);
    __builtin_va_start(ap, mid);
    r = my_call_obj_v(env, obj, mid, ap);
    __builtin_va_end(ap);
    return r;
}

/* objetos "falsos" para o EOS (ver DTR_JNI_FINDLOG): Application/ClassLoader/Context = jclass de ActivityThread (so precisam ser
 * nao nulos); ClassLoader.loadClass("a.b.C") = FindClass("a/b/C"), que o loader sabe responder. */
static void *obj_fixup(void *env, void *mid, void *r, void *arg0)
{
    if (r || !mid || !act_thread_cls) return r;
    if (mid == app_mid || mid == loader_mid || mid == appctx_mid) return act_thread_cls;
    if (mid == loadclass_mid && arg0) {
        void **t = *(void ***)env;
        const char *s = ((const char *(*)(void *, void *, void *))t[169])(env, arg0, 0);
        char nm[256]; int i;
        if (!s) return r;
        for (i = 0; s[i] && i < 255; i++) nm[i] = s[i] == '.' ? '/' : s[i];
        nm[i] = 0;
        r = real_find_class(env, nm);
        dprintf(2, "[dtr/jni] loadClass(%s) -> %p\n", nm, r);
        return r;
    }
    return r;
}

static void *my_call_obj_v(void *env, void *obj, void *mid, va_list ap)
{
    void *r, *arg0 = 0;
    if (is_codepath(mid)) return apk_string(env);
    if (mid && mid == strbytes_mid) return string_bytes(env, obj);
    if (want_input_ids && mid && mid == inputids_mid) return input_ids(env);
    if (want_input_ids && mid && mid == inputdev_mid) { va_list cp; int id; __builtin_va_copy(cp, ap); id = __builtin_va_arg(cp, int); __builtin_va_end(cp); return input_device(env, id); }
    if (real_find_class != 0 && mid && mid == loadclass_mid) { va_list cp; __builtin_va_copy(cp, ap); arg0 = __builtin_va_arg(cp, void *); __builtin_va_end(cp); }
    r = real_call_obj_v(env, obj, mid, ap);
    if (real_find_class != 0) {
        r = obj_fixup(env, mid, r, arg0);
        dprintf(2, "[dtr/jni] CallObjectMethod(mid %p) -> %p\n", mid, r);
    }
    return r;
}

static void *my_call_obj_a(void *env, void *obj, void *mid, const void *args)
{
    void *r;
    if (is_codepath(mid)) return apk_string(env);
    if (mid && mid == strbytes_mid) return string_bytes(env, obj);
    if (want_input_ids && mid && mid == inputids_mid) return input_ids(env);
    if (want_input_ids && mid && mid == inputdev_mid && args) return input_device(env, *(const int *)args);
    r = real_call_obj_a(env, obj, mid, args);
    if (real_find_class != 0) {
        r = obj_fixup(env, mid, r, mid && mid == loadclass_mid && args ? ((void *const *)args)[0] : 0);
        dprintf(2, "[dtr/jni] CallObjectMethodA(mid %p) -> %p\n", mid, r);
    }
    return r;
}

/* campos estaticos desconhecidos (ex.: enum EOSLog$Level.Fatal): id "falso" e, ao ler, o proprio jclass como objeto nao nulo */
static char fake_fids[32];
static int n_fake_fids;
typedef void *(*get_sfid_t)(void *, void *, const char *, const char *);
typedef void *(*get_sobj_t)(void *, void *, void *);
static get_sfid_t real_get_sfid;
static get_sobj_t real_get_sobj;
static void *my_get_sfid(void *env, void *cls, const char *name, const char *sig)
{
    void *r = real_get_sfid(env, cls, name, sig);
    if (!r && n_fake_fids < 32) r = &fake_fids[n_fake_fids++];
    dprintf(2, "[dtr/jni] GetStaticFieldID(%s %s) -> %p\n", name, sig, r);
    return r;
}
static void *my_get_sobj(void *env, void *cls, void *fid)
{
    if ((char *)fid >= fake_fids && (char *)fid < fake_fids + sizeof fake_fids) { dprintf(2, "[dtr/jni] GetStaticObjectField(fake %p) -> cls\n", fid); return cls; }
    {
        void *r = real_get_sobj(env, cls, fid);
        if (!r) r = cls;   /* enum Java (ex.: EOSLog$Level.FATAL): qualquer objeto nao nulo serve */
        dprintf(2, "[dtr/jni] GetStaticObjectField(fid %p) -> %p\n", fid, r);
        return r;
    }
}

/* ActivityThread.currentActivityThread() devolve null no loader; o EOS (libEOSSDK) usa isso para achar o Application e o ClassLoader.
 * DTR_JNI_FINDLOG=1 registra as chamadas; devolve o proprio jclass de ActivityThread como objeto "falso" nao nulo. */
typedef void *(*cso_v_t)(void *, void *, void *, va_list);
typedef void *(*cso_a_t)(void *, void *, void *, const void *);
static cso_v_t real_cso_v;
static cso_a_t real_cso_a;
static void *fix_cso(void *mid, void *r, const char *tag)
{
    if (!r && mid && mid == act_thread_mid && act_thread_cls) r = act_thread_cls;
    dprintf(2, "[dtr/jni] %s(mid %p) -> %p\n", tag, mid, r);
    return r;
}
static void *my_cso_v(void *env, void *cls, void *mid, va_list ap) { return fix_cso(mid, real_cso_v(env, cls, mid, ap), "CallStaticObjectMethodV"); }
static void *my_cso_a(void *env, void *cls, void *mid, const void *args) { return fix_cso(mid, real_cso_a(env, cls, mid, args), "CallStaticObjectMethodA"); }
static void *my_cso(void *env, void *cls, void *mid, ...)
{
    va_list ap; void *r;
    __builtin_va_start(ap, mid);
    r = real_cso_v(env, cls, mid, ap);
    __builtin_va_end(ap);
    return fix_cso(mid, r, "CallStaticObjectMethod");
}

static void *my_get_field_id(void *env, void *cls, const char *name, const char *sig)
{
    void *fid = real_get_fid(env, cls, name, sig);
    if (same(sig, "Ljava/lang/String;")) {
        if (same(name, "sourceDir")) srcdir_fid = fid;
        else if (same(name, "publicSourceDir")) pubsrcdir_fid = fid;
    }
    return fid;
}

static void *my_get_obj_field(void *env, void *obj, void *fid)
{
    if (fid && apk_path[0] && (fid == srcdir_fid || fid == pubsrcdir_fid)) {
        dprintf(2, "[dtr/adapter] ApplicationInfo.sourceDir -> %s\n", apk_path);
        return ((new_string_t)(*(void ***)env)[J_NEW_STRING_UTF])(env, apk_path);
    }
    return real_get_obj_field(env, obj, fid);
}

static unsigned char my_call_bool_obj(void *env, void *obj, void *mid, ...)
{
    va_list ap; unsigned char r;
    __builtin_va_start(ap, mid);
    if (mid && mid == ad_init_mid) {
        int a = __builtin_va_arg(ap, int), b = __builtin_va_arg(ap, int), c = __builtin_va_arg(ap, int), d = __builtin_va_arg(ap, int);
        r = ad_init(a, b, c, d);
    } else r = real_call_bool_v(env, obj, mid, ap);
    __builtin_va_end(ap);
    return r;
}

static unsigned char my_call_bool_obj_v(void *env, void *obj, void *mid, va_list ap)
{
    if (mid && mid == ad_init_mid) {
        int a = __builtin_va_arg(ap, int), b = __builtin_va_arg(ap, int), c = __builtin_va_arg(ap, int), d = __builtin_va_arg(ap, int);
        return ad_init(a, b, c, d);
    }
    return real_call_bool_v(env, obj, mid, ap);
}

static unsigned char my_call_bool_obj_a(void *env, void *obj, void *mid, const void *args)
{
    const long long *v = (const long long *)args; /* jvalue = 8 bytes */
    if (mid && mid == ad_init_mid) return ad_init((int)v[0], (int)v[1], (int)v[2], (int)v[3]);
    return real_call_bool_a(env, obj, mid, args);
}

static void my_call_void(void *env, void *obj, void *mid, ...)
{
    va_list ap;
    __builtin_va_start(ap, mid);
    if (mid && mid == ad_write_mid) {
        void *arr = __builtin_va_arg(ap, void *); int len = __builtin_va_arg(ap, int);
        ad_write(env, arr, len);
    } else real_call_void_v(env, obj, mid, ap);
    __builtin_va_end(ap);
}

static void my_call_void_v(void *env, void *obj, void *mid, va_list ap)
{
    if (mid && mid == ad_write_mid) {
        void *arr = __builtin_va_arg(ap, void *); int len = __builtin_va_arg(ap, int);
        ad_write(env, arr, len);
        return;
    }
    real_call_void_v(env, obj, mid, ap);
}

static void my_call_void_a(void *env, void *obj, void *mid, const void *args)
{
    const long long *v = (const long long *)args;
    if (mid && mid == ad_write_mid) { ad_write(env, (void *)v[0], (int)v[1]); return; }
    real_call_void_a(env, obj, mid, args);
}

static void *my_get_static_mid(void *env, void *cls, const char *name, const char *sig)
{
    void *mid = real_get_static_mid(env, cls, name, sig);
    if (real_find_class != 0) dprintf(2, "[dtr/jni] GetStaticMethodID(%s %s) -> %p\n", name, sig, mid);
    if (same(name, "currentActivityThread")) act_thread_mid = mid;
    if (same(name, "checkInit") && same(sig, "()Z")) {
        checkinit_mid = mid;
        dprintf(2, "[dtr/adapter] FMOD.checkInit -> mid %p (vai devolver true)\n", mid);
    }
    return mid;
}

static unsigned char my_call_bool(void *env, void *cls, void *mid, ...)
{
    va_list ap; unsigned char r;
    if (mid && mid == checkinit_mid) return 1;
    __builtin_va_start(ap, mid);
    r = real_call_static_bool_v(env, cls, mid, ap);
    __builtin_va_end(ap);
    return r;
}

static unsigned char my_call_bool_v(void *env, void *cls, void *mid, va_list ap)
{
    if (mid && mid == checkinit_mid) return 1;
    return real_call_static_bool_v(env, cls, mid, ap);
}

static unsigned char my_call_bool_a(void *env, void *cls, void *mid, const void *args)
{
    if (mid && mid == checkinit_mid) return 1;
    return real_call_static_bool_a(env, cls, mid, args);
}

/* sem DTR_APK (o launch.sh passa o APK preparado): primeiro *.apk da pasta do port */
extern void *opendir(const char *);
extern void *readdir(void *);
extern int closedir(void *);

static void find_apk(const char *dir)
{
    void *d = opendir(dir), *e;
    if (!d) return;
    while ((e = readdir(d))) {
        const char *n = (const char *)e + 19; /* glibc aarch64: d_ino, d_off, d_reclen, d_type, d_name */
        const char *p = n;
        while (*p) p++;
        if (p - n > 4 && p[-4] == '.' && (p[-3] | 32) == 'a' && (p[-2] | 32) == 'p' && (p[-1] | 32) == 'k') {
            snprintf(apk_path, sizeof apk_path, "%s/%s", dir, n);
            break;
        }
    }
    closedir(d);
}

static void patch_jni_table(void *env)
{
    void **tab = *(void ***)env;
    unsigned long lo = (unsigned long)tab & ~4095UL;
    unsigned long hi = ((unsigned long)&tab[J_TABLE_END] + 4095UL) & ~4095UL;
    char dir[1024]; const char *apk = getenv("DTR_APK");
    if (mprotect((void *)lo, hi - lo, 3) != 0) { dprintf(2, "[dtr/adapter] mprotect da tabela JNI falhou\n"); return; }
    real_get_static_mid = (get_mid_t)tab[J_GET_STATIC_METHOD_ID];
    real_call_static_bool_v = (call_bool_v_t)tab[J_CALL_STATIC_BOOL_V];
    real_call_static_bool_a = (call_bool_a_t)tab[J_CALL_STATIC_BOOL_A];
    tab[J_GET_STATIC_METHOD_ID] = (void *)my_get_static_mid;
    tab[J_CALL_STATIC_BOOL] = (void *)my_call_bool;
    tab[J_CALL_STATIC_BOOL_V] = (void *)my_call_bool_v;
    tab[J_CALL_STATIC_BOOL_A] = (void *)my_call_bool_a;
    dprintf(2, "[dtr/adapter] tabela JNI %p: checkInit interceptado\n", (void *)tab);
    if (!getenv("DTR_NO_APK_PATH")) {
        if (apk) snprintf(apk_path, sizeof apk_path, "%s", apk);
        else if (getcwd(dir, sizeof dir)) find_apk(dir);
        if (apk_path[0] && access(apk_path, 4) != 0) { dprintf(2, "[dtr/adapter] %s ausente: sourceDir sem mudanca\n", apk_path); apk_path[0] = 0; }
        if (apk_path[0]) {
            real_get_fid = (get_mid_t)tab[J_GET_FIELD_ID];
            real_get_obj_field = (get_obj_field_t)tab[J_GET_OBJECT_FIELD];
            real_call_obj_v = (call_obj_v_t)tab[J_CALL_OBJ_V];
            real_call_obj_a = (call_obj_a_t)tab[J_CALL_OBJ_A];
            tab[J_GET_FIELD_ID] = (void *)my_get_field_id;
            tab[J_GET_OBJECT_FIELD] = (void *)my_get_obj_field;
            tab[J_CALL_OBJ] = (void *)my_call_obj;
            tab[J_CALL_OBJ_V] = (void *)my_call_obj_v;
            tab[J_CALL_OBJ_A] = (void *)my_call_obj_a;
        }
    }
    if (getenv("DTR_JNI_FINDLOG")) {   /* diagnostico: registra cada FindClass e o que o loader devolve */
        real_find_class = (find_class_t)tab[6];
        tab[6] = (void *)my_find_class;
        real_cso_v = (cso_v_t)tab[115]; real_cso_a = (cso_a_t)tab[116];
        real_get_sfid = (get_sfid_t)tab[144]; real_get_sobj = (get_sobj_t)tab[145];
        tab[144] = (void *)my_get_sfid; tab[145] = (void *)my_get_sobj;
        tab[114] = (void *)my_cso; tab[115] = (void *)my_cso_v; tab[116] = (void *)my_cso_a;
    }
    /* GetMethodID: ids do AudioDevice (init/write) e do getPackageCodePath */
    real_get_mid = (get_mid_t)tab[J_GET_METHOD_ID];
    tab[J_GET_METHOD_ID] = (void *)my_get_method_id;
    keytrace = getenv("DTR_KEYTRACE") != 0;
    axis_trace = getenv("DTR_AXISTRACE") != 0;
    {   const char *am = getenv("DTR_AXISMAP");
        while (am && *am && n_axis_map < 8) {
            int a = 0, b = 0;
            while (*am >= '0' && *am <= '9') a = a * 10 + (*am++ - '0');
            if (*am == ':') am++;
            while (*am >= '0' && *am <= '9') b = b * 10 + (*am++ - '0');
            axis_map[n_axis_map][0] = a; axis_map[n_axis_map][1] = b; n_axis_map++;
            if (*am == ',') am++; else break;
        }
    }
    if (axis_trace || n_axis_map) {
        real_call_float_v = (call_float_v_t)tab[56]; real_call_float_a = (call_float_a_t)tab[57];
        tab[55] = (void *)my_call_float; tab[56] = (void *)my_call_float_v; tab[57] = (void *)my_call_float_a;   /* CallFloatMethod/V/A */
        dprintf(2, "[dtr/axis] ganchos de getAxisValue instalados (%d mapeamentos)\n", n_axis_map);
    }
    { const char *ii = getenv("DTR_INPUT_IDS"); want_input_ids = ii && ii[0] == '1'; }
    if (!real_call_obj_v) {   /* String.getBytes e as listas de controles dependem destes ganchos */
        real_call_obj_v = (call_obj_v_t)tab[J_CALL_OBJ_V];
        real_call_obj_a = (call_obj_a_t)tab[J_CALL_OBJ_A];
        tab[J_CALL_OBJ] = (void *)my_call_obj;
        tab[J_CALL_OBJ_V] = (void *)my_call_obj_v;
        tab[J_CALL_OBJ_A] = (void *)my_call_obj_a;
    }
    parse_keymap();
    if (keytrace || n_keymap) {
        real_call_int_v = (call_int_v_t)tab[J_CALL_INT_V];
        real_call_int_a = (call_int_a_t)tab[J_CALL_INT_A];
        tab[J_CALL_INT] = (void *)my_call_int;
        tab[J_CALL_INT_V] = (void *)my_call_int_v;
        tab[J_CALL_INT_A] = (void *)my_call_int_a;
    }
    if (!getenv("DTR_NO_FMOD_AUDIO")) {
        real_call_bool_v = (call_bool_v_t)tab[J_CALL_BOOL_V];
        real_call_bool_a = (call_bool_a_t)tab[J_CALL_BOOL_A];
        real_call_void_v = (call_void_v_t)tab[J_CALL_VOID_V];
        real_call_void_a = (call_void_a_t)tab[J_CALL_VOID_A];
        tab[J_CALL_BOOL] = (void *)my_call_bool_obj;
        tab[J_CALL_BOOL_V] = (void *)my_call_bool_obj_v;
        tab[J_CALL_BOOL_A] = (void *)my_call_bool_obj_a;
        tab[J_CALL_VOID] = (void *)my_call_void;
        tab[J_CALL_VOID_V] = (void *)my_call_void_v;
        tab[J_CALL_VOID_A] = (void *)my_call_void_a;
        dprintf(2, "[dtr/adapter] AudioDevice do FMOD -> SDL\n");
    }
}

static void fmod_jni_onload(void)
{
    int (*onload)(void *, void *);
    void *vm, *env;
    if (getenv("DTR_NO_FMOD_JNI")) return;
    if (!(sc_jni_vm || st_jni_vm) || !(sc_jni_env || st_jni_env)) { dprintf(2, "[dtr/adapter] loader sem sc_jni_vm/st_jni_vm: JNI do FMOD nao iniciado\n"); return; }
    vm = jni_vm_(); env = jni_env_();
    /* a tabela JNI (getPackageCodePath/sourceDir -> APK) e corrigida mesmo sem libfmod */
    if (env) patch_jni_table(env);
    if (fmod_mod) {
        onload = (int (*)(void *, void *))nx_lookup_in(fmod_mod, "JNI_OnLoad");
        if (!onload || !vm) dprintf(2, "[dtr/adapter] JNI_OnLoad do libfmod nao encontrado (vm=%p)\n", vm);
        else dprintf(2, "[dtr/adapter] JNI_OnLoad(libfmod.so) -> %#x\n", onload(vm, 0));
    }
    {   /* DTR_JNI_ONLOAD=a.so,b.so: JNI_OnLoad(vm) de outras bibliotecas carregadas com DTR_LOAD_LIBS. O
         * libEOSSDK.so so guarda a JavaVM se for chamado (senao EOS_Initialize -> AndroidJavaVMNotStored e o servico da plataforma
         * espera o EOS para sempre). */
        const char *el = getenv("DTR_JNI_ONLOAD"); char name[200]; int j = 0, e;
        if (el && *el && vm) for (e = 0; ; e++) {
            if (el[e] == ',' || el[e] == 0) {
                name[j] = 0;
                if (j) {
                    void *m = nx_find_mod(name), *fn = m ? nx_lookup_in(m, "JNI_OnLoad") : 0;
                    if (!fn) dprintf(2, "[dtr/adapter] JNI_OnLoad(%s) nao encontrado (modulo %p)\n", name, m);
                    else dprintf(2, "[dtr/adapter] JNI_OnLoad(%s) -> %#x\n", name, ((int (*)(void *, void *))fn)(vm, 0));
                }
                j = 0; if (!el[e]) break;
            } else if (j < 199) name[j++] = el[e];
        }
    }
}

/* ---- cursor virtual: analogico direito move, R3 (ou DTR_CURSOR_BUTTON=<botao SDL>) toca na tela via sc_jni_touch_event.
 * Desenhado com glScissor+glClear no SDL_GL_SwapWindow (sem shader); o estado do GL e restaurado. Desligar: DTR_NO_CURSOR=1 */
/* sc_jni_touch_event so monta o MotionEvent; quem entrega ao Unity e UnityPlayer.nativeInjectEvent(env, thiz, evento) */
extern void *sc_jni_touch_event(int action, float x, float y) __attribute__((weak));
extern void *sc_jni_native(const char *cls, const char *name) __attribute__((weak));
extern int atoi(const char *);
static unsigned char (*inject_event)(void *, void *, void *);

static void touch(int action, float x, float y)
{
    void *ev = sc_jni_touch_event(action, x, y);
    if (!inject_event && sc_jni_native)
        inject_event = (unsigned char (*)(void *, void *, void *))sc_jni_native("com/unity3d/player/UnityPlayer", "nativeInjectEvent");
    if (ev && inject_event) inject_event(sc_jni_env(), 0, ev);
    else dprintf(2, "[dtr/cursor] toque sem entrega (evento %p, nativeInjectEvent %p)\n", ev, (void *)inject_event);
}
static struct {
    void (*scissor)(int, int, int, int); void (*enable)(unsigned), (*disable)(unsigned); unsigned char (*is_enabled)(unsigned);
    void (*get_iv)(unsigned, int *); void (*get_fv)(unsigned, float *); void (*get_bv)(unsigned, unsigned char *);
    void (*clear_color)(float, float, float, float); void (*clear)(unsigned); void (*bind_fb)(unsigned, unsigned);
    void (*color_mask)(unsigned char, unsigned char, unsigned char, unsigned char);
} gl;
static int cur_init, cur_off, cur_w, cur_h, cur_btn = -5 /* R2: SDL_CONTROLLER_AXIS_TRIGGERRIGHT */, cur_down, cur_idle;
static float cur_x, cur_y;
static void *cur_pad;

static void rect(int x, int y, int w, int h, float r, float g, float b)
{
    gl.scissor(x, cur_h - y - h, w, h);
    gl.clear_color(r, g, b, 1);
    gl.clear(0x4000);
}

static long il_t0; static volatile int cm_close_req; static int fake_mem_mb(void) { return 2048; }
static void cursor_frame(void)
{
    static void *(*pad_open)(int); static short (*axis)(void *, int); static unsigned char (*button)(void *, int);
    static void *(*proc)(const char *);
    int scis_on, box[4], fb; float cc[4]; unsigned char mask[4], pressed; float ax, ay, sp;
    if (!cur_init) {
        const char *b = getenv("DTR_CURSOR_BUTTON");
        cur_init = 1;
        cur_off = getenv("DTR_NO_CURSOR") || !sc_jni_touch_event || !sc_jni_env;
        cur_w = getenv("SC_SCREEN_W") ? atoi(getenv("SC_SCREEN_W")) : 640;
        cur_h = getenv("SC_SCREEN_H") ? atoi(getenv("SC_SCREEN_H")) : 480;
        if (b) cur_btn = same(b, "r2") ? -5 : same(b, "l2") ? -4 : same(b, "r3") ? 8 : atoi(b);
        cur_x = cur_w / 2; cur_y = cur_h / 2; cur_idle = 1000;
        pad_open = (void *(*)(int))dlsym(RTLD_NEXT, "SDL_GameControllerOpen"); /* o real: com DTR_HIDE_PAD o gancho abaixo devolve NULL ao jogo */
        axis = (short (*)(void *, int))dlsym(RTLD_NEXT, "SDL_GameControllerGetAxis"); /* o real, nao o gancho abaixo */
        button = (unsigned char (*)(void *, int))dlsym(0, "SDL_GameControllerGetButton");
        proc = (void *(*)(const char *))dlsym(0, "SDL_GL_GetProcAddress");
        if (!pad_open || !axis || !button || !proc) cur_off = 1;
        else {
            gl.scissor = (void (*)(int, int, int, int))proc("glScissor");
            gl.enable = (void (*)(unsigned))proc("glEnable");
            gl.disable = (void (*)(unsigned))proc("glDisable");
            gl.is_enabled = (unsigned char (*)(unsigned))proc("glIsEnabled");
            gl.get_iv = (void (*)(unsigned, int *))proc("glGetIntegerv");
            gl.get_fv = (void (*)(unsigned, float *))proc("glGetFloatv");
            gl.get_bv = (void (*)(unsigned, unsigned char *))proc("glGetBooleanv");
            gl.clear_color = (void (*)(float, float, float, float))proc("glClearColor");
            gl.clear = (void (*)(unsigned))proc("glClear");
            gl.bind_fb = (void (*)(unsigned, unsigned))proc("glBindFramebuffer");
            gl.color_mask = (void (*)(unsigned char, unsigned char, unsigned char, unsigned char))proc("glColorMask");
            if (!gl.scissor || !gl.clear || !gl.bind_fb || !gl.get_iv || !gl.get_fv || !gl.get_bv || !gl.color_mask) cur_off = 1;
        }
        dprintf(2, "[dtr/cursor] %s (tela %dx%d, clique %s %d)\n", cur_off ? "desligado" : "analogico direito",
                cur_w, cur_h, cur_btn < 0 ? "eixo SDL" : "botao SDL", cur_btn < 0 ? -cur_btn : cur_btn);
    }
    if (cur_off) return;
    if (!cur_pad) { cur_pad = pad_open(0); if (!cur_pad) return; }
    ax = axis(cur_pad, 2) / 32767.0f; ay = axis(cur_pad, 3) / 32767.0f;
    if (ax > -0.2f && ax < 0.2f) ax = 0;
    if (ay > -0.2f && ay < 0.2f) ay = 0;
    if (ax || ay) {
        sp = cur_w / 90.0f;
        cur_x += ax * (ax < 0 ? -ax : ax) * sp * 1.5f + ax * sp * 0.3f;
        cur_y += ay * (ay < 0 ? -ay : ay) * sp * 1.5f + ay * sp * 0.3f;
        if (cur_x < 0) cur_x = 0;
        if (cur_x > cur_w - 1) cur_x = cur_w - 1;
        if (cur_y < 0) cur_y = 0;
        if (cur_y > cur_h - 1) cur_y = cur_h - 1;
        cur_idle = 0;
        if (cur_down) touch(2, cur_x, cur_y);
    } else if (cur_idle < 1000) cur_idle++;
    /* cur_btn < 0: gatilho (eixo SDL -cur_btn, ex.: R2 = 5) passando da metade */
    { /* teste automatico (DTR_AUTOTAP=<quadros entre toques>): toca no centro da tela, sem depender do controle */
        static int at_period = -1, at_n;
        if (at_period < 0) at_period = getenv("DTR_AUTOTAP") ? atoi(getenv("DTR_AUTOTAP")) : 0;
        if (at_period > 0) {
            at_n++;
            if (at_n % at_period == 0) touch(0, cur_w / 2.0f, cur_h / 2.0f);
            else if (at_n % at_period == 4) touch(1, cur_w / 2.0f, cur_h / 2.0f);
        }
    }
    {   /* teste: DTR_TAP=x,y,quadro toca uma vez em (x,y) no quadro indicado (pode repetir com DTR_TAP2) */
        static int tf = -2, tx, ty, tn; static int tf2 = -2, tx2, ty2;
        if (tf == -2) { const char *e = getenv("DTR_TAP"); tf = -1; if (e) sscanf(e, "%d,%d,%d", &tx, &ty, &tf);
                        e = getenv("DTR_TAP2"); tf2 = -1; if (e) sscanf(e, "%d,%d,%d", &tx2, &ty2, &tf2); }
        tn++;
        if (tf > 0) { if (tn == tf) touch(0, (float)tx, (float)ty); else if (tn == tf + 4) touch(1, (float)tx, (float)ty); }
        if (tf2 > 0) { if (tn == tf2) touch(0, (float)tx2, (float)ty2); else if (tn == tf2 + 4) touch(1, (float)tx2, (float)ty2); }
    }
    {   /* teste: DTR_TAPT="seg,x,y;seg,x,y;..." toca em (x,y) quando passarem 'seg' segundos desde o inicio do trace */
        static char spec[256]; static int parsed, np, done[8], st[8]; static int ps[8], px[8], py[8]; static long t0t;
        extern int clock_gettime(int, void *); long tsn[2];
        if (!parsed) { const char *e = getenv("DTR_TAPT"); parsed = 1; if (e) { char *p; int i; for (i = 0; e[i] && i < 255; i++) spec[i] = e[i]; spec[i] = 0;
            for (p = spec; *p && np < 8; ) { sscanf(p, "%d,%d,%d", &ps[np], &px[np], &py[np]); np++; while (*p && *p != ';') p++; if (*p == ';') p++; } } }
        if (np && il_t0) {
            long now; int i; clock_gettime(1, tsn); now = tsn[0] - il_t0; (void)t0t;
            for (i = 0; i < np; i++) {
                if (!done[i] && now >= ps[i]) { done[i] = 1; st[i] = 0; touch(0, (float)px[i], (float)py[i]); dprintf(2, "[dtr/adapter] TAPT %d (%d,%d)\n", ps[i], px[i], py[i]); }
                else if (done[i] == 1 && ++st[i] > 4) { done[i] = 2; touch(1, (float)px[i], (float)py[i]); }
            }
        }
    }
    {   /* SELECT sozinho = pede para fechar a tela de remapeamento (o botao Voltar dela nao responde no port) */
        static int sel_prev; int sel = getenv("DTR_SELECT_CLOSE") && button(cur_pad, 4) && !button(cur_pad, 6);
        if (sel && !sel_prev) cm_close_req = 1;
        sel_prev = sel;
    }
    {   /* captura sob demanda: SELECT + RB grava /tmp/pad-N.ppm (diagnostico de imagem; DTR_NO_PADSHOT=1 desliga) */
        static int cp_prev, cp_n; static void (*readpx)(int, int, int, int, unsigned, unsigned, void *); static unsigned char *buf;
        int cp = !getenv("DTR_NO_PADSHOT") && button(cur_pad, 4) && button(cur_pad, 10) && !button(cur_pad, 6);
        if (cp && !cp_prev && gl.bind_fb && gl.get_iv) {
            int w = (int)cur_w, h = (int)cur_h, fb0 = 0, y; char path[64]; int fd;
            if (!readpx) readpx = (void (*)(int, int, int, int, unsigned, unsigned, void *))proc("glReadPixels");
            if (!buf) buf = (unsigned char *)malloc((unsigned long)w * h * 4);
            if (readpx && buf) {
                gl.get_iv(0x8CA6, &fb0); gl.bind_fb(0x8D40, 0);
                readpx(0, 0, w, h, 0x1908, 0x1401, buf);
                gl.bind_fb(0x8D40, (unsigned)fb0);
                snprintf(path, sizeof path, "/tmp/pad-%d.ppm", ++cp_n);
                fd = open(path, 0x241, 0666);
                if (fd >= 0) {
                    char hd[32]; int hl = snprintf(hd, sizeof hd, "P6\n%d %d\n255\n", w, h); static unsigned char row[4096 * 3];
                    write(fd, hd, hl);
                    for (y = h - 1; y >= 0; y--) { int x; unsigned char *s = buf + (unsigned long)y * w * 4; for (x = 0; x < w && x < 4096; x++) { row[x*3] = s[x*4]; row[x*3+1] = s[x*4+1]; row[x*3+2] = s[x*4+2]; } write(fd, row, (unsigned long)w * 3); }
                    close(fd); dprintf(2, "[dtr/adapter] captura %s\n", path);
                }
            }
        }
        cp_prev = cp;
    }
    /* controle escondido do jogo (DTR_HIDE_PAD): o loader nao ve mais SELECT+START, entao a saida fica aqui (BACK=4, START=6) */
    if (getenv("DTR_HIDE_PAD") && button(cur_pad, 4) && button(cur_pad, 6)) { dprintf(2, "[dtr/adapter] SELECT+START: encerrando\n"); kill(getpid(), 15); }
    pressed = cur_btn < 0 ? axis(cur_pad, -cur_btn) > 16000 : button(cur_pad, cur_btn);
    if (pressed && !cur_down) { cur_down = 1; cur_idle = 0; touch(0, cur_x, cur_y); }
    else if (!pressed && cur_down) { cur_down = 0; touch(1, cur_x, cur_y); }
    if (cur_idle > 180) return; /* some depois de ~3 s parado */

    scis_on = gl.is_enabled(0x0C11);
    gl.get_iv(0x0C10, box); gl.get_iv(0x8CA6, &fb); gl.get_fv(0x0C22, cc); gl.get_bv(0x0C23, mask);
    gl.bind_fb(0x8D40, 0);
    gl.color_mask(1, 1, 1, 1);
    gl.enable(0x0C11);
    {
        int x = (int)cur_x, y = (int)cur_y, s = cur_h / 40 + 4;
        float c = cur_down ? 0.2f : 1.0f;
        rect(x - s - 1, y - 2, 2 * s + 3, 5, 0, 0, 0);
        rect(x - 2, y - s - 1, 5, 2 * s + 3, 0, 0, 0);
        rect(x - s, y - 1, 2 * s + 1, 3, 1, c, c);
        rect(x - 1, y - s, 3, 2 * s + 1, 1, c, c);
    }
    if (!scis_on) gl.disable(0x0C11);
    gl.scissor(box[0], box[1], box[2], box[3]);
    gl.clear_color(cc[0], cc[1], cc[2], cc[3]);
    gl.color_mask(mask[0], mask[1], mask[2], mask[3]);
    gl.bind_fb(0x8D40, (unsigned)fb);
}

/* com o cursor ligado, o analogico direito (eixos 2/3 do SDL, a2/a3 no mapping) e so do cursor: o jogo le 0 */
short SDL_GameControllerGetAxis(void *pad, int a)
{
    static short (*real)(void *, int);
    if (!real) real = (short (*)(void *, int))dlsym(RTLD_NEXT, "SDL_GameControllerGetAxis");
    if ((a == 2 || a == 3) && cur_init && !cur_off) return 0;
    /* gatilho do clique: so e do cursor enquanto ele esta na tela */
    if (cur_btn < 0 && a == -cur_btn && cur_init && !cur_off && cur_idle <= 180) return 0;
    return real(pad, a);
}

short SDL_JoystickGetAxis(void *joy, int a)
{
    static short (*real)(void *, int);
    if (!real) real = (short (*)(void *, int))dlsym(RTLD_NEXT, "SDL_JoystickGetAxis");
    if ((a == 2 || a == 3) && cur_init && !cur_off) return 0;
    return real(joy, a);
}

/* ---- Cutscenes: o Unity pede o video ao Android (sem player neste port). O adaptador decodifica o MP4 com o
 * ffmpeg do sistema (videos/*.mp4, extraidos pelo setup.py), le os quadros RGBA por um pipe e, a cada SDL_GL_SwapWindow,
 * copia o quadro atual para a tela com glBlitFramebuffer. O audio das cutscenes sai do FMOD (evento do proprio jogo).
 * Tudo roda na thread de renderizacao; a thread principal so manda comandos (vp_cmd) e le o estado (vp_state).
 * DTR_NO_VIDEO_PLAY=1 desliga (as cutscenes voltam a ser puladas). DTR_VIDEO_FPS=<n> (padrao 30), DTR_VIDEO_THREADS=<n> (padrao 3). */
extern FILE *popen(const char *, const char *);
extern int pclose(FILE *);
extern int fileno(FILE *);
extern int fcntl(int, int, ...);
extern long read(int, void *, unsigned long);
extern void *calloc(unsigned long, unsigned long);
extern void free(void *);

static char vp_path[600];
static volatile int vp_cmd, vp_state;          /* cmd: 1 inicia, 2 para; state: 0 parado, 1 tocando, 2 fim, 3 falhou */
static FILE *vp_fp; static int vp_fd = -1, vp_w, vp_h, vp_fps = 30, vp_fill; static long vp_idx, vp_t0;
static unsigned char *vp_buf, *vp_cur; static int vp_have_new;
static unsigned vp_tex, vp_fbo; static int vp_gl_ok;
static void (*g_gen_tex)(int, unsigned *), (*g_bind_tex)(unsigned, unsigned), (*g_tex_img)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *);
static void (*g_tex_sub)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *), (*g_tex_par)(unsigned, unsigned, int);
static void (*g_gen_fb)(int, unsigned *), (*g_bind_fb)(unsigned, unsigned), (*g_fb_tex)(unsigned, unsigned, unsigned, unsigned, int);
static void (*g_blit)(int, int, int, int, int, int, int, int, unsigned, unsigned), (*g_get_iv)(unsigned, int *), (*g_active)(unsigned), (*g_pix)(unsigned, int);
static void (*g_enable)(unsigned), (*g_disable)(unsigned), (*g_cmask)(unsigned char, unsigned char, unsigned char, unsigned char), (*g_get_bv)(unsigned, unsigned char *);
static unsigned char (*g_is_en)(unsigned);

static long vp_now_ms(void) { long ts[2]; clock_gettime(1, ts); return ts[0] * 1000 + ts[1] / 1000000; }

static int vp_gl_init(void)
{
    void *(*getp)(const char *) = (void *(*)(const char *))dlsym(0, "SDL_GL_GetProcAddress");
    int sdb = 0, rfb = 0, tb = 0, at = 0;
    if (!getp) return 0;
    g_gen_tex = (void (*)(int, unsigned *))getp("glGenTextures"); g_bind_tex = (void (*)(unsigned, unsigned))getp("glBindTexture");
    g_tex_img = (void (*)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *))getp("glTexImage2D");
    g_tex_sub = (void (*)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *))getp("glTexSubImage2D");
    g_tex_par = (void (*)(unsigned, unsigned, int))getp("glTexParameteri");
    g_gen_fb = (void (*)(int, unsigned *))getp("glGenFramebuffers"); g_bind_fb = (void (*)(unsigned, unsigned))getp("glBindFramebuffer");
    g_fb_tex = (void (*)(unsigned, unsigned, unsigned, unsigned, int))getp("glFramebufferTexture2D");
    g_blit = (void (*)(int, int, int, int, int, int, int, int, unsigned, unsigned))getp("glBlitFramebuffer");
    g_get_iv = (void (*)(unsigned, int *))getp("glGetIntegerv"); g_active = (void (*)(unsigned))getp("glActiveTexture"); g_pix = (void (*)(unsigned, int))getp("glPixelStorei");
    g_enable = (void (*)(unsigned))getp("glEnable"); g_disable = (void (*)(unsigned))getp("glDisable");
    g_cmask = (void (*)(unsigned char, unsigned char, unsigned char, unsigned char))getp("glColorMask");
    g_get_bv = (void (*)(unsigned, unsigned char *))getp("glGetBooleanv"); g_is_en = (unsigned char (*)(unsigned))getp("glIsEnabled");
    if (!g_gen_tex || !g_bind_tex || !g_tex_img || !g_tex_sub || !g_tex_par || !g_gen_fb || !g_bind_fb || !g_fb_tex || !g_blit || !g_get_iv || !g_active || !g_pix || !g_enable || !g_disable || !g_cmask || !g_get_bv || !g_is_en) {
        dprintf(2, "[dtr/vp] funcoes GL ausentes: sem video\n"); return 0; }
    g_get_iv(0x8CA6, &sdb); g_get_iv(0x8CAA, &rfb); g_get_iv(0x8069, &tb); g_get_iv(0x84E0, &at);
    g_gen_tex(1, &vp_tex); g_active(0x84C0); g_bind_tex(0x0DE1, vp_tex);
    g_tex_par(0x0DE1, 0x2801, 0x2600); g_tex_par(0x0DE1, 0x2800, 0x2600); g_tex_par(0x0DE1, 0x2802, 0x812F); g_tex_par(0x0DE1, 0x2803, 0x812F);
    g_pix(0x0CF5, 4);
    g_tex_img(0x0DE1, 0, 0x1908, vp_w, vp_h, 0, 0x1908, 0x1401, 0);
    g_gen_fb(1, &vp_fbo); g_bind_fb(0x8D40, vp_fbo); g_fb_tex(0x8D40, 0x8CE0, 0x0DE1, vp_tex, 0);
    g_bind_tex(0x0DE1, (unsigned)tb); g_active((unsigned)at); g_bind_fb(0x8CA8, (unsigned)rfb); g_bind_fb(0x8CA9, (unsigned)sdb);
    return 1;
}

static void vp_do_stop(void)
{
    if (vp_fp) { pclose(vp_fp); vp_fp = 0; }
    vp_fd = -1; free(vp_buf); free(vp_cur); vp_buf = vp_cur = 0; vp_fill = 0; vp_have_new = 0;
}

static void vp_do_start(void)
{
    char cmd[1000]; const char *sw = getenv("ST_SCREEN_W"), *sh = getenv("ST_SCREEN_H"), *vf = getenv("DTR_VIDEO_FPS"), *th = getenv("DTR_VIDEO_THREADS");
    long long fb;
    vp_do_stop();
    vp_w = sw ? atoi(sw) : 1280; vp_h = sh ? atoi(sh) : 720; vp_fps = vf ? atoi(vf) : 30; if (vp_fps < 5) vp_fps = 30;
    snprintf(cmd, sizeof cmd, "LD_PRELOAD= LD_LIBRARY_PATH= exec ffmpeg -v quiet -nostdin -threads %d -i '%s' -an -vf fps=%d,scale=%d:%d:flags=fast_bilinear -pix_fmt rgba -f rawvideo - 2>/dev/null",
             th ? atoi(th) : 3, vp_path, vp_fps, vp_w, vp_h);
    fb = (long long)vp_w * vp_h * 4;
    vp_buf = (unsigned char *)calloc(1, (unsigned long)fb); vp_cur = (unsigned char *)calloc(1, (unsigned long)fb);
    vp_fp = popen(cmd, "r");
    if (!vp_buf || !vp_cur || !vp_fp) { dprintf(2, "[dtr/vp] popen/alocacao falhou\n"); vp_do_stop(); vp_state = 3; return; }
    vp_fd = fileno(vp_fp); fcntl(vp_fd, 4, 0x800 /* O_NONBLOCK */); fcntl(vp_fd, 1031 /* F_SETPIPE_SZ */, 1048576);
    if (!vp_gl_ok) vp_gl_ok = vp_gl_init();
    if (!vp_gl_ok) { vp_do_stop(); vp_state = 3; return; }
    vp_idx = 0; vp_fill = 0; vp_t0 = vp_now_ms(); vp_state = 1;
    dprintf(2, "[dtr/vp] tocando %s (%dx%d a %d quadros/s)\n", vp_path, vp_w, vp_h, vp_fps);
}

/* chamado a cada troca de buffer (thread de renderizacao) */
static void vp_frame(void)
{
    unsigned long fb; long due; int new_frame = 0;
    {   /* teste: DTR_VIDEO_TEST=<arquivo.mp4> toca esse video 20 s depois de abrir, sem depender do jogo */
        static long first_ms; static int started; const char *tp = getenv("DTR_VIDEO_TEST");
        if (tp && !started) { if (!first_ms) first_ms = vp_now_ms(); if (vp_now_ms() - first_ms > 20000) { started = 1; snprintf(vp_path, sizeof vp_path, "%s", tp); vp_cmd = 1; } }
    }
    if (vp_cmd) { int c = vp_cmd; vp_cmd = 0; if (c == 1) vp_do_start(); else { vp_do_stop(); vp_state = 0; } }
    if (vp_state != 1 && vp_state != 2) return;
    if (!vp_buf) return;
    fb = (unsigned long)vp_w * vp_h * 4;
    due = (vp_now_ms() - vp_t0) * vp_fps / 1000;
    while (vp_state == 1 && vp_idx <= due + 1) {
        long r = read(vp_fd, vp_buf + vp_fill, fb - (unsigned long)vp_fill);
        if (r > 0) {
            vp_fill += (int)r;
            if ((unsigned long)vp_fill < fb) continue;
            vp_fill = 0;
            if (vp_idx >= due - 1) { unsigned char *t = vp_cur; vp_cur = vp_buf; vp_buf = t; new_frame = 1; vp_have_new = 1; }
            vp_idx++;
            if (new_frame) break;
            continue;
        }
        if (r == 0) { vp_state = 2; dprintf(2, "[dtr/vp] fim do video (%ld quadros)\n", vp_idx); }
        break;   /* r < 0: sem dados agora (EAGAIN) */
    }
    if (!vp_have_new) return;
    {   int sdb = 0, rfb = 0, tb = 0, at = 0; unsigned char scis = g_is_en(0x0C11), cm[4];
        g_get_iv(0x8CA6, &sdb); g_get_iv(0x8CAA, &rfb); g_get_iv(0x8069, &tb); g_get_iv(0x84E0, &at); g_get_bv(0x0C23, cm);
        if (new_frame) { g_active(0x84C0); g_bind_tex(0x0DE1, vp_tex); g_pix(0x0CF5, 4); g_tex_sub(0x0DE1, 0, 0, 0, vp_w, vp_h, 0x1908, 0x1401, vp_cur); g_bind_tex(0x0DE1, (unsigned)tb); g_active((unsigned)at); }
        if (scis) g_disable(0x0C11);
        g_cmask(1, 1, 1, 1);
        g_bind_fb(0x8CA8, vp_fbo); g_bind_fb(0x8CA9, 0);
        g_blit(0, 0, vp_w, vp_h, 0, vp_h, vp_w, 0, 0x4000, 0x2600);   /* inverte na vertical: o video vem de cima para baixo */
        {   /* diagnostico: DTR_VP_SHOT=<prefixo> grava o quadro ja desenhado (framebuffer 0) nos quadros 60 e 600 do video */
            const char *sp = getenv("DTR_VP_SHOT");
            static long shot_done; if (sp && new_frame && ((shot_done < 1 && vp_idx >= 60) || (shot_done < 2 && vp_idx >= 400))) { shot_done++;
                static void (*readpx)(int, int, int, int, unsigned, unsigned, void *); char path[300]; int fd, y;
                static unsigned char *px, row[4096 * 3];
                void *(*getp)(const char *) = (void *(*)(const char *))dlsym(0, "SDL_GL_GetProcAddress");
                if (!readpx && getp) readpx = (void (*)(int, int, int, int, unsigned, unsigned, void *))getp("glReadPixels");
                if (!px) px = (unsigned char *)malloc((unsigned long)vp_w * vp_h * 4);
                if (readpx && px) {
                    g_bind_fb(0x8CA8, 0); readpx(0, 0, vp_w, vp_h, 0x1908, 0x1401, px);
                    snprintf(path, sizeof path, "%s.%ld.ppm", sp, vp_idx); fd = open(path, 0x241, 0666);
                    if (fd >= 0) { char hd[32]; int hl = snprintf(hd, sizeof hd, "P6\n%d %d\n255\n", vp_w, vp_h); write(fd, hd, hl);
                        for (y = vp_h - 1; y >= 0; y--) { int x; unsigned char *s = px + (unsigned long)y * vp_w * 4; for (x = 0; x < vp_w && x < 4096; x++) { row[x*3] = s[x*4]; row[x*3+1] = s[x*4+1]; row[x*3+2] = s[x*4+2]; } write(fd, row, (unsigned long)vp_w * 3); }
                        close(fd); dprintf(2, "[dtr/vp] captura %s\n", path); }
                }
            }
        }
        g_bind_fb(0x8CA8, (unsigned)rfb); g_bind_fb(0x8CA9, (unsigned)sdb);
        g_cmask(cm[0], cm[1], cm[2], cm[3]);
        if (scis) g_enable(0x0C11);
    }
}

void SDL_GL_SwapWindow(void *win)
{
    static void (*real)(void *);
    if (!real) real = (void (*)(void *))dlsym(RTLD_NEXT, "SDL_GL_SwapWindow");
    if (!getenv("DTR_NO_VIDEO_PLAY")) vp_frame();
    cursor_frame();
    real(win);
}

/* ---- tabela de semaforos do loader.
 * O loader mapeia cada sem_t do jogo (Bionic, 16 bytes) para um semaforo nativo numa tabela FIXA de 512 entradas, que nunca e
 * liberada (b_sem_destroy e um "return 0"). O Unity 2017 mantem bem mais de 512 semaforos vivos ao carregar a 1a cena; com a
 * tabela cheia o loader loga "semaphore table full" e devolve um semaforo NOVO a cada consulta => ninguem e acordado (deadlock,
 * tela preta). Aqui a funcao de busca/criacao (S) e o b_sem_destroy do loader sao substituidos por uma tabela hash sem limite.
 * Offsets do dtr-loader deste pacote; os bytes sao conferidos antes de gravar (outro loader => nada e alterado).
 * Desligar: DTR_NO_SEMFIX=1 */
extern int pthread_mutex_lock(void *);
extern int pthread_mutex_unlock(void *);
extern int sem_init(void *, int, unsigned);
extern int sem_destroy(void *);
extern int sem_getvalue(void *, int *);
extern int sem_post(void *);
extern void *calloc(unsigned long, unsigned long);
extern void *malloc(unsigned long);
extern void free(void *);
#define LD_NX_LOAD       0x34968UL
#define LD_S             0x36b50UL   /* S(key, valor, criar) -> sem_t* nativo */
#define LD_B_SEM_DESTROY 0x36f30UL
#define LD_CAVE          0x5cd00UL
#define SEM_BUCKETS      4096
typedef struct snode { void *key; void *sem; struct snode *next; } snode;
static snode *sbuck[SEM_BUCKETS];
static char sem_mx[64] __attribute__((aligned(8)));   /* zerado == PTHREAD_MUTEX_INITIALIZER */
static volatile int sem_live, sem_peak, sd_calls;

static unsigned sem_hash(void *key) { return (unsigned)((((unsigned long)key >> 3) * 0x9E3779B97F4A7C15UL) >> 52) & (SEM_BUCKETS - 1); }

static void *my_S(void *key, unsigned value, int create)
{
    unsigned h = sem_hash(key); snode *n; void *sem;
    pthread_mutex_lock(sem_mx);
    for (n = sbuck[h]; n && n->key != key; n = n->next) ;
    if (!n) {
        sem = calloc(1, 32);
        sem_init(sem, 0, value);
        n = (snode *)malloc(sizeof *n);
        n->key = key; n->sem = sem; n->next = sbuck[h]; sbuck[h] = n;
        if (++sem_live > sem_peak) { sem_peak = sem_live; if (sem_peak % 256 == 0) dprintf(2, "[dtr/adapter] semaforos vivos: %d\n", sem_peak); }
    } else if (create) {
        int cur = 0; sem_getvalue(n->sem, &cur);
        while ((unsigned)cur < value) { sem_post(n->sem); cur++; }
    }
    sem = n->sem;
    pthread_mutex_unlock(sem_mx);
    return sem;
}

static int my_sem_destroy(void *key)
{
    unsigned h = sem_hash(key); snode *n, **pp; void *sem = 0;
    pthread_mutex_lock(sem_mx);
    for (pp = &sbuck[h]; (n = *pp) != 0; pp = &n->next)
        if (n->key == key) { *pp = n->next; sem = n->sem; free(n); sem_live--; break; }
    pthread_mutex_unlock(sem_mx);
    sd_calls++;
    if (sd_calls <= 3) dprintf(2, "[dtr/adapter] sem_destroy #%d key=%p achou=%d\n", sd_calls, key, sem != 0);
    if (sem) { sem_destroy(sem); free(sem); }
    return 0;
}

static void flush_icache(void *p, unsigned long n)
{
    unsigned long a, s = (unsigned long)p & ~63UL, e = (unsigned long)p + n;
    for (a = s; a < e; a += 64) __asm__ volatile("dc cvau, %0" :: "r"(a) : "memory");
    __asm__ volatile("dsb ish" ::: "memory");
    for (a = s; a < e; a += 64) __asm__ volatile("ic ivau, %0" :: "r"(a) : "memory");
    __asm__ volatile("dsb ish\n\tisb" ::: "memory");
}

/* grava "ldr x16,#8; br x16; .quad alvo" (16 bytes) em dst */
static int write_jump(unsigned int *dst, unsigned long target)
{
    unsigned long lo = (unsigned long)dst & ~4095UL, hi = ((unsigned long)dst + 16 + 4095UL) & ~4095UL;
    if (mprotect((void *)lo, hi - lo, 7) != 0) return -1;
    dst[0] = 0x58000050u; dst[1] = 0xd61f0200u;
    dst[2] = (unsigned int)(target & 0xffffffffu); dst[3] = (unsigned int)(target >> 32);
    flush_icache(dst, 16);
    mprotect((void *)lo, hi - lo, 5);
    return 0;
}

static void fix_sem_table(void)
{
    char *base; unsigned int *s, *fn, *cave; unsigned long lo, hi;
    if (getenv("DTR_NO_SEMFIX")) return;
    base = (char *)nx_load - LD_NX_LOAD;
    s = (unsigned int *)(base + LD_S); fn = (unsigned int *)(base + LD_B_SEM_DESTROY); cave = (unsigned int *)(base + LD_CAVE);
    if (s[0] != 0xa9ba7bfdu || s[1] != 0x910003fdu || fn[0] != 0x52800000u || fn[1] != 0xd65f03c0u) {
        dprintf(2, "[dtr/adapter] semfix: loader diferente do esperado, nada alterado\n"); return; }
    if (cave[0] || cave[1] || cave[2] || cave[3]) { dprintf(2, "[dtr/adapter] semfix: espaco do desvio ocupado, nada alterado\n"); return; }
    /* b_sem_destroy tem so 8 bytes: desvia (b) para o "cave" (zeros ao fim do texto), que salta para my_sem_destroy */
    if (write_jump(cave, (unsigned long)my_sem_destroy) != 0 || write_jump(s, (unsigned long)my_S) != 0) {
        dprintf(2, "[dtr/adapter] semfix: mprotect falhou\n"); return; }
    lo = (unsigned long)fn & ~4095UL; hi = ((unsigned long)fn + 8 + 4095UL) & ~4095UL;
    if (mprotect((void *)lo, hi - lo, 7) != 0) { dprintf(2, "[dtr/adapter] semfix: mprotect de b_sem_destroy falhou\n"); return; }
    fn[0] = 0x14000000u | (unsigned int)((((unsigned long)cave - (unsigned long)fn) >> 2) & 0x3ffffffu);  /* b cave */
    flush_icache(fn, 8);
    mprotect((void *)lo, hi - lo, 5);
    dprintf(2, "[dtr/adapter] semfix: tabela de semaforos sem limite (hash) no lugar da fixa de 512 (base=%p)\n", (void *)base);
}

/* ---- identidade do controle.
 * O Rewired escolhe o mapa de botoes pelo nome/vendor/product do controle. O controle do aparelho
 * (rk3562-joystick, 0000:0000) nao esta em nenhum mapa; aqui ele se apresenta ao jogo como um gamepad Xbox 360 (045e:028e).
 * Ajustar: DTR_PAD_NAME="nome"  DTR_PAD_VID=045e  DTR_PAD_PID=028e (hexadecimal)   Usar o real: DTR_PAD_REAL=1 */
extern long strtol(const char *, char **, int);
extern int kill(int, int);
extern int getpid(void);
/* DTR_HIDE_PAD=1: o jogo (Rewired) nao enxerga nenhum gamepad => mostra a interface de toque; o cursor virtual
 * (analogico direito + R2) continua funcionando porque usa o SDL real. */
static int pad_hidden(void) { static int v = -1; if (v < 0) v = getenv("DTR_HIDE_PAD") != 0; return v; }
int SDL_NumJoysticks(void)
{
    static int (*real)(void);
    if (!real) real = (int (*)(void))dlsym(RTLD_NEXT, "SDL_NumJoysticks");
    return pad_hidden() ? 0 : real();
}
void *SDL_GameControllerOpen(int i)
{
    static void *(*real)(int);
    if (!real) real = (void *(*)(int))dlsym(RTLD_NEXT, "SDL_GameControllerOpen");
    return pad_hidden() ? 0 : real(i);
}
void *SDL_JoystickOpen(int i)
{
    static void *(*real)(int);
    if (!real) real = (void *(*)(int))dlsym(RTLD_NEXT, "SDL_JoystickOpen");
    return pad_hidden() ? 0 : real(i);
}
static unsigned short pad_hex(const char *var, unsigned short def)
{
    const char *s = getenv(var);
    return s && *s ? (unsigned short)strtol(s, 0, 16) : def;
}
const char *SDL_JoystickName(void *js)
{
    static const char *(*real)(void *);
    if (!real) real = (const char *(*)(void *))dlsym(RTLD_NEXT, "SDL_JoystickName");
    if (getenv("DTR_PAD_REAL")) return real(js);
    return getenv("DTR_PAD_NAME") ? getenv("DTR_PAD_NAME") : "Microsoft X-Box 360 pad";
}
const char *SDL_GameControllerName(void *gc)
{
    static const char *(*real)(void *);
    if (!real) real = (const char *(*)(void *))dlsym(RTLD_NEXT, "SDL_GameControllerName");
    if (getenv("DTR_PAD_REAL")) return real(gc);
    return getenv("DTR_PAD_NAME") ? getenv("DTR_PAD_NAME") : "Microsoft X-Box 360 pad";
}
unsigned short SDL_JoystickGetVendor(void *js)
{
    static unsigned short (*real)(void *);
    if (!real) real = (unsigned short (*)(void *))dlsym(RTLD_NEXT, "SDL_JoystickGetVendor");
    return getenv("DTR_PAD_REAL") ? real(js) : pad_hex("DTR_PAD_VID", 0x045e);
}
unsigned short SDL_JoystickGetProduct(void *js)
{
    static unsigned short (*real)(void *);
    if (!real) real = (unsigned short (*)(void *))dlsym(RTLD_NEXT, "SDL_JoystickGetProduct");
    return getenv("DTR_PAD_REAL") ? real(js) : pad_hex("DTR_PAD_PID", 0x028e);
}

/* ---- rastreio do IL2CPP (diagnostico).
 * O Unity chama os scripts (Awake/Start/Update...) por il2cpp_runtime_invoke. Aqui o simbolo exportado por libil2cpp passa a
 * apontar para uma funcao que (1) registra a 1a chamada de cada metodo ("[dtr/il2cpp] Classe::Metodo") e (2) registra TODA
 * excecao devolvida ao Unity, com classe e mensagem. So observa: o resultado e a excecao seguem para o chamador intactos.
 * Desligar: DTR_NO_IL2CPP_TRACE=1 */
typedef void *(*il_invoke_t)(void *, void *, void **, void **);
static il_invoke_t il_real_invoke;
static const char *(*il_method_name)(void *), *(*il_class_name)(void *), *(*il_class_ns)(void *);
static void *(*il_method_class)(void *), *(*il_obj_class)(void *), *(*il_find_method)(void *, const char *, int);
static unsigned short *(*il_str_chars)(void *);
static int (*il_str_len)(void *);
static void *il_seen[8192];
static char il_mx[64] __attribute__((aligned(8)));
static volatile int il_nexc, il_nseen;

static void il_utf16(char *dst, int cap, void *str)
{
    int i, n = 0, len = str && il_str_len ? il_str_len(str) : 0; unsigned short *c = len ? il_str_chars(str) : 0;
    for (i = 0; c && i < len && n < cap - 1; i++) dst[n++] = c[i] < 128 && c[i] >= 32 ? (char)c[i] : '?';
    dst[n] = 0;
}

static unsigned il_cnt[8192];
static long il_t0; static void *(*il_string_new)(const char *);
extern int clock_gettime(int, void *);

static void *(*il_declaring)(void *);
static void *(*il_resolve_icall)(const char *);
static float (*ic_time)(void), (*ic_delta)(void), (*ic_scale)(void), (*ic_unscaled)(void), (*ic_real)(void);

/* nome da classe, com a classe externa quando e aninhada (ex.: GameStartScene/<Start>c__Iterator0) */
static void il_cname(char *dst, int cap, void *k)
{
    void *d = il_declaring ? il_declaring(k) : 0;
    if (d) snprintf(dst, cap, "%s.%s/%s", il_class_ns(d), il_class_name(d), il_class_name(k));
    else snprintf(dst, cap, "%s.%s", il_class_ns(k), il_class_name(k));
}


static void *il_find_class_ns(const char *, const char *);
static void *(*il_class_get_type)(void *), *(*il_type_object)(void *);
/* ---- reparo de sprites invisiveis: SpriteRenderer com shader que o Mali/Unity marca como nao suportado (isSupported=false)
 * desenha nada. Troca o material desses renderers pelo de um SpriteRenderer que usa "Sprites/Default" e e suportado.
 * DTR_NO_SPRITEFIX=1 desliga; DTR_SPRITE_AUDIT=1 so audita (nao repara). */
static void *spf_call(void *m, void *o, void **a)
{
    void *ex = 0, *r = il_real_invoke(m, o, a, &ex);
    return ex ? 0 : r;
}
static void il_sprite_fix(void)
{
    static int fx_ids[512], fx_n; static void *m_gid, *m_gcol, *m_scol;
    static int last_inv, ninv, nbig; static void *k_spr, *k_tex, *m_gsp, *m_gtx, *m_en, *k_obj, *k_sr, *k_rd, *k_mat, *k_sh, *m_find, *m_gm, *m_sm, *m_gs, *m_sup, *m_nm; static int ready, last_n, last_bad, nlog;
    void *arr, *args[1], *ref = 0, **items; unsigned long n, i; int bad = 0, fixed = 0, audit_only = getenv("DTR_SPRITE_AUDIT") != 0;
    if (!ready) {
        ready = 1;
        k_obj = il_find_class_ns("UnityEngine", "Object"); k_sr = il_find_class_ns("UnityEngine", "SpriteRenderer");
        k_rd = il_find_class_ns("UnityEngine", "Renderer"); k_mat = il_find_class_ns("UnityEngine", "Material"); k_sh = il_find_class_ns("UnityEngine", "Shader");
        if (k_obj && k_sr && k_rd && k_mat && k_sh) {
            m_find = il_find_method(k_obj, "FindObjectsOfType", 1); m_nm = il_find_method(k_obj, "get_name", 0); m_gid = il_find_method(k_obj, "GetInstanceID", 0); m_gcol = il_find_method(k_sr, "get_color", 0); m_scol = il_find_method(k_sr, "set_color", 1);
            m_gm = il_find_method(k_rd, "get_sharedMaterial", 0); m_sm = il_find_method(k_rd, "set_sharedMaterial", 1);
            m_gs = il_find_method(k_mat, "get_shader", 0); m_sup = il_find_method(k_sh, "get_isSupported", 0);
        }
        dprintf(2, "[dtr/spritefix] find=%p getMat=%p setMat=%p shader=%p supported=%p name=%p\n", m_find, m_gm, m_sm, m_gs, m_sup, m_nm);
    }
    if (!m_find || !m_gm || !m_sm || !m_gs || !m_sup || !m_nm || !il_class_get_type || !il_type_object) return;
    args[0] = il_type_object(il_class_get_type(k_sr));
    arr = spf_call(m_find, 0, args);
    if (!arr) return;
    n = *(unsigned long *)((char *)arr + 0x18); items = (void **)((char *)arr + 0x20);
    if (n > 4000) n = 4000;
    if ((int)n != last_inv && n >= 8 && ninv < 14 && (n < 100 || nbig < 1)) audit_only = 1;   /* deixa o inventario ver os materiais originais antes do reparo */
    for (i = 0; i < n; i++) {   /* 1a passada: acha o material de referencia */
        void *mat = spf_call(m_gm, items[i], 0), *sh, *sup; char nm[64] = "";
        if (!mat) continue; sh = spf_call(m_gs, mat, 0); if (!sh) continue;
        sup = spf_call(m_sup, sh, 0); if (!sup || !*(unsigned char *)((char *)sup + 0x10)) continue;
        il_utf16(nm, sizeof nm, spf_call(m_nm, sh, 0));
        if (same(nm, "Sprites/Default")) { ref = mat; break; }
    }
    for (i = 0; i < n; i++) {
        void *mat = spf_call(m_gm, items[i], 0), *sh, *sup; char nm[64] = "", on[64] = "";
        if (m_gid && m_gcol && m_scol && fx_n) {   /* renderers ja trocados: repoe a cor branca se o jogo voltar a zera-la */
            void *idb = spf_call(m_gid, items[i], 0); int id = idb ? *(int *)((char *)idb + 0x10) : 0, k;
            for (k = 0; k < fx_n; k++) if (fx_ids[k] == id) {
                void *cb = spf_call(m_gcol, items[i], 0);
                if (cb) { float *c = (float *)((char *)cb + 0x10); if (c[0] + c[1] + c[2] < 0.01f) { float w[4]; void *a3[1]; w[0] = w[1] = w[2] = 1.0f; w[3] = c[3]; a3[0] = w; spf_call(m_scol, items[i], a3); } }
                break; }
        }
        if (!mat) continue; sh = spf_call(m_gs, mat, 0);
        if (!sh) { bad++; continue; }
        sup = spf_call(m_sup, sh, 0);
        if (sup && *(unsigned char *)((char *)sup + 0x10)) {
            /* um shader proprio do jogo (prefixo em DTR_SHADER_PREFIX, ex.: Estudio/) pode constar como suportado,
             * mas nao desenha nada neste driver: usa o Sprites/Default no lugar. DTR_KEEP_BLEND=1 mantem o original */
            const char *p; int hit = 0;
            if (getenv("DTR_KEEP_BLEND")) continue;
            il_utf16(nm, sizeof nm, spf_call(m_nm, sh, 0));
            p = nm; { const char *sp = getenv("DTR_SHADER_PREFIX"); if (sp && *sp) { hit = 1; for (; *sp; sp++, p++) if (*p != *sp) { hit = 0; break; } } }
            if (!hit) continue;
        }
        bad++;
        if (nlog < 40) { nlog++; il_utf16(nm, sizeof nm, spf_call(m_nm, sh, 0)); il_utf16(on, sizeof on, spf_call(m_nm, items[i], 0));
            dprintf(2, "[dtr/spritefix] renderer '%s' shader '%s' trocado%s\n", on, nm, (!audit_only && ref) ? " -> Sprites/Default" : ""); }
        if (!audit_only && ref) { void *a2[1]; a2[0] = ref; spf_call(m_sm, items[i], a2); fixed++; }
        if (!audit_only && ref && m_gid && m_gcol && m_scol) {   /* a cor do sprite e so o flash do shader original: com o padrao, preto = sprite preto */
            void *idb = spf_call(m_gid, items[i], 0), *cb = spf_call(m_gcol, items[i], 0); int id = idb ? *(int *)((char *)idb + 0x10) : 0, k, have = 0;
            for (k = 0; k < fx_n; k++) if (fx_ids[k] == id) have = 1;
            if (!have && fx_n < 512) fx_ids[fx_n++] = id;
            if (cb) { float *c = (float *)((char *)cb + 0x10); float w[4]; void *a3[1]; w[0] = w[1] = w[2] = 1.0f; w[3] = c[3]; a3[0] = w; spf_call(m_scol, items[i], a3); }
        }
    }
    {   /* auditoria de sprite/textura: renderers ativos sem sprite ou sem textura */
        static int init2, nlog2, last_ns, last_nt, last_ne;
        int nosp = 0, notex = 0, off = 0; unsigned long j;
        if (!init2) { init2 = 1; k_spr = il_find_class_ns("UnityEngine", "Sprite");
            m_gsp = il_find_method(il_find_class_ns("UnityEngine", "SpriteRenderer"), "get_sprite", 0);
            m_gtx = k_spr ? il_find_method(k_spr, "get_texture", 0) : 0; m_en = il_find_method(k_rd, "get_enabled", 0);
            dprintf(2, "[dtr/spritefix] audit: get_sprite=%p get_texture=%p get_enabled=%p\n", m_gsp, m_gtx, m_en); }
        if (m_gsp && m_gtx && m_en) for (j = 0; j < n; j++) {
            void *en = spf_call(m_en, items[j], 0), *sp; char on[64] = "";
            if (!en || !*(unsigned char *)((char *)en + 0x10)) { off++; continue; }
            sp = spf_call(m_gsp, items[j], 0);
            if (!sp) { nosp++; if (nlog2 < 30) { nlog2++; il_utf16(on, sizeof on, spf_call(m_nm, items[j], 0)); dprintf(2, "[dtr/spritefix] SEM sprite: '%s'\n", on); } continue; }
            if (!spf_call(m_gtx, sp, 0)) { notex++; if (nlog2 < 30) { char sn[64] = ""; nlog2++; il_utf16(on, sizeof on, spf_call(m_nm, items[j], 0)); il_utf16(sn, sizeof sn, spf_call(m_nm, sp, 0)); dprintf(2, "[dtr/spritefix] SEM textura: '%s' sprite '%s'\n", on, sn); } }
        }
        if (nosp != last_ns || notex != last_nt || off != last_ne) { dprintf(2, "[dtr/spritefix] ativos: sem sprite=%d, sem textura=%d, desligados=%d (de %lu)\n", nosp, notex, off, n); last_ns = nosp; last_nt = notex; last_ne = off; }
    }
    {   /* inventario completo (uma vez por cena/contagem): nome | ligado | sprite | alpha da cor | material */
        static void *m_gc, *m_fmt, *m_tw, *m_th;
        if ((int)n != last_inv && n >= 8 && ninv < 14 && (n < 100 || nbig < 1) && m_gsp && m_en) {
            if (n >= 100) nbig++;
            unsigned long j; last_inv = (int)n; ninv++;
            if (!m_gc) { void *kt2 = il_find_class_ns("UnityEngine", "Texture2D"), *kt = il_find_class_ns("UnityEngine", "Texture"); m_gc = il_find_method(k_sr, "get_color", 0); m_fmt = kt2 ? il_find_method(kt2, "get_format", 0) : 0; m_tw = kt ? il_find_method(kt, "get_width", 0) : 0; m_th = kt ? il_find_method(kt, "get_height", 0) : 0; }
            dprintf(2, "[dtr/inv] ---- %lu SpriteRenderers ----\n", n);
            for (j = 0; j < n && j < 160; j++) {
                void *en = spf_call(m_en, items[j], 0), *sp = spf_call(m_gsp, items[j], 0), *col = m_gc ? spf_call(m_gc, items[j], 0) : 0, *mat = spf_call(m_gm, items[j], 0);
                char on[64] = "", sn[64] = "", mn[48] = "", shn[48] = ""; float a = -1, cr = -1, cg = -1, cb = -1; void *shh, *tx = 0; int fmt = -1, tw = 0, th = 0;
                il_utf16(on, sizeof on, spf_call(m_nm, items[j], 0));
                if (sp) il_utf16(sn, sizeof sn, spf_call(m_nm, sp, 0));
                if (mat) { il_utf16(mn, sizeof mn, spf_call(m_nm, mat, 0)); shh = spf_call(m_gs, mat, 0); if (shh) il_utf16(shn, sizeof shn, spf_call(m_nm, shh, 0)); }
                if (col) { cr = *(float *)((char *)col + 0x10); cg = *(float *)((char *)col + 0x14); cb = *(float *)((char *)col + 0x18); a = *(float *)((char *)col + 0x1c); }
                if (sp && m_gtx) tx = spf_call(m_gtx, sp, 0);
                if (tx && m_fmt) { void *b = spf_call(m_fmt, tx, 0); if (b) fmt = *(int *)((char *)b + 0x10); }
                if (tx && m_tw) { void *b = spf_call(m_tw, tx, 0); if (b) tw = *(int *)((char *)b + 0x10); }
                if (tx && m_th) { void *b = spf_call(m_th, tx, 0); if (b) th = *(int *)((char *)b + 0x10); }
                dprintf(2, "[dtr/inv] %s | en=%d | sp=%s | rgba=%.2f,%.2f,%.2f,%.2f | mat=%s | sh=%s | tex fmt=%d %dx%d\n", on, en ? *(unsigned char *)((char *)en + 0x10) : -1, sn, (double)cr, (double)cg, (double)cb, (double)a, mn, shn, fmt, tw, th);
            }
        }
    }
    {   /* fase do tutorial: lista tudo o que existe (qualquer tipo de Renderer), uma vez por contagem */
        static int tut_last, tut_prints; int has_tut = 0; unsigned long j;
        for (j = 0; j < n && !has_tut && n < 100; j++) {
            void *sp = m_gsp ? spf_call(m_gsp, items[j], 0) : 0; char sn[64] = ""; const char *p;
            if (!sp) continue; il_utf16(sn, sizeof sn, spf_call(m_nm, sp, 0));
            for (p = sn; *p && !has_tut; p++) has_tut = p[0] == 't' && p[1] == 'u' && p[2] == 't' && p[3] == 'o' && p[4] == 'r';
        }
        if (has_tut && (int)n != tut_last && tut_prints < 6) {
            void *a1[1], *ra; unsigned long rn, q; void **ri; tut_last = (int)n; tut_prints++;
            a1[0] = il_type_object(il_class_get_type(k_rd)); ra = spf_call(m_find, 0, a1);
            dprintf(2, "[dtr/tut] ---- fase do tutorial: %lu sprites ----\n", n);
            for (j = 0; j < n && j < 120; j++) {
                void *sp = m_gsp ? spf_call(m_gsp, items[j], 0) : 0, *en = m_en ? spf_call(m_en, items[j], 0) : 0; char on[64] = "", sn[64] = "";
                il_utf16(on, sizeof on, spf_call(m_nm, items[j], 0)); if (sp) il_utf16(sn, sizeof sn, spf_call(m_nm, sp, 0));
                dprintf(2, "[dtr/tut] spr %s | en=%d | %s\n", on, en ? *(unsigned char *)((char *)en + 0x10) : -1, sn);
            }
            if (ra) { rn = *(unsigned long *)((char *)ra + 0x18); ri = (void **)((char *)ra + 0x20); if (rn > 300) rn = 300;
                for (q = 0; q < rn; q++) {
                    void *oc = il_obj_class(ri[q]), *mt, *sh2; char on[64] = "", shn2[48] = "";
                    if (oc && same(il_class_name(oc), "SpriteRenderer")) continue;
                    il_utf16(on, sizeof on, spf_call(m_nm, ri[q], 0)); mt = spf_call(m_gm, ri[q], 0);
                    if (mt) { sh2 = spf_call(m_gs, mt, 0); if (sh2) il_utf16(shn2, sizeof shn2, spf_call(m_nm, sh2, 0)); }
                    dprintf(2, "[dtr/tut] OUTRO %s | %s | sh=%s\n", oc ? il_class_name(oc) : "?", on, shn2);
                } }
        }
    }
    if ((int)n != last_n || bad != last_bad) { dprintf(2, "[dtr/spritefix] %lu SpriteRenderer, %d sem shader suportado, %d reparados, ref=%p\n", n, bad, fixed, ref); last_n = (int)n; last_bad = bad; }
}

/* ---- UI (Canvas): Graphic (Image/RawImage/Text) com shader proprio do jogo tambem pode nao desenhar. Audita e, se achar, troca o
 * material pelo Graphic.defaultGraphicMaterial. DTR_NO_UIFIX=1 desliga; DTR_UI_AUDIT=1 so audita. */
static void il_ui_fix(void)
{
    static void *k_gr, *m_find, *m_gmat, *m_smat, *m_gs, *m_nm, *m_def; static int ready, last_n, last_bad, nlog;
    void *arr, *args[1], **items, *defm; unsigned long n, i; int bad = 0, fixed = 0, audit_only = getenv("DTR_UI_AUDIT") != 0;
    char names[10][48]; int cnt[10], nn = 0, k;
    if (!ready) {
        void *ko = il_find_class_ns("UnityEngine", "Object"), *km = il_find_class_ns("UnityEngine", "Material"); ready = 1;
        k_gr = il_find_class_ns("UnityEngine.UI", "Graphic");
        if (ko && k_gr && km) { m_find = il_find_method(ko, "FindObjectsOfType", 1); m_nm = il_find_method(ko, "get_name", 0);
            m_gmat = il_find_method(k_gr, "get_material", 0); m_smat = il_find_method(k_gr, "set_material", 1);
            m_def = il_find_method(k_gr, "get_defaultGraphicMaterial", 0); m_gs = il_find_method(km, "get_shader", 0); }
        dprintf(2, "[dtr/uifix] Graphic=%p find=%p getMat=%p setMat=%p def=%p\n", k_gr, m_find, m_gmat, m_smat, m_def);
    }
    if (!k_gr || !m_find || !m_gmat || !m_smat || !m_gs || !m_nm || !il_class_get_type || !il_type_object) return;
    args[0] = il_type_object(il_class_get_type(k_gr));
    arr = spf_call(m_find, 0, args); if (!arr) return;
    n = *(unsigned long *)((char *)arr + 0x18); items = (void **)((char *)arr + 0x20); if (n > 3000) n = 3000;
    defm = m_def ? spf_call(m_def, 0, 0) : 0;
    for (i = 0; i < n; i++) {
        void *mat = spf_call(m_gmat, items[i], 0), *sh; char sn[48] = "", on[64] = "";
        if (!mat) continue; sh = spf_call(m_gs, mat, 0); if (!sh) continue;
        il_utf16(sn, sizeof sn, spf_call(m_nm, sh, 0));
        for (k = 0; k < nn; k++) if (same(names[k], sn)) { cnt[k]++; break; }
        if (k == nn && nn < 10) { int c; for (c = 0; c < 47 && sn[c]; c++) names[nn][c] = sn[c]; names[nn][c] = 0; cnt[nn++] = 1; }
        if (sn[0] == 'C' && sn[1] == 'u' && sn[2] == 'p' && sn[3] == 'h' && sn[4] == 'e' && sn[5] == 'a' && sn[6] == 'd' && sn[7] == '/') {
            bad++;
            if (nlog < 30) { nlog++; il_utf16(on, sizeof on, spf_call(m_nm, items[i], 0)); dprintf(2, "[dtr/uifix] Graphic '%s' shader '%s'%s\n", on, sn, (!audit_only && defm) ? " -> padrao" : ""); }
            if (!audit_only && defm) { void *a2[1]; a2[0] = defm; spf_call(m_smat, items[i], a2); fixed++; }
        }
    }
    if ((int)n != last_n || bad != last_bad) {
        dprintf(2, "[dtr/uifix] %lu Graphic, %d com shader do jogo, %d trocados |", n, bad, fixed);
        for (k = 0; k < nn; k++) dprintf(2, " %s=%d", names[k], cnt[k]);
        dprintf(2, "\n"); last_n = (int)n; last_bad = bad;
    }
}
static void il_time(void)
{
    if (!il_resolve_icall) return;
    if (!ic_time) {
        ic_time = (float (*)(void))il_resolve_icall("UnityEngine.Time::get_time");
        ic_delta = (float (*)(void))il_resolve_icall("UnityEngine.Time::get_deltaTime");
        ic_scale = (float (*)(void))il_resolve_icall("UnityEngine.Time::get_timeScale");
        ic_unscaled = (float (*)(void))il_resolve_icall("UnityEngine.Time::get_unscaledTime");
        ic_real = (float (*)(void))il_resolve_icall("UnityEngine.Time::get_realtimeSinceStartup");
    }
    if (!ic_time || !ic_delta || !ic_scale) { dprintf(2, "[dtr/il2cpp] TEMPO: icalls de Time nao encontradas\n"); return; }
    dprintf(2, "[dtr/il2cpp] TEMPO time=%.3f delta=%.4f timeScale=%.3f unscaled=%.3f realtime=%.3f\n", (double)ic_time(), (double)ic_delta(),
            (double)ic_scale(), ic_unscaled ? (double)ic_unscaled() : -1.0, ic_real ? (double)ic_real() : -1.0);
}

/* ---- lista metodos e campos (com valores) das classes observadas: GameStartScene e TouchOverlay */
static void *(*il_get_fields)(void *, void **), *(*il_get_methods)(void *, void **), *(*il_get_parent)(void *);
static const char *(*il_field_name)(void *), *(*il_type_name)(void *);
static void *(*il_field_type)(void *);
static int (*il_type_enum)(void *);
static void (*il_field_get)(void *, void *, void *), (*il_field_sget)(void *, void *); static void (*il_field_set)(void *, void *, void *);
static unsigned (*il_field_flags)(void *), (*il_param_count)(void *);
static void *il_watch_k[5], *il_watch_o[5];
static const char *const il_watch_names[5] = { "GameStartScene", "TouchOverlay", "ControlMapper", "CanvasScalerFitterControlMapperOverride", "ControlMapperResizer" };

static void *il_scene_k;                       /* classe UnityEngine.SceneManagement.SceneManager (vista no rastreio) */
static void *(*il_method_param)(void *, unsigned);

static void il_watch_note(void *klass, void *obj)
{
    int i;
    if (!il_scene_k && same(il_class_name(klass), "SceneManager")) il_scene_k = klass;
    for (i = 0; i < 5; i++)
        if (!il_watch_k[i] && obj && same(il_class_name(klass), il_watch_names[i])) { il_watch_k[i] = klass; il_watch_o[i] = obj; }
}

static void *(*il_class_from_type)(void *);
static void il_dump_obj(const char *tag, void *k, void *o, int with_methods)
{
    void *c = k;
    while (c && il_class_ns(c) && !same(il_class_ns(c), "UnityEngine") && !prefix(il_class_ns(c), "System") && !prefix(il_class_ns(c), "UnityEngine.EventSystems")) {
        void *it = 0, *m, *f;
        if (with_methods && il_get_methods)
            while ((m = il_get_methods(c, &it)) != 0)
                dprintf(2, "[dtr/obj] %s metodo %s.%s::%s(%u)\n", tag, il_class_ns(c), il_class_name(c), il_method_name(m), il_param_count ? il_param_count(m) : 0);
        it = 0;
        while (il_get_fields && (f = il_get_fields(c, &it)) != 0) {
            unsigned char buf[16] = { 0 }; void *ft = il_field_type(f); int t = il_type_enum(ft); unsigned fl = il_field_flags(f);
            const char *fn = il_field_name(f), *tn = il_type_name ? il_type_name(ft) : "?";
            if (t == 0x11 && tn && (same(tn, "UnityEngine.Vector2") || same(tn, "UnityEngine.Vector3")) && ((fl & 0x10) || o)) {
                float v[4] = { 0, 0, 0, 0 };
                if (fl & 0x10) il_field_sget(f, v); else il_field_get(o, f, v);
                dprintf(2, "[dtr/obj] %s %s.%s %s %s = (%f, %f, %f)\n", tag, il_class_ns(c), il_class_name(c), tn, fn, (double)v[0], (double)v[1], (double)v[2]);
                continue;
            }
            if (t == 0x11 && ((fl & 0x10) || o)) {   /* enum ou struct pequeno: mostra os 4 primeiros bytes como int (enum = valor) */
                long long vb[16] = {0};
                if (fl & 0x10) il_field_sget(f, vb); else il_field_get(o, f, vb);
                char en[64] = "";
                if (il_class_from_type && il_get_fields) {   /* se for enum: nome do valor = n-esimo campo estatico (sem value__) */
                    void *ec = il_class_from_type(ft), *eit = 0, *ef; int idx = 0, want = (int)vb[0];
                    while (ec && (ef = il_get_fields(ec, &eit)) != 0) {
                        if (!(il_field_flags(ef) & 0x10)) continue;
                        if (idx++ == want) { snprintf(en, sizeof en, " = %s", il_field_name(ef)); break; }
                    }
                }
                dprintf(2, "[dtr/obj] %s %s.%s %s %s = (valor) %d%s\n", tag, il_class_ns(c), il_class_name(c), tn, fn, (int)vb[0], en);
                continue;
            }
            if (t == 0x11 || t == 0x1d || t == 0x15) { dprintf(2, "[dtr/obj] %s %s.%s %s %s = (nao lido)\n", tag, il_class_ns(c), il_class_name(c), tn, fn); continue; }
            if (!(fl & 0x10) && !o) continue;
            if (fl & 0x10) il_field_sget(f, buf); else il_field_get(o, f, buf);
            switch (t) {
            case 2: case 4: case 5: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %d\n", tag, il_class_ns(c), il_class_name(c), tn, fn, buf[0]); break;
            case 6: case 7: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %d\n", tag, il_class_ns(c), il_class_name(c), tn, fn, *(short *)buf); break;
            case 8: case 9: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %d\n", tag, il_class_ns(c), il_class_name(c), tn, fn, *(int *)buf); break;
            case 10: case 11: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %ld\n", tag, il_class_ns(c), il_class_name(c), tn, fn, *(long *)buf); break;
            case 12: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %f\n", tag, il_class_ns(c), il_class_name(c), tn, fn, (double)*(float *)buf); break;
            case 13: dprintf(2, "[dtr/obj] %s %s.%s %s %s = %f\n", tag, il_class_ns(c), il_class_name(c), tn, fn, *(double *)buf); break;
            case 14: { char s[160]; il_utf16(s, sizeof s, *(void **)buf); dprintf(2, "[dtr/obj] %s %s.%s string %s = \"%s\"\n", tag, il_class_ns(c), il_class_name(c), fn, s); break; }
            default: {
                void *p = *(void **)buf;
                dprintf(2, "[dtr/obj] %s %s.%s %s %s = %p%s%s\n", tag, il_class_ns(c), il_class_name(c), tn, fn, p, p ? " " : " (null)", "");
                if (p && same(fn, "canvasScaler")) {   /* desce um nivel no CanvasScaler do ControlMapper */
                    dprintf(2, "[dtr/obj] %s --- objeto %s (%p)\n", tag, il_class_name(il_obj_class(p)), p);
                    il_dump_obj(tag, il_obj_class(p), p, 0);
                }
            }
            }
        }
        c = il_get_parent ? il_get_parent(c) : 0;
    }
}

static void *(*il_domain_get)(void), *(*il_asm_image)(void *), *(*il_from_name)(void *, const char *, const char *);
static void *(*il_domain_asms)(void *, unsigned long *);

static void *il_find_class_ns(const char *ns, const char *name)
{
    unsigned long n = 0, i; void **asms; void *dom;
    if (!il_domain_get || !il_domain_asms || !il_asm_image || !il_from_name) return 0;
    dom = il_domain_get(); asms = (void **)il_domain_asms(dom, &n);
    for (i = 0; asms && i < n; i++) { void *k = il_from_name(il_asm_image(asms[i]), ns, name); if (k) return k; }
    return 0;
}

static void *il_find_class(const char *name) { return il_find_class_ns("", name); }

/* ---- cria um delegate gerenciado (System.Delegate.CreateDelegate(Type, object, MethodInfo)) e chama SettingsData.LoadFromCloud(delegate),
 * a chamada real que a GameStartScene deveria fazer (DTR_REAL_LOAD=<segundos>) */
static void *(*il_class_get_type)(void *), *(*il_type_object)(void *), *(*il_method_object)(void *, void *);
static unsigned (*il_method_flags)(void *, unsigned *);

static void *il_make_delegate(void *dlg_klass, void *target, void *method)
{
    void *dk = il_find_class_ns("System", "Delegate"), *it = 0, *m, *cd = 0, *args[3], *ex = 0;
    if (!dk || !il_get_methods || !il_method_param || !il_type_name) return 0;
    while ((m = il_get_methods(dk, &it)) != 0)
        if (same(il_method_name(m), "CreateDelegate") && il_param_count(m) == 3 &&
            same(il_type_name(il_method_param(m, 0)), "System.Type") && same(il_type_name(il_method_param(m, 2)), "System.Reflection.MethodInfo")) { cd = m; break; }
    if (!cd) { dprintf(2, "[dtr/il2cpp] CreateDelegate(Type,object,MethodInfo) nao encontrado\n"); return 0; }
    args[0] = il_type_object(il_class_get_type(dlg_klass)); args[1] = target; args[2] = il_method_object(method, 0);
    return il_real_invoke(cd, 0, args, &ex);
}

/* DTR_START_CR=<segundos>: inicia a corrotina GameStartScene.start_cr() que, neste port, nao e iniciada pelo jogo
 * (start_cr() devolve o IEnumerator; MonoBehaviour.StartCoroutine(IEnumerator) o executa) */
static void il_start_cr(void)
{
    void *k = il_watch_k[0], *o = il_watch_o[0], *scr, *mb, *it = 0, *m, *sc = 0, *ex = 0, *iter, *args[1];
    if (!k || !o) { dprintf(2, "[dtr/il2cpp] START_CR: GameStartScene indisponivel\n"); return; }
    scr = il_find_method(k, "start_cr", 0);
    mb = il_find_class_ns("UnityEngine", "MonoBehaviour");
    if (!scr || !mb || !il_get_methods || !il_method_param || !il_type_name) { dprintf(2, "[dtr/il2cpp] START_CR: start_cr=%p MonoBehaviour=%p\n", scr, mb); return; }
    while ((m = il_get_methods(mb, &it)) != 0)
        if (same(il_method_name(m), "StartCoroutine") && il_param_count(m) == 1 && same(il_type_name(il_method_param(m, 0)), "System.Collections.IEnumerator")) { sc = m; break; }
    if (!sc) { dprintf(2, "[dtr/il2cpp] START_CR: StartCoroutine(IEnumerator) nao encontrado\n"); return; }
    iter = il_real_invoke(scr, o, 0, &ex);
    dprintf(2, "[dtr/il2cpp] START_CR: start_cr() -> iterador %p%s\n", iter, ex ? " EXCECAO" : "");
    if (!iter || ex) return;
    args[0] = iter; ex = 0;
    il_real_invoke(sc, o, args, &ex);
    dprintf(2, "[dtr/il2cpp] START_CR: StartCoroutine -> %s\n", ex ? "EXCECAO" : "ok");
}

static void il_real_load(void)
{
    void *sd = il_find_class("SettingsData"), *lm, *dk, *dlg, *ex = 0, *args[1], *tm; unsigned ifl = 0;
    if (!sd || !il_watch_o[0]) { dprintf(2, "[dtr/il2cpp] REAL_LOAD: SettingsData/GameStartScene indisponiveis\n"); return; }
    lm = il_find_method(sd, "LoadFromCloud", 1); tm = il_find_method(il_watch_k[0], "OnSettingsDataLoaded", 1);
    if (!lm || !tm || !il_class_from_type || !il_class_get_type || !il_type_object || !il_method_object || !il_method_flags) { dprintf(2, "[dtr/il2cpp] REAL_LOAD: API incompleta\n"); return; }
    dk = il_class_from_type(il_method_param(lm, 0));
    dlg = il_make_delegate(dk, il_watch_o[0], tm);
    il_method_flags(lm, &ifl);
    dprintf(2, "[dtr/il2cpp] REAL_LOAD: delegate=%p LoadFromCloud flags=0x%x (%s)\n", dlg, ifl, (il_method_flags(lm, &ifl) & 0x10) ? "estatico" : "instancia");
    if (!dlg || !(il_method_flags(lm, &ifl) & 0x10)) return;
    args[0] = dlg;
    il_real_invoke(lm, 0, args, &ex);
    dprintf(2, "[dtr/il2cpp] REAL_LOAD: SettingsData.LoadFromCloud(delegate) -> %s\n", ex ? "EXCECAO" : "ok");
}

/* DTR_DUMP=Classe1,Classe2: lista metodos e campos estaticos (classe sem namespace, ex.: SettingsData) */
static void il_dump_named(const char *tag)
{
    const char *d = getenv("DTR_DUMP"); char nm[96]; int n;
    while (d && *d) {
        for (n = 0; *d && *d != ',' && n < 95; d++) nm[n++] = *d;
        nm[n] = 0; if (*d == ',') d++;
        if (n) {
            char *dot = 0, *q; void *k;
            for (q = nm; *q; q++) if (*q == 0x2e) dot = q;
            if (dot) { *dot = 0; k = il_find_class_ns(nm, dot + 1); *dot = 0x2e; } else k = il_find_class(nm);
            if (!k) { dprintf(2, "[dtr/obj] %s classe %s nao encontrada\n", tag, nm); continue; }
            dprintf(2, "[dtr/obj] %s === classe %s\n", tag, nm);
            il_dump_obj(tag, k, 0, 1);
        }
    }
}

/* DTR_PROBE_REWIRED=1: Rewired.ReInput.isReady (propriedade estatica) a cada 4 s */
static void il_probe_rewired(void)
{
    static void *k, *m; static int tried;
    if (!tried) { tried = 1; k = il_find_class_ns("Rewired", "ReInput"); m = k ? il_find_method(k, "get_isReady", 0) : 0;
                  dprintf(2, "[dtr/il2cpp] Rewired.ReInput classe=%p get_isReady=%p\n", k, m); }
    if (m) { void *ex = 0; void *r = il_real_invoke(m, 0, 0, &ex);
             dprintf(2, "[dtr/il2cpp] Rewired.ReInput.isReady = %d%s\n", r ? *(unsigned char *)((char *)r + 16) : -1, ex ? " (EXCECAO)" : ""); }
}

static void il_dump_watch(const char *tag, int with_methods)
{
    int i;
    for (i = 0; i < 5; i++) if (il_watch_k[i]) { dprintf(2, "[dtr/obj] %s === %s (obj=%p)\n", tag, il_watch_names[i], il_watch_o[i]); il_dump_obj(tag, il_watch_k[i], il_watch_o[i], with_methods); }
}

static void il_dump(const char *tag)
{
    int i; char cn[200];
    for (i = 0; i < 8192; i++)
        if (il_seen[i] && il_cnt[i]) {
            il_cname(cn, sizeof cn, il_method_class(il_seen[i]));
            dprintf(2, "[dtr/il2cpp] %s %u %s::%s\n", tag, il_cnt[i], cn, il_method_name(il_seen[i]));
        }
}

/* ---- sem player de video neste port, as cinematicas deixam a tela preta e o jogo espera o fim do video.
 * DTR_SKIP_VIDEOS=1: a cada ~300 ms olha Framework.Managers.Core.Cinematics (campo cinematicRunning) e, se estiver
 * tocando, chama EndCutscene(true) (cancelada). DTR_ILQUIET=1: o rastreio do IL2CPP so serve de "relogio" (sem logs). */
static int il_quiet;
static void *il_find_field(void *k, const char *name)
{
    void *c = k, *it, *f;
    while (c) { it = 0; while ((f = il_get_fields(c, &it)) != 0) if (same(il_field_name(f), name)) return f; c = il_get_parent ? il_get_parent(c) : 0; }
    return 0;
}
/* diagnostico/identificacao do video: CutsceneData.videoClip -> nome, quadros, duracao */
static int il_cutscene_info(void *cd)
{
    void *kc = il_obj_class(cd), *f, *it = 0, *c = kc, *vcf = 0;
    dprintf(2, "[dtr/video] CutsceneData %s.%s campos:", il_class_ns(kc), il_class_name(kc));
    while (c) { it = 0; while ((f = il_get_fields(c, &it)) != 0) { unsigned fl = il_field_flags ? il_field_flags(f) : 0; long long v[8] = {0};
        if (fl & 0x10) continue; il_field_get(cd, f, v);
        dprintf(2, " %s:%s=%lld", il_field_name(f), il_field_type && il_type_name ? il_type_name(il_field_type(f)) : "?", v[0]);
        if (same(il_field_name(f), "video")) vcf = f; }
        c = il_get_parent ? il_get_parent(c) : 0; }
    dprintf(2, "\n");
    if (vcf) {
        void *vc = 0, *ex = 0, *kv, *mn, *mf, *ml, *mw, *r; il_field_get(cd, vcf, &vc);
        if (!vc) { dprintf(2, "[dtr/video] videoClip nulo\n"); return -1; }
        kv = il_obj_class(vc);
        mn = il_find_method(kv, "get_name", 0); mf = il_find_method(kv, "get_frameCount", 0); ml = il_find_method(kv, "get_length", 0); mw = il_find_method(kv, "get_width", 0);
        { char nm[96] = ""; unsigned long long fc = 0; double len = 0; int w = 0;
          if (mn) { r = il_real_invoke(mn, vc, 0, &ex); if (r && !ex) il_utf16(nm, sizeof nm, r); }
          if (mf) { ex = 0; r = il_real_invoke(mf, vc, 0, &ex); if (r && !ex) fc = *(unsigned long long *)((char *)r + 0x10); }
          if (ml) { ex = 0; r = il_real_invoke(ml, vc, 0, &ex); if (r && !ex) len = *(double *)((char *)r + 0x10); }
          if (mw) { ex = 0; r = il_real_invoke(mw, vc, 0, &ex); if (r && !ex) w = *(unsigned *)((char *)r + 0x10); }
          dprintf(2, "[dtr/video] CLIP nome='%s' quadros=%llu duracao=%.3f largura=%d\n", nm, fc, len, w); return (int)(len * 1000.0 + 0.5); }
    }
    return -1;
}

/* videos/index.txt ("duracao_ms arquivo"): acha o MP4 da cutscene pela duracao do VideoClip (tolerancia 80 ms) */
static int vp_find(int ms, char *out, int cap)
{
    char dir[400], idx[460], txt[2048]; int fd, n, best = 100000, bi = 0, i = 0;
    if (!getcwd(dir, sizeof dir)) return 0;
    snprintf(idx, sizeof idx, "%s/videos/index.txt", dir);
    fd = open(idx, 0); if (fd < 0) return 0;
    n = (int)read(fd, txt, sizeof txt - 1); close(fd); if (n <= 0) return 0; txt[n] = 0;
    while (i < n) {
        int v = 0, d, j = i; char name[64]; int k = 0;
        while (txt[j] >= '0' && txt[j] <= '9') v = v * 10 + (txt[j++] - '0');
        if (txt[j] != ' ') { while (j < n && txt[j] != '\n') j++; i = j + 1; continue; }
        j++; while (j < n && txt[j] != '\n' && k < 63) name[k++] = txt[j++]; name[k] = 0;
        d = v > ms ? v - ms : ms - v;
        if (d <= 80 && d < best) { best = d; snprintf(out, cap, "%s/videos/%s", dir, name); bi = 1; }
        while (j < n && txt[j] != '\n') j++; i = j + 1;
    }
    return bi;
}

/* DTR_BOOL_SAFE=1: troca System.Boolean.Parse por uma versao que nao lanca excecao. Texto invalido vira false e vai para o log
 * ("[dtr/bool]"). Serve quando uma excecao de Parse na leitura do save derruba a inicializacao do jogo. */
static volatile int bool_bad, bool_ok;
static unsigned char bool_chars(const unsigned short *c, long len, void *from)
{
    static const char t[] = "true", f[] = "false"; long i, a = 0, b = len; int isT = 1, isF = 1;
    while (a < b && (c[a] <= 32 || c[a] == 0xfeff)) a++;
    while (b > a && c[b - 1] <= 32) b--;
    if (b - a != 4) isT = 0;
    if (b - a != 5) isF = 0;
    for (i = a; i < b && (isT || isF); i++) {
        unsigned short ch = c[i] >= 'A' && c[i] <= 'Z' ? c[i] + 32 : c[i];
        if (isT && ch != (unsigned char)t[i - a]) isT = 0;
        if (isF && ch != (unsigned char)f[i - a]) isF = 0;
    }
    if (isT || isF) { bool_ok++; return (unsigned char)isT; }
    if (bool_bad++ < 40) {
        char txt[100]; int n = 0;
        for (i = 0; i < len && n < 96; i++) txt[n++] = c[i] >= 32 && c[i] < 127 ? (char)c[i] : '?';
        txt[n] = 0;
        dprintf(2, "[dtr/bool] Parse invalido #%d len=%ld '%s' primeiro=0x%x (chamador %p; validos ate aqui %d)\n", bool_bad, len, txt, len ? c[0] : 0, from, bool_ok);
    }
    return 0;
}
static unsigned char my_bool_parse_str(void *str, void *method)
{
    void *from = __builtin_return_address(0);
    if (!str || !il_str_len || !il_str_chars) { if (bool_bad++ < 40) dprintf(2, "[dtr/bool] Parse(null) (chamador %p)\n", from); return 0; }
    return bool_chars(il_str_chars(str), il_str_len(str), from);
}
static unsigned char my_bool_parse_span(unsigned short *ptr, long len, void *method)
{
    len &= 0xffffffffL;
    if (!ptr || len > 65536) { if (bool_bad++ < 40) dprintf(2, "[dtr/bool] Parse(span) estranho ptr=%p len=%ld\n", (void *)ptr, len); return 0; }
    return bool_chars(ptr, len, __builtin_return_address(0));
}

static void il_skip_tick(void)
{
    static long next_ms, last_call_ms, vp_started; static void *m_get; static int ready, logged, vp_on; static unsigned char canc_start;
    long ts[2], ms; void *cin, *ex = 0, *k, *fr; unsigned char running = 0;
    clock_gettime(1, ts); ms = ts[0] * 1000 + ts[1] / 1000000;
    {   /* esta funcao roda a cada chamada do Unity ao codigo do jogo (milhares por quadro): sem este portao os getenv abaixo pesam na thread principal */
        static long tick_gate; if (ms < tick_gate) return; tick_gate = ms + 100;
    }
    {   /* DTR_CALL_STATIC=Ns.Classe::Metodo[,...]: chama metodos estaticos sem argumentos uma vez, logo que o IL2CPP esta ativo
         * (ex.: Ns.Classe::Init, que o jogo so chama tarde demais neste port) */
        static int called; const char *cs = getenv("DTR_CALL_STATIC");
        if (cs && !called && il_find_method) {
            char nm[160]; int n; const char *d = cs; called = 1;
            while (*d) {
                char *sep = 0, *q, *dot = 0; void *kc, *mm, *ex3 = 0;
                for (n = 0; *d && *d != ',' && n < 159; d++) nm[n++] = *d;
                nm[n] = 0; if (*d == ',') d++;
                if (!n) continue;
                for (q = nm; q[0]; q++) if (q[0] == ':' && q[1] == ':') { sep = q; break; }
                if (!sep) continue;
                *sep = 0;
                for (q = nm; *q; q++) if (*q == '.') dot = q;
                if (dot) { *dot = 0; kc = il_find_class_ns(nm, dot + 1); *dot = '.'; } else kc = il_find_class(nm);
                mm = kc ? il_find_method(kc, sep + 2, 0) : 0;
                if (!mm) { dprintf(2, "[dtr/call] %s::%s nao encontrado\n", nm, sep + 2); continue; }
                il_real_invoke(mm, 0, 0, &ex3);
                dprintf(2, "[dtr/call] %s::%s() -> %s\n", nm, sep + 2, ex3 ? "EXCECAO" : "ok");
            }
        }
    }
    {   /* DTR_BOOL_SAFE: instala as versoes acima assim que o IL2CPP esta ativo */
        static int bs_done; const char *bs = getenv("DTR_BOOL_SAFE");
        if (bs && bs[0] == '1' && !bs_done && il_find_method && il_get_methods && il_method_param && il_type_name && il_param_count) {
            void *kb = il_find_class_ns("System", "Boolean"), *it = 0, *m;
            bs_done = 1;
            while (kb && (m = il_get_methods(kb, &it)) != 0) {
                const char *tn; void *tp;
                if (!same(il_method_name(m), "Parse") || il_param_count(m) != 1) continue;
                tp = il_method_param(m, 0); tn = tp ? il_type_name(tp) : "";
                if (*(void **)m && same(tn, "System.String")) { write_jump(*(unsigned int **)m, (unsigned long)my_bool_parse_str); dprintf(2, "[dtr/bool] Parse(string) trocado\n"); }
                else if (*(void **)m) { write_jump(*(unsigned int **)m, (unsigned long)my_bool_parse_span); dprintf(2, "[dtr/bool] Parse(%s) trocado\n", tn); }
            }
        }
    }
    {   /* DTR_NOOP=Ns.Classe::Metodo:nparams[,...]: troca o inicio do metodo por 'ret', e ele passa a nao fazer nada. So serve
         * para metodos VOID de servicos que nao existem neste aparelho (ex.: a inicializacao das compras do Google Play, que lanca
         * excecao a cada quadro e trava o jogo). Sem namespace: Classe::Metodo:nparams. Tenta a cada ~2 s ate achar todos. */
        static long noop_next_ms; static unsigned long noop_done; const char *noop = getenv("DTR_NOOP");
        if (noop && *noop && il_find_method && ms >= noop_next_ms) {
            char nm[160]; int n, idx = 0; const char *d = noop; noop_next_ms = ms + 2000;
            while (*d && idx < 62) {
                char *sep = 0, *q, *dot = 0, *col; void *kc, *mm; int na = 0;
                for (n = 0; *d && *d != ',' && n < 159; d++) nm[n++] = *d;
                nm[n] = 0; if (*d == ',') d++;
                if (!n) continue;
                idx++;
                if ((noop_done >> idx) & 1UL) continue;
                for (q = nm; q[0]; q++) if (q[0] == ':' && q[1] == ':') { sep = q; break; }
                if (!sep) { noop_done |= 1UL << idx; dprintf(2, "[dtr/noop] formato invalido: %s\n", nm); continue; }
                *sep = 0; col = sep + 2; while (*col && *col != ':') col++;
                if (*col) { *col++ = 0; na = atoi(col); }
                for (q = nm; *q; q++) if (*q == '.') dot = q;
                if (dot) { *dot = 0; kc = il_find_class_ns(nm, dot + 1); *dot = '.'; } else kc = il_find_class(nm);
                mm = kc ? il_find_method(kc, sep + 2, na) : 0;
                if (mm && *(void **)mm) {
                    unsigned int *fn = *(unsigned int **)mm; unsigned long lo = (unsigned long)fn & ~4095UL;
                    if (mprotect((void *)lo, 8192, 7) == 0) {
                        fn[0] = 0xd65f03c0u; flush_icache(fn, 4); mprotect((void *)lo, 8192, 5);
                        dprintf(2, "[dtr/noop] %s::%s(%d) neutralizado (%p)\n", nm, sep + 2, na, (void *)fn);
                        noop_done |= 1UL << idx;
                    }
                }
            }
        }
    }
    {   /* DTR_DUMP_INST=Ns.Classe,Ns.Outra: a cada 30 s imprime os campos (e metodos, na 1a vez) da instancia viva de cada classe */
        static long next_dump_ms; static int ndump_rounds; const char *di = getenv("DTR_DUMP_INST");
        if (di && il_resolve_icall && il_class_get_type && il_type_object && ms >= next_dump_ms && ndump_rounds < 6) {
            char nm[120]; int n; const char *d = di; next_dump_ms = ms + 30000; ndump_rounds++;
            if (ndump_rounds == 1) next_dump_ms = ms + 40000;   /* da tempo ao jogo para chegar na tela de carregamento */
            while (*d) {
                char *dot = 0, *q; void *kk, *fo, *args2[1], *arr, *ex2 = 0; int nm_n = 0;
                for (n = 0; *d && *d != ',' && n < 119; d++) nm[n++] = *d;
                nm[n] = 0; if (*d == ',') d++;
                if (!n) continue;
                for (q = nm; *q; q++) if (*q == '.') dot = q;
                if (dot) { *dot = 0; kk = il_find_class_ns(nm, dot + 1); *dot = '.'; } else kk = il_find_class(nm);
                if (!kk) { dprintf(2, "[dtr/inst] %s nao encontrada\n", nm); continue; }
                { void *ko = il_find_class_ns("UnityEngine", "Object"); fo = ko ? il_find_method(ko, "FindObjectsOfType", 1) : 0; (void)nm_n; }
                if (!fo) continue;
                args2[0] = il_type_object(il_class_get_type(kk));
                arr = il_real_invoke(fo, 0, args2, &ex2);
                if (!arr || ex2) { dprintf(2, "[dtr/inst] %s: FindObjectsOfType falhou\n", nm); continue; }
                { unsigned long cnt = *(unsigned long *)((char *)arr + 0x18); void **its = (void **)((char *)arr + 0x20);
                  dprintf(2, "[dtr/inst] ==== %s: %lu instancia(s) (rodada %d)\n", nm, cnt, ndump_rounds);
                  if (cnt) il_dump_obj("inst", kk, its[0], ndump_rounds == 2); }
            }
        }
    }
    {   /* DTR_CALL_INST=Ns.Classe::Metodo:nparams:valor:atraso_s: chama o metodo UMA vez na 1a instancia viva da classe (achada com
         * FindObjectsOfType), com 1 argumento de valor (bool/int = valor), `atraso_s` segundos depois de a instancia aparecer.
         * Gancho de depuracao (desligado por padrao): chama um metodo para destravar filas de inicializacao que esperam um servico ausente. */
        static const char *const ci_names[5] = { "DTR_CALL_INST", "DTR_CALL_INST2", "DTR_CALL_INST3", "DTR_CALL_INST4", "DTR_CALL_INST5" };
        static int ci_done_a[5]; static long ci_first_a[5], ci_next_a[5]; int cj;
        for (cj = 0; cj < 5; cj++) {   /* ate 5 chamadas, cada uma com o seu atraso (DTR_CALL_INST, DTR_CALL_INST2, ...) */
        const char *ci = getenv(ci_names[cj]);
        #define ci_done ci_done_a[cj]
        #define ci_first_ms ci_first_a[cj]
        #define ci_next_ms ci_next_a[cj]
        if (ci && !ci_done && il_resolve_icall && il_class_get_type && il_type_object && il_find_method && ms >= ci_next_ms) {
            char buf[200], *cls, *meth, *np, *val, *dly, *sep, *q, *dot = 0; void *kk, *fo, *args2[1], *arr, *ex2 = 0, *mm, *ko;
            ci_next_ms = ms + 2000;
            snprintf(buf, sizeof buf, "%s", ci);
            sep = 0; for (q = buf; q[0]; q++) if (q[0] == ':' && q[1] == ':') { sep = q; break; }
            if (!sep) { ci_done = 1; dprintf(2, "[dtr/callinst] formato invalido: %s\n", ci); }
            else {
                *sep = 0; cls = buf; meth = sep + 2; np = meth; while (*np && *np != ':') np++;
                if (*np) *np++ = 0; val = np; while (*val && *val != ':') val++; if (*val) *val++ = 0;
                dly = val; while (*dly && *dly != ':') dly++; if (*dly) *dly++ = 0;
                { char *t = np; np = t; }
                for (q = cls; *q; q++) if (*q == '.') dot = q;
                if (dot) { *dot = 0; kk = il_find_class_ns(cls, dot + 1); *dot = '.'; } else kk = il_find_class(cls);
                ko = il_find_class_ns("UnityEngine", "Object"); fo = ko ? il_find_method(ko, "FindObjectsOfType", 1) : 0;
                if (kk && fo) {
                    args2[0] = il_type_object(il_class_get_type(kk));
                    arr = il_real_invoke(fo, 0, args2, &ex2);
                    if (arr && !ex2 && *(unsigned long *)((char *)arr + 0x18) > 0) {
                        void *obj = ((void **)((char *)arr + 0x20))[0];
                        if (!ci_first_ms) { ci_first_ms = ms; dprintf(2, "[dtr/callinst] %s: instancia %p; chama %s em %s s\n", cls, obj, meth, dly); }
                        if (ms - ci_first_ms >= (long)atoi(dly) * 1000) {
                            int n = atoi(np); long long argv = (long long)atoi(val); void *a1[1], *ex4 = 0;
                            ci_done = 1; a1[0] = &argv;
                            mm = il_find_method(kk, meth, n);
                            if (!mm) dprintf(2, "[dtr/callinst] %s::%s(%d) nao encontrado\n", cls, meth, n);
                            else { il_real_invoke(mm, obj, n ? a1 : 0, &ex4); dprintf(2, "[dtr/callinst] %s::%s(%s) -> %s\n", cls, meth, val, ex4 ? "EXCECAO" : "ok"); }
                        }
                    }
                }
            }
        }
        #undef ci_done
        #undef ci_first_ms
        #undef ci_next_ms
        }
    }
    {   /* DTR_SET_INST=Ns.Classe::campo=valor[,campo=valor]:atraso_s: grava campos de valor (bool/int de 1 byte... ate 4 bytes) na 1a
         * instancia viva da classe, `atraso_s` s depois de ela aparecer, e repete a cada ~2 s (o jogo pode reescrever).
         * Gancho de depuracao (desligado por padrao): marca campos de estado de servicos ausentes neste loader. */
        static long si_first_ms, si_next_ms; static int si_logged; const char *si = getenv("DTR_SET_INST");
        if (si && il_resolve_icall && il_class_get_type && il_type_object && il_find_method && il_find_field && il_field_set && ms >= si_next_ms) {
            char buf[240], *cls, *flds, *dly, *sep, *q, *dot = 0; void *kk, *fo, *args2[1], *arr, *ex2 = 0, *ko;
            si_next_ms = ms + 2000;
            snprintf(buf, sizeof buf, "%s", si);
            sep = 0; for (q = buf; q[0]; q++) if (q[0] == ':' && q[1] == ':') { sep = q; break; }
            if (sep) {
                *sep = 0; cls = buf; flds = sep + 2; dly = flds; while (*dly && *dly != ':') dly++; if (*dly) *dly++ = 0;
                for (q = cls; *q; q++) if (*q == '.') dot = q;
                if (dot) { *dot = 0; kk = il_find_class_ns(cls, dot + 1); *dot = '.'; } else kk = il_find_class(cls);
                ko = il_find_class_ns("UnityEngine", "Object"); fo = ko ? il_find_method(ko, "FindObjectsOfType", 1) : 0;
                if (kk && fo) {
                    args2[0] = il_type_object(il_class_get_type(kk));
                    arr = il_real_invoke(fo, 0, args2, &ex2);
                    if (arr && !ex2 && *(unsigned long *)((char *)arr + 0x18) > 0) {
                        void *obj = ((void **)((char *)arr + 0x20))[0];
                        if (!si_first_ms) si_first_ms = ms;
                        if (ms - si_first_ms >= (long)atoi(dly) * 1000) {
                            char *p = flds;
                            while (*p) {
                                char *e = p, *eq = 0; void *fld; int v;
                                while (*e && *e != ',') { if (*e == '=') eq = e; e++; }
                                if (eq) {
                                    char save = *e; *eq = 0; *e = 0; v = atoi(eq + 1);
                                    fld = il_find_field(il_obj_class(obj), p);
                                    if (fld) { il_field_set(obj, fld, &v); if (!si_logged) dprintf(2, "[dtr/setinst] %s.%s = %d\n", cls, p, v); }
                                    else if (!si_logged) dprintf(2, "[dtr/setinst] campo %s.%s nao achado\n", cls, p);
                                    *eq = '='; *e = save;
                                }
                                p = *e ? e + 1 : e;
                            }
                            si_logged = 1;
                        }
                    }
                }
            }
        }
    }
    {   /* DTR_TARGET_FPS=<n>: Application.targetFrameRate = n e vSyncCount = 0, reaplicado a cada ~2 s (o jogo pode trocar) */
        static long next_fps_ms; const char *tf = getenv("DTR_TARGET_FPS");
        if (tf && il_resolve_icall && ms >= next_fps_ms) {
            void (*set_fps)(int) = (void (*)(int))il_resolve_icall("UnityEngine.Application::set_targetFrameRate");
            void (*set_vs)(int) = (void (*)(int))il_resolve_icall("UnityEngine.QualitySettings::set_vSyncCount");
            static int logged_fps; next_fps_ms = ms + 2000;
            if (set_fps) set_fps(atoi(tf)); if (set_vs) set_vs(0);
            if (!logged_fps) { logged_fps = 1; dprintf(2, "[dtr/fps] targetFrameRate=%d vSync=0 (set_fps=%p set_vs=%p)\n", atoi(tf), (void *)set_fps, (void *)set_vs); }
        }
    }
    {   /* DTR_TEXTURE_LIMIT=N: QualitySettings.globalTextureMipmapLimit = N (0 = original, 1 = metade da resolucao, 2 = um quarto...).
         * Reduz a memoria so de texturas COM mipmaps (jogo 2D costuma nao ter); reaplicado a cada ~2 s (o jogo pode trocar). */
        static long next_tl_ms; static int tl_logged; const char *tl = getenv("DTR_TEXTURE_LIMIT");
        if (tl && *tl && il_resolve_icall && ms >= next_tl_ms) {
            void (*set_lim)(int) = (void (*)(int))il_resolve_icall("UnityEngine.QualitySettings::set_globalTextureMipmapLimit");
            const char *which = "globalTextureMipmapLimit";
            next_tl_ms = ms + 2000;
            if (!set_lim) { set_lim = (void (*)(int))il_resolve_icall("UnityEngine.QualitySettings::set_masterTextureLimit"); which = "masterTextureLimit"; }
            if (set_lim) set_lim(atoi(tl));
            if (!tl_logged) { tl_logged = 1; dprintf(2, "[dtr/texture] %s = %d (%s)\n", which, atoi(tl), set_lim ? "aplicado" : "icall nao encontrada"); }
        }
    }
    if (!getenv("DTR_SKIP_VIDEOS") || !il_get_fields || !il_field_name || !il_field_get) return;
    if (ms < next_ms) return;
    next_ms = ms + 300;
    if (!ready) { void *kc = il_find_class_ns("Framework.Managers", "Core"); ready = 1; m_get = kc ? il_find_method(kc, "get_Cinematics", 0) : 0;
                  dprintf(2, "[dtr/video] Core=%p get_Cinematics=%p\n", kc, m_get); }
    if (!m_get) return;
    cin = il_real_invoke(m_get, 0, 0, &ex);
    if (!cin || ex) return;
    k = il_obj_class(cin);
    fr = il_find_field(k, "cinematicRunning");
    if (!fr) { if (!logged) { void *it = 0, *f; logged = 1; dprintf(2, "[dtr/video] campo cinematicRunning nao achado; campos:"); while ((f = il_get_fields(k, &it)) != 0) dprintf(2, " %s", il_field_name(f)); dprintf(2, "\n"); } return; }
    il_field_get(cin, fr, &running);
    {   /* durante o video cinematicRunning continua 0; quem muda e currentData (ponteiro). O jogo nao limpa currentData
         * depois de encerrada a cinematica: cada valor novo e tratado uma unica vez (senao o fade reinicia sem parar) */
        static void *handled_cd; void *fd = il_find_field(k, "currentData"); void *cd = 0;
        if (fd) il_field_get(cin, fd, &cd);
        if (!running && cd && cd != handled_cd) {
            int clip_ms = il_cutscene_info(cd); void *fcn0 = il_find_field(k, "cinematicCancelled");
            running = 2; handled_cd = cd;
            if (!getenv("DTR_NO_VIDEO_PLAY") && clip_ms > 0 && vp_find(clip_ms, vp_path, sizeof vp_path)) {
                canc_start = 0; if (fcn0) il_field_get(cin, fcn0, &canc_start);
                vp_state = 0; vp_cmd = 1; vp_on = 1; vp_started = ms; running = 0;
                dprintf(2, "[dtr/video] cutscene %d ms -> %s\n", clip_ms, vp_path);
            }
        }
    }
    { static long ntick, last_log_ms; extern long syscall(long, ...); ntick++; if (ms - last_log_ms >= 10000) { last_log_ms = ms; dprintf(2, "[dtr/video] ticks=%ld running=%d tid=%ld pid=%d\n", ntick, running, syscall(178), getpid()); } }
    { static int last_run = -1; if ((int)running != last_run) { void *ft = il_find_field(k, "cinematicType"); int ty = -1; if (ft) il_field_get(cin, ft, &ty); dprintf(2, "[dtr/video] cinematicRunning=%d tipo=%d\n", running, ty); last_run = running; } }
    if (running && il_get_methods) { static int md; if (!md) { void *it = 0, *mm; md = 1; dprintf(2, "[dtr/video] metodos:");
        while ((mm = il_get_methods(k, &it)) != 0) dprintf(2, " %s(%u)", il_method_name(mm), il_param_count ? il_param_count(mm) : 0); dprintf(2, "\n"); } }
    if (vp_on) {   /* video em andamento: termina no fim do arquivo, em falha, quando o jogo cancela, ou apos 150 s */
        unsigned char canc = 0; void *fcn = il_find_field(k, "cinematicCancelled"); int by_game;
        if (fcn) il_field_get(cin, fcn, &canc);
        by_game = canc && !canc_start;
        if (vp_state != 2 && vp_state != 3 && !by_game && ms - vp_started < 150000) return;
        dprintf(2, "[dtr/video] fim da cutscene (estado=%d, cancelada pelo jogo=%d)\n", vp_state, by_game);
        vp_cmd = 2; vp_on = 0;
        if (by_game) return;
        running = 2;   /* acabou o video: encerra a cinematica do jogo como se tivesse terminado */
    }
    if (!running || ms - last_call_ms < 1000) return;
    {   void *m = il_find_method(k, "EndCutscene", 1), *args[1]; unsigned char yes = 1; void *e2 = 0;
        last_call_ms = ms;
        /* o video nunca fica "preparado" (nao ha player): cinematicRunning fica 0 e EndCutscene ignora o pedido.
         * Liga o campo (so quando o unico sinal e currentData) e entao cancela; EndCinematic() desliga a camera da cinematica */
        if (running == 2 && il_field_set) { unsigned char one = 1; il_field_set(cin, fr, &one); dprintf(2, "[dtr/video] cinematicRunning forcado para 1\n"); }
        if (!m) { dprintf(2, "[dtr/video] EndCutscene(1) nao encontrado\n"); return; }
        { void *rv; args[0] = &yes; rv = il_real_invoke(m, cin, args, &e2);
          dprintf(2, "[dtr/video] EndCutscene(true) retorno=%p -> %s\n", rv, e2 ? "EXCECAO" : "ok"); }
        {   void *me = il_find_method(k, "EndCinematic", 0), *e3 = 0;
            if (me) { il_real_invoke(me, cin, 0, &e3); dprintf(2, "[dtr/video] EndCinematic() -> %s\n", e3 ? "EXCECAO" : "ok"); }
        }
    }
}

static void *il_trace_invoke(void *method, void *obj, void **params, void **exc)
{
    void *r = il_real_invoke(method, obj, params, exc);
    if (il_quiet) { il_skip_tick(); return r; }
    unsigned long h = ((unsigned long)method >> 4) * 0x9E3779B97F4A7C15UL >> 51;   /* 13 bits */
    int i, first = 0;
    if (exc && *exc && il_nexc < 200) {
        void *mc = il_method_class(method), *ec = il_obj_class(*exc); void *gm; char msg[300] = "";
        il_nexc++;
        gm = il_find_method ? il_find_method(ec, "get_Message", 0) : 0;
        if (gm) { void *e2 = 0; void *s = il_real_invoke(gm, *exc, 0, &e2); if (!e2) il_utf16(msg, sizeof msg, s); }
        dprintf(2, "[dtr/il2cpp] EXCECAO em %s.%s::%s -> %s.%s: %s\n", il_class_ns(mc), il_class_name(mc), il_method_name(method),
                il_class_ns(ec), il_class_name(ec), msg);
    }
    if (il_nseen < 4000) {
        for (i = 0; i < 8192; i++) {
            unsigned slot = (unsigned)(h + i) & 8191; void **p = &il_seen[slot];
            if (*p == method) { il_cnt[slot]++; break; }
            if (!*p) { *p = method; il_cnt[slot] = 1; first = 1; break; }
        }
        if (first) {
            void *mc = il_method_class(method);
            il_watch_note(mc, obj);
            pthread_mutex_lock(il_mx); il_nseen++; pthread_mutex_unlock(il_mx);
            dprintf(2, "[dtr/il2cpp] #%d %s.%s::%s\n", il_nseen, il_class_ns(mc), il_class_name(mc), il_method_name(method));
        }
    }
    {   /* resumo de contagens aos 15 s e aos 35 s apos o inicio do rastreio */
        long ts[2]; static int d1, d2;
        clock_gettime(1, ts);
        if (!il_t0) il_t0 = ts[0];
        { static long next5 = 5; if (ts[0] - il_t0 >= next5) { next5 += 5; il_time(); if (getenv("DTR_PROBE_REWIRED")) il_probe_rewired(); } }
        if ((!d1 && ts[0] - il_t0 >= 15) || (!d2 && ts[0] - il_t0 >= 35)) {
            const char *tag = !d1 ? "T15" : "T35";
            pthread_mutex_lock(il_mx);
            if (!d1 && ts[0] - il_t0 >= 15) d1 = 1; else if (!d2 && ts[0] - il_t0 >= 35) d2 = 1; else tag = 0;
            pthread_mutex_unlock(il_mx);
            if (tag) { il_dump(tag); il_dump_watch(tag, d2 == 0); if (d2 == 0) il_dump_named(tag); }
        }
        /* GameStartScene espera o callback OnSettingsDataLoaded(bool), que neste port nunca chega
         * (settingsDataLoaded fica 0 e o prompt "PRESS ANY BUTTON TO SKIP" nao e liberado). Chama-o uma vez, 8 s apos o rastreio comecar.
         * Desligar: DTR_NO_FORCE_SETTINGS=1 */
        {
            static int forced;
            if (!forced && il_watch_o[0] && ts[0] - il_t0 >= 8 && il_find_method && !getenv("DTR_NO_FORCE_SETTINGS")) {
                void *mm = il_find_method(il_watch_k[0], "OnSettingsDataLoaded", 1);
                forced = 1;
                if (mm) {
                    unsigned char ok = 1; void *args[1]; void *ex = 0;
                    args[0] = &ok;
                    il_real_invoke(mm, il_watch_o[0], args, &ex);
                    dprintf(2, "[dtr/il2cpp] forcado GameStartScene::OnSettingsDataLoaded(true) -> %s\n", ex ? "EXCECAO" : "ok");
                } else dprintf(2, "[dtr/il2cpp] OnSettingsDataLoaded nao encontrado\n");
            }
        {   /* esconde a sobreposicao de toque do Android (direcional, ENTER, BACK); DTR_SHOW_TOUCH=1 mantem */
            static long nexttp; static void *(*get_go)(void *); static void (*set_act)(void *, int);
            if (il_watch_o[1] && !getenv("DTR_SHOW_TOUCH") && ts[0] >= nexttp) {
                nexttp = ts[0] + 2;
                if (!get_go) { get_go = (void *(*)(void *))il_resolve_icall("UnityEngine.Component::get_gameObject");
                               set_act = (void (*)(void *, int))il_resolve_icall("UnityEngine.GameObject::SetActive"); }
                if (get_go && set_act) { void *go = get_go(il_watch_o[1]); if (go) set_act(go, 0); }
            }
        }
        {   /* "Edit Controls" no Android abre o editor de layout dos botoes de toque; sem toque ele deixa o menu vazio e
             * o ControlMapper fechado por dentro. Troca o corpo dos dois lados por 'ret': o botao nao faz nada. DTR_KEEP_EDITOR=1 mantem */
            static int ne[2]; int k;
            static const int ci[2] = {1, 2}, na[2] = {1, 0};
            static const char *const nm[2] = {"OnEditControlsOpened", "onEditControlsSelected"};
            for (k = 0; k < 2; k++) {
                if (ne[k] || !il_watch_o[ci[k]] || !il_find_method || getenv("DTR_KEEP_EDITOR")) continue;
                ne[k] = 1;
                {   void *mm = il_find_method(il_watch_k[ci[k]], nm[k], na[k]);
                    if (mm && *(void **)mm) {
                        unsigned int *fn = *(unsigned int **)mm; unsigned long lo = (unsigned long)fn & ~4095UL;
                        if (mprotect((void *)lo, 8192, 7) == 0) { fn[0] = 0xd65f03c0u; flush_icache(fn, 4); mprotect((void *)lo, 8192, 5);
                            dprintf(2, "[dtr/il2cpp] %s neutralizado (%p)\n", nm[k], (void *)fn); }
                    } else dprintf(2, "[dtr/il2cpp] %s nao encontrado\n", nm[k]);
                }
            }
        }
        {   /* reparo de UI (a cada 500 ms) quando o mapeador de controles existe */
            static long nextui_ms;
            if (!getenv("DTR_NO_UIFIX") && il_find_method && il_watch_o[2] && ts[0] - il_t0 >= 10 && ts[0] * 1000 + ts[1] / 1000000 >= nextui_ms) { nextui_ms = ts[0] * 1000 + ts[1] / 1000000 + 500; il_ui_fix(); }
        }
        {   /* reparo periodico de sprites invisiveis (a cada 1 s) */
            static long nextsf_ms;
            if (!getenv("DTR_NO_SPRITEFIX") && il_find_method && il_watch_o[0] && ts[0] - il_t0 >= 10 && ts[0] * 1000 + ts[1] / 1000000 >= nextsf_ms) { nextsf_ms = ts[0] * 1000 + ts[1] / 1000000 + 100; il_sprite_fix(); }
        }
        {   /* fecha o ControlMapper (SELECT ou DTR_CLOSE_CM=<segundos>) */
            static int cc; const char *cs = getenv("DTR_CLOSE_CM");
            if (cs && !cc && ts[0] - il_t0 >= atoi(cs)) { cc = 1; cm_close_req = 1; }
            if (cm_close_req && il_watch_o[2] && il_find_method) {
                void *mm = il_find_method(il_watch_k[2], "Close", 1), *ex = 0; unsigned char sv = 1; void *args[1];
                args[0] = &sv; cm_close_req = 0;
                if (mm) { il_real_invoke(mm, il_watch_o[2], args, &ex); dprintf(2, "[dtr/il2cpp] CLOSE_CM: ControlMapper.Close(true) -> %s\n", ex ? "EXCECAO" : "ok"); }
            }
        }
        {   /* diagnostico: DTR_LOAD_SCENE=<nome da cena> [DTR_LOAD_AT=<s>] chama SceneLoader.LoadScene(string, Transition, Transition) */
            static int ls; const char *sn = getenv("DTR_LOAD_SCENE"); const char *at = getenv("DTR_LOAD_AT");
            if (sn && !ls && il_string_new && il_get_methods && ts[0] - il_t0 >= (at ? atoi(at) : 12)) {
                void *k = il_find_class("SceneLoader"), *it = 0, *m, *pick = 0, *ex = 0; ls = 1;
                while (k && (m = il_get_methods(k, &it)) != 0) if (same(il_method_name(m), "LoadScene")) {
                    unsigned n = il_param_count(m), i; dprintf(2, "[dtr/il2cpp] SceneLoader.LoadScene(%u):", n);
                    for (i = 0; i < n; i++) dprintf(2, " %s", il_type_name(il_method_param(m, i)));
                    dprintf(2, "\n");
                    if (!pick && n >= 1 && same(il_type_name(il_method_param(m, 0)), "System.String")) pick = m;
                }
                if (pick) {
                    void *args[8]; static int ival[8]; unsigned i, n = il_param_count(pick);
                    args[0] = il_string_new(sn);
                    for (i = 1; i < n && i < 8; i++) { ival[i] = 0; args[i] = &ival[i]; }
                    il_real_invoke(pick, 0, args, &ex);
                    dprintf(2, "[dtr/il2cpp] LOAD_SCENE %s -> %s\n", sn, ex ? "EXCECAO" : "ok");
                } else dprintf(2, "[dtr/il2cpp] LOAD_SCENE: sem overload com string\n");
            }
        }
        {   /* DTR_OPEN_CM=<segundos>: abre a tela "Editar controles" (Rewired ControlMapper.Open) para diagnostico */
            static int oc; const char *os = getenv("DTR_OPEN_CM");
            if (os && !oc && il_watch_o[2] && ts[0] - il_t0 >= atoi(os)) {
                void *mm = il_find_method(il_watch_k[2], "Open", 0), *ex = 0; oc = 1;
                if (mm) { il_real_invoke(mm, il_watch_o[2], 0, &ex); dprintf(2, "[dtr/il2cpp] OPEN_CM: ControlMapper.Open() -> %s\n", ex ? "EXCECAO" : "ok"); }
                else dprintf(2, "[dtr/il2cpp] OPEN_CM: Open() nao encontrado\n");
            }
        }
        }
        {   /* DTR_START_CR=<segundos> */
            static int sc1; const char *ss = getenv("DTR_START_CR");
            if (ss && !sc1 && il_watch_o[0] && ts[0] - il_t0 >= atoi(ss)) { sc1 = 1; il_start_cr(); }
        }
        {   /* DTR_REAL_LOAD=<segundos>: chama SettingsData.LoadFromCloud(OnSettingsDataLoaded) como a cena deveria */
            static int rl; const char *rs = getenv("DTR_REAL_LOAD");
            if (rs && !rl && il_watch_o[0] && ts[0] - il_t0 >= atoi(rs)) { rl = 1; il_real_load(); }
        }
        {   /* o Unity le 0 MB de RAM neste loader; devolve 2048 em SystemInfo.systemMemorySize (DTR_NO_FAKE_MEM=1 desliga) */
            static int fm; static const char *const mn[2] = {"UnityEngine.SystemInfo::GetSystemMemorySize", "UnityEngine.SystemInfo::get_systemMemorySize"};
            if (!fm && il_resolve_icall && ts[0] - il_t0 >= 1 && !getenv("DTR_NO_FAKE_MEM")) {
                int k; fm = 1;
                for (k = 0; k < 2; k++) {
                    void *f = (void *)il_resolve_icall(mn[k]);
                    dprintf(2, "[dtr/il2cpp] fake-mem %s -> %p\n", mn[k], f);
                    if (f && !write_jump((unsigned int *)f, (unsigned long)fake_mem_mb)) dprintf(2, "[dtr/il2cpp] systemMemorySize = 2048 (%s)\n", mn[k]);
                }
            }
        }
        {   /* DTR_FPS_LIMIT=<n>: Application.targetFrameRate = n e QualitySettings.vSyncCount = 0 (o port antigo limita a 30) */
            static int fl; const char *fs = getenv("DTR_FPS_LIMIT");
            if (fs && !fl && il_resolve_icall && ts[0] - il_t0 >= 1) {
                void (*set_fps)(int) = (void (*)(int))il_resolve_icall("UnityEngine.Application::set_targetFrameRate");
                void (*set_vs)(int) = (void (*)(int))il_resolve_icall("UnityEngine.QualitySettings::set_vSyncCount");
                fl = 1;
                if (set_vs) set_vs(0);
                if (set_fps) set_fps(atoi(fs));
                dprintf(2, "[dtr/il2cpp] FPS_LIMIT=%d (set_targetFrameRate=%p set_vSyncCount=%p)\n", atoi(fs), (void *)set_fps, (void *)set_vs);
            }
        }
        {   /* caminhos que o jogo enxerga (aos 6 s) */
            static int pp;
            if (!pp && ts[0] - il_t0 >= 6 && il_resolve_icall) {
                static const char *const nm[] = { "UnityEngine.Application::get_persistentDataPath", "UnityEngine.Application::get_dataPath",
                                                  "UnityEngine.Application::get_streamingAssetsPath", "UnityEngine.Application::get_temporaryCachePath", 0 };
                int k; pp = 1;
                for (k = 0; nm[k]; k++) {
                    void *(*f)(void) = (void *(*)(void))il_resolve_icall(nm[k]);
                    char s[400] = "";
                    if (f) il_utf16(s, sizeof s, f());
                    dprintf(2, "[dtr/il2cpp] CAMINHO %s = \"%s\"%s\n", nm[k] + 17, s, f ? "" : " (icall nao encontrada)");
                }
            }
        }
        /* DTR_ONLINE_INIT=<segundos>: cria o OnlineManager (singleton do jogo, nulo neste port) e chama Init() */
        {
            static int oi; const char *os = getenv("DTR_ONLINE_INIT");
            if (os && !oi && il_find_method && ts[0] - il_t0 >= atoi(os)) {
                void *k = il_find_class("OnlineManager");
                oi = 1;
                if (k) {
                    void *gi = il_find_method(k, "get_Instance", 0), *in = il_find_method(k, "Init", 0), *ex = 0, *inst = 0;
                    if (gi) inst = il_real_invoke(gi, 0, 0, &ex);
                    dprintf(2, "[dtr/il2cpp] OnlineManager.get_Instance() -> %p%s\n", inst, ex ? " EXCECAO" : "");
                    if (inst && in) { ex = 0; il_real_invoke(in, inst, 0, &ex); dprintf(2, "[dtr/il2cpp] OnlineManager.Init() -> %s\n", ex ? "EXCECAO" : "ok"); }
                } else dprintf(2, "[dtr/il2cpp] classe OnlineManager nao encontrada\n");
            }
        }
        /* DTR_FORCE_TITLE=<segundos>: carrega a cena de indice 1 (scene_title na ordem do build) com SceneManager.LoadScene(int),
         * saltando a cena de disclaimer que nao libera o "PRESS ANY BUTTON TO SKIP" */
        {
            static int forced_scene; const char *fs = getenv("DTR_FORCE_TITLE");
            if (fs && !forced_scene && il_scene_k && il_get_methods && il_method_param && ts[0] - il_t0 >= atoi(fs)) {
                void *it = 0, *mm, *target = 0;
                forced_scene = 1;
                while ((mm = il_get_methods(il_scene_k, &it)) != 0)
                    if (same(il_method_name(mm), "LoadScene") && il_param_count(mm) == 1 && il_type_enum(il_method_param(mm, 0)) == 8) { target = mm; break; }
                if (target) {
                    int idx = 1; void *args[1]; void *ex = 0;
                    args[0] = &idx;
                    il_real_invoke(target, 0, args, &ex);
                    dprintf(2, "[dtr/il2cpp] forcado SceneManager.LoadScene(%d) -> %s\n", idx, ex ? "EXCECAO" : "ok");
                } else dprintf(2, "[dtr/il2cpp] SceneManager.LoadScene(int) nao encontrado\n");
            }
        }
    }
    return r;
}

static void install_il2cpp_trace(void)
{
    void *m = nx_find_mod("libil2cpp.so");
    if (getenv("DTR_NO_IL2CPP_TRACE")) return;
    il_quiet = getenv("DTR_ILQUIET") != 0;
    if (!m) { dprintf(2, "[dtr/adapter] il2cpp trace: libil2cpp.so nao carregado\n"); return; }
    il_method_name = (const char *(*)(void *))nx_lookup_in(m, "il2cpp_method_get_name");
    il_class_name = (const char *(*)(void *))nx_lookup_in(m, "il2cpp_class_get_name");
    il_class_ns = (const char *(*)(void *))nx_lookup_in(m, "il2cpp_class_get_namespace");
    il_method_class = (void *(*)(void *))nx_lookup_in(m, "il2cpp_method_get_class");
    il_obj_class = (void *(*)(void *))nx_lookup_in(m, "il2cpp_object_get_class");
    il_find_method = (void *(*)(void *, const char *, int))nx_lookup_in(m, "il2cpp_class_get_method_from_name");
    il_str_chars = (unsigned short *(*)(void *))nx_lookup_in(m, "il2cpp_string_chars");
    il_str_len = (int (*)(void *))nx_lookup_in(m, "il2cpp_string_length");
    il_declaring = (void *(*)(void *))nx_lookup_in(m, "il2cpp_class_get_declaring_type");
    il_resolve_icall = (void *(*)(const char *))nx_lookup_in(m, "il2cpp_resolve_icall");
    il_get_fields = (void *(*)(void *, void **))nx_lookup_in(m, "il2cpp_class_get_fields");
    il_get_methods = (void *(*)(void *, void **))nx_lookup_in(m, "il2cpp_class_get_methods");
    il_get_parent = (void *(*)(void *))nx_lookup_in(m, "il2cpp_class_get_parent");
    il_field_name = (const char *(*)(void *))nx_lookup_in(m, "il2cpp_field_get_name");
    il_type_name = (const char *(*)(void *))nx_lookup_in(m, "il2cpp_type_get_name");
    il_field_type = (void *(*)(void *))nx_lookup_in(m, "il2cpp_field_get_type");
    il_type_enum = (int (*)(void *))nx_lookup_in(m, "il2cpp_type_get_type");
    il_field_get = (void (*)(void *, void *, void *))nx_lookup_in(m, "il2cpp_field_get_value");
    il_field_set = (void (*)(void *, void *, void *))nx_lookup_in(m, "il2cpp_field_set_value");
    il_field_sget = (void (*)(void *, void *))nx_lookup_in(m, "il2cpp_field_static_get_value");
    il_field_flags = (unsigned (*)(void *))nx_lookup_in(m, "il2cpp_field_get_flags");
    il_param_count = (unsigned (*)(void *))nx_lookup_in(m, "il2cpp_method_get_param_count");
    il_method_param = (void *(*)(void *, unsigned))nx_lookup_in(m, "il2cpp_method_get_param");
    il_domain_get = (void *(*)(void))nx_lookup_in(m, "il2cpp_domain_get");
    il_class_from_type = (void *(*)(void *))nx_lookup_in(m, "il2cpp_class_from_type");
    il_class_get_type = (void *(*)(void *))nx_lookup_in(m, "il2cpp_class_get_type");
    il_type_object = (void *(*)(void *))nx_lookup_in(m, "il2cpp_type_get_object");
    il_method_object = (void *(*)(void *, void *))nx_lookup_in(m, "il2cpp_method_get_object");
    il_method_flags = (unsigned (*)(void *, unsigned *))nx_lookup_in(m, "il2cpp_method_get_flags");
    il_domain_asms = (void *(*)(void *, unsigned long *))nx_lookup_in(m, "il2cpp_domain_get_assemblies");
    il_asm_image = (void *(*)(void *))nx_lookup_in(m, "il2cpp_assembly_get_image");
    il_from_name = (void *(*)(void *, const char *, const char *))nx_lookup_in(m, "il2cpp_class_from_name");
    il_string_new = (void *(*)(const char *))nx_lookup_in(m, "il2cpp_string_new");
    if (!il_get_fields || !il_field_name || !il_field_type || !il_type_enum || !il_field_get || !il_field_sget || !il_field_flags) il_get_fields = 0;
    if (!il_method_name || !il_class_name || !il_class_ns || !il_method_class || !il_obj_class) { dprintf(2, "[dtr/adapter] il2cpp trace: API incompleta\n"); return; }
    il_real_invoke = (il_invoke_t)override_symbol(m, "il2cpp_runtime_invoke", (void *)il_trace_invoke);
    dprintf(2, "[dtr/adapter] il2cpp trace %s\n", il_real_invoke ? "ativo" : "NAO instalado");
}

/* ---- remapeamento de caminhos do APK (GPL-3.0). */
/* ---- DTR_APK_ASSETS_DIR=<pasta>: o loader trata o APK como pasta e le "<apk>/assets/..." do disco (bin/Data),
 * enquanto o Unity abre "jar:file://<apk>!/..." como zip (AssetBundles). Com DTR_APK apontando para um zip dos
 * assets, os caminhos "<apk>/..." passam a ser "<pasta>/..." nas funcoes de arquivo que o loader importa. */
extern void *dlvsym(void *, const char *, const char *);
extern unsigned long strlen(const char *);
static char apk_dir[1024];
static unsigned long apk_len;

static const char *map_path(const char *p, char *buf, unsigned long n)
{
    static int init;
    if (!init) {
        const char *d = getenv("DTR_APK_ASSETS_DIR"), *a = getenv("DTR_APK");
        init = 1;
        if (d && a) { snprintf(apk_dir, sizeof apk_dir, "%s", d); apk_len = strlen(a); }
    }
    if (!apk_len || !p) return p;
    {
        const char *a = getenv("DTR_APK"); unsigned long i;
        for (i = 0; i < apk_len && p[i] == a[i]; i++) ;
        if (i < apk_len || p[i] != '/') return p;
        snprintf(buf, n, "%s%s", apk_dir, p + apk_len);
        return buf;
    }
}

#define REAL(var, name) if (!var) var = dlsym(RTLD_NEXT, name)
int open(const char *p, int fl, ...)
{
    static int (*real)(const char *, int, ...); char b[1400]; va_list ap; int mode;
    REAL(real, "open");
    __builtin_va_start(ap, fl); mode = __builtin_va_arg(ap, int); __builtin_va_end(ap);
    return real(map_path(p, b, sizeof b), fl, mode);
}
int open64(const char *p, int fl, ...)
{
    static int (*real)(const char *, int, ...); char b[1400]; va_list ap; int mode;
    REAL(real, "open64");
    __builtin_va_start(ap, fl); mode = __builtin_va_arg(ap, int); __builtin_va_end(ap);
    return real(map_path(p, b, sizeof b), fl, mode);
}
int openat(int dfd, const char *p, int fl, ...)
{
    static int (*real)(int, const char *, int, ...); char b[1400]; va_list ap; int mode;
    REAL(real, "openat");
    __builtin_va_start(ap, fl); mode = __builtin_va_arg(ap, int); __builtin_va_end(ap);
    return real(dfd, map_path(p, b, sizeof b), fl, mode);
}
void *fopen(const char *p, const char *m)
{
    static void *(*real)(const char *, const char *); char b[1400];
    REAL(real, "fopen");
    return real(map_path(p, b, sizeof b), m);
}
void *opendir(const char *p)
{
    static void *(*real)(const char *); char b[1400];
    REAL(real, "opendir");
    return real(map_path(p, b, sizeof b));
}
int access(const char *p, int m)
{
    static int (*real)(const char *, int); char b[1400];
    REAL(real, "access");
    return real(map_path(p, b, sizeof b), m);
}
int __xstat(int ver, const char *p, void *st)
{
    static int (*real)(int, const char *, void *); char b[1400];
    if (!real) real = (int (*)(int, const char *, void *))dlvsym(RTLD_NEXT, "__xstat", "GLIBC_2.17");
    return real(ver, map_path(p, b, sizeof b), st);
}

/* o loader faz stat/open dos caminhos do Android com syscall() direto: reescreve o caminho (2o argumento) em
 * faccessat(48), openat(56), newfstatat(79), statx(291), faccessat2(439) do aarch64 */
long syscall(long nr, ...)
{
    static long (*real)(long, ...);
    va_list ap; long a[6]; int i; char b[1400];
    REAL(real, "syscall");
    __builtin_va_start(ap, nr);
    for (i = 0; i < 6; i++) a[i] = __builtin_va_arg(ap, long);
    __builtin_va_end(ap);
    if (apk_len || getenv("DTR_APK_ASSETS_DIR"))
        if (nr == 48 || nr == 56 || nr == 79 || nr == 291 || nr == 439)
            a[1] = (long)map_path((const char *)a[1], b, sizeof b);
    return real(nr, a[0], a[1], a[2], a[3], a[4], a[5]);
}

/* gatilhos do loader: "modulos carregados" e "JNI_OnLoad(libmain.so)" (unity2017: __fprintf_chk; unity6-gles3: fprintf) */
static const char HOOK_VM_ST[] = "[st] JNI_OnLoad(libmain.so)";
static int hk_done, hk_vm_done;
static void hook_check(const char *fmt)
{
    if (!hk_done && (same(fmt, HOOK_FMT) || same(fmt, HOOK_FMT_ST))) { hk_done = 1; fix_sem_table(); install_il2cpp_trace(); load_extra(); }
    else if (hk_done && !hk_vm_done && (prefix(fmt, HOOK_VM) || prefix(fmt, HOOK_VM_ST))) { hk_vm_done = 1; fmod_jni_onload(); }
}

int fprintf(FILE *f, const char *fmt, ...)
{
    static int (*real_v)(FILE *, const char *, va_list);
    va_list ap; int r;
    if (!real_v) real_v = (int (*)(FILE *, const char *, va_list))dlsym(RTLD_NEXT, "vfprintf");
    __builtin_va_start(ap, fmt);
    r = real_v(f, fmt, ap);
    __builtin_va_end(ap);
    hook_check(fmt);
    return r;
}

int __fprintf_chk(FILE *f, int flag, const char *fmt, ...)
{
    static int (*real_v)(FILE *, int, const char *, va_list);
    va_list ap; int r;
    if (!real_v) real_v = (int (*)(FILE *, int, const char *, va_list))dlsym(RTLD_NEXT, "__vfprintf_chk");
    __builtin_va_start(ap, fmt);
    r = real_v(f, flag, fmt, ap);
    __builtin_va_end(ap);
    hook_check(fmt);
    /* DTR_CHAIN=1 (so para diagnostico): este adaptador roda junto de outro que usa as mesmas duas mensagens do loader como gatilho;
     * repassa essas duas (cada uma com um unico argumento int) ao proximo __fprintf_chk da cadeia de LD_PRELOAD */
    if (getenv("DTR_CHAIN") && (same(fmt, HOOK_FMT) || same(fmt, HOOK_FMT_ST) || prefix(fmt, HOOK_VM))) {
        static int (*next_fp)(FILE *, int, const char *, int);
        va_list ap2; int a;
        if (!next_fp) next_fp = (int (*)(FILE *, int, const char *, int))dlsym(RTLD_NEXT, "__fprintf_chk");
        __builtin_va_start(ap2, fmt); a = __builtin_va_arg(ap2, int); __builtin_va_end(ap2);
        if (next_fp) next_fp(f, flag, fmt, a);
    }
    return r;
}
