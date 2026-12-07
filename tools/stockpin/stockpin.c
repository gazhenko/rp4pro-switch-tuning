#define _GNU_SOURCE
/*
 * stockpin: a pass-through Vulkan HAL module for Eden's custom-driver loader (adrenotools).
 * It starts a thread that pins Eden's hot threads to the big cores (Eden pins its emulated
 * CPU threads to cores 0-3, which are the A55 little cores on the Dimensity 1100), then loads
 * the real Arm Mali driver and hands its hwvulkan device back to the loader unchanged.
 * Knob: Android property debug.stockpin.mask (hex CPU mask, default f0, 0 = no pinning).
 */
#include <dirent.h>
#include <dlfcn.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <android/log.h>
#include <sys/system_properties.h>

#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "stockpin", __VA_ARGS__)

struct hw_module_t;
struct hw_device_t;
typedef struct hw_module_methods_t {
   int (*open)(const struct hw_module_t *module, const char *id, struct hw_device_t **device);
} hw_module_methods_t;
typedef struct hw_module_t {
   uint32_t tag;
   uint16_t module_api_version;
   uint16_t hal_api_version;
   const char *id;
   const char *name;
   const char *author;
   hw_module_methods_t *methods;
   void *dso;
   uint64_t reserved[32 - 7];
} hw_module_t;

#define MAKE_TAG(A, B, C, D) (((A) << 24) | ((B) << 16) | ((C) << 8) | (D))
#define HARDWARE_MODULE_TAG MAKE_TAG('H', 'W', 'M', 'T')

static unsigned long pin_mask = 0xf0;

static int
wanted(const char *c)
{
   static const char *const names[] = {"CPUCore_", "GPU", "VulkanWorker", "VulkanPresent",
                                       "GPUFencingThrea", "HostTiming", "Core", "nvservices",
                                       "mali-"};
   for (unsigned i = 0; i < sizeof(names) / sizeof(names[0]); i++)
      if (!strncmp(c, names[i], strlen(names[i])))
         return 1;
   return 0;
}

static void *
pin_thread(void *arg)
{
   (void)arg;
   cpu_set_t set;
   CPU_ZERO(&set);
   for (int c = 0; c < 64; c++)
      if (pin_mask & (1ul << c))
         CPU_SET(c, &set);
   int logged = 0;
   for (;;) {
      DIR *d = opendir("/proc/self/task");
      unsigned pinned = 0;
      if (d) {
         struct dirent *e;
         while ((e = readdir(d))) {
            if (e->d_name[0] < '0' || e->d_name[0] > '9')
               continue;
            char path[64], comm[32] = {0};
            snprintf(path, sizeof(path), "/proc/self/task/%s/comm", e->d_name);
            FILE *f = fopen(path, "r");
            if (!f)
               continue;
            if (fgets(comm, sizeof(comm), f)) {
               comm[strcspn(comm, "\n")] = 0;
               if (wanted(comm) && sched_setaffinity(atoi(e->d_name), sizeof(set), &set) == 0)
                  pinned++;
            }
            fclose(f);
         }
         closedir(d);
      }
      if (!logged && pinned) {
         LOG("pinned %u threads to mask 0x%lx", pinned, pin_mask);
         logged = 1;
      }
      usleep(500000);
   }
   return NULL;
}

static hw_module_t *
real_module(void)
{
   static hw_module_t *real;
   if (real)
      return real;
   void *h = NULL;
   void *vs = dlopen("libvndksupport.so", RTLD_NOW);
   if (vs) {
      void *(*load_sphal)(const char *, int) = (void *(*)(const char *, int))dlsym(vs, "android_load_sphal_library");
      if (load_sphal)
         h = load_sphal("/vendor/lib64/hw/vulkan.mali.so", RTLD_NOW | RTLD_LOCAL);
   }
   if (!h)
      h = dlopen("/vendor/lib64/hw/vulkan.mali.so", RTLD_NOW | RTLD_LOCAL);
   if (!h) {
      LOG("cannot load vulkan.mali.so: %s", dlerror());
      return NULL;
   }
   real = (hw_module_t *)dlsym(h, "HMI");
   LOG("real driver HMI %p", (void *)real);
   return real;
}

static int
shim_open(const hw_module_t *module, const char *id, struct hw_device_t **device)
{
   (void)module;
   char v[PROP_VALUE_MAX] = {0};
   if (__system_property_get("debug.stockpin.mask", v) > 0)
      pin_mask = strtoul(v, NULL, 16);
   static int started;
   if (!started && pin_mask) {
      started = 1;
      pthread_t t;
      if (pthread_create(&t, NULL, pin_thread, NULL) == 0)
         pthread_detach(t);
   }
   hw_module_t *r = real_module();
   if (!r)
      return -1;
   return r->methods->open(r, id, device);
}

static hw_module_methods_t shim_methods = {.open = shim_open};

__attribute__((visibility("default"))) hw_module_t HMI = {
   .tag = HARDWARE_MODULE_TAG,
   .module_api_version = 0x0001, /* HWVULKAN_MODULE_API_VERSION_0_1 */
   .hal_api_version = 0x0100,    /* HARDWARE_HAL_API_VERSION */
   .id = "vulkan",
   .name = "stockpin (Arm Mali driver + big-core pinning)",
   .author = "rp4pro-switch-tuning",
   .methods = &shim_methods,
};
