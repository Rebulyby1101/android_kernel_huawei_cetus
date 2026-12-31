# 华为 Mate 50 内核构建支持

[English](README.md) · [源码信息](PROVENANCE.md) · [许可与归属](NOTICE.md)

本仓库为 Huawei Mate 50 CET-AL00（`cetus`，Qualcomm SM8475 / `taro`）提供内核构建配置和辅助工具。华为 Linux 5.10.136 内核源码需单独获取，来源信息见 [`source.json`](source.json)。

## 构建

请使用区分大小写的 Linux 文件系统，并安装华为内核构建所需依赖。按照 [`source.json`](source.json) 和 [`mas-source.json`](mas-source.json) 获取内核及补充 MAS 源码。在本仓库中设置源码输入，并为不同变体指定独立输出目录。

```bash
export SOURCE_ROOT=/path/to/Code_Opensource/kernel
export HUAWEI_MAS_ARCHIVE=/path/to/CET-AL00_HarmonyOS3.0.0_opensource.tar.gz

bash tools/build_kernel.sh "$SOURCE_ROOT" /path/to/cetus-kernel-plain 2 plain
bash tools/build_kernel.sh "$SOURCE_ROOT" /path/to/cetus-kernel-bakasu 2 bakasu
```

脚本参数依次为华为内核源码根目录、输出目录、并行任务数和变体（`plain` 或 `bakasu`）。构建支持会准备源码树并应用本仓库定义的设备专用修改。

## 源码结构

- `configs/cetus_defconfig`：设备内核配置。
- `source.json` 与 `mas-source.json`：外部源码输入说明。
- `bakasu.json`：可选 BakaSU 变体的源码选择。
- `tools/`：构建和源码准备脚本。
- `certs/huawei-stock.pem`：配置使用的原厂公钥证书。

配套的 `android_device_huawei_cetus` 设备树 与 `mate50-lineageos24-manifest` 提供 Android 集成配置。

## 许可

内核及第三方组件沿用各自适用的上游许可。归属与源码信息见 [NOTICE.md](NOTICE.md) 和 [PROVENANCE.md](PROVENANCE.md)。
