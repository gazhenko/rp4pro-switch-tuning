/*
 * cachedl: put Eden's GPU->CPU download staging memory in CPU-cached memory on the stock Mali driver.
 *
 * The r32p1 driver on the Dimensity 1100 exposes two host-visible memory types:
 *   0: DEVICE_LOCAL | HOST_VISIBLE | HOST_COHERENT  (uncached: memcpy reads ~0.7 GB/s)
 *   1: DEVICE_LOCAL | HOST_VISIBLE | HOST_CACHED    (cached, non-coherent: ~12 GB/s)
 * Eden asks VMA for HOST_CACHED | HOST_COHERENT for downloads; both types miss one preferred bit, so VMA takes
 * type 0, and Eden's fence thread spends most of its time in memcpy from uncached memory (Paper Mario: 63 % of a
 * core). Eden never invalidates download memory (it treats it as coherent), so simply reordering the types would
 * return stale cache lines.
 *
 * This layer reports the cached type as HOST_COHERENT too, and makes that true for GPU writes: it records the
 * buffer ranges that command buffers write (vkCmdCopyBuffer / CopyImageToBuffer / CopyQueryPoolResults /
 * FillBuffer / UpdateBuffer) into such memory, attaches them at vkQueueSubmit to the timeline semaphore value
 * (or fence) the submit signals, and invalidates them (vkInvalidateMappedMemoryRanges) when the application
 * observes that value through vkGetSemaphoreCounterValue / vkWaitSemaphores / fence waits / idle waits, before
 * the call returns. CPU writes to the memory would need flushes; Eden does not write download buffers, and
 * Upload/Stream allocations still prefer type 0. Writes by shaders (storage buffers in that memory) are counted
 * and logged, not handled.
 *
 * On by default from Stock-Mali-bigcore-pin-4; debug.stockpin.cachedl=0 turns it off.
 */
#include <vulkan/vulkan.h>
#include <android/log.h>
#include <mutex>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <cstring>
#include <cstdint>
#include <algorithm>

#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "stockpin", __VA_ARGS__)

