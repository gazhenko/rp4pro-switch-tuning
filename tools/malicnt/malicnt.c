/*
 * malicnt: minimal Mali (kbase, JM) hardware-counter sampler for Android.
 * Device-wide counters, so it profiles any Vulkan driver (stock Arm or PanVK) without root.
 *
 *   malicnt <seconds> <out.bin> [interval_ms]
 *
 * Takes one dump to reset, then (with interval_ms) a dump every interval, or one dump after
 * <seconds>. Each record written to out.bin: u64 timestamp_ns, u32 bytes, then <bytes> of
 * counter blocks (64 x u32 per block) exactly as the kernel lays them out.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#define KBASE_IOCTL_TYPE 0x80
struct kbase_ioctl_version_check { uint16_t major, minor; };
struct kbase_ioctl_set_flags { uint32_t create_flags; };
struct kbase_ioctl_hwcnt_reader_setup {
   uint32_t buffer_count, fe_bm, shader_bm, tiler_bm, mmu_l2_bm;
};
#define KBASE_IOCTL_VERSION_CHECK _IOWR(KBASE_IOCTL_TYPE, 0, struct kbase_ioctl_version_check)
#define KBASE_IOCTL_SET_FLAGS _IOW(KBASE_IOCTL_TYPE, 1, struct kbase_ioctl_set_flags)
#define KBASE_IOCTL_HWCNT_READER_SETUP _IOW(KBASE_IOCTL_TYPE, 8, struct kbase_ioctl_hwcnt_reader_setup)

struct kbase_hwcnt_reader_metadata { uint64_t timestamp; uint32_t event_id; uint32_t buffer_idx; };
#define KBASE_HWCNT_READER 0xBE
#define KBASE_HWCNT_READER_GET_HWVER _IOR(KBASE_HWCNT_READER, 0x00, uint32_t)
#define KBASE_HWCNT_READER_GET_BUFFER_SIZE _IOR(KBASE_HWCNT_READER, 0x01, uint32_t)
#define KBASE_HWCNT_READER_DUMP _IOW(KBASE_HWCNT_READER, 0x10, uint32_t)
#define KBASE_HWCNT_READER_GET_BUFFER _IOR(KBASE_HWCNT_READER, 0x20, struct kbase_hwcnt_reader_metadata)
#define KBASE_HWCNT_READER_PUT_BUFFER _IOW(KBASE_HWCNT_READER, 0x21, struct kbase_hwcnt_reader_metadata)

#define NBUF 16

static int dump_one(int rfd, uint8_t *map, uint32_t bsz, FILE *out)
{
   if (ioctl(rfd, KBASE_HWCNT_READER_DUMP, 0) < 0) { perror("DUMP"); return -1; }
   struct kbase_hwcnt_reader_metadata md;
   for (int tries = 0; ; tries++) {
      if (ioctl(rfd, KBASE_HWCNT_READER_GET_BUFFER, &md) == 0) break;
      if (errno != EAGAIN || tries > 1000) { perror("GET_BUFFER"); return -1; }
      usleep(1000);
   }
   if (out) {
      fwrite(&md.timestamp, 8, 1, out);
      fwrite(&bsz, 4, 1, out);
      fwrite(map + (size_t)md.buffer_idx * bsz, 1, bsz, out);
   }
   if (ioctl(rfd, KBASE_HWCNT_READER_PUT_BUFFER, &md) < 0) { perror("PUT_BUFFER"); return -1; }
   return 0;
}

int main(int argc, char **argv)
{
   if (argc < 3) { fprintf(stderr, "usage: %s <seconds> <out.bin> [interval_ms]\n", argv[0]); return 2; }
   double secs = atof(argv[1]);
   int interval_ms = argc > 3 ? atoi(argv[3]) : 0;

   int fd = open("/dev/mali0", O_RDWR | O_CLOEXEC);
   if (fd < 0) { perror("open /dev/mali0"); return 1; }
   struct kbase_ioctl_version_check ver = { 11, 0 };
   if (ioctl(fd, KBASE_IOCTL_VERSION_CHECK, &ver) < 0) { perror("VERSION_CHECK"); return 1; }
   struct kbase_ioctl_set_flags fl = { 0 };
   if (ioctl(fd, KBASE_IOCTL_SET_FLAGS, &fl) < 0) { perror("SET_FLAGS"); return 1; }

   struct kbase_ioctl_hwcnt_reader_setup setup = { NBUF, ~0u, ~0u, ~0u, ~0u };
   int rfd = ioctl(fd, KBASE_IOCTL_HWCNT_READER_SETUP, &setup);
   if (rfd < 0) { perror("HWCNT_READER_SETUP"); return 1; }
   uint32_t hwver = 0, bsz = 0;
   ioctl(rfd, KBASE_HWCNT_READER_GET_HWVER, &hwver);
   if (ioctl(rfd, KBASE_HWCNT_READER_GET_BUFFER_SIZE, &bsz) < 0) { perror("GET_BUFFER_SIZE"); return 1; }
   uint8_t *map = mmap(NULL, (size_t)bsz * NBUF, PROT_READ, MAP_PRIVATE, rfd, 0);
   if (map == MAP_FAILED) { perror("mmap"); return 1; }
   fprintf(stderr, "kbase uapi %u.%u, hwcnt hwver %u, buffer %u bytes (%u blocks)\n",
           ver.major, ver.minor, hwver, bsz, bsz / 256);

   FILE *out = fopen(argv[2], "wb");
   if (!out) { perror("fopen"); return 1; }
   if (dump_one(rfd, map, bsz, NULL)) return 1; /* reset accumulation */
   if (interval_ms > 0) {
      int n = (int)(secs * 1000 / interval_ms);
      for (int i = 0; i < n; i++) {
         usleep(interval_ms * 1000);
         if (dump_one(rfd, map, bsz, out)) return 1;
      }
   } else {
      usleep((useconds_t)(secs * 1e6));
      if (dump_one(rfd, map, bsz, out)) return 1;
   }
   fclose(out);
   return 0;
}
