# Huawei Mate 50 CET-AL00 kernel build support

This repository provides reproducible build metadata and scripts for the Huawei Mate 50 CET-AL00 (`cetus`) kernel, based on Huawei's Linux 5.10.136 source release for the Qualcomm `taro` platform.

## Status

Kernel bring-up is experimental. The build can produce separate plain and BakaSU-enabled kernel artifacts. Compilation does not establish that a kernel boots or works with the factory vendor modules. Keep device testing separate and record the tested image and boot path.

## Source and layout

The full kernel source is fetched from the Huawei source archive identified in `source.json` and verified against its SHA-256 before staging. The archive is not committed to this repository. The build scripts use the matching `Code_Opensource/kernel` tree from that release and stage modifications in the output directory, leaving the downloaded source tree untouched.

The BakaSU source revision and base-source hash are pinned in `bakasu.json`. The build report records kernel source metadata, BakaSU revision when enabled, and hashes for generated artifacts. MAS source substitutions and the device-specific ABI adjustments are described in `mas-source.json` and `stock-layout.json`.

## Build

Run from a Linux environment with the Android-compatible host tools installed. The source root must be the extracted `Code_Opensource/kernel` directory, containing `common/`, `prebuilts-master/clang/`, and `build/abi/`.

```bash
# Kernel without KernelSU
bash tools/build_kernel.sh \
  "$HOME/mate50-work/huawei-source/Code_Opensource/kernel" \
  "$HOME/mate50-work/cetus-kernel-plain" 1 plain

# Kernel with BakaSU
bash tools/build_kernel.sh \
  "$HOME/mate50-work/huawei-source/Code_Opensource/kernel" \
  "$HOME/mate50-work/cetus-kernel-bakasu" 1 bakasu
```

Use distinct output directories for the two variants. The script stages verified source overlays, configures the selected variant, builds the image and modules, then writes artifacts and `build.json` under `OUT_DIR/dist/`. Generated images, modules, signing keys, source archives, and build outputs are excluded from Git.

## Reproducibility and safety

- `source.json` pins the Huawei release URL, archive size and SHA-256, kernel version, stock release string, and certificate metadata.
- `bakasu.json` pins the BakaSU commit and the Huawei source archive it targets.
- The private development signing key is generated inside the local build output and must not be committed.
- The public Huawei certificate in `certs/huawei-stock.pem` is retained for the kernel configuration.
- Building does not flash the device. Validate the boot image layout and use the device's known working recovery path for any separately authorized boot test.

## License

Kernel sources remain subject to Huawei's source-release license notices and the applicable upstream licenses. Build scripts in this repository are marked with their SPDX identifiers.
