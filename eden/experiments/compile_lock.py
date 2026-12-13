"""Build lock_bench.cpp from Eden's original and patched source files."""
from pathlib import Path
import os
import re
import subprocess
from tempfile import TemporaryDirectory

x = Path(__file__).resolve().parent
eden = Path(os.environ['EDEN_SRC'])
oak = Path(os.environ['OAKNUT_INCLUDE'])
cxx = os.environ['NDK_CXX']
relative = Path('src/dynarmic/src/dynarmic')
base = Path(os.environ['BASE_SRC'])
new = Path(os.environ['DIRECT_SRC'])
abi = (eden / relative / 'backend/arm64/abi.h').read_text()
scratch = re.search(r'^constexpr oaknut::WReg Wscratch0.*$', abi, re.M).group()
target = Path.cwd() / 'lock_bench'
if target.exists():
    raise FileExistsError(target)
driver = ['-std=c++20', '-pthread', '-O3', '-fstack-protector-strong', '-static-libstdc++',
          '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections', '-I'+str(oak)]
with TemporaryDirectory() as tmp:
    t = Path(tmp)
    files = []
    for folder, label in [(base, 'Base'), (new, 'Direct')]:
        # The two implementations differ only in Lock/Unlock. Use a minimal
        # ABI header to avoid unrelated dependencies on Eden's logger.
        header = (eden / relative / 'common/spin_lock.h').read_text()
        (t / (label + '.h')).write_text(header.replace('namespace Dynarmic', 'namespace ' + label))
        source = (folder / relative / 'common/spin_lock_arm64.cpp').read_text()
        if ('__atomic_store_n(&storage' in source) != (label == 'Direct'):
            raise ValueError('Expected the np130 and np132 sources in that order')
        source = source.replace('#include "dynarmic/backend/arm64/abi.h"',
                                'namespace Dynarmic::Backend::Arm64 { ' + scratch + ' }')
        source = source.replace('#include "dynarmic/common/spin_lock.h"', '#include "' + label + '.h"')
        source = source.replace('namespace Dynarmic', 'namespace ' + label)
        cpp = t / (label + '.cpp')
        cpp.write_text(source)
        files.append(str(cpp))
    subprocess.run([cxx, *driver, '-I'+str(t), *files, str(x / 'lock_bench.cpp'),
                    '-o', str(target)], check=True)