namespace {

struct hw_device_t_ {
   uint32_t tag, version;
   void *module;
   uint64_t reserved[12];
   int (*close)(hw_device_t_ *);
};
struct hwvulkan_device_t_ {
   hw_device_t_ common;
   PFN_vkEnumerateInstanceExtensionProperties EnumerateInstanceExtensionProperties;
   PFN_vkCreateInstance CreateInstance;
   PFN_vkGetInstanceProcAddr GetInstanceProcAddr;
};

hwvulkan_device_t_ wrapped;
PFN_vkGetInstanceProcAddr real_gipa;
PFN_vkGetDeviceProcAddr real_gdpa;

uint32_t faked_types;       /* bit per memory type index reported as coherent but not */
VkDeviceSize atom = 64;

struct Range { VkDeviceMemory mem; VkDeviceSize off, size; };
struct BufInfo { VkDeviceSize size; VkDeviceMemory mem; VkDeviceSize memoff; };
struct Pending { VkSemaphore sem; uint64_t value; VkFence fence; std::vector<Range> ranges; };

std::mutex mtx;
std::unordered_set<uint64_t> faked_mem;                     /* VkDeviceMemory in faked types */
std::unordered_map<uint64_t, VkDeviceSize> mem_size;
std::unordered_map<uint64_t, BufInfo> bufs;                 /* buffers bound to faked memory */
std::unordered_map<VkCommandBuffer, std::vector<Range>> cb_ranges;
std::vector<Pending> pending;
VkDevice the_device;
uint64_t stat_inval_calls, stat_inval_bytes, stat_ranges, stat_untracked, stat_ssbo, stat_fallback;

#define REAL(name) PFN_##name real_##name
REAL(vkGetPhysicalDeviceMemoryProperties);
REAL(vkGetPhysicalDeviceMemoryProperties2);
REAL(vkGetPhysicalDeviceMemoryProperties2KHR);
REAL(vkGetPhysicalDeviceProperties);
REAL(vkCreateDevice);
REAL(vkAllocateMemory);
REAL(vkFreeMemory);
REAL(vkBindBufferMemory);
REAL(vkBindBufferMemory2);
REAL(vkBindBufferMemory2KHR);
REAL(vkDestroyBuffer);
REAL(vkBeginCommandBuffer);
REAL(vkCmdCopyBuffer);
REAL(vkCmdCopyImageToBuffer);
REAL(vkCmdCopyQueryPoolResults);
REAL(vkCmdFillBuffer);
REAL(vkCmdUpdateBuffer);
REAL(vkQueueSubmit);
REAL(vkGetSemaphoreCounterValue);
REAL(vkGetSemaphoreCounterValueKHR);
REAL(vkWaitSemaphores);
REAL(vkWaitSemaphoresKHR);
REAL(vkWaitForFences);
REAL(vkGetFenceStatus);
REAL(vkQueueWaitIdle);
REAL(vkDeviceWaitIdle);
REAL(vkInvalidateMappedMemoryRanges);
REAL(vkUpdateDescriptorSets);

void fake_props(VkPhysicalDeviceMemoryProperties *p)
{
   for (uint32_t i = 0; i < p->memoryTypeCount; i++) {
      VkMemoryPropertyFlags f = p->memoryTypes[i].propertyFlags;
      if ((f & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT) && (f & VK_MEMORY_PROPERTY_HOST_CACHED_BIT) &&
          !(f & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)) {
         p->memoryTypes[i].propertyFlags |= VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
         if (!(faked_types & (1u << i)))
            LOG("cachedl: memory type %u (flags 0x%x) reported as coherent", i, f);
         faked_types |= 1u << i;
      }
   }
}

VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceMemoryProperties(VkPhysicalDevice pd, VkPhysicalDeviceMemoryProperties *p)
{
   real_vkGetPhysicalDeviceMemoryProperties(pd, p);
   fake_props(p);
}
VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceMemoryProperties2(VkPhysicalDevice pd, VkPhysicalDeviceMemoryProperties2 *p)
{
   real_vkGetPhysicalDeviceMemoryProperties2(pd, p);
   fake_props(&p->memoryProperties);
}
VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceMemoryProperties2KHR(VkPhysicalDevice pd, VkPhysicalDeviceMemoryProperties2 *p)
{
   real_vkGetPhysicalDeviceMemoryProperties2KHR(pd, p);
   fake_props(&p->memoryProperties);
}

VKAPI_ATTR VkResult VKAPI_CALL h_CreateDevice(VkPhysicalDevice pd, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *d)
{
   VkResult r = real_vkCreateDevice(pd, ci, a, d);
   if (r == VK_SUCCESS && real_vkGetPhysicalDeviceProperties) {
      VkPhysicalDeviceProperties pp;
      real_vkGetPhysicalDeviceProperties(pd, &pp);
      atom = std::max<VkDeviceSize>(pp.limits.nonCoherentAtomSize, 1);
      VkPhysicalDeviceMemoryProperties mp;
      real_vkGetPhysicalDeviceMemoryProperties(pd, &mp);
      fake_props(&mp);
      the_device = *d;
      LOG("cachedl: device %p, faked types 0x%x, atom %llu", (void *)*d, faked_types, (unsigned long long)atom);
   }
   return r;
}

VKAPI_ATTR VkResult VKAPI_CALL h_AllocateMemory(VkDevice d, const VkMemoryAllocateInfo *ai, const VkAllocationCallbacks *a, VkDeviceMemory *m)
{
   VkResult r = real_vkAllocateMemory(d, ai, a, m);
   if (r == VK_SUCCESS && (faked_types & (1u << ai->memoryTypeIndex))) {
      std::lock_guard<std::mutex> l(mtx);
      faked_mem.insert((uint64_t)*m);
      mem_size[(uint64_t)*m] = ai->allocationSize;
   }
   return r;
}

VKAPI_ATTR void VKAPI_CALL h_FreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks *a)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      faked_mem.erase((uint64_t)m);
      mem_size.erase((uint64_t)m);
   }
   real_vkFreeMemory(d, m, a);
}

