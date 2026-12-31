# Huawei Mate 50 kernel build support

[简体中文](README.zh-CN.md) · [Source information](PROVENANCE.md) · [Licenses and attribution](NOTICE.md)

Build configuration and helper tools for the Huawei Mate 50 CET-AL00 (`cetus`, Qualcomm SM8475 / `taro`). The Huawei Linux 5.10.136 kernel source is supplied separately and described by [`source.json`](source.json).

## Build

Use a Linux environment with a case-sensitive filesystem and the packages required by the Huawei kernel build. Obtain the kernel and supplementary MAS sources identified by [`source.json`](source.json) and [`mas-source.json`](mas-source.json). From this repository, set the source inputs and choose separate output directories for each variant.

```bash
export SOURCE_ROOT=/path/to/Code_Opensource/kernel
export HUAWEI_MAS_ARCHIVE=/path/to/CET-AL00_HarmonyOS3.0.0_opensource.tar.gz

bash tools/build_kernel.sh "$SOURCE_ROOT" /path/to/cetus-kernel-plain 2 plain
bash tools/build_kernel.sh "$SOURCE_ROOT" /path/to/cetus-kernel-bakasu 2 bakasu
```

The script arguments are the Huawei kernel source root, output directory, parallel job count, and variant (`plain` or `bakasu`). The build support prepares the source tree and applies the device-specific changes described in this repository.

## Source layout

- `configs/cetus_defconfig` — kernel configuration for the device.
- `source.json` and `mas-source.json` — external source inputs.
- `bakasu.json` — BakaSU source selection for the optional variant.
- `tools/` — build and source preparation scripts.
- `certs/huawei-stock.pem` — factory public certificate used by the configuration.

The companion `android_device_huawei_cetus` device tree and `mate50-lineageos24-manifest` provide the Android integration.

## License

Kernel and third-party components retain their applicable upstream licenses. See [NOTICE.md](NOTICE.md) and [PROVENANCE.md](PROVENANCE.md) for attribution and source information.
