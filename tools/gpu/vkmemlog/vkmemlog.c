// Diagnostic intermediate libvulkan.so: logs Vulkan images/buffers/allocations and splits live memory by destination.
// Origin: doster00's Chained Echoes port (2026-12-06); v2 (2026-12-15, Minishoot NX): classification by bind and periodic summary.
// Variables: VKML_MIN_KB (default 1024) = threshold for per-object lines; VKML_SUM_S (default 10, 0 disables) = periodic summary;
// VKML_REAL = the real libvulkan. Usage: LD_LIBRARY_PATH=<folder> (the host dlopen()s "libvulkan.so"; LD_PRELOAD does not catch it).
// Summary "[vkml] sum": live memory by category — img1 (allocation with one image), imgN (several images = pool),
// buf (by usage bits), mix (images and buffers), unbound (not bound), by memoryTypeIndex, and the largest allocations with their caller.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
#include <vulkan/vulkan.h>
static PFN_vkGetDeviceProcAddr r_gdpa; static PFN_vkGetInstanceProcAddr r_gipa;
static PFN_vkCreateImage r_ci; static PFN_vkCreateBuffer r_cb; static PFN_vkAllocateMemory r_am; static PFN_vkFreeMemory r_fm;
static PFN_vkBindImageMemory r_bi; static PFN_vkBindBufferMemory r_bb; static PFN_vkDestroyBuffer r_db; static PFN_vkDestroyImage r_di;
static long long live, peak; static long minb = -1; static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
#define NM 65536
struct mem { VkDeviceMemory m; VkDeviceSize s; unsigned type, nimg, nbuf, busage; long long imgbytes; void *caller; };
static struct mem tab[NM];
#define NB 262144
static struct { VkBuffer b; unsigned usage; VkDeviceSize s; } btab[NB]; // live buffers (open hash)
static long long nbuf_live, buf_bytes_live, nimg_created;
static long mn(void) { if (minb < 0) { const char *e = getenv("VKML_MIN_KB"); minb = (e ? atol(e) : 1024) * 1024; } return minb; }
static unsigned bh(VkBuffer b) { return (unsigned)(((unsigned long long)(uintptr_t)b * 0x9E3779B97F4A7C15ull) >> 46) & (NB - 1); }
static struct mem *findm(VkDeviceMemory m) { for (int k = 0; k < NM; k++) if (tab[k].m == m) return &tab[k]; return 0; }
static const char *who(void *p, char *buf, size_t n) { Dl_info d; if (p && dladdr(p, &d) && d.dli_fname) { const char *f = strrchr(d.dli_fname, '/');
  snprintf(buf, n, "%s+%#lx", f ? f + 1 : d.dli_fname, (unsigned long)((char *)p - (char *)d.dli_fbase)); } else snprintf(buf, n, "%p", p); return buf; }
static VkResult w_ci(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) {
  VkResult r = r_ci(d, c, a, o); long long est = (long long)c->extent.width * c->extent.height * c->extent.depth * c->arrayLayers;
  __sync_fetch_and_add(&nimg_created, 1);
  if (est * 4 >= mn()) fprintf(stderr, "[vkml] image %ux%ux%u layers=%u mips=%u fmt=%d usage=%#x samples=%d r=%d\n", c->extent.width, c->extent.height, c->extent.depth, c->arrayLayers, c->mipLevels, c->format, c->usage, c->samples, r);
  return r; }
static VkResult w_cb(VkDevice d, const VkBufferCreateInfo *c, const VkAllocationCallbacks *a, VkBuffer *o) {
  VkResult r = r_cb(d, c, a, o); char w[160];
  if (r == VK_SUCCESS) { pthread_mutex_lock(&mu); unsigned h = bh(*o); for (unsigned k = 0; k < NB; k++) { unsigned j = (h + k) & (NB - 1);
      if (!btab[j].b || btab[j].b == (VkBuffer)(uintptr_t)1) { btab[j].b = *o; btab[j].usage = c->usage; btab[j].s = c->size; break; } }
    nbuf_live++; buf_bytes_live += c->size; pthread_mutex_unlock(&mu); }
  if ((long long)c->size >= mn()) fprintf(stderr, "[vkml] buffer %.1f MB usage=%#x caller=%s r=%d\n", c->size / 1048576.0, c->usage, who(__builtin_return_address(0), w, sizeof w), r); return r; }
static void w_db(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) {
  if (b) { pthread_mutex_lock(&mu); unsigned h = bh(b); for (unsigned k = 0; k < NB; k++) { unsigned j = (h + k) & (NB - 1);
      if (btab[j].b == b) { nbuf_live--; buf_bytes_live -= btab[j].s; btab[j].b = 0; /* leaves a tombstone: linear probing continues until found */ btab[j].b = (VkBuffer)(uintptr_t)1; btab[j].s = 0; break; }
      if (!btab[j].b) break; } pthread_mutex_unlock(&mu); }
  r_db(d, b, a); }
