/* exit-watch: encerra um processo quando SELECT + START do controle sao apertados juntos DUAS vezes em ate 3 s
 * (como nos outros ports; START segurado e SELECT tocado duas vezes tambem vale). Um aperto so nao faz nada.
 * Uso: exit-watch <pid> [codigo_select=314] [codigo_start=315]   (codigos evdev: BTN_SELECT / BTN_START)
 * Le direto o /dev/input/event*: nao depende do SDL nem do mapeamento do controle, entao serve em qualquer aparelho.
 * Sai sozinho quando o processo termina. Licenca: GPL-3.0-or-later (escrito para este port). */
#include <dirent.h>
#include <fcntl.h>
#include <linux/input.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define MAXDEV 16
#define BITSET(a, n) ((a)[(n) / 8] & (1 << ((n) % 8)))

static int open_pads(int *fd, int sel, int sta)
{
    int n = 0, i; char path[64]; DIR *d = opendir("/dev/input"); struct dirent *e;
    if (!d) return 0;
    while ((e = readdir(d)) && n < MAXDEV) {
        unsigned char keys[KEY_MAX / 8 + 1]; int f;
        if (strncmp(e->d_name, "event", 5)) continue;
        snprintf(path, sizeof path, "/dev/input/%.40s", e->d_name);
        f = open(path, O_RDONLY | O_NONBLOCK);
        if (f < 0) continue;
        memset(keys, 0, sizeof keys);
        if (ioctl(f, EVIOCGBIT(EV_KEY, sizeof keys), keys) < 0 || !BITSET(keys, sel) || !BITSET(keys, sta)) { close(f); continue; }
        fd[n++] = f;
    }
    closedir(d);
    for (i = n; i < MAXDEV; i++) fd[i] = -1;
    return n;
}

int main(int argc, char **argv)
{
    pid_t pid; int sel = BTN_SELECT, sta = BTN_START, down_prev = 0, presses = 0, since = 0, fd[MAXDEV], n = 0, i, scan = 0;
    if (argc < 2) return 2;
    pid = (pid_t)atoi(argv[1]);
    if (argc > 2) sel = atoi(argv[2]);
    if (argc > 3) sta = atoi(argv[3]);
    for (i = 0; i < MAXDEV; i++) fd[i] = -1;
    for (;;) {
        int down = 0;
        if (kill(pid, 0) != 0) break;                          /* jogo ja saiu */
        if (n == 0 && scan-- <= 0) { n = open_pads(fd, sel, sta); scan = 40; }   /* procura de novo a cada ~2 s */
        for (i = 0; i < MAXDEV; i++) {
            unsigned char st[KEY_MAX / 8 + 1];
            if (fd[i] < 0) continue;
            memset(st, 0, sizeof st);
            if (ioctl(fd[i], EVIOCGKEY(sizeof st), st) < 0) { close(fd[i]); fd[i] = -1; if (--n < 0) n = 0; continue; }
            if (BITSET(st, sel) && BITSET(st, sta)) down = 1;
        }
        if (presses && ++since > 60) presses = 0;              /* janela de 3 s (60 leituras de 50 ms) */
        if (down && !down_prev) {                              /* borda de subida do combo */
            if (++presses == 1) since = 0;
            if (presses >= 2) {
                fprintf(stderr, "exit-watch: SELECT+START x2 -> encerrando %d\n", (int)pid);
                kill(pid, SIGTERM); usleep(1500000);
                if (kill(pid, 0) == 0) kill(pid, SIGKILL);
                break;
            }
        }
        down_prev = down;
        usleep(50000);
    }
    return 0;
}