void note_bind(VkBuffer b, VkDeviceMemory m, VkDeviceSize off)
{
   if (!faked_mem.count((uint64_t)m))
      return;
   bufs[(uint64_t)b] = BufInfo{VK_WHOLE_SIZE, m, off};
}

VKAPI_ATTR VkResult VKAPI_CALL h_BindBufferMemory(VkDevice d, VkBuffer b, VkDeviceMemory m, VkDeviceSize off)
{
   VkResult r = real_vkBindBufferMemory(d, b, m, off);
   if (r == VK_SUCCESS) {
      std::lock_guard<std::mutex> l(mtx);
      note_bind(b, m, off);
   }
   return r;
}
VkResult bind2(PFN_vkBindBufferMemory2 f, VkDevice d, uint32_t n, const VkBindBufferMemoryInfo *bi)
{
   VkResult r = f(d, n, bi);
   if (r == VK_SUCCESS) {
      std::lock_guard<std::mutex> l(mtx);
      for (uint32_t i = 0; i < n; i++)
         note_bind(bi[i].buffer, bi[i].memory, bi[i].memoryOffset);
   }
   return r;
}
VKAPI_ATTR VkResult VKAPI_CALL h_BindBufferMemory2(VkDevice d, uint32_t n, const VkBindBufferMemoryInfo *bi)
{
   return bind2(real_vkBindBufferMemory2, d, n, bi);
}
VKAPI_ATTR VkResult VKAPI_CALL h_BindBufferMemory2KHR(VkDevice d, uint32_t n, const VkBindBufferMemoryInfo *bi)
{
   return bind2(real_vkBindBufferMemory2KHR, d, n, bi);
}

VKAPI_ATTR void VKAPI_CALL h_DestroyBuffer(VkDevice d, VkBuffer b, const VkAllocationCallbacks *a)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      bufs.erase((uint64_t)b);
   }
   real_vkDestroyBuffer(d, b, a);
}

VKAPI_ATTR VkResult VKAPI_CALL h_BeginCommandBuffer(VkCommandBuffer cb, const VkCommandBufferBeginInfo *bi)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      auto it = cb_ranges.find(cb);
      if (it != cb_ranges.end())
         it->second.clear();
   }
   return real_vkBeginCommandBuffer(cb, bi);
}

/* caller holds mtx */
void note_write(VkCommandBuffer cb, VkBuffer b, VkDeviceSize off, VkDeviceSize size)
{
   auto it = bufs.find((uint64_t)b);
   if (it == bufs.end())
      return;
   VkDeviceSize mo = it->second.memoff + off;
   VkDeviceSize msz = mem_size[(uint64_t)it->second.mem];
   if (size == VK_WHOLE_SIZE || mo + size > msz)
      size = msz > mo ? msz - mo : 0;
   if (size)
      cb_ranges[cb].push_back(Range{it->second.mem, mo, size});
}

VKAPI_ATTR void VKAPI_CALL h_CmdCopyBuffer(VkCommandBuffer cb, VkBuffer s, VkBuffer dst, uint32_t n, const VkBufferCopy *r)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      if (bufs.count((uint64_t)dst))
         for (uint32_t i = 0; i < n; i++)
            note_write(cb, dst, r[i].dstOffset, r[i].size);
   }
   real_vkCmdCopyBuffer(cb, s, dst, n, r);
}

