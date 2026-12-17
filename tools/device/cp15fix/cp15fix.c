// cp15fix.so (armhf, LD_PRELOAD): arm64 kernels without CONFIG_ARMV8_DEPRECATED (e.g. Arch-R 3.2.0)
// raise SIGILL on the ARMv6 CP15 barriers (mcr p15,0,Rt,c7,c10,5/4 and c7,c5,4). This shim handles
// SIGILL before any other handler: it swaps the barrier for the equivalent ARMv7 one (dmb/dsb/isb) in
// the code itself and continues. Other instructions go to the program's handler (e.g. Mono).
// doster00, 2026-12-14. Public domain / CC0.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <ucontext.h>
#include <unistd.h>

typedef int (*sigaction_fn)(int, const struct sigaction *, struct sigaction *);
static sigaction_fn real_sigaction;
static struct sigaction next_act;   // o tratador de SIGILL que o programa pediu
static int have_next;
static int logged;

static void say(const char *s) { (void)!write(2, s, strlen(s)); }
static void hex(uint32_t v) {
    char b[11] = "0x"; for (int i = 0; i < 8; i++) b[2 + i] = "0123456789abcdef"[(v >> (28 - 4 * i)) & 15];
    b[10] = 0; say(b);
}

static void patch(void *at, const void *code, size_t n) {
    uintptr_t pg = (uintptr_t)at & ~(uintptr_t)4095;
    size_t len = ((uintptr_t)at + n - pg + 4095) & ~(size_t)4095;
    if (mprotect((void *)pg, len, PROT_READ | PROT_WRITE | PROT_EXEC) == 0) {
        memcpy(at, code, n);
        __builtin___clear_cache((char *)at, (char *)at + n);
    }
}

// 0 = barreira dmb, 1 = dsb, 2 = isb, -1 = outra coisa
static int kind(uint32_t w) {
    switch (w & 0x0FFF0FFFu) {
    case 0x0E070FBAu: return 0;   // mcr p15,0,Rt,c7,c10,5
    case 0x0E070F9Au: return 1;   // mcr p15,0,Rt,c7,c10,4
    case 0x0E070F95u: return 2;   // mcr p15,0,Rt,c7,c5,4
    }
    return -1;
}

static void on_sigill(int sig, siginfo_t *si, void *uc_) {
    ucontext_t *uc = uc_;
    uint32_t pc = uc->uc_mcontext.arm_pc;
    int thumb = (uc->uc_mcontext.arm_cpsr >> 5) & 1;
    uint32_t w;
    if (thumb) { uint16_t *h = (uint16_t *)pc; w = ((uint32_t)h[0] << 16) | h[1]; }
    else w = *(uint32_t *)pc;
    int k = kind(thumb ? (w | 0xE0000000u) : w);
    if (k >= 0) {
        __sync_synchronize();
        static const uint32_t arm[3] = {0xF57FF05Bu, 0xF57FF04Bu, 0xF57FF06Fu};          // dmb ish, dsb ish, isb
        static const uint16_t thm[3][2] = {{0xF3BF, 0x8F5B}, {0xF3BF, 0x8F4B}, {0xF3BF, 0x8F6F}};
        if (thumb) patch((void *)pc, thm[k], 4);
        else if ((w >> 28) == 0xE) patch((void *)pc, &arm[k], 4);
        uc->uc_mcontext.arm_pc = pc + 4;
        if (logged < 3) { logged++; say("[cp15fix] CP15 barrier replaced at "); hex(pc); say(" instr "); hex(w); say("\n"); }
        return;
    }
    say("[cp15fix] unhandled SIGILL at "); hex(pc); say(thumb ? " (thumb) instr " : " instr "); hex(w); say("\n");
    if (have_next) {
        if (next_act.sa_flags & SA_SIGINFO) { if (next_act.sa_sigaction) next_act.sa_sigaction(sig, si, uc_); return; }
        if (next_act.sa_handler != SIG_DFL && next_act.sa_handler != SIG_IGN) { next_act.sa_handler(sig); return; }
    }
    struct sigaction d; memset(&d, 0, sizeof d); d.sa_handler = SIG_DFL;
    real_sigaction(SIGILL, &d, NULL);   // retries the instruction and dies with SIGILL
}

static void init(void) {
    if (real_sigaction) return;
    real_sigaction = (sigaction_fn)dlsym(RTLD_NEXT, "sigaction");
}

int sigaction(int sig, const struct sigaction *act, struct sigaction *old) {
    init();
    if (sig != SIGILL) return real_sigaction(sig, act, old);
    if (old) *old = have_next ? next_act : (struct sigaction){0};
    if (act) { next_act = *act; have_next = 1; }
    return 0;
}

sighandler_t signal(int sig, sighandler_t h) {
    struct sigaction a, o; memset(&a, 0, sizeof a); a.sa_handler = h; sigemptyset(&a.sa_mask); a.sa_flags = SA_RESTART;
    if (sigaction(sig, &a, &o) < 0) return SIG_ERR;
    return o.sa_handler;
}

__attribute__((constructor)) static void start(void) {
    init();
    struct sigaction a; memset(&a, 0, sizeof a);
    a.sa_sigaction = on_sigill; a.sa_flags = SA_SIGINFO | SA_NODEFER | SA_ONSTACK; sigemptyset(&a.sa_mask);
    real_sigaction(SIGILL, &a, NULL);
    say("[cp15fix] ativo\n");
}
