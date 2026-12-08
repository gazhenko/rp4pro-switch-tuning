/*
 * gtl: GPU/thread timeline sampler for Android (Mali kbase JM), no root.
 *
 *   gtl <pid> <seconds> <out.bin> [interval_us]
 *
 * Every interval (default 1000 us) it records CLOCK_MONOTONIC, the front-end counters of the Mali
 * hardware-counter block (GPU_ACTIVE and job-slot 0/1/2 ACTIVE cycles since the previous sample), and the
 * cumulative on-CPU time (schedstat, ns) of every thread of <pid>. Frame present times come separately
 * from SurfaceFlinger --latency (same clock). Decode with gtl.py.
 *
 * out.bin: "GTL1", u32 nthreads, then per thread: i32 tid, char comm[16]; then records:
 *   u64 t_ns, u32 gpu_active, u32 js0, u32 js1, u32 js2, u64 cpu_ns[nthreads]
 */
#include <dirent.h>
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
struct kbase_ioctl_hwcnt_reader_setup { uint32_t buffer_count, fe_bm, shader_bm, tiler_bm, mmu_l2_bm; };
#define KBASE_IOCTL_VERSION_CHECK _IOWR(KBASE_IOCTL_TYPE, 0, struct kbase_ioctl_version_check)
#define KBASE_IOCTL_SET_FLAGS _IOW(KBASE_IOCTL_TYPE, 1, struct kbase_ioctl_set_flags)
#define KBASE_IOCTL_HWCNT_READER_SETUP _IOW(KBASE_IOCTL_TYPE, 8, struct kbase_ioctl_hwcnt_reader_setup)
struct kbase_hwcnt_reader_metadata { uint64_t timestamp; uint32_t event_id; uint32_t buffer_idx; };
#define KBASE_HWCNT_READER 0xBE
#define KBASE_HWCNT_READER_GET_BUFFER_SIZE _IOR(KBASE_HWCNT_READER, 0x01, uint32_t)
#define KBASE_HWCNT_READER_DUMP _IOW(KBASE_HWCNT_READER, 0x10, uint32_t)
#define KBASE_HWCNT_READER_GET_BUFFER _IOR(KBASE_HWCNT_READER, 0x20, struct kbase_hwcnt_reader_metadata)
#define KBASE_HWCNT_READER_PUT_BUFFER _IOW(KBASE_HWCNT_READER, 0x21, struct kbase_hwcnt_reader_metadata)
#define NBUF 16
#define MAXT 512

static int rfd; static uint8_t *map; static uint32_t bsz;

static int dump_fe(uint32_t fe[4])
{
   if (ioctl(rfd, KBASE_HWCNT_READER_DUMP, 0) < 0) return -1;
   struct kbase_hwcnt_reader_metadata md;
   for (int tries = 0; ioctl(rfd, KBASE_HWCNT_READER_GET_BUFFER, &md) != 0; tries++) {
      if (errno != EAGAIN || tries > 10000) return -1;
      usleep(50);
   }
   const uint32_t *b = (const uint32_t *)(map + (size_t)md.buffer_idx * bsz);
   fe[0] = b[6]; fe[1] = b[10]; fe[2] = b[18]; fe[3] = b[26];
   return ioctl(rfd, KBASE_HWCNT_READER_PUT_BUFFER, &md);
}

static uint64_t now_ns(void)
{
   struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
   return (uint64_t)ts.tv_sec * 1000000000ull + ts.tv_nsec;
}

int main(int argc, char **argv)
{
   if (argc < 4) { fprintf(stderr, "usage: %s <pid> <seconds> <out.bin> [interval_us]\n", argv[0]); return 2; }
   int pid = atoi(argv[1]); double secs = atof(argv[2]);
   long iv = argc > 4 ? atol(argv[4]) : 1000;

   int fd = open("/dev/mali0", O_RDWR | O_CLOEXEC);
   if (fd < 0) { perror("open /dev/mali0"); return 1; }
   struct kbase_ioctl_version_check ver = { 11, 0 };
   if (ioctl(fd, KBASE_IOCTL_VERSION_CHECK, &ver) < 0) { perror("VERSION_CHECK"); return 1; }
   struct kbase_ioctl_set_flags fl = { 0 };
   if (ioctl(fd, KBASE_IOCTL_SET_FLAGS, &fl) < 0) { perror("SET_FLAGS"); return 1; }
   struct kbase_ioctl_hwcnt_reader_setup setup = { NBUF, ~0u, 0, 0, 0 };
   rfd = ioctl(fd, KBASE_IOCTL_HWCNT_READER_SETUP, &setup);
   if (rfd < 0) { perror("HWCNT_READER_SETUP"); return 1; }
   if (ioctl(rfd, KBASE_HWCNT_READER_GET_BUFFER_SIZE, &bsz) < 0) { perror("GET_BUFFER_SIZE"); return 1; }
   map = mmap(NULL, (size_t)bsz * NBUF, PROT_READ, MAP_PRIVATE, rfd, 0);
   if (map == MAP_FAILED) { perror("mmap"); return 1; }

   char path[128]; snprintf(path, sizeof path, "/proc/%d/task", pid);
   DIR *d = opendir(path); if (!d) { perror(path); return 1; }
   int tids[MAXT], sfd[MAXT], n = 0; char comm[MAXT][16];
   struct dirent *e;
   while ((e = readdir(d)) && n < MAXT) {
      if (e->d_name[0] < '0' || e->d_name[0] > '9') continue;
      int tid = atoi(e->d_name);
      snprintf(path, sizeof path, "/proc/%d/task/%d/schedstat", pid, tid);
      int f = open(path, O_RDONLY | O_CLOEXEC); if (f < 0) continue;
      memset(comm[n], 0, 16);
      snprintf(path, sizeof path, "/proc/%d/task/%d/comm", pid, tid);
      int c = open(path, O_RDONLY | O_CLOEXEC);
      if (c >= 0) { ssize_t r = read(c, comm[n], 15); if (r > 0 && comm[n][r - 1] == '\n') comm[n][r - 1] = 0; close(c); }
      tids[n] = tid; sfd[n] = f; n++;
   }
   closedir(d);

   FILE *out = fopen(argv[3], "wb"); if (!out) { perror("fopen"); return 1; }
   fwrite("GTL1", 4, 1, out); uint32_t nt = n; fwrite(&nt, 4, 1, out);
   for (int i = 0; i < n; i++) { fwrite(&tids[i], 4, 1, out); fwrite(comm[i], 16, 1, out); }

   uint32_t fe[4]; dump_fe(fe); /* reset */
   uint64_t cpu[MAXT]; char buf[96];
   struct timespec next; clock_gettime(CLOCK_MONOTONIC, &next);
   long count = (long)(secs * 1e6 / iv);
   for (long k = 0; k < count; k++) {
      next.tv_nsec += iv * 1000; while (next.tv_nsec >= 1000000000) { next.tv_nsec -= 1000000000; next.tv_sec++; }
      clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
      uint64_t t = now_ns();
      if (dump_fe(fe)) { perror("dump"); break; }
      for (int i = 0; i < n; i++) {
         ssize_t r = pread(sfd[i], buf, sizeof buf - 1, 0);
         cpu[i] = r > 0 ? (buf[r] = 0, strtoull(buf, NULL, 10)) : 0;
      }
      fwrite(&t, 8, 1, out); fwrite(fe, 4, 4, out); fwrite(cpu, 8, n, out);
   }
   fclose(out);
   return 0;
}
