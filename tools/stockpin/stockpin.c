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
#include <sys/syscall.h>
#include <errno.h>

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
static int uclamp_min = 0;           /* debug.stockpin.uclamp: 0..1024, util clamp floor for hot threads */
static unsigned long spin_mask = 0;  /* debug.stockpin.spin: hex CPU mask of SCHED_IDLE spinners */

struct sched_attr_v1 {
   uint32_t size, sched_policy;
   uint64_t sched_flags;
   int32_t sched_nice;
   uint32_t sched_priority;
   uint64_t sched_runtime, sched_deadline, sched_period;
   uint32_t sched_util_min, sched_util_max;
};
#define SF_KEEP_POLICY 0x08
#define SF_KEEP_PARAMS 0x10
#define SF_UCLAMP_MIN 0x20

static int
set_uclamp(int tid, int min)
{
   struct sched_attr_v1 a;
   memset(&a, 0, sizeof(a));
   a.size = sizeof(a);
   a.sched_flags = SF_KEEP_POLICY | SF_KEEP_PARAMS | SF_UCLAMP_MIN;
   a.sched_util_min = min;
   return syscall(SYS_sched_setattr, tid, &a, 0);
}

static void *
spin_thread(void *arg)
{
   int cpu = (int)(intptr_t)arg;
   cpu_set_t one;
   CPU_ZERO(&one);
   CPU_SET(cpu, &one);
   sched_setaffinity(0, sizeof(one), &one);
   struct sched_param sp = {0};
   sched_setscheduler(0, 5 /* SCHED_IDLE */, &sp);
   char name[16];
   snprintf(name, sizeof(name), "spin%d", cpu);
   pthread_setname_np(pthread_self(), name);
   volatile uint64_t x = 0;
   for (;;)
      x++;
   return NULL;
}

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
   (void)logged;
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
               if (wanted(comm)) {
                  int tid = atoi(e->d_name);
                  if (pin_mask && sched_setaffinity(tid, sizeof(set), &set) == 0)
                     pinned++;
                  if (uclamp_min > 0) {
                     int r = set_uclamp(tid, uclamp_min);
                     static int uc_logged;
                     if (!uc_logged) {
                        uc_logged = 1;
                        LOG("uclamp_min %d on tid %d: %s", uclamp_min, tid, r == 0 ? "ok" : strerror(errno));
                     }
                  }
               }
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
   if (__system_property_get("debug.stockpin.uclamp", v) > 0)
      uclamp_min = atoi(v);
   if (__system_property_get("debug.stockpin.spin", v) > 0)
      spin_mask = strtoul(v, NULL, 16);
   static int started;
   if (!started) {
      started = 1;
      pthread_t t;
      if ((pin_mask || uclamp_min) && pthread_create(&t, NULL, pin_thread, NULL) == 0)
         pthread_detach(t);
      for (int c = 0; c < 64; c++)
         if ((spin_mask & (1ul << c)) && pthread_create(&t, NULL, spin_thread, (void *)(intptr_t)c) == 0)
            pthread_detach(t);
      LOG("mask 0x%lx uclamp_min %d spin 0x%lx", pin_mask, uclamp_min, spin_mask);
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