/* bytes per texel block for the formats Eden downloads; unknown formats -> 16 (upper bound) */
VkDeviceSize texel_bytes(VkFormat f)
{
   switch (f) {
   case VK_FORMAT_R8_UNORM: case VK_FORMAT_R8_UINT: case VK_FORMAT_R8_SNORM: case VK_FORMAT_R8_SINT:
   case VK_FORMAT_S8_UINT:
      return 1;
   case VK_FORMAT_R8G8_UNORM: case VK_FORMAT_R16_UNORM: case VK_FORMAT_R16_SFLOAT: case VK_FORMAT_R16_UINT:
   case VK_FORMAT_D16_UNORM: case VK_FORMAT_R5G6B5_UNORM_PACK16: case VK_FORMAT_B5G6R5_UNORM_PACK16:
   case VK_FORMAT_A1R5G5B5_UNORM_PACK16: case VK_FORMAT_R4G4B4A4_UNORM_PACK16: case VK_FORMAT_R8G8_UINT:
      return 2;
   case VK_FORMAT_R8G8B8A8_UNORM: case VK_FORMAT_R8G8B8A8_SRGB: case VK_FORMAT_B8G8R8A8_UNORM:
   case VK_FORMAT_B8G8R8A8_SRGB: case VK_FORMAT_A8B8G8R8_UNORM_PACK32: case VK_FORMAT_A8B8G8R8_SRGB_PACK32:
   case VK_FORMAT_A2B10G10R10_UNORM_PACK32: case VK_FORMAT_B10G11R11_UFLOAT_PACK32: case VK_FORMAT_R32_SFLOAT:
   case VK_FORMAT_R32_UINT: case VK_FORMAT_R32_SINT: case VK_FORMAT_D32_SFLOAT: case VK_FORMAT_D24_UNORM_S8_UINT:
   case VK_FORMAT_X8_D24_UNORM_PACK32: case VK_FORMAT_R16G16_SFLOAT: case VK_FORMAT_R16G16_UNORM:
   case VK_FORMAT_R8G8B8A8_UINT: case VK_FORMAT_R16G16_UINT: case VK_FORMAT_E5B9G9R9_UFLOAT_PACK32:
      return 4;
   case VK_FORMAT_R16G16B16A16_SFLOAT: case VK_FORMAT_R16G16B16A16_UNORM: case VK_FORMAT_R32G32_SFLOAT:
   case VK_FORMAT_R32G32_UINT: case VK_FORMAT_D32_SFLOAT_S8_UINT: case VK_FORMAT_R16G16B16A16_UINT:
      return 8;
   default:
      return 16;
   }
}

std::mutex img_mtx;
std::unordered_map<uint64_t, VkFormat> img_fmt;
REAL(vkCreateImage);
REAL(vkDestroyImage);
VKAPI_ATTR VkResult VKAPI_CALL h_CreateImage(VkDevice d, const VkImageCreateInfo *ci, const VkAllocationCallbacks *a, VkImage *img)
{
   VkResult r = real_vkCreateImage(d, ci, a, img);
   if (r == VK_SUCCESS) {
      std::lock_guard<std::mutex> l(img_mtx);
      img_fmt[(uint64_t)*img] = ci->format;
   }
   return r;
}
VKAPI_ATTR void VKAPI_CALL h_DestroyImage(VkDevice d, VkImage img, const VkAllocationCallbacks *a)
{
   {
      std::lock_guard<std::mutex> l(img_mtx);
      img_fmt.erase((uint64_t)img);
   }
   real_vkDestroyImage(d, img, a);
}

VKAPI_ATTR void VKAPI_CALL h_CmdCopyImageToBuffer(VkCommandBuffer cb, VkImage img, VkImageLayout lay, VkBuffer dst, uint32_t n, const VkBufferImageCopy *r)
{
   bool tracked;
   {
      std::lock_guard<std::mutex> l(mtx);
      tracked = bufs.count((uint64_t)dst);
   }
   if (tracked) {
      VkFormat f = VK_FORMAT_UNDEFINED;
      {
         std::lock_guard<std::mutex> l(img_mtx);
         auto it = img_fmt.find((uint64_t)img);
         if (it != img_fmt.end())
            f = it->second;
      }
      VkDeviceSize bpp = texel_bytes(f);
      std::lock_guard<std::mutex> l(mtx);
      for (uint32_t i = 0; i < n; i++) {
         /* compressed formats fall in the 16-byte default, which over-covers 4x4 blocks */
         VkDeviceSize w = r[i].bufferRowLength ? r[i].bufferRowLength : r[i].imageExtent.width;
         VkDeviceSize h = r[i].bufferImageHeight ? r[i].bufferImageHeight : r[i].imageExtent.height;
         VkDeviceSize sz = w * h * std::max<VkDeviceSize>(r[i].imageExtent.depth, 1) *
                           std::max<VkDeviceSize>(r[i].imageSubresource.layerCount, 1) * bpp;
         note_write(cb, dst, r[i].bufferOffset, sz);
      }
   }
   real_vkCmdCopyImageToBuffer(cb, img, lay, dst, n, r);
}

