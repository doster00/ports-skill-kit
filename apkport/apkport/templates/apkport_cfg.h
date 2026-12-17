/* apkport_cfg.h - reads the configuration the launcher exports (conf/apkport.ini -> APKPORT_*)
 * and provides a glTexImage2D hook that downscales uncompressed textures.
 * For .so loaders (so_loader route). A single header, C99, no dependencies.
 *
 *   #define APKPORT_CFG_IMPL   in ONE .c file before the include.
 *
 *   apkport_cfg c; apkport_cfg_load(&c);          // at the start of main()
 *   create the EGL surface / FBO with c.render_w x c.render_h and scale to c.panel_w x c.panel_h
 *   in the import table:  {"glTexImage2D", (uintptr_t)apkport_glTexImage2D}
 *   and before the first frame: apkport_tex_init(glTexImage2D_real, c.texture_scale);
 */
#ifndef APKPORT_CFG_H
#define APKPORT_CFG_H
#include <stdint.h>

typedef struct {
    int panel_w, panel_h;     /* logical panel (already landscape) */
    int render_w, render_h;   /* requested internal size */
    float render_scale;
    int fps;                  /* 0 = the game's own */
    int quality;              /* 0 low, 1 medium, 2 high */
    int texture_scale;        /* 1, 2 or 4: divisor of the texture side */
    int rotated;              /* 1 = portrait physical panel */
    char soc[32];
} apkport_cfg;

void apkport_cfg_load(apkport_cfg *c);

typedef void (*apkport_teximage2d_fn)(unsigned target, int level, int internalformat, int width, int height,
                                      int border, unsigned format, unsigned type, const void *pixels);
void apkport_tex_init(apkport_teximage2d_fn real, int divisor);
void apkport_glTexImage2D(unsigned target, int level, int internalformat, int width, int height,
                          int border, unsigned format, unsigned type, const void *pixels);
/* average of d x d blocks; returns a new buffer (free) or NULL if it cannot be reduced */
uint8_t *apkport_downscale(const uint8_t *src, int w, int h, int channels, int d, int *ow, int *oh);

#ifdef APKPORT_CFG_IMPL
#include <stdlib.h>
#include <string.h>

static int apkport__envi(const char *k, int def) { const char *v = getenv(k); return v && *v ? atoi(v) : def; }

void apkport_cfg_load(apkport_cfg *c) {
    const char *q = getenv("APKPORT_QUALITY"), *s = getenv("APKPORT_SOC"), *f = getenv("APKPORT_FPS");
    memset(c, 0, sizeof *c);
    c->panel_w = apkport__envi("APKPORT_PANEL_W", 640);
    c->panel_h = apkport__envi("APKPORT_PANEL_H", 480);
    c->render_w = apkport__envi("APKPORT_RENDER_W", c->panel_w);
    c->render_h = apkport__envi("APKPORT_RENDER_H", c->panel_h);
    c->render_scale = getenv("APKPORT_RENDER_SCALE") ? (float)atof(getenv("APKPORT_RENDER_SCALE")) : 1.0f;
    c->fps = f && strcmp(f, "auto") ? atoi(f) : 0;
    c->quality = !q ? 2 : !strcmp(q, "low") ? 0 : !strcmp(q, "medium") ? 1 : 2;
    c->texture_scale = apkport__envi("APKPORT_TEXTURE_SCALE", 1);
    if (c->texture_scale != 2 && c->texture_scale != 4) c->texture_scale = 1;
    c->rotated = apkport__envi("APKPORT_ROTATED", 0);
    strncpy(c->soc, s ? s : "unknown", sizeof c->soc - 1);
}

uint8_t *apkport_downscale(const uint8_t *src, int w, int h, int ch, int d, int *ow, int *oh) {
    int nw = w / d, nh = h / d, x, y, k, i, j;
    uint8_t *dst;
    if (!src || d < 2 || nw < 1 || nh < 1 || w % d || h % d) return NULL;
    dst = (uint8_t *)malloc((size_t)nw * nh * ch);
    if (!dst) return NULL;
    for (y = 0; y < nh; y++)
        for (x = 0; x < nw; x++)
            for (k = 0; k < ch; k++) {
                unsigned sum = 0;
                for (j = 0; j < d; j++)
                    for (i = 0; i < d; i++)
                        sum += src[((size_t)(y * d + j) * w + (x * d + i)) * ch + k];
                dst[((size_t)y * nw + x) * ch + k] = (uint8_t)((sum + d * d / 2) / (d * d));
            }
    *ow = nw; *oh = nh;
    return dst;
}

static apkport_teximage2d_fn apkport__real;
static int apkport__div = 1;

void apkport_tex_init(apkport_teximage2d_fn real, int divisor) { apkport__real = real; apkport__div = divisor; }

/* Downscales only: GL_TEXTURE_2D (0x0DE1), GL_UNSIGNED_BYTE (0x1401), RGBA/RGB/LUMINANCE/ALPHA, level 0,
 * side >= 64 and divisible. Everything else passes through untouched (compressed ETC2/ASTC, levels > 0, cubemaps).
 * LIMITS the game adapter has to handle:
 *  - a game that uploads the mipmap chain by hand (levels 1..n) ends up with an incomplete texture;
 *  - a game that updates the texture with glTexSubImage2D (font atlas, video) uses the old coordinates.
 * In those cases export APKPORT_TEX_NO_DOWNSCALE=1 for the game, or handle those two imports too. */
void apkport_glTexImage2D(unsigned target, int level, int internalformat, int width, int height,
                          int border, unsigned format, unsigned type, const void *pixels) {
    int ch = format == 0x1908 ? 4 : format == 0x1907 ? 3 : (format == 0x1909 || format == 0x1906) ? 1 : 0;
    static int off = -1;
    if (off < 0) off = getenv("APKPORT_TEX_NO_DOWNSCALE") != NULL;
    if (!off && apkport__div > 1 && target == 0x0DE1 && level == 0 && type == 0x1401 && ch && pixels &&
        width >= 64 && height >= 64 && (ch == 4 || width % (4 * apkport__div) == 0)) {
        int ow, oh;
        uint8_t *small = apkport_downscale((const uint8_t *)pixels, width, height, ch, apkport__div, &ow, &oh);
        if (small) {
            apkport__real(target, level, internalformat, ow, oh, border, format, type, small);
            free(small);
            return;
        }
    }
    apkport__real(target, level, internalformat, width, height, border, format, type, pixels);
}
#endif /* APKPORT_CFG_IMPL */
#endif
