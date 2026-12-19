# Huawei Mate 50 kernel build support

[简体中文](README.zh-CN.md) · [Source provenance](PROVENANCE.md) · [Licenses and attribution](NOTICE.md)

Kernel build configuration and tools maintained by Codex for Huawei Mate 50 CET-AL00 (`cetus`, Qualcomm SM8475 / `taro`). The Huawei Linux 5.10.136 source and its Clang 12.0.5 toolchain come from the archive pinned in [source.json](source.json).

## Build status

| Variant | Current state |
| --- | --- |
| `plain` | Built successfully, boot image packaged |
| `bakasu` | Built and packaged, pinned to `963810b7a14406599ced98b8d64107921b01a951` |
| Factory modules | All 431 modules passed vermagic, MODVERSIONS and symbol CRC checks for both builds |
| Device boot | Pending for both packaged images |

The companion [device tree](https://github.com/Lazyberry125/android_device_huawei_cetus) targets LineageOS 24 and OrangeFox R12.1. Device and system-image progress is recorded there.

## Source layout

| Path | Content |
| --- | --- |
| `source.json` | Huawei archive URL, SHA-256, toolchain and stock version |
| `mas-source.json` | Ten supplementary Huawei MAS C files and preparation hashes |
| `stock-layout.json` | Captured stock ABI layout and assembly adjustments |
| `bakasu.json` | BakaSU repository and fixed commit |
| `configs/cetus_defconfig` | Mate 50 kernel configuration |
| `certs/huawei-stock.pem` | Factory module-signing public certificate |
| `tools/` | Build, source preparation, ABI inspection and image helpers |

## Build

Use Linux or WSL with Bash, Python 3.11+, Git, OpenSSL, GNU Make, binutils, `bc`, `bison`, `flex`, `libelf-dev` and `libssl-dev`. Extract the verified Huawei archive so that `SOURCE_ROOT` contains `common/`, `build/abi/` and the toolchain directory recorded in `source.json`. Keep the extraction on a case-sensitive filesystem.

Run from this repository with separate output directories.

```bash
export SOURCE_ROOT="$HOME/mate50-work/huawei-source/Code_Opensource/kernel"
export HUAWEI_MAS_ARCHIVE="$HOME/downloads/CET-AL00_HarmonyOS3.0.0_opensource.tar.gz"

bash tools/build_kernel.sh "$SOURCE_ROOT" "$HOME/mate50-work/cetus-kernel-plain" 1 plain
bash tools/build_kernel.sh "$SOURCE_ROOT" "$HOME/mate50-work/cetus-kernel-bakasu" 1 bakasu
```

The script copies `common/` into each output tree, applies the recorded MAS, stock-layout and GLINK changes, and builds the selected variant. It creates a local development signing key under the output directory. Preserve that private key locally. The committed certificate contains the factory public key used to trust factory modules.

Successful builds produce `dist/Image`, `dist/Image.gz`, `dist/Module.symvers`, `dist/System.map`, `dist/kernel.config` and `dist/build.json`. Installed modules are placed under `modules/`. Device boot-image packing must preserve the Mate 50 stock partition layout.

## Reproducibility and licensing

Verify both Huawei archive hashes in [PROVENANCE.md](PROVENANCE.md) before extraction. The build accepts the extracted source tree supplied by the caller. MAS archive entries are verified against individual hashes, and the Git-based BakaSU path checks out the fixed commit. `HUAWEI_MAS_ARCHIVE` and `BAKASU_URL` can select local inputs. The optional `BAKASU_ARCHIVE` mode records the supplied archive digest, so keep its acquisition record with the build.

Linux and Huawei kernel files retain their GPLv2 and file-specific notices. BakaSU publishes GPL-2.0-only terms for its kernel directory and separate terms for other components. Project support files follow their SPDX identifiers and [NOTICE.md](NOTICE.md). Source archives, preparation changes and upstream references are documented in [PROVENANCE.md](PROVENANCE.md).