VKAPI_ATTR void VKAPI_CALL h_CmdCopyQueryPoolResults(VkCommandBuffer cb, VkQueryPool qp, uint32_t first, uint32_t count, VkBuffer dst, VkDeviceSize off, VkDeviceSize stride, VkQueryResultFlags fl)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      if (bufs.count((uint64_t)dst))
         note_write(cb, dst, off, stride * count + 16);
   }
   real_vkCmdCopyQueryPoolResults(cb, qp, first, count, dst, off, stride, fl);
}

VKAPI_ATTR void VKAPI_CALL h_CmdFillBuffer(VkCommandBuffer cb, VkBuffer dst, VkDeviceSize off, VkDeviceSize size, uint32_t data)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      if (bufs.count((uint64_t)dst))
         note_write(cb, dst, off, size);
   }
   real_vkCmdFillBuffer(cb, dst, off, size, data);
}

VKAPI_ATTR void VKAPI_CALL h_CmdUpdateBuffer(VkCommandBuffer cb, VkBuffer dst, VkDeviceSize off, VkDeviceSize size, const void *data)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      if (bufs.count((uint64_t)dst))
         note_write(cb, dst, off, size);
   }
   real_vkCmdUpdateBuffer(cb, dst, off, size, data);
}

VKAPI_ATTR void VKAPI_CALL h_UpdateDescriptorSets(VkDevice d, uint32_t nw, const VkWriteDescriptorSet *w, uint32_t nc, const VkCopyDescriptorSet *c)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      for (uint32_t i = 0; i < nw; i++)
         if ((w[i].descriptorType == VK_DESCRIPTOR_TYPE_STORAGE_BUFFER ||
              w[i].descriptorType == VK_DESCRIPTOR_TYPE_STORAGE_BUFFER_DYNAMIC) && w[i].pBufferInfo)
            for (uint32_t k = 0; k < w[i].descriptorCount; k++)
               if (bufs.count((uint64_t)w[i].pBufferInfo[k].buffer))
                  stat_ssbo++;
   }
   real_vkUpdateDescriptorSets(d, nw, w, nc, c);
}

const void *find_next(const void *p, VkStructureType t)
{
   for (auto *b = (const VkBaseInStructure *)p; b; b = b->pNext)
      if (b->sType == t)
         return b;
   return nullptr;
}

VKAPI_ATTR VkResult VKAPI_CALL h_QueueSubmit(VkQueue q, uint32_t n, const VkSubmitInfo *si, VkFence fence)
{
   {
      std::lock_guard<std::mutex> l(mtx);
      std::vector<Range> loose;
      for (uint32_t i = 0; i < n; i++) {
         std::vector<Range> rs;
         for (uint32_t k = 0; k < si[i].commandBufferCount; k++) {
            auto it = cb_ranges.find(si[i].pCommandBuffers[k]);
            if (it != cb_ranges.end() && !it->second.empty()) {
               rs.insert(rs.end(), it->second.begin(), it->second.end());
               it->second.clear();
            }
         }
         if (rs.empty())
            continue;
         auto *ts = (const VkTimelineSemaphoreSubmitInfo *)find_next(si[i].pNext, VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO);
         bool attached = false;
         if (ts && ts->pSignalSemaphoreValues)
            for (uint32_t k = 0; k < si[i].signalSemaphoreCount && k < ts->signalSemaphoreValueCount; k++)
               if (ts->pSignalSemaphoreValues[k]) {
                  pending.push_back(Pending{si[i].pSignalSemaphores[k], ts->pSignalSemaphoreValues[k], VK_NULL_HANDLE, rs});
                  attached = true;
                  break;
               }
         if (!attached)
            loose.insert(loose.end(), rs.begin(), rs.end());
      }
      if (!loose.empty()) {
         if (fence)
            pending.push_back(Pending{VK_NULL_HANDLE, 0, fence, loose});
         else {
            pending.push_back(Pending{VK_NULL_HANDLE, 0, VK_NULL_HANDLE, loose});
            stat_untracked++;
         }
      }
   }
   return real_vkQueueSubmit(q, n, si, fence);
}

