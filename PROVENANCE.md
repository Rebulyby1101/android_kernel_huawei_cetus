# Source provenance / 源码来源

[English README](README.md) · [中文说明](README.zh-CN.md) · [Licenses / 许可](NOTICE.md)

## Huawei releases / Huawei 发布包

Both archives were checked locally against the following size and SHA-256 values on 2026-12-18. Extract the complete kernel release with its notices and toolchain on a case-sensitive Linux filesystem.

两份归档已于 2026-12-18 在本地核对以下大小及 SHA-256。完整内核发布包需要连同许可声明、工具链解压到区分大小写的 Linux 文件系统。

| Input / 输入 | Size / 字节 | SHA-256 |
| --- | --- | --- |
| [CET-AL00_HarmonyOS4.0.0_opensource.tar.gz](https://download-c1.huawei.com/download/downloadCenter?downloadId=45F01E9426DAAE3C0BE371C13C4197EE&version=715E62DF873BD783D247BCAA3E9411BD&siteCode=worldwide) | 1,427,309,957 | `ba021f998b3f80f4d3aa993626ba14028a8a150ca91d5b06eda155b2e7c0bb02` |
| [CET-AL00_HarmonyOS3.0.0_opensource.tar.gz](https://download-c1.huawei.com/download/downloadCenter?downloadId=2AB19665D6CE908014AB4EDDE0C7DBE7&version=A5A32721B07F79FBE5CD4EFF11B85ACB&siteCode=worldwide) | 1,401,511,158 | `276e4fcbe9ac7fb85641d0c4fc070420405389f8804c2259aff7d56dc7103bcf` |

The base kernel is `Code_Opensource/kernel/common`, Linux 5.10.136. Its pinned toolchain is `prebuilts-master/clang/host/linux-x86/clang-r416183b`, Clang 12.0.5. The supplementary MAS archive supplies Linux 5.10.81 C translation units while the base release supplies the target headers and interfaces. Exact coordinates are in [source.json](source.json) and [mas-source.json](mas-source.json).

基线内核路径为 `Code_Opensource/kernel/common`，版本 Linux 5.10.136。固定工具链为 `prebuilts-master/clang/host/linux-x86/clang-r416183b`，版本 Clang 12.0.5。MAS 补充归档提供 Linux 5.10.81 的 C 编译单元，目标头文件与接口沿用基线发布包。精确参数见 [source.json](source.json) 和 [mas-source.json](mas-source.json)。

## MAS source files / MAS 源文件

| Path / 路径 | Original bytes / 原始字节 | Original SHA-256 / 原始摘要 |
| --- | --- | --- |
| `block/mas_blk_dump.c` | 17,894 | `47114b468126148df43891c91327e8d2cbf3427b16fd98ad7b10032495bad2af` |
| `block/mas_bkops_core.c` | 15,887 | `8eb693ecd8b89d739e251f79caea01005248ab45c15a005f53f20015428954d0` |
| `block/mas_blk_busy_idle_notify.c` | 23,374 | `c6afd27d9546a3f6747c6a26ab1fb1846182c7e4bbf36e91e18ff652f1b2698e` |
| `block/mas_blk_flush.c` | 11,749 | `f06e33a518550d6ab980af7f306dae23a039d3b3654c86fba2df7575bdcd4b54` |
| `block/mas_blk_iosched_ufs_mq.c` | 87,565 | `e073dc1d885d66bfeddbff9b1a56cabf06633ed95a5ab6d822d1399ef4bc55e2` |
| `block/mas_blk_latency.c` | 14,532 | `534685e57a0318edebf4e01d9027f3f354828e41086d8fe0368f462e6a53c00d` |
| `block/mas_blk_core.c` | 22,053 | `2ae86dddc9f3730c24222b106b4c23a200fceee10d129a5934ae4290c0c0acf4` |
| `block/mas_bkops_sysfs.c` | 13,361 | `54c8fa1e7cbbdf5bce3c59436a6b5a5557ff826f4080b9014b09e37897408715` |
| `block/mas_blk_mq_tag.c` | 11,468 | `a6331a15ad599340b36363974c9fb0a282d7d79d77e946278942570e1eaf295a` |
| `drivers/scsi/ufs/mas_ufs.c` | 15,668 | `7c08bf6dabe1ea4d6436cda187617d71294f666897296b5158b2c48925477cbd` |

The first nine files retain Huawei GPLv2 copyright notices. `drivers/scsi/ufs/mas_ufs.c` comes from the same published kernel archive and has no separate notice at its start. Preparation changes two include names in that file, `ufs-vendor-cmd.h` to `ufs_vendor_cmd.h` and `ufs-vendor-extern.h` to `ufs_vendor_extern.h`. Its resulting SHA-256 is `5d5d19283e09adcd047ffd327ff7cd6fbe02fd06452b01ec0de33223a85976fc`. The script selects these C units in place of their generated assembly counterparts.

前九个文件保留 Huawei GPLv2 版权声明。`drivers/scsi/ufs/mas_ufs.c` 来自同一内核发布包，开头没有单独声明。准备流程将其中 `ufs-vendor-cmd.h` 改为 `ufs_vendor_cmd.h`，将 `ufs-vendor-extern.h` 改为 `ufs_vendor_extern.h`。修改后 SHA-256 为 `5d5d19283e09adcd047ffd327ff7cd6fbe02fd06452b01ec0de33223a85976fc`。脚本选择这些 C 编译单元替代对应生成汇编。

## Device compatibility changes / 设备兼容修改

Codex maintains the changes implemented by [prepare_kernel_sources.py](tools/prepare_kernel_sources.py). Exact replacements and hashes are also retained in [stock-layout.json](stock-layout.json).

Codex 维护 [prepare_kernel_sources.py](tools/prepare_kernel_sources.py) 中的兼容修改，精确替换内容及哈希同时保存在 [stock-layout.json](stock-layout.json)。

| Source / 源码 | Change / 修改 |
| --- | --- |
| `include/linux/perf_event.h` | Restore `perf_event.group_generation` from captured stock headers / 恢复原厂头文件中的 `perf_event.group_generation` |
| `drivers/scsi/ufs/mas-ufs-bkops.S` | Guard eleven shadow-stack push/pop pairs with `CONFIG_SHADOW_CALL_STACK` / 为十一组影子栈压栈与出栈添加配置条件 |
| `drivers/huawei_platform/usb/pd/hw_pd.c` | Handle the stock GLINK event with null callback data before charger-type dereference / 在解引用充电类型前处理原厂 GLINK 空数据事件 |

The stock header capture was recorded on 2026-12-11 from `/sys/kernel/kheaders.tar.xz`, 3,630,736 bytes, SHA-256 `8f4b447f0c23cd939cf7d5d0699a17aecd853244f7b6cfcddb42185d68ef90dd`. The recorded initial ABI probe matched 138 of 138 sampled exports with `module_layout` CRC `0xc97c2a37`. Complete module compatibility and boot results are recorded with each new build.

原厂头文件于 2026-12-11 从 `/sys/kernel/kheaders.tar.xz` 采集，大小为 3,630,736 字节，SHA-256 为 `8f4b447f0c23cd939cf7d5d0699a17aecd853244f7b6cfcddb42185d68ef90dd`。早期 ABI 探测记录为 138 个抽样导出全部匹配，`module_layout` CRC 为 `0xc97c2a37`。完整模块兼容与开机结果随每次新构建记录。

## BakaSU revision / BakaSU 修订

The integration pins [Baka-SU/BakaSU](https://github.com/Baka-SU/BakaSU) commit [`963810b7a14406599ced98b8d64107921b01a951`](https://github.com/Baka-SU/BakaSU/tree/963810b7a14406599ced98b8d64107921b01a951). The requested name `ksu` is retained in metadata. On 2026-12-18 the upstream API returned HTTP 404 for that branch, and `main` resolved to the pinned commit.

集成固定 [Baka-SU/BakaSU](https://github.com/Baka-SU/BakaSU) 提交 [`963810b7a14406599ced98b8d64107921b01a951`](https://github.com/Baka-SU/BakaSU/tree/963810b7a14406599ced98b8d64107921b01a951)。元数据保留用户要求的名称 `ksu`。2026-12-18 上游 API 对该分支返回 HTTP 404，`main` 指向固定提交。

The [upstream license section](https://github.com/Baka-SU/BakaSU/blob/963810b7a14406599ced98b8d64107921b01a951/docs/README.md#license) declares GPL-2.0-only for `kernel/`, GPL-3.0-or-later for other code, and separate terms for designated artwork. `kernel/include/uapi` is a symlink to `../../uapi`. A primary-source metadata check on December 25, 2026 confirmed that its six shared headers, `app_profile.h`, `feature.h`, `ksu.h`, `selinux.h`, `sulog.h` and `supercall.h`, contain zero individual SPDX, copyright or license declarations. Public source bytes matched the pinned Git objects.

Ancestor commit [003ef46728484f227c6105121bf28dc2ff4d5bd2](https://github.com/Baka-SU/BakaSU/commit/003ef46728484f227c6105121bf28dc2ff4d5bd2) introduces the symlink and four shared headers. Ancestor [5d17fb2c07a0584bb355f827c0c523e58dc10e5b](https://github.com/Baka-SU/BakaSU/commit/5d17fb2c07a0584bb355f827c0c523e58dc10e5b) adds `ksu.h` and `sulog.h`. At the pinned revision and both introducing ancestors, `uapi/` contains headers only and `docs/README.md` states the same kernel/general-code license split. The specific license scope of the shared target remains an upstream-clarification item.

[上游许可段落](https://github.com/Baka-SU/BakaSU/blob/963810b7a14406599ced98b8d64107921b01a951/docs/README.md#license)对 `kernel/` 声明 GPL-2.0-only，对其他代码声明 GPL-3.0-or-later，指定图形另有条款。`kernel/include/uapi` 是指向 `../../uapi` 的符号链接。2026-12-25 的主源许可元数据核对确认，六个共享头文件 `app_profile.h`、`feature.h`、`ksu.h`、`selinux.h`、`sulog.h`、`supercall.h` 均无逐文件 SPDX、版权或许可声明，公开源文件字节与固定 Git 对象一致。

祖先提交 [003ef46728484f227c6105121bf28dc2ff4d5bd2](https://github.com/Baka-SU/BakaSU/commit/003ef46728484f227c6105121bf28dc2ff4d5bd2) 引入该符号链接及四个共享头文件，祖先提交 [5d17fb2c07a0584bb355f827c0c523e58dc10e5b](https://github.com/Baka-SU/BakaSU/commit/5d17fb2c07a0584bb355f827c0c523e58dc10e5b) 新增 `ksu.h` 与 `sulog.h`。固定提交及上述两个引入祖先的 `uapi/` 均仅含头文件，`docs/README.md` 继续声明相同的内核目录/其余代码许可划分。共享目标的具体许可适用范围继续作为待上游明确事项记录。

## Stock public certificate / 原厂公开证书

The stock baseline release is `5.10.136-ga9c554378a4c-dirty`. Metadata records an X.509 certificate at Image offset 40,877,056, length 1,430 bytes. The DER bytes of [certs/huawei-stock.pem](certs/huawei-stock.pem) match SHA-256 `bde85a765b2343bd2eff3843361e7d7514875eaf615427be8bd2340e30efa003`.

原厂基线版本为 `5.10.136-ga9c554378a4c-dirty`。元数据记录 X.509 证书位于 Image 偏移 40,877,056，长度 1,430 字节。[certs/huawei-stock.pem](certs/huawei-stock.pem) 的 DER 内容 SHA-256 为 `bde85a765b2343bd2eff3843361e7d7514875eaf615427be8bd2340e30efa003`。

## Build input checks / 构建输入校验

The build script uses the base-archive digest as a staging identifier and trusts the supplied extracted source tree. MAS archive size, archive digest and selected file digests are checked by the preparation helper. The BakaSU Git path checks out the fixed commit. The optional archive path records its actual digest and checks layout, while archive-to-commit content verification depends on the acquisition record.

构建脚本使用基线归档摘要标记暂存目录，并使用调用方提供的解压源码。准备工具检查 MAS 归档大小、归档摘要和选定文件摘要。BakaSU 的 Git 路径检出固定提交，可选归档路径记录实际摘要并检查目录结构，归档与提交的内容对应关系依赖获取记录。

## Related projects / 相关项目

- [LineageOS SM8450 kernel](https://github.com/LineageOS/android_kernel_xiaomi_sm8450) and [Sony SM8450 kernel](https://github.com/LineageOS/android_kernel_sony_sm8450), repository and documentation references / 仓库及文档参考
- [KernelSU](https://github.com/tiann/KernelSU) and [SukiSU-Ultra](https://github.com/SukiSU-Ultra/SukiSU-Ultra), BakaSU upstream lineage / BakaSU 上游项目
- [KernelSU on Huawei](https://github.com/xixiaobei-bei/KernelSU_on_Huawei), [Huawei PTO kernels](https://github.com/huawei-csl/pto-kernels) and [Huawei VTR KernelSU](https://github.com/Coconutat/android_kernel_huawei_vtr_emui9_KernelSU), integration research / 集成研究资料
