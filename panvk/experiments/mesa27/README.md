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

Apply the [layer output fix](layers.patch) to both trees. The preparation
script includes it. The first 6g attempt crashed in `nir_load_var` while
compiling a graphics copy shader before BotW reached the title screen.
Mesa change `5a82a05e2` clears the output location on the temporary created
for a shader output. The Android lowering pass still tried to find the
temporary by that location. The updated pass follows the copy into the
layer output and keeps the original declaration for G77 layered draws.
The loader reports 26.99.99 for both versions so the ZIP names include
the first eight characters of each library digest.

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
| BotW 6g | `8e0150dd651a7e5852e05db72493b5eeb0b31f1670b1b7308c8da0c9e68767e9` | `Mesa-PanVK-27-rp4-g77-6g-8e0150dd` |
| Mario Kart 5m | `d90cddb0ca0632c90870145c8e6869902b3f03b6602f20ae2e578bdd06e41212` | `Mesa-PanVK-27-rp4-g77-5m-d90cddb0` |

The unique package names keep Eden’s extraction cache separate. The tests
check the live driver version in the game log. The system driver and
the global RP4 driver selection stay unchanged.

## Results on the Retroid

[The comparison](../../../RESULTS.md#nightly-comparison-and-release-decision-2026-12-13)
uses both the release and nightly Eden. The release with the new 5m
driver triggered the temperature guard loading the existing 9,034
Mario Kart pipelines. Both races with a separate, smaller cache worked.
Keep the original cache and driver together for normal play.