/* caller holds mtx. Invalidate and drop pending entries matching pred. */
template <class F>
void retire(VkDevice d, F pred)
{
   std::vector<VkMappedMemoryRange> mr;
   for (auto it = pending.begin(); it != pending.end();) {
      if (!pred(*it)) {
         ++it;
         continue;
      }
      for (auto &r : it->ranges) {
         if (!faked_mem.count((uint64_t)r.mem))
            continue;
         VkDeviceSize msz = mem_size[(uint64_t)r.mem];
         VkDeviceSize a = r.off / atom * atom;
         VkDeviceSize e = std::min(msz, (r.off + r.size + atom - 1) / atom * atom);
         VkMappedMemoryRange m = {VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE, nullptr, r.mem, a, e - a};
         if (e == msz)
            m.size = VK_WHOLE_SIZE;
         mr.push_back(m);
         stat_inval_bytes += e - a;
      }
      it = pending.erase(it);
   }
   if (!mr.empty()) {
      VkResult res = real_vkInvalidateMappedMemoryRanges(d, (uint32_t)mr.size(), mr.data());
      if (res != VK_SUCCESS) {
         /* a range not inside the mapping: fall back to one call per range, whole allocation */
         for (auto &m : mr) {
            m.offset = 0;
            m.size = VK_WHOLE_SIZE;
            real_vkInvalidateMappedMemoryRanges(d, 1, &m);
         }
         stat_fallback++;
      }
      stat_inval_calls++;
      stat_ranges += mr.size();
      if ((stat_inval_calls & 4095) == 0)
         LOG("cachedl: %llu invalidations, %llu ranges, %.1f MB, untracked submits %llu, ssbo writes %llu, fallbacks %llu, pending %zu",
             (unsigned long long)stat_inval_calls, (unsigned long long)stat_ranges, stat_inval_bytes / 1e6,
             (unsigned long long)stat_untracked, (unsigned long long)stat_ssbo, (unsigned long long)stat_fallback,
             pending.size());
   }
}

void sem_reached(VkDevice d, VkSemaphore s, uint64_t v)
{
   std::lock_guard<std::mutex> l(mtx);
   if (pending.empty())
      return;
   retire(d, [&](const Pending &p) { return (p.sem == s && p.value <= v) || (!p.sem && !p.fence); });
}

VkResult counter(PFN_vkGetSemaphoreCounterValue f, VkDevice d, VkSemaphore s, uint64_t *v)
{
   VkResult r = f(d, s, v);
   if (r == VK_SUCCESS)
      sem_reached(d, s, *v);
   return r;
}
VKAPI_ATTR VkResult VKAPI_CALL h_GetSemaphoreCounterValue(VkDevice d, VkSemaphore s, uint64_t *v)
{
   return counter(real_vkGetSemaphoreCounterValue, d, s, v);
}
VKAPI_ATTR VkResult VKAPI_CALL h_GetSemaphoreCounterValueKHR(VkDevice d, VkSemaphore s, uint64_t *v)
{
   return counter(real_vkGetSemaphoreCounterValueKHR, d, s, v);
}

VkResult waitsem(PFN_vkWaitSemaphores f, VkDevice d, const VkSemaphoreWaitInfo *wi, uint64_t t)
{
   VkResult r = f(d, wi, t);
   if (r == VK_SUCCESS)
      for (uint32_t i = 0; i < wi->semaphoreCount; i++) {
         uint64_t v = 0;
         PFN_vkGetSemaphoreCounterValue g = real_vkGetSemaphoreCounterValue ? real_vkGetSemaphoreCounterValue : real_vkGetSemaphoreCounterValueKHR;
         if (g && g(d, wi->pSemaphores[i], &v) == VK_SUCCESS)
            sem_reached(d, wi->pSemaphores[i], v);
      }
   return r;
}
VKAPI_ATTR VkResult VKAPI_CALL h_WaitSemaphores(VkDevice d, const VkSemaphoreWaitInfo *wi, uint64_t t)
{
   return waitsem(real_vkWaitSemaphores, d, wi, t);
}
VKAPI_ATTR VkResult VKAPI_CALL h_WaitSemaphoresKHR(VkDevice d, const VkSemaphoreWaitInfo *wi, uint64_t t)
{
   return waitsem(real_vkWaitSemaphoresKHR, d, wi, t);
}

