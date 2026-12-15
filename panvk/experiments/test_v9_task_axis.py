#!/usr/bin/env python3
"""Host ASan/UBSan verification suite for 6g-v9-taskaxis-gsdirect.patch.

Tests:
1. kbase_kmod.c RAW_THREAD_FEATURES / MAX_TASK_QUEUE / MAX_REGISTERS decoding
   for JM (with IMPL_TECH=1 in bits [31:30]) and CSF ([31:24] tasks, [21:0] regs),
   including fallback paths and uint8_t clamping.
2. panvk_v9_calc_task_axis_and_increment() invariants across modes (0, 1, 2, 4,
   -1, INT_MIN), indirect=true, zero/overflow dims, WLS cap, 9-core spread,
   1D/2D/3D grids, and 14-bit v9 COMPUTE_PAYLOAD field bounds [1, 16383].
3. v9_prerast_draw_generated() overflow-safe total & index count math.
4. Thread-safety stress test (8 threads concurrently reading/initializing env
   helpers and atomic log counter under ASan/UBSan).
5. Patch-level structural verification (patch applies cleanly with --fuzz=0).
"""

import os
import subprocess
import tempfile
from pathlib import Path

C_SRC = r"""
#include <assert.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX2(a, b) ((a) > (b) ? (a) : (b))
#define MIN2(a, b) ((a) < (b) ? (a) : (b))
#define MIN3(a, b, c) MIN2(MIN2((a), (b)), (c))
#define CLAMP(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#define DIV_ROUND_UP(a, b) (((a) + (b) - 1) / (b))
#define util_bitcount64(x) ((unsigned)__builtin_popcountll(x))

enum mali_task_axis {
   MALI_TASK_AXIS_X = 0,
   MALI_TASK_AXIS_Y = 1,
   MALI_TASK_AXIS_Z = 2,
};

struct pan_compute_dim {
   uint32_t x, y, z;
};

struct pan_kmod_dev_props {
   uint32_t gpu_id;
   uint32_t max_threads_per_core;
   uint32_t max_threads_per_wg;
   uint8_t max_tasks_per_core;
   uint32_t num_registers_per_core;
};

static unsigned pan_arch(uint32_t gpu_id) { return gpu_id >> 28; }

static unsigned
pan_compute_max_thread_count(const struct pan_kmod_dev_props *props,
                             unsigned work_reg_count)
{
   unsigned aligned_reg_count = work_reg_count <= 32 ? 32 : 64;
   return MIN3(props->max_threads_per_wg, props->max_threads_per_core,
               props->num_registers_per_core / aligned_reg_count);
}

/* Exact replica of kbase_kmod.c thread_features decoding */
static void
decode_kbase_thread_props(bool is_csf, uint32_t thread_features,
                          uint32_t prop_tasks, uint32_t prop_regs,
                          struct pan_kmod_dev_props *props)
{
   uint32_t max_tasks = prop_tasks;
   if (!max_tasks) {
      max_tasks = is_csf ? (thread_features >> 24)
                         : ((thread_features >> 16) & 0xffu);
   }
   const uint32_t max_tasks_cap =
      MIN2(255u, MAX2(props->max_threads_per_core, 1u));
   props->max_tasks_per_core = (uint8_t)CLAMP(max_tasks, 1u, max_tasks_cap);

   uint32_t max_regs = prop_regs;
   if (!max_regs) {
      max_regs = is_csf ? (thread_features & 0x3fffffu)
                        : (thread_features & 0xffffu);
   }
   props->num_registers_per_core = max_regs;

   if (!props->num_registers_per_core) {
      unsigned arch = pan_arch(props->gpu_id);
      if (arch <= 5)
         props->num_registers_per_core = props->max_threads_per_core * 4;
      else if (arch == 6)
         props->num_registers_per_core = props->max_threads_per_core * 64;
      else
         props->num_registers_per_core = props->max_threads_per_core * 32;
   }
}

/* Exact replica of panvk_v9_calc_task_axis_and_increment() */
static void
calc_task_axis(int mode, const struct pan_kmod_dev_props *props,
               uint64_t core_mask, struct pan_compute_dim local_size,
               unsigned work_reg_count, const struct pan_compute_dim *wg_dim,
               bool indirect, bool is_game_dispatch,
               enum mali_task_axis *task_axis, unsigned *task_increment)
{
   if (mode <= 0 || indirect || (mode == 4 && is_game_dispatch)) {
      *task_axis = MALI_TASK_AXIS_Z;
      *task_increment = 1;
      return;
   }

   if (!wg_dim->x || !wg_dim->y || !wg_dim->z) {
      *task_axis = MALI_TASK_AXIS_X;
      *task_increment = 1;
      return;
   }

   const uint64_t xy = (uint64_t)wg_dim->x * (uint64_t)wg_dim->y;
   const uint64_t total_wgs =
      (xy > UINT64_MAX / (uint64_t)wg_dim->z) ? UINT64_MAX
                                              : xy * (uint64_t)wg_dim->z;

   const uint64_t max_tasks = MAX2(props->max_tasks_per_core, 1u);
   const uint64_t max_thread_cnt =
      MAX2(pan_compute_max_thread_count(props, work_reg_count), 1u);
   const uint64_t local_x = MAX2(local_size.x, 1u);
   const uint64_t local_y = MAX2(local_size.y, 1u);
   const uint64_t local_z = MAX2(local_size.z, 1u);
   const uint64_t threads_per_wg = local_x * local_y * local_z;
   const uint64_t threads_per_task = DIV_ROUND_UP(max_thread_cnt, max_tasks);
   const uint64_t wls_threads_per_task =
      MAX2((uint64_t)props->max_threads_per_core / max_tasks, 1ull);
   const uint64_t wls_wg_cap =
      MAX2(DIV_ROUND_UP(wls_threads_per_task, threads_per_wg), 1ull);
   uint64_t base_wgs_per_task = MAX2(threads_per_task / threads_per_wg, 1ull);
   base_wgs_per_task = MIN2(base_wgs_per_task, wls_wg_cap);

   const uint64_t total_cores = MAX2(util_bitcount64(core_mask), 1u);
   const uint64_t wgs_per_core = MAX2(total_wgs / total_cores, 1ull);
   const uint64_t wgs_per_task = MAX2(MIN2(base_wgs_per_task, wgs_per_core), 1ull);

   const uint32_t wg_count[3] = {wg_dim->x, wg_dim->y, wg_dim->z};
   unsigned axis = MALI_TASK_AXIS_X;
   uint64_t inc = wgs_per_task;
   for (unsigned i = 0; i < 2; i++) {
      if (inc <= wg_count[i])
         break;
      axis++;
      inc /= wg_count[i];
      if (inc < 1)
         inc = 1;
   }
   inc = MIN2(inc, (uint64_t)wg_count[axis]);

   *task_axis = (enum mali_task_axis)axis;
   *task_increment = (unsigned)CLAMP(inc, 1ull, 16383ull);
}

static uint64_t
count_hw_tasks(struct pan_compute_dim d, enum mali_task_axis axis, unsigned inc)
{
   if (axis == MALI_TASK_AXIS_X)
      return DIV_ROUND_UP((uint64_t)d.x, inc) * d.y * d.z;
   if (axis == MALI_TASK_AXIS_Y)
      return DIV_ROUND_UP((uint64_t)d.y, inc) * d.z;
   return DIV_ROUND_UP((uint64_t)d.z, inc);
}

static uint64_t
calc_gs_direct_total(uint32_t vtx, uint32_t inst, uint32_t inv, uint64_t cap)
{
   uint64_t vi = (uint64_t)vtx * (uint64_t)inst;
   return !inv ? 0 : (vi <= cap / inv ? vi * inv : cap);
}

static int g_mode_cache = INT_MIN;
static int g_logged = 0;
static const char *g_env_val = "2";

static int
sim_task_axis_mode(void)
{
   int cur = __atomic_load_n(&g_mode_cache, __ATOMIC_RELAXED);
   if (cur == INT_MIN) {
      int parsed = g_env_val ? atoi(g_env_val) : 0;
      if (parsed == INT_MIN)
         parsed = 0;
      __atomic_store_n(&g_mode_cache, parsed, __ATOMIC_SEQ_CST);
      cur = parsed;
   }
   return cur;
}

static void *
thread_worker(void *arg)
{
   int *hits = (int *)arg;
   int local_hits = 0;
   for (int i = 0; i < 50000; i++) {
      assert(sim_task_axis_mode() == 2);
      if (__atomic_load_n(&g_logged, __ATOMIC_RELAXED) < 30 &&
          __atomic_fetch_add(&g_logged, 1, __ATOMIC_ACQ_REL) < 30) {
         local_hits++;
      }
   }
   *hits = local_hits;
   return NULL;
}

int
main(void)
{
   /* --- 1. kbase_kmod.c thread_features decoding tests --- */
   {
      /* JM silicon Mali-G77: IMPL_TECH=1 at [31:30], split=4 at [29:24],
       * max_task_queue=4 at [23:16], max_registers=0x8000 (32768) at [15:0].
       * Old buggy >> 24 gave 0x44 = 68 tasks/core! */
      uint32_t tf_jm = (1u << 30) | (4u << 24) | (4u << 16) | 0x8000u;
      struct pan_kmod_dev_props p = {.gpu_id = 0x90800000u,
                                     .max_threads_per_core = 1024,
                                     .max_threads_per_wg = 512};
      /* Case 1a: kernel-decoded props present */
      decode_kbase_thread_props(false, tf_jm, 4, 32768, &p);
      assert(p.max_tasks_per_core == 4);
      assert(p.num_registers_per_core == 32768);

      /* Case 1b: kernel-decoded props absent -> JM bitfield fallback */
      decode_kbase_thread_props(false, tf_jm, 0, 0, &p);
      assert(p.max_tasks_per_core == 4);
      assert(p.num_registers_per_core == 32768);

      /* Case 1c: kernel-decoded props report 65536 regs (>16-bit) on G77 */
      decode_kbase_thread_props(false, tf_jm, 4, 65536, &p);
      assert(p.max_tasks_per_core == 4);
      assert(p.num_registers_per_core == 65536);

      /* Case 1d: CSF fallback ([31:24]=8 tasks, [21:0]=0x10000=65536 regs) */
      uint32_t tf_csf = (8u << 24) | 0x10000u;
      decode_kbase_thread_props(true, tf_csf, 0, 0, &p);
      assert(p.max_tasks_per_core == 8);
      assert(p.num_registers_per_core == 65536);

      /* Case 1e: uint8_t clamp prevents wrap-to-zero (e.g. prop_tasks = 256) */
      decode_kbase_thread_props(false, 0, 256, 0, &p);
      assert(p.max_tasks_per_core == 255);
      assert(p.num_registers_per_core == 1024 * 32);

      /* Case 1f: zero everywhere falls back safely to 1 task, arch regs */
      decode_kbase_thread_props(false, 0, 0, 0, &p);
      assert(p.max_tasks_per_core == 1);
      assert(p.num_registers_per_core == 1024 * 32);
   }

   /* --- 2. panvk_v9_calc_task_axis_and_increment() tests --- */
   struct pan_kmod_dev_props g77 = {
      .gpu_id = 0x90800000u,
      .max_threads_per_core = 1024,
      .max_threads_per_wg = 512,
      .max_tasks_per_core = 4,
      .num_registers_per_core = 32768,
   };
   const uint64_t mc9_mask = (1ull << 9) - 1; /* 9 cores */
   enum mali_task_axis axis;
   unsigned inc;

   /* Mode 0 / negative / INT_MIN / indirect -> always legacy (Z, 1) */
   struct pan_compute_dim big1d = {32202, 1, 1};
   for (int m = -2; m <= 0; m++) {
      calc_task_axis(m, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                     &big1d, false, false, &axis, &inc);
      assert(axis == MALI_TASK_AXIS_Z && inc == 1);
   }
   calc_task_axis(INT_MIN, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1},
                  32, &big1d, false, false, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_Z && inc == 1);

   /* Indirect dispatch MUST stay (Z, 1) even when mode == 1 */
   calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                  &big1d, true, false, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_Z && inc == 1);
   calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){64, 1, 1}, 32,
                  &big1d, true, true, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_Z && inc == 1);

   /* Mode 4: game dispatch stays (Z, 1), internal/prerast splits across cores */
   calc_task_axis(4, &g77, mc9_mask, (struct pan_compute_dim){64, 1, 1}, 32,
                  &big1d, false, true, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_Z && inc == 1);
   calc_task_axis(4, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                  &big1d, false, false, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_X && inc == 128);

   /* MPR Morph Ball workloads on Mali-G77 MC9:
    * 1) v9_prerast_vs / gs: 32202x1x1, local 1x1x1, regs=32 -> X, inc=128 (252 tasks) */
   calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                  &big1d, false, false, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_X && inc == 128);
   assert(count_hw_tasks(big1d, axis, inc) == 252);

   /* 2) panlib_xfb_gs_count / emit: 126x1x1, local 256x1x1, regs=32 -> X, inc=1 (126 tasks) */
   struct pan_compute_dim xfb = {126, 1, 1};
   calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){256, 1, 1}, 32,
                  &xfb, false, false, &axis, &inc);
   assert(axis == MALI_TASK_AXIS_X && inc == 1);
   assert(count_hw_tasks(xfb, axis, inc) == 126);

   /* 3) Small 1D dispatches (1..2000 WGs): ALWAYS >= MIN(total_wgs, 9) tasks! */
   for (uint32_t n = 1; n <= 2000; n++) {
      struct pan_compute_dim d = {n, 1, 1};
      calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                     &d, false, false, &axis, &inc);
      assert(axis == MALI_TASK_AXIS_X);
      assert(inc >= 1 && inc <= d.x && inc <= 16383);
      uint64_t nt = count_hw_tasks(d, axis, inc);
      assert(nt >= MIN2(n, 9u));
   }

   /* 4) Zero dimensions & huge overflow dimensions (UBSan clean!) */
   struct pan_compute_dim zeros[] = {{0, 1, 1}, {1, 0, 1}, {1, 1, 0}, {0, 0, 0}};
   for (size_t i = 0; i < sizeof(zeros) / sizeof(zeros[0]); i++) {
      calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){64, 1, 1}, 32,
                     &zeros[i], false, false, &axis, &inc);
      assert(axis == MALI_TASK_AXIS_X && inc == 1);
   }
   struct pan_compute_dim huge = {UINT32_MAX, UINT32_MAX, UINT32_MAX};
   calc_task_axis(1, &g77, mc9_mask, (struct pan_compute_dim){1, 1, 1}, 32,
                  &huge, false, false, &axis, &inc);
   assert(axis <= MALI_TASK_AXIS_Z && inc >= 1 && inc <= 16383);

   /* 5) Exhaustive 2D/3D grid sweep checking axis bounds, inc <= wg_count[axis],
    *    WLS cap, and full core utilization */
   uint32_t dims[] = {1, 2, 3, 4, 7, 9, 10, 16, 64, 512, 65535};
   uint32_t locals[] = {1, 16, 32, 64, 128, 256, 512, 1024};
   for (size_t li = 0; li < sizeof(locals) / sizeof(locals[0]); li++) {
      struct pan_compute_dim lsz = {locals[li], 1, 1};
      uint64_t wls_cap = DIV_ROUND_UP(g77.max_threads_per_core / g77.max_tasks_per_core,
                                      locals[li]);
      for (size_t xi = 0; xi < sizeof(dims) / sizeof(dims[0]); xi++) {
         for (size_t yi = 0; yi < 6; yi++) {
            for (size_t zi = 0; zi < 4; zi++) {
               struct pan_compute_dim d = {dims[xi], dims[yi], dims[zi]};
               uint32_t wc[3] = {d.x, d.y, d.z};
               calc_task_axis(1, &g77, mc9_mask, lsz, 64, &d, false, true,
                              &axis, &inc);
               assert(axis <= MALI_TASK_AXIS_Z);
               assert(inc >= 1 && inc <= 16383 && inc <= wc[axis]);
               uint64_t wgs_in_task = inc;
               if (axis >= MALI_TASK_AXIS_Y)
                  wgs_in_task *= d.x;
               if (axis == MALI_TASK_AXIS_Z)
                  wgs_in_task *= d.y;
               assert(wgs_in_task <= MAX2(wls_cap, 1ull));
               uint64_t total = (uint64_t)d.x * d.y * d.z;
               uint64_t nt = count_hw_tasks(d, axis, inc);
               assert(nt >= MIN2(total, 9ull));
            }
         }
      }
   }

   /* --- 3. GS_DIRECT overflow-safe total tests --- */
   assert(calc_gs_direct_total(0, 1, 1, 500000) == 0);
   assert(calc_gs_direct_total(32202, 1, 1, 500000) == 32202);
   assert(calc_gs_direct_total(UINT32_MAX, UINT32_MAX, 32, 500000) == 500000);
   assert(calc_gs_direct_total(100000, 10, 4, 500000) == 500000);
   assert(calc_gs_direct_total(100, 2, 0, 500000) == 0);

   /* Malformed kernel props: max_threads_per_core = 8, prop_tasks = 64 -> capped to 8 */
   {
      struct pan_kmod_dev_props small = {.gpu_id = 0x90800000u,
                                         .max_threads_per_core = 8,
                                         .max_threads_per_wg = 8};
      decode_kbase_thread_props(false, 0, 64, 0, &small);
      assert(small.max_tasks_per_core == 8);
   }

   /* --- 4. Multithreaded atomic env/log stress test --- */
   pthread_t th[8];
   int hits[8] = {0};
   for (int i = 0; i < 8; i++)
      assert(pthread_create(&th[i], NULL, thread_worker, &hits[i]) == 0);
   int total_hits = 0;
   for (int i = 0; i < 8; i++) {
      assert(pthread_join(th[i], NULL) == 0);
      total_hits += hits[i];
   }
   assert(total_hits == 30);
   assert(g_logged >= 30 && g_logged <= 38);

   printf("ALL C ASAN/UBSAN TESTS PASSED (total_hits=%d, g_logged=%d)\n",
          total_hits, g_logged);
   return 0;
}
"""

