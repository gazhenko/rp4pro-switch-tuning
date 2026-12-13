"""Run the G77 vertex-program selector directly from the dual driver patch."""
from pathlib import Path
import subprocess
import tempfile
import unittest

STUBS = r"""
#include <assert.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define PANVK_VS_VARIANT_HW 0
#define PANVK_VS_VARIANT_RP4_PUSH 4
#define MESA_SHADER_VERTEX 0
#define panvk_priv_mem_check_alloc(handle) ((handle) != 0)
#define unlikely(cond) (cond)
static void mesa_logi(const char *fmt, ...) { (void)fmt; }

struct panvk_shader_variant {
   struct { uint8_t count; } rp4_plan;
   uint32_t bin_size;
   struct { int pos_triangles; } spds;
};
struct panvk_shader {
   struct { unsigned stage; } vk;
   struct panvk_shader_variant variants[5];
};
struct panvk_draw_info {
   bool gpu_prerast_generated;
   struct { uint64_t buffer_dev_addr; } indirect;
   struct { uint32_t count; } vertex, instance;
};

static const char *option;
static const char *os_get_option(const char *name) {
   assert(!strcmp(name, "PANVK_RP4_VCUT"));
   return option;
}
"""

CASES = r"""
int main(int argc, const char **argv) {
   assert(argc == 3);
   option = !strcmp(argv[1], "unset") ? NULL : argv[1];
   const unsigned cutoff = (unsigned)strtoul(argv[2], NULL, 10);
   assert(rp4_vertex_cutoff() == cutoff);
   option = "off";
   assert(rp4_vertex_cutoff() == cutoff);

   struct panvk_shader shader = {0};
   struct panvk_shader_variant *hw = &shader.variants[PANVK_VS_VARIANT_HW];
   struct panvk_shader_variant *fast = &shader.variants[PANVK_VS_VARIANT_RP4_PUSH];
   struct panvk_draw_info draw = {0};
   fast->rp4_plan.count = 17;
   fast->bin_size = 256;
   fast->spds.pos_triangles = 1;

   uint32_t counts[] = {0, 1, 2, 7, 64, 512, 65536, UINT32_MAX, cutoff,
                        cutoff ? cutoff - 1 : 0, cutoff + 1};
   for (unsigned i = 0; i < sizeof(counts) / sizeof(counts[0]); i++) {
      for (unsigned j = 0; j < sizeof(counts) / sizeof(counts[0]); j++) {
         draw.vertex.count = counts[i];
         draw.instance.count = counts[j];
         /* Use division so the oracle is independent of the product. */
         const bool promote = cutoff && counts[j] &&
            counts[i] >= 1u + (cutoff - 1u) / counts[j];
         assert(rp4_vertex_variant(&shader, hw, &draw, cutoff) ==
                (promote ? fast : hw));
      }
   }

   draw.vertex.count = 10000;
   draw.instance.count = 1;
   struct panvk_shader_variant other = {0};
   assert(rp4_vertex_variant(NULL, hw, &draw, 1) == hw);
   assert(rp4_vertex_variant(&shader, &other, &draw, 1) == &other);
   for (unsigned mask = 0; mask < 64; ++mask) {
      draw.indirect.buffer_dev_addr = mask & 1;
      draw.gpu_prerast_generated = mask & 2;
      shader.vk.stage = mask & 4;
      fast->bin_size = !(mask & 8);
      fast->spds.pos_triangles = !(mask & 16);
      fast->rp4_plan.count = !(mask & 32);
      assert(rp4_vertex_variant(&shader, hw, &draw, 1) == (mask ? hw : fast));
   }
   return 0;
}
"""


class DualTest(unittest.TestCase):
    def test_shader_selection(self):
        patch = Path(__file__).with_name("6g-dual.patch").read_text()
        additions = "\n".join(line[1:] for line in patch.splitlines()
                              if line.startswith("+") and not line.startswith("+++"))
        start = additions.index("static unsigned\nrp4_vertex_cutoff(")
        end = additions.index("\n}", additions.index("return use ? push : vs;", start))
        source = STUBS + "\n" + additions[start:end + 2] + CASES
        options = {"unset": 512, "": 512, "off": 0, "all": 1, "-1": 0, "128x": 0,
                   "128": 128, "256": 256, "512": 512, "1024": 1024, "2048": 2048}
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "test"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                            "-x", "c", "-", "-o", str(exe)], input=source, text=True, check=True)
            for key, cutoff in options.items():
                with self.subTest(key=key):
                    subprocess.run([str(exe), key, str(cutoff)], check=True)


if __name__ == "__main__":
    unittest.main()
