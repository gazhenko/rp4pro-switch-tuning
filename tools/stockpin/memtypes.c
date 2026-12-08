/* memtypes: list the Vulkan memory types of the system driver and time 32 MB memcpy reads from each
 * host-visible type. Build: aarch64-linux-android29-clang -O2 -fno-builtin-memcpy -o memtypes memtypes.c -lvulkan */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <time.h>
#include <vulkan/vulkan.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(void){
  VkApplicationInfo ai={VK_STRUCTURE_TYPE_APPLICATION_INFO,0,"mt",1,"mt",1,VK_API_VERSION_1_1};
  VkInstanceCreateInfo ici={VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,0,0,&ai};
  VkInstance inst; if(vkCreateInstance(&ici,0,&inst)){puts("no instance");return 1;}
  uint32_t n=1; VkPhysicalDevice pd; vkEnumeratePhysicalDevices(inst,&n,&pd);
  VkPhysicalDeviceProperties pp; vkGetPhysicalDeviceProperties(pd,&pp); printf("%s driver 0x%x\n",pp.deviceName,pp.driverVersion);
  VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd,&mp);
  for(uint32_t i=0;i<mp.memoryTypeCount;i++){VkMemoryPropertyFlags f=mp.memoryTypes[i].propertyFlags;
    printf("type %u heap %u:%s%s%s%s%s\n",i,mp.memoryTypes[i].heapIndex,f&1?" DEVICE_LOCAL":"",f&2?" HOST_VISIBLE":"",f&4?" HOST_COHERENT":"",f&8?" HOST_CACHED":"",f&16?" LAZY":"");}
  float pr=1; VkDeviceQueueCreateInfo q={VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,0,0,0,1,&pr};
  VkDeviceCreateInfo dci={VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,0,0,1,&q};
  VkDevice dev; if(vkCreateDevice(pd,&dci,0,&dev)){puts("no device");return 1;}
  size_t sz=32<<20; char * volatile dstv=malloc(sz); char *dst=dstv;
  for(uint32_t i=0;i<mp.memoryTypeCount;i++){ if(!(mp.memoryTypes[i].propertyFlags&2)) continue;
    VkMemoryAllocateInfo mai={VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,0,sz,i}; VkDeviceMemory m;
    if(vkAllocateMemory(dev,&mai,0,&m)){printf("type %u alloc fail\n",i);continue;}
    void *p; vkMapMemory(dev,m,0,sz,0,&p); memset(p,1,sz);
    double best=1e9; for(int r=0;r<5;r++){ if(!(mp.memoryTypes[i].propertyFlags&4)){VkMappedMemoryRange mr={VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE,0,m,0,VK_WHOLE_SIZE}; vkInvalidateMappedMemoryRanges(dev,1,&mr);}
      double t=now(); memcpy(dst,p,sz); __asm__ volatile("" ::: "memory"); volatile char sink=dst[sz/2]; (void)sink; t=now()-t; if(t<best)best=t;}
    printf("type %u read memcpy %.0f MB/s\n",i,sz/best/1e6);
    vkUnmapMemory(dev,m); vkFreeMemory(dev,m,0);}
  return 0;}