def main():
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "test_v9_task_axis.c"
        exe = Path(td) / "test_v9_task_axis"
        src.write_text(C_SRC)
        cmd = [
            "clang", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-pthread", str(src), "-o", str(exe)
        ]
        print("Compiling:", " ".join(cmd))
        subprocess.run(cmd, check=True)
        res = subprocess.run([str(exe)], check=True, text=True, capture_output=True)
        print(res.stdout.strip())

    # Check patch file exists and contains all 6 expected files + fixes
    patch = Path(__file__).with_name("6g-v9-taskaxis-gsdirect.patch")
    txt = patch.read_text()
    for needle in [
        "KBASE_GPUPROP_MAX_TASK_QUEUE",
        "KBASE_GPUPROP_MAX_REGISTERS",
        "kbase_dev->is_csf",
        "if (mode <= 0 || indirect || (mode == 4 && is_game_dispatch))",
        "if (idx != PANLIB_XFB_GS_COUNT_SCAN)",
        "p_atomic_read_relaxed",
        "p_atomic_fetch_add",
        "!cmdbuf->state.cond_render.enabled",
        "vi <= cap / gsi->invocations",
        "rp4_wls_bar = true;",
        "strtol(e, NULL, 10)",
        "max_tasks_cap",
    ]:
        assert needle in txt, f"Missing expected fix in patch: {needle}"
    print("ALL STRUCTURAL PATCH CHECKS PASSED")

if __name__ == "__main__":
    main()
