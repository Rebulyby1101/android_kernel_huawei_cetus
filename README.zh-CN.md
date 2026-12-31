# 华为 Mate 50 内核构建支持

[English](README.md) · [源码来源](PROVENANCE.md) · [许可与署名](NOTICE.md)

由 Codex 维护的 Huawei Mate 50 CET-AL00（`cetus`，Qualcomm SM8475 / `taro`）内核配置与工具。Huawei Linux 5.10.136 源码及 Clang 12.0.5 工具链来自 [source.json](source.json) 固定的官方归档。

## 构建状态

| 变体 | 当前状态 |
| --- | --- |
| `plain` | 编译成功，已封装 boot 镜像 |
| `bakasu` | 编译与封装完成，固定提交为 `963810b7a14406599ced98b8d64107921b01a951` |
| 原厂模块 | 两版均通过全部 431 个模块的 vermagic、MODVERSIONS 与符号 CRC 检查 |
| 实机启动 | 两版于 2026 年 12 月 20 日进入原厂 Android 12，镜像读回与运行配置哈希匹配 |
| 实际模块加载 | 两版各加载 398 个模块 |
| BakaSU 运行状态 | ADB root 已验证，管理器显示“工作中 / Built-in”，超级用户列表可读取 |
| LineageOS 24 | 完整系统构建及搭配两版内核的最终实机验收仍待完成 |

配套[设备树](https://github.com/Lazyberry125/android_device_huawei_cetus)面向 LineageOS 24 与 OrangeFox R12.1 community / Unofficial（社区非官方版），系统镜像及设备适配进度记录在该仓库中。仓库上传安排在 LineageOS 24 完整构建及两版内核的实机验收完成之后。

## 12 月 25 日策略导出版

下表两版镜像来自独立的完整源码树，均已通过原厂 Android 启动采样。本支持仓库现为两种构建应用 `tools/patches/kernel/` 下相同的两项修正，保留华为 F2FS 只读 quota 检查语义，并按规范化后的实际长度导出 SELinux 策略，不改变强制访问控制。两份补丁的 SHA-256 会写入 `dist/build.json`。尚未用更新后的支持仓库重新生成镜像，LineageOS 组合启动仍待测试。

| boot.img | SHA-256 |
| --- | --- |
| `plain` | `7da6f445fff4296b00513c1a0e6f0f0aeefba7688c376f29021545e22834be20` |
| `bakasu` | `0d198f338041903a7d565632e21c18f25c530fc71505cbe6baac111dcd9cf773` |

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `source.json` | Huawei 归档地址、SHA-256、工具链与原厂版本 |
| `mas-source.json` | 十个 Huawei MAS 补充 C 文件及准备前后哈希 |
| `stock-layout.json` | 原厂 ABI 布局采集与汇编调整 |
| `bakasu.json` | BakaSU 仓库与固定提交 |
| `configs/cetus_defconfig` | Mate 50 内核配置 |
| `certs/huawei-stock.pem` | 原厂模块签名公钥证书 |
| `tools/` | 构建、源码准备、ABI 检查及镜像辅助工具 |

## 编译

使用 Linux 或 WSL，准备 Bash、Python 3.11+、Git、OpenSSL、GNU Make、binutils、`bc`、`bison`、`flex`、`libelf-dev` 与 `libssl-dev`。校验 Huawei 归档后解压，使 `SOURCE_ROOT` 包含 `common/`、`build/abi/` 及 `source.json` 记录的工具链目录。源码需要放在区分大小写的文件系统中。

在本仓库目录执行，每个变体使用独立输出目录。

```bash
export SOURCE_ROOT="$HOME/mate50-work/huawei-source/Code_Opensource/kernel"
export HUAWEI_MAS_ARCHIVE="$HOME/downloads/CET-AL00_HarmonyOS3.0.0_opensource.tar.gz"

bash tools/build_kernel.sh "$SOURCE_ROOT" "$HOME/mate50-work/cetus-kernel-plain" 1 plain
bash tools/build_kernel.sh "$SOURCE_ROOT" "$HOME/mate50-work/cetus-kernel-bakasu" 1 bakasu
```

脚本会将 `common/` 复制到对应输出树，应用记录的 MAS、原厂布局和 GLINK 修复后编译指定变体。开发签名私钥在输出目录内生成，由本地保存。仓库中的证书包含用于信任原厂模块的公钥。

成功构建后生成 `dist/Image`、`dist/Image.gz`、`dist/Module.symvers`、`dist/System.map`、`dist/kernel.config` 和 `dist/build.json`，安装模块位于 `modules/`。封装开机镜像时需要保留 Mate 50 原厂分区布局。

## 复现与许可

解压前校验 [PROVENANCE.md](PROVENANCE.md) 中两份 Huawei 归档的哈希。构建使用调用方提供的解压源码，MAS 文件逐项校验哈希，Git 方式获取的 BakaSU 检出固定提交。`HUAWEI_MAS_ARCHIVE` 与 `BAKASU_URL` 可指定本地输入。可选的 `BAKASU_ARCHIVE` 模式会记录所用归档的摘要，使用时应保留获取来源记录。

Linux 与 Huawei 内核文件保留 GPLv2 及逐文件许可。BakaSU 对其内核目录声明 GPL-2.0-only，其他组件另有条款。本项目支持文件以各自 SPDX 标记及 [NOTICE.md](NOTICE.md) 为准。源码归档、准备流程及上游参考见 [PROVENANCE.md](PROVENANCE.md)。
