"""Exercise the word-copy helpers in 6g-fau against the old 64-bit writes."""
from pathlib import Path
import subprocess
import tempfile
import unittest


HEADER = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define STATIC_ASSERT(c) _Static_assert(c, #c)
#define PAN_MAX_PUSH 128
struct pan_fau_layout {
    union {
        uint32_t constant;
        struct { uint16_t ubo, offset; } relocation;
    } words[PAN_MAX_PUSH];
    uint32_t is_const[4];
    unsigned reserved, count, max;
};
"""

VERIFY = r"""
static uint32_t seq = 13;
static uint32_t next_word(void)
{
   seq = seq * 1664525u + 1013904223u;
   return seq;
}
static void old_store(uint64_t *dst, unsigned i, uint32_t value)
{
   unsigned hi = i & 1;
   dst[i / 2] = (dst[i / 2] & ((uint64_t)UINT32_MAX << (32 * !hi))) |
                ((uint64_t)value << (32 * hi));
}

int main(void)
{
   assert(*(const uint8_t *)&(const uint32_t){1} == 1);
   for (unsigned count = 0; count <= PAN_MAX_PUSH; count++) {
      for (unsigned reserved = 0; reserved <= count; reserved++) {
         struct pan_fau_layout fau = {.reserved = reserved, .count = count};
         for (unsigned i = 0; i < count; i++)
            fau.words[i].constant = next_word();

         for (unsigned mode = 0; mode < 5; mode++) {
            // Adjacent repeats and the untouched sentinel words at both ends.
            uint64_t expected[2 + 3 * PAN_MAX_PUSH / 2];
            uint64_t got[2 + 3 * PAN_MAX_PUSH / 2];
            for (unsigned i = 0; i < sizeof(got) / sizeof(got[0]); i++)
               got[i] = expected[i] = (uint64_t)next_word() * 0x100000001ull;

            for (unsigned rep = 0; rep < 3; rep++) {
               unsigned start = 1 + rep * ((count + 1) / 2);
               rp4_copy_fau_words(got + start, &fau);
               for (unsigned i = reserved; i < count; i++) {
                  int reloc = mode == 0 ? 0 : mode == 1 ? 1 :
                              mode == 2 ? (i & 1) : mode == 3 ? !(i & 1) : (next_word() >> 31);
                  uint32_t value = fau.words[i].constant;
                  if (reloc) {
                     value = next_word() % 3 ? next_word() : 0;
                     rp4_store_fau_word(got + start, i, value);
                  }
                  old_store(expected + start, i, value);
               }
            }
            assert(!memcmp(expected, got, sizeof(got)));
         }
      }
   }
}
"""


class PushWords(unittest.TestCase):
    def test_repeats_constants_relocations_and_guard_words(self):
        patch = Path(__file__).with_name('6g-fau.patch').read_text()
        added = '\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+'))
        start = added.index('static inline void\nrp4_copy_fau_words')
        end = added.index('\n}', added.index('rp4_store_fau_word', start))
        helpers = added[start:end+2]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'test'
            subprocess.run(['cc', '-std=c11', '-O2', '-fsanitize=address,undefined',
                            '-fno-sanitize-recover=all', '-x', 'c', '-o', str(exe), '-'],
                           input=HEADER + helpers + VERIFY, text=True, check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    unittest.main()