static void w_di(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { r_di(d, i, a); }
static VkResult w_am(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *o) {
  VkResult r = r_am(d, i, a, o); void *ra = __builtin_return_address(0); char w[160];
  if (r == VK_SUCCESS) { pthread_mutex_lock(&mu); live += i->allocationSize; if (live > peak) peak = live;
    for (int k = 0; k < NM; k++) if (!tab[k].m) { memset(&tab[k], 0, sizeof tab[k]); tab[k].m = *o; tab[k].s = i->allocationSize; tab[k].type = i->memoryTypeIndex; tab[k].caller = ra; break; }
    pthread_mutex_unlock(&mu); }
  if ((long long)i->allocationSize >= mn()) fprintf(stderr, "[vkml] alloc %.1f MB type=%u live=%.1f MB peak=%.1f caller=%s r=%d\n", i->allocationSize / 1048576.0, i->memoryTypeIndex, live / 1048576.0, peak / 1048576.0, who(ra, w, sizeof w), r);
  return r; }
static void w_fm(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) {
  pthread_mutex_lock(&mu); struct mem *t = m ? findm(m) : 0; if (t) { live -= t->s; t->m = 0; } pthread_mutex_unlock(&mu); r_fm(d, m, a); }
static VkResult w_bi(VkDevice d, VkImage im, VkDeviceMemory m, VkDeviceSize off) {
  VkMemoryRequirements rq; static PFN_vkGetImageMemoryRequirements gr; if (!gr) gr = (void *)r_gdpa(d, "vkGetImageMemoryRequirements");
  rq.size = 0; if (gr) gr(d, im, &rq);
  pthread_mutex_lock(&mu); struct mem *t = findm(m); if (t) { t->nimg++; t->imgbytes += rq.size; } pthread_mutex_unlock(&mu); return r_bi(d, im, m, off); }
static VkResult w_bb(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize off) {
  pthread_mutex_lock(&mu); unsigned u = 0, h = bh(b); for (unsigned k = 0; k < NB; k++) { unsigned j = (h + k) & (NB - 1); if (btab[j].b == b) { u = btab[j].usage; break; } if (!btab[j].b) break; }
  struct mem *t = findm(m); if (t) { t->nbuf++; t->busage |= u; } pthread_mutex_unlock(&mu); return r_bb(d, b, m, off); }
static void *sumthr(void *x) {
  int s = (int)(long)x; for (int n = 1;; n++) { sleep(s);
    double img1 = 0, imgN = 0, buf = 0, mix = 0, unb = 0, ty[32] = {0}, bu[8] = {0}; long cnt = 0; int top[6] = {-1, -1, -1, -1, -1, -1};
    pthread_mutex_lock(&mu);
    for (int k = 0; k < NM; k++) { struct mem *t = &tab[k]; if (!t->m) continue; double mb = t->s / 1048576.0; cnt++;
      if (t->type < 32) ty[t->type] += mb;
      if (t->nimg && t->nbuf) mix += mb; else if (t->nimg == 1) img1 += mb; else if (t->nimg) imgN += mb;
      else if (t->nbuf) { buf += mb; unsigned u = t->busage;
        if (u & VK_BUFFER_USAGE_STORAGE_BUFFER_BIT) bu[0] += mb; else if (u & VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT) bu[1] += mb;
        else if (u & (VK_BUFFER_USAGE_VERTEX_BUFFER_BIT | VK_BUFFER_USAGE_INDEX_BUFFER_BIT)) bu[2] += mb;
        else if (u == VK_BUFFER_USAGE_TRANSFER_SRC_BIT) bu[3] += mb; else if (u & VK_BUFFER_USAGE_TRANSFER_DST_BIT) bu[4] += mb; else bu[5] += mb; }
      else unb += mb;
      for (int q = 0; q < 6; q++) if (top[q] < 0 || tab[top[q]].s < t->s) { memmove(&top[q + 1], &top[q], (5 - q) * sizeof(int)); top[q] = k; break; } }
    fprintf(stderr, "[vkml] sum t=%ds live=%.1fMB peak=%.1f nalloc=%ld img1=%.1f imgN=%.1f buf=%.1f[ssbo=%.1f ubo=%.1f vtx/idx=%.1f src=%.1f dst=%.1f other=%.1f] mix=%.1f unbound=%.1f bufobj=%lld/%.1fMB images_created=%lld types:",
      n * s, live / 1048576.0, peak / 1048576.0, cnt, img1, imgN, buf, bu[0], bu[1], bu[2], bu[3], bu[4], bu[5], mix, unb, nbuf_live, buf_bytes_live / 1048576.0, nimg_created);
    for (int q = 0; q < 32; q++) if (ty[q] > 0) fprintf(stderr, " %d=%.1f", q, ty[q]);
    fprintf(stderr, "\n");
    for (int q = 0; q < 6; q++) if (top[q] >= 0) { struct mem *t = &tab[top[q]]; char w[160];
      fprintf(stderr, "[vkml]   top %.1fMB type=%u nimg=%u imgMB=%.1f nbuf=%u usage=%#x caller=%s\n", t->s / 1048576.0, t->type, t->nimg, t->imgbytes / 1048576.0, t->nbuf, t->busage, who(t->caller, w, sizeof w)); }
    pthread_mutex_unlock(&mu); } return 0; }
static PFN_vkVoidFunction wrap(const char *n, PFN_vkVoidFunction f) {
  if (!f) return f;
  if (!strcmp(n, "vkCreateImage")) { r_ci = (void *)f; return (PFN_vkVoidFunction)w_ci; }
  if (!strcmp(n, "vkCreateBuffer")) { r_cb = (void *)f; return (PFN_vkVoidFunction)w_cb; }
  if (!strcmp(n, "vkDestroyBuffer")) { r_db = (void *)f; return (PFN_vkVoidFunction)w_db; }
  if (!strcmp(n, "vkDestroyImage")) { r_di = (void *)f; return (PFN_vkVoidFunction)w_di; }
  if (!strcmp(n, "vkAllocateMemory")) { r_am = (void *)f; return (PFN_vkVoidFunction)w_am; }
  if (!strcmp(n, "vkFreeMemory")) { r_fm = (void *)f; return (PFN_vkVoidFunction)w_fm; }
  if (!strcmp(n, "vkBindImageMemory")) { r_bi = (void *)f; return (PFN_vkVoidFunction)w_bi; }
  if (!strcmp(n, "vkBindBufferMemory")) { r_bb = (void *)f; return (PFN_vkVoidFunction)w_bb; }
  return f; }
static void *real;
static void init(void) { if (!r_gdpa) { const char *e = getenv("VKML_REAL"); real = dlopen(e ? e : "/usr/lib/aarch64-linux-gnu/libvulkan.so.1", RTLD_NOW | RTLD_LOCAL);
  if (!real) { fprintf(stderr, "[vkml] no real libvulkan: %s\n", dlerror()); abort(); }
  r_gdpa = (PFN_vkGetDeviceProcAddr)dlsym(real, "vkGetDeviceProcAddr"); r_gipa = (PFN_vkGetInstanceProcAddr)dlsym(real, "vkGetInstanceProcAddr");
  const char *ss = getenv("VKML_SUM_S"); long s = ss ? atol(ss) : 10; if (s > 0) { pthread_t th; pthread_create(&th, 0, sumthr, (void *)s); pthread_detach(th); }
  fprintf(stderr, "[vkml] active v2 sum=%lds\n", s); } }
PFN_vkVoidFunction vkGetDeviceProcAddr(VkDevice d, const char *n) { init(); PFN_vkVoidFunction f = r_gdpa(d, n); if (!strcmp(n, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr; return wrap(n, f); }
PFN_vkVoidFunction vkGetInstanceProcAddr(VkInstance i, const char *n) { init(); PFN_vkVoidFunction f = r_gipa(i, n);
  if (!strcmp(n, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr; if (!strcmp(n, "vkGetInstanceProcAddr")) return (PFN_vkVoidFunction)vkGetInstanceProcAddr; return wrap(n, f); }
#define FWD(nm, rf, sym) if (!rf) rf = dlsym(real, sym)
VkResult vkCreateImage(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) { init(); FWD(, r_ci, "vkCreateImage"); return w_ci(d, c, a, o); }
VkResult vkCreateBuffer(VkDevice d, const VkBufferCreateInfo *c, const VkAllocationCallbacks *a, VkBuffer *o) { init(); FWD(, r_cb, "vkCreateBuffer"); return w_cb(d, c, a, o); }
void vkDestroyBuffer(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a) { init(); FWD(, r_db, "vkDestroyBuffer"); w_db(d, b, a); }
void vkDestroyImage(VkDevice d, VkImage i, const VkAllocationCallbacks *a) { init(); FWD(, r_di, "vkDestroyImage"); w_di(d, i, a); }
VkResult vkAllocateMemory(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *o) { init(); FWD(, r_am, "vkAllocateMemory"); return w_am(d, i, a, o); }
void vkFreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) { init(); FWD(, r_fm, "vkFreeMemory"); w_fm(d, m, a); }
VkResult vkBindImageMemory(VkDevice d, VkImage i, VkDeviceMemory m, VkDeviceSize o) { init(); FWD(, r_bi, "vkBindImageMemory"); return w_bi(d, i, m, o); }
VkResult vkBindBufferMemory(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize o) { init(); FWD(, r_bb, "vkBindBufferMemory"); return w_bb(d, b, m, o); }
