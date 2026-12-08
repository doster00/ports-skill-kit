// LD_PRELOAD de diagnóstico: registra imagens/buffers/alocações Vulkan >= VKML_MIN_KB (padrão 1024) em stderr com o total vivo.
// Origem: port Chained Echoes de doster00 (06/12/2026). Ver tools/README.md e CREDITOS.md.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <vulkan/vulkan.h>
static PFN_vkGetDeviceProcAddr r_gdpa; static PFN_vkGetInstanceProcAddr r_gipa;
static PFN_vkCreateImage r_ci; static PFN_vkCreateBuffer r_cb; static PFN_vkAllocateMemory r_am; static PFN_vkFreeMemory r_fm;
static long long live, peak; static long minb = -1; static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
#define NM 65536
static struct { VkDeviceMemory m; VkDeviceSize s; } tab[NM];
static long mn(void) { if (minb < 0) { const char *e = getenv("VKML_MIN_KB"); minb = (e ? atol(e) : 1024) * 1024; } return minb; }
static VkResult w_ci(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) {
  VkResult r = r_ci(d, c, a, o); long long est = (long long)c->extent.width * c->extent.height * c->extent.depth * c->arrayLayers;
  if (est * 4 >= mn()) fprintf(stderr, "[vkml] image %ux%ux%u layers=%u mips=%u fmt=%d usage=%#x samples=%d r=%d\n", c->extent.width, c->extent.height, c->extent.depth, c->arrayLayers, c->mipLevels, c->format, c->usage, c->samples, r);
  return r; }
static VkResult w_cb(VkDevice d, const VkBufferCreateInfo *c, const VkAllocationCallbacks *a, VkBuffer *o) {
  VkResult r = r_cb(d, c, a, o); if ((long long)c->size >= mn()) fprintf(stderr, "[vkml] buffer %.1f MB usage=%#x caller=%p r=%d\n", c->size / 1048576.0, c->usage, __builtin_return_address(0), r); return r; }
static VkResult w_am(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *o) {
  VkResult r = r_am(d, i, a, o);
  if (r == VK_SUCCESS) { pthread_mutex_lock(&mu); live += i->allocationSize; if (live > peak) peak = live;
    for (int k = 0; k < NM; k++) if (!tab[k].m) { tab[k].m = *o; tab[k].s = i->allocationSize; break; } pthread_mutex_unlock(&mu); }
  if ((long long)i->allocationSize >= mn()) fprintf(stderr, "[vkml] alloc %.1f MB type=%u live=%.1f MB peak=%.1f r=%d\n", i->allocationSize / 1048576.0, i->memoryTypeIndex, live / 1048576.0, peak / 1048576.0, r);
  return r; }
static void w_fm(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) {
  pthread_mutex_lock(&mu); for (int k = 0; k < NM; k++) if (tab[k].m == m) { live -= tab[k].s; tab[k].m = 0; break; } pthread_mutex_unlock(&mu); r_fm(d, m, a); }
static PFN_vkVoidFunction wrap(const char *n, PFN_vkVoidFunction f) {
  if (!f) return f;
  if (!strcmp(n, "vkCreateImage")) { r_ci = (void *)f; return (PFN_vkVoidFunction)w_ci; }
  if (!strcmp(n, "vkCreateBuffer")) { r_cb = (void *)f; return (PFN_vkVoidFunction)w_cb; }
  if (!strcmp(n, "vkAllocateMemory")) { r_am = (void *)f; return (PFN_vkVoidFunction)w_am; }
  if (!strcmp(n, "vkFreeMemory")) { r_fm = (void *)f; return (PFN_vkVoidFunction)w_fm; }
  return f; }
static void *real;
static void init(void) { if (!r_gdpa) { const char *e = getenv("VKML_REAL"); real = dlopen(e ? e : "/usr/lib/aarch64-linux-gnu/libvulkan.so.1", RTLD_NOW | RTLD_LOCAL);
  if (!real) { fprintf(stderr, "[vkml] sem libvulkan real: %s\n", dlerror()); abort(); }
  r_gdpa = (PFN_vkGetDeviceProcAddr)dlsym(real, "vkGetDeviceProcAddr"); r_gipa = (PFN_vkGetInstanceProcAddr)dlsym(real, "vkGetInstanceProcAddr"); fprintf(stderr, "[vkml] ativo\n"); } }
PFN_vkVoidFunction vkGetDeviceProcAddr(VkDevice d, const char *n) { init(); PFN_vkVoidFunction f = r_gdpa(d, n); if (!strcmp(n, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr; return wrap(n, f); }
PFN_vkVoidFunction vkGetInstanceProcAddr(VkInstance i, const char *n) { init(); PFN_vkVoidFunction f = r_gipa(i, n);
  if (!strcmp(n, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)vkGetDeviceProcAddr; if (!strcmp(n, "vkGetInstanceProcAddr")) return (PFN_vkVoidFunction)vkGetInstanceProcAddr; return wrap(n, f); }
VkResult vkCreateImage(VkDevice d, const VkImageCreateInfo *c, const VkAllocationCallbacks *a, VkImage *o) { init(); if (!r_ci) r_ci = dlsym(real, "vkCreateImage"); return w_ci(d, c, a, o); }
VkResult vkCreateBuffer(VkDevice d, const VkBufferCreateInfo *c, const VkAllocationCallbacks *a, VkBuffer *o) { init(); if (!r_cb) r_cb = dlsym(real, "vkCreateBuffer"); return w_cb(d, c, a, o); }
VkResult vkAllocateMemory(VkDevice d, const VkMemoryAllocateInfo *i, const VkAllocationCallbacks *a, VkDeviceMemory *o) { init(); if (!r_am) r_am = dlsym(real, "vkAllocateMemory"); return w_am(d, i, a, o); }
void vkFreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a) { init(); if (!r_fm) r_fm = dlsym(real, "vkFreeMemory"); w_fm(d, m, a); }
