"""Compile the IDVS reuse predicate and compare it with per-word lookups."""

from pathlib import Path
import subprocess
import tempfile
import unittest


HEADER = r"""
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <stdint.h>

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

ALLOC = r"""
static unsigned pan_fau_available(const struct pan_fau_layout *fau)
{
   return fau->max - fau->count;
}
static void pan_fau_emit_reloc(struct pan_fau_layout *fau, struct pan_ubo_relocation word)
{
   assert(fau->count < fau->max);
   const unsigned i = fau->count++;
   fau->words[i].relocation = word;
   fau->is_const[i / 32] &= ~(1u << (i % 32));
}
"""

TEST = r"""
static bool
expected(const struct pan_fau_layout *fau, unsigned ubo, unsigned off, unsigned n)
{
   if (!n || n > 4 || (uint64_t)off + n * 4 > 65536)
      return false;
   for (unsigned c = 0; c < n; ++c) {
      bool found = false;
      pan_fau_foreach_reloc(fau, i) {
         const struct pan_ubo_relocation r = fau->words[i].relocation;
         if (r.ubo == ubo && r.offset == off + 4 * c)
            found = true;
      }
      if (!found)
         return false;
   }
   return true;
}

int main(void)
{
   struct pan_fau_layout fau = {.count = 128, .reserved = 118};
   for (unsigned base = 0; base <= 65520; base += 16) {
      for (unsigned i = 0; i < fau.count; ++i) {
         unsigned reverse = 3 - (i & 3);
         fau.words[i].relocation = (struct pan_ubo_relocation){
            i >= 120 && i < 124 ? 3 : 1, base + reverse * 4
         };
      }
      // Four duplicate offsets in a different binding, four matching words
      // in reverse order, and distractors in the reserved prefix.
      for (unsigned mask = 0; mask < 16; ++mask) {
         fau.is_const[3] = mask << 28;
         for (unsigned start = 0; start < 4; ++start)
            for (unsigned n = 1; n <= 4; ++n) {
               const unsigned off = base + 4 * start;
               for (unsigned ubo = 1; ubo <= 3; ++ubo)
                  assert(bi_rp4_can_reuse(&fau, ubo, off, n) ==
                         expected(&fau, ubo, off, n));
            }
      }
   }
   for (unsigned mask = 0; mask < 16; ++mask) {
      for (unsigned capacity = 0; capacity <= 4; ++capacity) {
         struct pan_fau_layout test = {.count = 124, .reserved = 120,
                                       .max = 124 + capacity};
         unsigned missing = 0;
         for (unsigned i = 0; i < 4; ++i) {
            test.words[120 + i].relocation =
               (struct pan_ubo_relocation){5, 20 - 4 * i};
            if (mask & (1u << i)) {
               test.is_const[3] |= 1u << (24 + i);
               ++missing;
            }
         }
         test.is_const[3] |= 15u << 28;
         struct pan_fau_layout initial = test;
         bi_rp4_add_missing(&test, 5, 8, 4);
         assert(test.count == 124 + (missing <= capacity ? missing : 0));
         assert(!memcmp(initial.words, test.words, 124 * sizeof(test.words[0])));
         assert(expected(&test, 5, 8, 4) == (missing <= capacity));
         if (missing > capacity)
            assert(!memcmp(&initial, &test, sizeof(test)));
         initial = test;
         bi_rp4_add_missing(&test, 5, 8, 4);
         bi_rp4_add_missing(&test, 5, 65532, 4);
         assert(!memcmp(&initial, &test, sizeof(test)));
      }
   }
   fau.reserved = 124;
   fau.is_const[3] = 0;
   assert(bi_rp4_can_reuse(&fau, 1, 65520, 4));
   fau.words[127] = fau.words[126];
   assert(!bi_rp4_can_reuse(&fau, 1, 65520, 4));
   assert(!bi_rp4_can_reuse(&fau, 1, UINT32_MAX, 2));
   assert(!bi_rp4_can_reuse(&fau, 1, 0, 0));
   assert(!bi_rp4_can_reuse(&fau, 1, 0, 5));
   fau.count = fau.reserved;
   assert(!bi_rp4_can_reuse(&fau, 1, 65532, 1));
}
"""


class TestIdvsReuse(unittest.TestCase):
    def test_all_components_required(self):
        patch = Path(__file__).with_name("6g-idvs-reuse.patch").read_text()
        added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
        start = added.index("static bool\nbi_rp4_can_reuse")
        end = added.index("\n}", start) + 2
        distinct = Path(__file__).with_name("6g-distinct.patch").read_text()
        extra = "\n".join(line[1:] for line in distinct.splitlines() if line.startswith("+"))
        first = extra.index("static void\nbi_rp4_add_missing")
        last = extra.index("\n}", first) + 2
        source = HEADER + ALLOC + added[start:end] + "\n" + extra[first:last] + TEST
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "test"
            subprocess.run(
                ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c",
                 "-", "-o", str(exe)],
                text=True, input=source, check=True,
            )
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
