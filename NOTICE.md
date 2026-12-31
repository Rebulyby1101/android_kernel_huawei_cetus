# Licenses and attribution / 许可与署名

## English

Codex maintains the Mate 50 build integration, configuration and original support files. Original project documentation and machine-readable build metadata use Apache License 2.0. Source files carrying an SPDX identifier use the license declared in that file. The full Apache text is in [LICENSE](LICENSE), and the GPLv2 text is in [LICENSE-GPL-2.0](LICENSE-GPL-2.0).

| Component | License and attribution |
| --- | --- |
| `tools/build_kernel.sh`, `tools/prepare_kernel_sources.py` | GPL-2.0-only, with original preparation changes maintained by Codex |
| `tools/avb_image.py`, `boot_image.py`, `check_module_abi.py`, `cpio_archive.py`, `elf_file.py` | Apache-2.0, as declared in each file |
| Huawei Linux 5.10.136 | GPL-2.0-only overall, with the Linux syscall exception and licenses recorded in individual files. Linux, Huawei and other contributors retain their notices |
| Ten supplementary MAS C files | Huawei HarmonyOS 3.0.0 kernel release. Original Huawei notices and the applicable kernel licenses are preserved during preparation |
| BakaSU `kernel/` | GPL-2.0-only according to the pinned upstream declaration. BakaSU, SukiSU and KernelSU contributors retain their notices |
| Other BakaSU components | GPL-3.0-or-later according to upstream, with separate terms for designated artwork |
| External Huawei build tools and compiler | Licenses supplied in the Huawei archive and corresponding toolchain components |
| External AOSP `avbtool.py` | Its own AOSP copyright and MIT-style permission notice, retained with the supplied tool |
| `certs/huawei-stock.pem` | Public factory certificate extracted from the stock kernel, with provenance recorded below |

BakaSU at the pinned revision links `kernel/include/uapi` to the top-level `uapi/` directory. Those shared headers have no individual license identifier. The upstream kernel-directory grant and the general grant are linked in [PROVENANCE.md](PROVENANCE.md), preserving the scope actually declared by upstream.

When distributing built kernel binaries, include the matching source, configuration, preparation changes and license notices. The Huawei release URLs, digests, changed source paths and BakaSU revision are recorded in [PROVENANCE.md](PROVENANCE.md). The factory certificate supplies public-key material. Development private keys are generated under local build outputs.

## 简体中文

Codex 维护 Mate 50 构建集成、配置及原创支持文件。原创项目文档和机器可读构建元数据采用 Apache License 2.0。带 SPDX 标记的源码适用其逐文件声明。Apache 全文见 [LICENSE](LICENSE)，GPLv2 全文见 [LICENSE-GPL-2.0](LICENSE-GPL-2.0)。

| 组件 | 许可与署名 |
| --- | --- |
| `tools/build_kernel.sh`、`tools/prepare_kernel_sources.py` | GPL-2.0-only，原创准备流程由 Codex 维护 |
| `tools/avb_image.py`、`boot_image.py`、`check_module_abi.py`、`cpio_archive.py`、`elf_file.py` | 以各文件声明的 Apache-2.0 为准 |
| Huawei Linux 5.10.136 | 整体适用 GPL-2.0-only，包含 Linux 系统调用例外及逐文件许可，保留 Linux、Huawei 和其他贡献者声明 |
| 十个 MAS 补充 C 文件 | 来自 Huawei HarmonyOS 3.0.0 内核发布包，准备流程保留原始 Huawei 声明和适用内核许可 |
| BakaSU `kernel/` | 上游固定修订声明 GPL-2.0-only，保留 BakaSU、SukiSU 与 KernelSU 贡献者声明 |
| BakaSU 其他组件 | 依上游声明适用 GPL-3.0-or-later，指定图形资源另有条款 |
| 外部 Huawei 构建工具与编译器 | 以 Huawei 归档和各工具链组件附带许可为准 |
| 外部 AOSP `avbtool.py` | 保留所用版本附带的 AOSP 版权及 MIT 风格许可 |
| `certs/huawei-stock.pem` | 从原厂内核提取的公开证书，来源记录见下文 |

BakaSU 固定修订中的 `kernel/include/uapi` 指向顶层 `uapi/`。共享头文件未包含独立许可标识。[PROVENANCE.md](PROVENANCE.md) 链接上游的内核目录声明与通用声明，保留上游实际声明的适用范围。

分发构建后的内核时，应同时提供匹配源码、配置、准备修改及许可声明。Huawei 发布地址、摘要、修改路径和 BakaSU 修订记录在 [PROVENANCE.md](PROVENANCE.md)。原厂证书包含公开密钥，开发私钥在本地构建输出内生成。

## Upstream notices / 上游声明

- [Linux v5.10 COPYING](https://github.com/torvalds/linux/blob/v5.10/COPYING)
- [Linux licensing rules](https://github.com/torvalds/linux/blob/v5.10/Documentation/process/license-rules.rst)
- [BakaSU license declaration](https://github.com/Baka-SU/BakaSU/blob/963810b7a14406599ced98b8d64107921b01a951/docs/README.md#license)
- [BakaSU kernel GPLv2](https://github.com/Baka-SU/BakaSU/blob/963810b7a14406599ced98b8d64107921b01a951/kernel/LICENSE)
- [BakaSU general GPLv3](https://github.com/Baka-SU/BakaSU/blob/963810b7a14406599ced98b8d64107921b01a951/LICENSE)
- [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)

## Cetus kernel fixes / 内核修正

`tools/patches/kernel/` contains GPL-2.0-only changes to the Huawei Linux 5.10.136 baseline in [source.json](source.json): `fs/hw_f2fs/recovery.c` and `security/selinux/ss/{policydb.h,services.c}`. Preserve Huawei, Linux and SELinux contributor notices. The two host test harnesses follow their Apache-2.0 headers. 两项内核修改按 GPL-2.0-only 提供，保留华为、Linux 与 SELinux 贡献者署名；主机测试脚本遵循各自的 Apache-2.0 文件头。
