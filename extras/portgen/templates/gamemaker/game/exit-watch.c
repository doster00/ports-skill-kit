/* exit-watch: terminates a process when the controller SELECT + START are pressed together TWICE within 3 s
 * (as in the other ports; holding START and tapping SELECT twice also counts). A single press does nothing.
 * Usage: exit-watch <pid> [select_code=314] [start_code=315]   (evdev codes: BTN_SELECT / BTN_START)
 * Reads /dev/input/event* directly: independent of SDL and of the controller mapping, so it works on any device.
 * Exits by itself when the process ends. License: GPL-3.0-or-later (written for this port). */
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
        if (kill(pid, 0) != 0) break;                          /* game already exited */
        if (n == 0 && scan-- <= 0) { n = open_pads(fd, sel, sta); scan = 40; }   /* look again every ~2 s */
        for (i = 0; i < MAXDEV; i++) {
            unsigned char st[KEY_MAX / 8 + 1];
            if (fd[i] < 0) continue;
            memset(st, 0, sizeof st);
            if (ioctl(fd[i], EVIOCGKEY(sizeof st), st) < 0) { close(fd[i]); fd[i] = -1; if (--n < 0) n = 0; continue; }
            if (BITSET(st, sel) && BITSET(st, sta)) down = 1;
        }
        if (presses && ++since > 60) presses = 0;              /* 3 s window (60 reads of 50 ms) */
        if (down && !down_prev) {                              /* rising edge of the combo */
            if (++presses == 1) since = 0;
            if (presses >= 2) {
                fprintf(stderr, "exit-watch: SELECT+START x2 -> terminating %d\n", (int)pid);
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