void fences_done(VkDevice d, uint32_t n, const VkFence *f)
{
   std::lock_guard<std::mutex> l(mtx);
   if (pending.empty())
      return;
   retire(d, [&](const Pending &p) {
      if (!p.sem && !p.fence)
         return true;
      for (uint32_t i = 0; i < n; i++)
         if (p.fence == f[i])
            return true;
      return false;
   });
}
VKAPI_ATTR VkResult VKAPI_CALL h_WaitForFences(VkDevice d, uint32_t n, const VkFence *f, VkBool32 all, uint64_t t)
{
   VkResult r = real_vkWaitForFences(d, n, f, all, t);
   if (r == VK_SUCCESS) {
      if (all)
         fences_done(d, n, f);
      else
         for (uint32_t i = 0; i < n; i++)
            if (real_vkGetFenceStatus(d, f[i]) == VK_SUCCESS)
               fences_done(d, 1, &f[i]);
   }
   return r;
}
VKAPI_ATTR VkResult VKAPI_CALL h_GetFenceStatus(VkDevice d, VkFence f)
{
   VkResult r = real_vkGetFenceStatus(d, f);
   if (r == VK_SUCCESS)
      fences_done(d, 1, &f);
   return r;
}
void all_done(VkDevice d)
{
   std::lock_guard<std::mutex> l(mtx);
   retire(d, [](const Pending &) { return true; });
}
VKAPI_ATTR VkResult VKAPI_CALL h_QueueWaitIdle(VkQueue q)
{
   VkResult r = real_vkQueueWaitIdle(q);
   if (r == VK_SUCCESS && the_device)
      all_done(the_device);
   return r;
}
VKAPI_ATTR VkResult VKAPI_CALL h_DeviceWaitIdle(VkDevice d)
{
   VkResult r = real_vkDeviceWaitIdle(d);
   if (r == VK_SUCCESS)
      all_done(d);
   return r;
}

#define HOOK(name, h) {#name, (PFN_vkVoidFunction)h, (PFN_vkVoidFunction *)&real_##name}
struct Hook { const char *name; PFN_vkVoidFunction fn; PFN_vkVoidFunction *real; };
const Hook inst_hooks[] = {
   HOOK(vkGetPhysicalDeviceMemoryProperties, h_GetPhysicalDeviceMemoryProperties),
   HOOK(vkGetPhysicalDeviceMemoryProperties2, h_GetPhysicalDeviceMemoryProperties2),
   HOOK(vkGetPhysicalDeviceMemoryProperties2KHR, h_GetPhysicalDeviceMemoryProperties2KHR),
   HOOK(vkCreateDevice, h_CreateDevice),
};
const Hook dev_hooks[] = {
   HOOK(vkAllocateMemory, h_AllocateMemory),
   HOOK(vkFreeMemory, h_FreeMemory),
   HOOK(vkBindBufferMemory, h_BindBufferMemory),
   HOOK(vkBindBufferMemory2, h_BindBufferMemory2),
   HOOK(vkBindBufferMemory2KHR, h_BindBufferMemory2KHR),
   HOOK(vkDestroyBuffer, h_DestroyBuffer),
   HOOK(vkCreateImage, h_CreateImage),
   HOOK(vkDestroyImage, h_DestroyImage),
   HOOK(vkBeginCommandBuffer, h_BeginCommandBuffer),
   HOOK(vkCmdCopyBuffer, h_CmdCopyBuffer),
   HOOK(vkCmdCopyImageToBuffer, h_CmdCopyImageToBuffer),
   HOOK(vkCmdCopyQueryPoolResults, h_CmdCopyQueryPoolResults),
   HOOK(vkCmdFillBuffer, h_CmdFillBuffer),
   HOOK(vkCmdUpdateBuffer, h_CmdUpdateBuffer),
   HOOK(vkUpdateDescriptorSets, h_UpdateDescriptorSets),
   HOOK(vkQueueSubmit, h_QueueSubmit),
   HOOK(vkGetSemaphoreCounterValue, h_GetSemaphoreCounterValue),
   HOOK(vkGetSemaphoreCounterValueKHR, h_GetSemaphoreCounterValueKHR),
   HOOK(vkWaitSemaphores, h_WaitSemaphores),
   HOOK(vkWaitSemaphoresKHR, h_WaitSemaphoresKHR),
   HOOK(vkWaitForFences, h_WaitForFences),
   HOOK(vkGetFenceStatus, h_GetFenceStatus),
   HOOK(vkQueueWaitIdle, h_QueueWaitIdle),
   HOOK(vkDeviceWaitIdle, h_DeviceWaitIdle),
};

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL h_GetDeviceProcAddr(VkDevice d, const char *name);

