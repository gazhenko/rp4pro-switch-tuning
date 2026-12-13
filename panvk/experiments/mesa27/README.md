# Mesa main on the Retroid Pocket 4 Pro

The Android kbase fork remained at `cf70e02b918e1864cbcd746a7fefa57b96c673ce`.
It had no newer nightly branch. This experiment moves the RP4 driver to
[Mesa main at cad5ef555](https://gitlab.freedesktop.org/mesa/mesa/-/commit/cad5ef5553b83009f6e5c805011b653bd72a46db)
from December 13. Mesa labels the source 27.0.0-devel and reports Vulkan
driver version 26.99.99 for this development series.

## What changed

The common Mesa compiler, NIR, Vulkan runtime and utilities come from
main. The Android kbase integration, most PanVK device code, libpan
and the RP4 register allocator still use the Android fork where the
interfaces differ. This is a hybrid build. A stock Mesa driver cannot
replace the Android kernel interface on this device.

The [integration patch](mesa27.patch) adapts the G77 shader compiler,
GPU metadata, descriptor sorting, memory reports and optional X11
loader. It uses upstream subgroup lowering and the upstream first-generation
Valhall alpha-test fix. The 6g version keeps storage AFBC and 16 tiler
heaps. The [5m delta](mk5m.patch) comes from the older tuning at
`177a920`, with the staged compiler fixes and the new Mesa interfaces.
It removes the BotW overrides for the Grand Prix comparison.

## Reproducing the source

Start with a local Mesa Git repository that includes the pinned commit.
Separately prepare the [Android 6g tree](../../README.md#build)
through jm-v7-wip 0175 and apply patches 0003, 0004 and 0005 as
described there. The same input produces both test trees.

```sh
python3 prepare.py /path/to/mesa-git /path/to/6g-source 6g /path/to/new-botw-tree
python3 prepare.py /path/to/mesa-git /path/to/6g-source 5m /path/to/new-mk-tree
```

The script uses a temporary Git index, verifies all 207 input files in
[the manifest](files.txt), omits [four incompatible files](deletions.txt)
and checks the final Git tree hash before writing a new output directory.
It writes Git objects to the local Mesa repository and leaves its
checkout, index and branches intact. Both outputs were verified against
the corresponding build sources, including the 5m differences.

## Android builds

Use the Android fork’s cross file and dependency setup with NDK r28c,
API 29, LLVM 18 and Mesa’s C backend for Panfrost. Build matching
`mesa_clc`, `vtn_bindgen2` and `panfrost_compile` host tools for each
source tree with `-Dpanfrost-rust=false`. Keep the tools on PATH for
the Android build. The two changed compiler configurations use separate
host tool builds. These were the cross build flags.

```sh
export MESA_GIT_SHA1_OVERRIDE=""
meson setup "$OUT" "$SOURCE" --cross-file "$CROSS" \
  -Dbuildtype=release -Dpanfrost-rust=false -Dplatforms=android,x11 \
  -Dandroid-stub=true -Dandroid-strict=false -Dgallium-drivers= \
  -Dvulkan-drivers=panfrost -Dpanfrost-kmds=kbase -Dmesa-clc=system \
  -Dprecomp-compiler=system -Dxlib-lease=disabled -Degl=disabled \
  -Dgles1=disabled -Dgles2=disabled -Dopengl=false -Dglx=disabled \
  -Dgbm=disabled -Dlibunwind=disabled -Dzstd=disabled \
  -Dcpp_link_args=-static-libstdc++
ninja -C "$OUT" src/panfrost/vulkan/libvulkan_panfrost.so
```

| Profile | Library SHA-256 | Temporary package name |
|---|---|---|
| BotW 6g | `3171ea2b540f3ab94ecfc6e691076d2374cc6edce7caa43a67f50ce2a3a4eb6d` | `Mesa-PanVK-27-rp4-g77-6g-3171ea2b` |
| Mario Kart 5m | `ace62a31d366df9998f9c191fe11aa6f3579c9d8ce6d26e5fed75facee03eebb` | `Mesa-PanVK-27-rp4-g77-5m-ace62a31` |

The unique package names keep Eden’s extraction cache separate. The tests
check the live driver version in the game log. The system driver and
the global RP4 driver selection stay unchanged.
