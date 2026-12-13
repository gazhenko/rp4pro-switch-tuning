"""Cross-check every ARM32 decoder mask with the patterns in Eden's source."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the patched source')
class A32Masks(unittest.TestCase):
    def test_all_patterns(self):
        frontend = Path(os.environ['EDEN_SRC']) / 'src/dynarmic/src/dynarmic/frontend'
        decoders = frontend / 'A32/decoder'
        source = (frontend / 'decoder/decoder_detail.h').read_text()
        # Build the actual StringToArray and GetMaskAndExpect routines without
        # pulling in the full emulator, its logging system or the JIT.
        start = source.index('template<size_t N>')
        end = source.index('    /// @brief Generates the masks and shifts')
        parts = ["""
#include <array>
#include <cstddef>
#include <cstdint>
#include <tuple>
using std::size_t;
namespace mcl { template<class T> constexpr auto bitsizeof = sizeof(T) * 8; }
template<class T> struct Matcher { using opcode_type = T; using visitor_type = void; };
""", source[start:end], '};']
        for family in ('arm', 'vfp', 'asimd', 'thumb16', 'thumb32'):
            text = (decoders / (family + '.h')).read_text()
            if 'constexpr auto pattern = ' not in text:
                patch = Path(__file__).with_name('np120.patch').read_text()
                patch = patch.split('+++ b/' + str((decoders / (family + '.h')).relative_to(
                    os.environ['EDEN_SRC'])) + '\n', 1)[1].split('diff --git', 1)[0]
                old, = [ln[1:] for ln in patch.splitlines() if ln.startswith('-')]
                new = '\n'.join(ln[1:] for ln in patch.splitlines() if ln.startswith('+'))
                self.assertEqual(text.count(old), 1)
                text = text.replace(old, new)
            width = 16 if family == 'thumb16' else 32
            # A constexpr function alone still permits a runtime call under Clang.
            self.assertIn('constexpr auto pattern = DYNARMIC_DECODER_GET_MATCHER(', text, family)
            self.assertIn('auto const [mask, expect] = pattern;', text, family)
            self.assertNotIn('[mask, expect] = DYNARMIC_DECODER_GET_MATCHER(', text, family)
            rows = (decoders / (family + '.inc')).read_text().splitlines()
            patterns = [row.split('"')[-2] for row in rows if row.strip().startswith('INST(')]
            self.assertTrue(patterns)
            for i, bits in enumerate(patterns):
                self.assertRegex(bits, r'^[01a-zA-Z-]{' + str(width) + r'}$')
                mask = int(''.join('1' if bit in '01' else '0' for bit in bits), 2)
                expect = int(''.join('1' if bit == '1' else '0' for bit in bits), 2)
                name = f'{family}_{i}'
                parts.append(f'constexpr auto {name} = detail<Matcher<std::uint{width}_t>>::'
                             f'GetMaskAndExpect(StringToArray<{width}>("{bits}"));')
                parts.append(f'static_assert(std::get<0>({name}) == {mask}u && '
                             f'std::get<1>({name}) == {expect}u);')
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-x', 'c++', '-',
                            '-fsyntax-only'], cwd=tmp, input='\n'.join(parts), text=True,
                           check=True, timeout=60)


if __name__ == '__main__':
    unittest.main()