/* resolve real device functions the hooks call but the app may never look up */
void resolve_dev(VkDevice d)
{
   static bool done;
   if (done || !d)
      return;
   done = true;
   for (auto &h : dev_hooks)
      if (!*h.real)
         *h.real = real_gdpa(d, h.name);
   real_vkInvalidateMappedMemoryRanges = (PFN_vkInvalidateMappedMemoryRanges)real_gdpa(d, "vkInvalidateMappedMemoryRanges");
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL h_GetDeviceProcAddr(VkDevice d, const char *name)
{
   resolve_dev(d);
   if (!strcmp(name, "vkGetDeviceProcAddr"))
      return (PFN_vkVoidFunction)h_GetDeviceProcAddr;
   for (auto &h : dev_hooks)
      if (!strcmp(name, h.name)) {
         PFN_vkVoidFunction r = real_gdpa(d, name);
         if (!r)
            return nullptr;
         *h.real = r;
         return h.fn;
      }
   return real_gdpa(d, name);
}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL h_GetInstanceProcAddr(VkInstance inst, const char *name)
{
   if (!strcmp(name, "vkGetInstanceProcAddr"))
      return (PFN_vkVoidFunction)h_GetInstanceProcAddr;
   if (inst) {
      if (!real_vkGetPhysicalDeviceProperties)
         real_vkGetPhysicalDeviceProperties = (PFN_vkGetPhysicalDeviceProperties)real_gipa(inst, "vkGetPhysicalDeviceProperties");
      if (!real_vkGetPhysicalDeviceMemoryProperties)
         real_vkGetPhysicalDeviceMemoryProperties = (PFN_vkGetPhysicalDeviceMemoryProperties)real_gipa(inst, "vkGetPhysicalDeviceMemoryProperties");
   }
   if (!strcmp(name, "vkGetDeviceProcAddr")) {
      PFN_vkVoidFunction r = real_gipa(inst, name);
      if (!r)
         return nullptr;
      real_gdpa = (PFN_vkGetDeviceProcAddr)r;
      return (PFN_vkVoidFunction)h_GetDeviceProcAddr;
   }
   for (auto &h : inst_hooks)
      if (!strcmp(name, h.name)) {
         PFN_vkVoidFunction r = real_gipa(inst, name);
         if (!r)
            return nullptr;
         *h.real = r;
         return h.fn;
      }
   /* device-level entry points looked up through the instance */
   for (auto &h : dev_hooks)
      if (!strcmp(name, h.name)) {
         PFN_vkVoidFunction r = real_gipa(inst, name);
         if (!r)
            return nullptr;
         *h.real = r;
         return h.fn;
      }
   return real_gipa(inst, name);
}

} // namespace

extern "C" void cachedl_wrap(void **device)
{
   auto *real = (hwvulkan_device_t_ *)*device;
   wrapped = *real;
   real_gipa = real->GetInstanceProcAddr;
   wrapped.GetInstanceProcAddr = h_GetInstanceProcAddr;
   *device = &wrapped;
   LOG("cachedl: wrapped hwvulkan device %p", (void *)real);
}
