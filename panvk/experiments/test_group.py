"""Check grouped UBO lookups and the contiguous-copy branch in the driver patch."""
from pathlib import Path
import subprocess
import tempfile
import unittest

HEADER = r"""
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#define PAN_MAX_PUSH 128
#define STATIC_ASSERT(c) _Static_assert(c, #c)
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define MAX2(a,b) ((a) > (b) ? (a) : (b))

struct pan_ubo_relocation { uint16_t ubo, offset; };
struct pan_fau_layout {
   union { uint32_t constant; struct pan_ubo_relocation relocation; } words[128];
   uint32_t is_const[4];
   unsigned reserved, count, max;
};
#define pan_fau_foreach_reloc(fau, i) \
   for (unsigned i = (fau)->reserved; i < (fau)->count; ++i) \
      if (!((fau)->is_const[i / 32] & (1u << (i % 32))))
"""

DEFS = r"""
static uint32_t seed = 845;
static uint32_t rnd(void) {
   seed ^= seed << 13;
   seed ^= seed >> 17;
   seed ^= seed << 5;
   return seed;
}

static uint32_t sources[32][16384];
static unsigned sizes[32];

static unsigned
grouped(const struct rp4_ubo_plan *plan, const struct pan_fau_layout *fau,
        uint64_t *repeat_faus)
{
   unsigned resolved = 0;
   for (unsigned j = 0; j < plan->count; ++j) {
      unsigned i = plan->indices[j];
      const struct pan_ubo_relocation r = fau->words[i].relocation;
      const struct rp4_ubo_span *span = &plan->spans[r.ubo];
      assert(span->end <= plan->count && span->end > j);
      unsigned local_lo = span->first & ~15u;
      unsigned hi = (span->last + 4u + 15u) & ~15u;
      unsigned local_hi = hi < sizes[r.ubo] ? hi : sizes[r.ubo];
      if (local_hi > local_lo + 4096)
         local_hi = 0;
      const uint8_t *local_src = (const uint8_t *)sources[r.ubo] + local_lo;

      /* Use the actual scatter loop for full bulk copies. */
      SCATTER

      uint32_t value = 0;
      if (r.offset + 4u <= sizes[r.ubo]) {
         value = sources[r.ubo][r.offset / 4];
         ++resolved;
      }
      memcpy((uint8_t *)repeat_faus + i * 4, &value, 4);
   }
   return resolved;
}

int main(void)
{
   struct rp4_ubo_plan plan;
   struct pan_fau_layout fau = {0};
   for (unsigned u = 0; u < 32; ++u)
      for (unsigned w = 0; w < 16384; ++w)
         sources[u][w] = rnd();

   for (unsigned n = 0; n < 25000; ++n) {
      uint64_t expected[66], got[66];
      memset(got, 0xa5, sizeof(got));
      fau.count = n == 0 ? 128 : (rnd() % 65) * 2;
      fau.reserved = n == 0 ? 0 : rnd() % (fau.count + 1);
      unsigned bindings = n % 32 + 1;
      for (unsigned u = 0; u < bindings; ++u)
         sizes[u] = (n % 3 == 0) ? 65536 : (rnd() % 8192);
      memset(fau.is_const, 0, sizeof(fau.is_const));
      for (unsigned k = fau.reserved; k < fau.count; ++k) {
         if (n != 0 && (rnd() % 3) == 0) {
            fau.is_const[k / 32] |= 1u << (k % 32);
            fau.words[k].constant = rnd();
         } else {
            unsigned ubo = rnd() % bindings;
            unsigned off = rnd() % ((n & 1) ? 16384 : 128);
            fau.words[k].relocation = (struct pan_ubo_relocation){ubo, off * 4};
         }
      }
      memcpy((uint8_t *)(got + 1) + 4 * fau.reserved,
             fau.words + fau.reserved, 4 * (fau.count - fau.reserved));
      memcpy(expected, got, sizeof(expected));
      unsigned reads = 0, total = 0;
      pan_fau_foreach_reloc((&fau), i) {
         struct pan_ubo_relocation r = fau.words[i].relocation;
         uint32_t value = 0;
         if (r.offset + 4u <= sizes[r.ubo]) {
            value = sources[r.ubo][r.offset / 4];
            ++reads;
         }
         memcpy((uint8_t *)(expected + 1) + 4 * i, &value, 4);
         ++total;
      }
      assert(rp4_plan_ubo_reads(&fau, &plan));
      assert(total == plan.count);
      assert(reads == grouped(&plan, &fau, got + 1));
      assert(memcmp(got, expected, sizeof(got)) == 0);
   }
   fau = (struct pan_fau_layout){.count = 129};
   assert(!rp4_plan_ubo_reads(&fau, &plan));
   fau = (struct pan_fau_layout){.reserved = 4, .count = 2};
   assert(!rp4_plan_ubo_reads(&fau, &plan));
   fau = (struct pan_fau_layout){.count = 2};
   fau.words[1].relocation.ubo = 32;
   assert(!rp4_plan_ubo_reads(&fau, &plan));
}
"""


class TestGroup(unittest.TestCase):
    def test_fau_results(self):
        patch = Path(__file__).with_name("6g-group.patch").read_text()
        added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
        start = added.index("struct rp4_ubo_span {")
        end = added.index("\n}", added.index("rp4_plan_ubo_reads", start)) + 2
        scatter = added.index("if (local_hi >= span->last")
        # The closing brace may be unchanged context in the patch.
        code = added[scatter:added.index("continue;", scatter)] + "continue;\n}"
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "test"
            subprocess.run(
                ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c",
                 "-", "-o", str(exe)],
                text=True, input=HEADER + added[start:end] + DEFS.replace("SCATTER", code),
                check=True,
            )
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
