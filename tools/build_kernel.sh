#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 4 ]; then
    printf 'Usage: bash tools/build_kernel.sh SOURCE_ROOT [OUT_DIR] [JOBS] [plain|bakasu]\n' >&2
    exit 2
fi

repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
source_root=$(realpath "$1")
jobs=${3:-$(nproc)}
variant=${4:-$(cat "$repo_dir/default-variant.txt")}

case "$variant" in
    plain|bakasu) ;;
    *)
        printf 'Unknown kernel variant: %s\n' "$variant" >&2
        exit 2
        ;;
esac

out_dir=$(realpath -m "${2:-$HOME/mate50-work/cetus-kernel-$variant}")
build_dir="$out_dir/build"
source_info="$repo_dir/source.json"
base_kernel_dir="$source_root/common"
overlay_root="$out_dir/source"
kernel_dir="$overlay_root/common"
base_source_sha256=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$source_info")
stage_marker="$kernel_dir/.cetus-huawei-source"
stage_fingerprint="$base_source_sha256 $variant"

case "$out_dir/" in
    "$source_root/"*)
        printf 'Kernel output must be outside the original kernel source tree.\n' >&2
        exit 2
        ;;
esac

[ -f "$base_kernel_dir/Makefile" ]
[ -f "$base_kernel_dir/drivers/Makefile" ]
[ -f "$base_kernel_dir/drivers/Kconfig" ]
[ -x "$base_kernel_dir/scripts/config" ]
mkdir -p "$out_dir"
exec 9>"$out_dir/.build.lock"
flock 9

if [ -f "$stage_marker" ]; then
    if [ "$(cat "$stage_marker")" != "$stage_fingerprint" ]; then
        printf 'The staged kernel source belongs to a different Huawei release or kernel variant.\n' >&2
        exit 1
    fi
elif [ -f "$overlay_root/.cetus-huawei-source" ]; then
    if [ "$(cat "$overlay_root/.cetus-huawei-source")" != "$stage_fingerprint" ]; then
        printf 'The staged kernel source belongs to a different Huawei release or kernel variant.\n' >&2
        exit 1
    fi
    cp "$overlay_root/.cetus-huawei-source" "$stage_marker"
elif [ "$variant" = bakasu ] && [ -f "$overlay_root/.cetus-bakasu-source" ]; then
    # Adopt the marker written by earlier BakaSU builds of this same release.
    read -r previous_base previous_bakasu < "$overlay_root/.cetus-bakasu-source"
    if [ "$previous_base" != "$base_source_sha256" ]; then
        printf 'The previous BakaSU source uses a different Huawei release.\n' >&2
        exit 1
    fi
    printf '%s\n' "$stage_fingerprint" > "$stage_marker"
else
    if [ -e "$kernel_dir" ]; then
        printf 'Unrecognized staged kernel source at %s.\n' "$kernel_dir" >&2
        exit 1
    fi
    mkdir -p "$overlay_root"
    staging_dir=$(mktemp -d "$overlay_root/.common-stage.XXXXXX")
    trap 'rm -rf -- "$staging_dir"' EXIT
    cp -a --reflink=auto "$base_kernel_dir" "$staging_dir/common"
    printf '%s\n' "$stage_fingerprint" > "$staging_dir/common/.cetus-huawei-source"
    mv "$staging_dir/common" "$kernel_dir"
    rmdir "$staging_dir"
    trap - EXIT
fi
mas_args=(--kernel-dir "$kernel_dir")
if [ -n "${HUAWEI_MAS_ARCHIVE:-}" ]; then
    mas_args+=(--archive "$HUAWEI_MAS_ARCHIVE")
fi
python3 "$repo_dir/tools/prepare_kernel_sources.py" "${mas_args[@]}"

# The staged kernel may live below a different Git checkout. Without a
# discovery ceiling, git apply can silently skip every patch path there.
f2fs_patch="$repo_dir/tools/patches/kernel/hw-f2fs-check-only-readonly-quota.patch"
f2fs_patch_sha256=$(sha256sum "$f2fs_patch" | awk '{print $1}')
policy_export_patch="$repo_dir/tools/patches/kernel/selinux-policy-export-size.patch"
policy_export_patch_sha256=$(sha256sum "$policy_export_patch" | awk '{print $1}')
apply_kernel_fixes() (
    unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
    export GIT_CEILING_DIRECTORIES="$overlay_root"
    if git -C "$kernel_dir" apply --check "$f2fs_patch" >/dev/null 2>&1; then
        git -C "$kernel_dir" apply "$f2fs_patch"
    elif ! git -C "$kernel_dir" apply --check --reverse "$f2fs_patch" >/dev/null 2>&1; then
        printf 'Huawei F2FS sources do not match the readonly quota patch or its applied state\n' >&2
        exit 1
    fi
    if [ "$(sha256sum "$f2fs_patch" | awk '{print $1}')" != "$f2fs_patch_sha256" ]; then
        printf 'Huawei F2FS patch changed while preparing the kernel sources\n' >&2
        exit 1
    fi

    if git -C "$kernel_dir" apply --check "$policy_export_patch" >/dev/null 2>&1; then
        git -C "$kernel_dir" apply "$policy_export_patch"
    elif ! git -C "$kernel_dir" apply --check --reverse "$policy_export_patch" >/dev/null 2>&1; then
        printf 'Huawei SELinux sources do not match the policy export patch or its applied state\n' >&2
        exit 1
    fi
    for applied in "$f2fs_patch" "$policy_export_patch"; do
        if ! git -C "$kernel_dir" apply --check --reverse "$applied" >/dev/null 2>&1 ||
           git -C "$kernel_dir" apply --check "$applied" >/dev/null 2>&1; then
            printf 'Cannot confirm patched Huawei sources for %s\n' "$applied" >&2
            exit 1
        fi
    done
    if [ "$(sha256sum "$policy_export_patch" | awk '{print $1}')" != "$policy_export_patch_sha256" ]; then
        printf 'Huawei SELinux patch changed while preparing the kernel sources\n' >&2
        exit 1
    fi
)
apply_kernel_fixes

if [ "$variant" = bakasu ]; then
    bakasu_info="$repo_dir/bakasu.json"
    readarray -t bakasu_metadata < <(python3 - "$bakasu_info" <<'PY'
import json
import sys
from pathlib import Path
metadata = json.loads(Path(sys.argv[1]).read_text())
print(metadata['repository'])
print(metadata['resolved_ref'])
print(metadata['commit'])
print(metadata['base_source_sha256'])
PY
    )
    bakasu_url=${BAKASU_URL:-${bakasu_metadata[0]}}
    bakasu_ref=${bakasu_metadata[1]}
    bakasu_commit=${bakasu_metadata[2]}
    if [ "$base_source_sha256" != "${bakasu_metadata[3]}" ]; then
        printf 'BakaSU metadata targets a different Huawei source archive.\n' >&2
        exit 1
    fi
    bakasu_root="$overlay_root/KernelSU"
    bakasu_source_kind=git
    bakasu_archive="${BAKASU_ARCHIVE:-}"
    if [ -z "$bakasu_archive" ]; then
        for candidate in \
            "$repo_dir/out/_cache/BakaSU-$bakasu_commit.ghproxy.tar.gz" \
            "$repo_dir/out/_cache/BakaSU-$bakasu_commit.full.tar.gz" \
            "$repo_dir/out/_cache/BakaSU-$bakasu_commit.tar.gz"; do
            if [ -f "$candidate" ]; then
                bakasu_archive="$candidate"
                break
            fi
        done
    fi

    if [ -n "$bakasu_archive" ]; then
        if [ ! -f "$bakasu_archive" ]; then
            printf 'BakaSU archive does not exist: %s\n' "$bakasu_archive" >&2
            exit 1
        fi
        archive_marker="$bakasu_root/.cetus-bakasu-archive"
        archive_sha256=$(sha256sum "$bakasu_archive" | awk '{print $1}')
        archive_fingerprint="$bakasu_commit $archive_sha256"
        if [ -f "$archive_marker" ]; then
            if [ "$(cat "$archive_marker")" != "$archive_fingerprint" ]; then
                printf 'The staged BakaSU archive does not match the pinned commit or archive. Choose a fresh OUT_DIR.\n' >&2
                exit 1
            fi
        else
            if [ -e "$bakasu_root" ]; then
                printf 'Incomplete BakaSU source stage at %s. Choose a fresh OUT_DIR.\n' "$bakasu_root" >&2
                exit 1
            fi
            extract_dir="$overlay_root/.bakasu-extract"
            rm -rf "$extract_dir"
            mkdir -p "$extract_dir"
            tar -xzf "$bakasu_archive" -C "$extract_dir"
            archive_top=$(find "$extract_dir" -mindepth 1 -maxdepth 1 -type d -print -quit)
            if [ -z "$archive_top" ] || [ ! -f "$archive_top/kernel/Kconfig" ]; then
                printf 'The BakaSU archive has an unexpected layout: %s\n' "$bakasu_archive" >&2
                exit 1
            fi
            mv "$archive_top" "$bakasu_root"
            rmdir "$extract_dir"
            printf '%s\n' "$archive_fingerprint" > "$archive_marker"
        fi
        bakasu_source_kind=archive
    elif [ ! -d "$bakasu_root/.git" ]; then
        if [ -e "$bakasu_root" ]; then
            printf 'Incomplete BakaSU checkout at %s. Repair it or choose a fresh OUT_DIR.\n' "$bakasu_root" >&2
            exit 1
        fi
        git clone --single-branch --branch "$bakasu_ref" "$bakasu_url" "$bakasu_root"
    fi

    if [ "$bakasu_source_kind" = git ]; then
        if [ -n "$(git -C "$bakasu_root" status --porcelain)" ]; then
            printf 'The staged BakaSU checkout has local changes. Choose a fresh OUT_DIR.\n' >&2
            exit 1
        fi
        git -C "$bakasu_root" checkout --detach "$bakasu_commit"
        bakasu_status=$(git -C "$bakasu_root" status --porcelain)
        if [ -n "$bakasu_status" ]; then
            printf 'BakaSU checkout verification failed after selecting commit %s. Inspect %s before building.\n' "$bakasu_commit" "$bakasu_root" >&2
            printf '%s\n' "$bakasu_status" >&2
            exit 1
        fi
    fi

    kernel_dir="$overlay_root/common"
    bakasu_link="$kernel_dir/drivers/kernelsu"
    bakasu_kernel="$bakasu_root/kernel"
    if [ -L "$bakasu_link" ]; then
        if [ "$(realpath "$bakasu_link")" != "$(realpath "$bakasu_kernel")" ]; then
            printf 'Unexpected BakaSU kernel link at %s.\n' "$bakasu_link" >&2
            exit 1
        fi
    elif [ -e "$bakasu_link" ]; then
        printf 'Cannot install BakaSU over existing path %s.\n' "$bakasu_link" >&2
        exit 1
    else
        ln -s "$bakasu_kernel" "$bakasu_link"
    fi

    if ! grep -Fqx 'obj-$(CONFIG_KSU) += kernelsu/' "$kernel_dir/drivers/Makefile"; then
        printf '\nobj-$(CONFIG_KSU) += kernelsu/\n' >> "$kernel_dir/drivers/Makefile"
    fi
    if ! grep -Fqx 'source "drivers/kernelsu/Kconfig"' "$kernel_dir/drivers/Kconfig"; then
        printf '\nsource "drivers/kernelsu/Kconfig"\n' >> "$kernel_dir/drivers/Kconfig"
    fi
fi

clang_bin="$source_root/prebuilts-master/clang/host/linux-x86/clang-r416183b/bin"
[ -x "$clang_bin/clang" ]
mkdir -p "$build_dir/certs" "$out_dir/dist"
cp "$repo_dir/configs/cetus_defconfig" "$build_dir/.config"
cp "$repo_dir/certs/huawei-stock.pem" "$build_dir/certs/huawei-stock.pem"

if [ "$variant" = bakasu ]; then
    "$kernel_dir/scripts/config" --file "$build_dir/.config" \
        -e KSU -e KSU_TRACEPOINT_HOOK -d KSU_MANUAL_HOOK -d KSU_SUSFS
fi

# Use the symbol lists shipped with this exact Huawei release.
python3 - "$base_kernel_dir" "$source_root/build/abi/flatten_symbol_list" "$build_dir/abi_symbollist.raw" <<'PY'
from pathlib import Path
import subprocess
import sys
kernel, flatten, destination = map(Path, sys.argv[1:])
inputs = sorted(p for p in (kernel / 'android').glob('abi_gki_aarch64*')
                if p.is_file() and p.suffix != '.xml')
combined = b'\n'.join(p.read_bytes() for p in inputs)
result = subprocess.run([sys.executable, str(flatten)], input=combined,
                        capture_output=True, check=True)
if not result.stdout.strip():
    raise SystemExit('Huawei KMI symbol list is empty')
destination.write_bytes(result.stdout)
PY
# The stock certificate keeps signed factory modules in the trusted keyring.
# The development private key stays inside the local build output directory.
if [ ! -s "$build_dir/certs/cetus-signing.pem" ]; then
    openssl req -new -nodes -utf8 -sha512 -days 36500 -batch -x509 \
        -newkey rsa:4096 -subj '/O=Mate50 Port/CN=Cetus Development Kernel/' \
        -keyout "$build_dir/certs/cetus-signing.pem" \
        -out "$build_dir/certs/cetus-signing.pem" > "$out_dir/key-generation.log" 2>&1
    chmod 600 "$build_dir/certs/cetus-signing.pem"
fi
"$kernel_dir/scripts/config" --file "$build_dir/.config" \
    --set-str UNUSED_KSYMS_WHITELIST "$build_dir/abi_symbollist.raw" \
    --set-str MODULE_SIG_KEY "$build_dir/certs/cetus-signing.pem" \
    --set-str SYSTEM_TRUSTED_KEYS "$build_dir/certs/huawei-stock.pem"

export PATH="$clang_bin:$source_root/prebuilts/gas/linux-x86:$PATH"
export TARGET_BOARD_PLATFORM=taro
export KBUILD_BUILD_USER=${KBUILD_BUILD_USER:-mate50}
export KBUILD_BUILD_HOST=${KBUILD_BUILD_HOST:-cetus}
export KCFLAGS="${KCFLAGS:-} -D__ANDROID_COMMON_KERNEL__"
power_event_header="$kernel_dir/include/chipset_common/hwpower/common_module/power_event_ne.h"
power_event_hash_file="$build_dir/.cetus-power-event-ne.sha256"
power_event_hash=$(sha256sum "$power_event_header" | awk '{print $1}')
if [ ! -s "$power_event_hash_file" ] || [ "$(cat "$power_event_hash_file")" != "$power_event_hash" ]; then
    # Huawei source archives can preserve old header timestamps across revisions.
    # Refresh dependent objects when the notifier event ABI changes.
    touch "$power_event_header"
fi
make_args=(-C "$kernel_dir" O="$build_dir" ARCH=arm64 LLVM=1 LLVM_IAS=1
           CROSS_COMPILE=aarch64-linux-gnu- CROSS_COMPILE_COMPAT=arm-linux-gnueabi-
           HOSTCC=gcc HOSTCXX=g++)
make "${make_args[@]}" olddefconfig > "$build_dir/configure.log" 2>&1

if [ "$variant" = bakasu ]; then
    for setting in KSU KSU_TRACEPOINT_HOOK KALLSYMS_ALL KRETPROBES HAVE_SYSCALL_TRACEPOINTS; do
        if ! grep -Fqx "CONFIG_${setting}=y" "$build_dir/.config"; then
            printf 'Required BakaSU kernel setting CONFIG_%s=y is disabled. See %s/configure.log\n' \
                "$setting" "$build_dir" >&2
            exit 1
        fi
    done
elif grep -q '^CONFIG_KSU=y$' "$build_dir/.config"; then
    printf 'The plain kernel configuration unexpectedly enables KSU.\n' >&2
    exit 1
fi

printf 'Building Cetus %s kernel. Log is %s/build.log\n' "$variant" "$build_dir"
if ! make "${make_args[@]}" -j"$jobs" Image modules > "$build_dir/build.log" 2>&1; then
    tail -60 "$build_dir/build.log" >&2
    exit 1
fi
make "${make_args[@]}" modules_install INSTALL_MOD_PATH="$out_dir/modules" \
    INSTALL_MOD_STRIP=1 > "$build_dir/modules-install.log" 2>&1
printf '%s\n' "$power_event_hash" > "$power_event_hash_file"
cp "$build_dir/arch/arm64/boot/Image" "$out_dir/dist/Image"
gzip -n -c "$out_dir/dist/Image" > "$out_dir/dist/Image.gz"
cp "$build_dir/Module.symvers" "$build_dir/System.map" "$out_dir/dist/"
cp "$build_dir/.config" "$out_dir/dist/kernel.config"
python3 - "$out_dir" "$source_info" "$variant" "${bakasu_commit:-}" "${bakasu_ref:-}" "$build_dir" \
    "$f2fs_patch_sha256" "$policy_export_patch_sha256" <<'PY'
from pathlib import Path
import hashlib
import json
import sys
output = Path(sys.argv[1])
source = json.loads(Path(sys.argv[2]).read_text())
mas_source = json.loads(Path(sys.argv[2]).with_name("mas-source.json").read_text())
stock_layout = json.loads(Path(sys.argv[2]).with_name("stock-layout.json").read_text())
variant, bakasu_commit, bakasu_ref, build_dir, f2fs_patch_sha256, policy_export_patch_sha256 = sys.argv[3:]
build = Path(build_dir)
files = {}
for name in ('Image', 'Image.gz', 'Module.symvers', 'System.map', 'kernel.config'):
    path = output / 'dist' / name
    files[name] = {'size': path.stat().st_size,
                   'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
report = {'source': source, 'variant': variant, 'artifacts': files,
          'kernel_release': (build / 'include/config/kernel.release').read_text().strip(),
          'mas_source': mas_source, 'stock_layout': stock_layout,
          'stock_module_abi': 'requires check_module_abi.py and device boot verification',
          'patches': [{
              'path': 'tools/patches/kernel/hw-f2fs-check-only-readonly-quota.patch',
              'sha256': f2fs_patch_sha256,
              'target': 'fs/hw_f2fs/recovery.c',
          }, {
              'path': 'tools/patches/kernel/selinux-policy-export-size.patch',
              'sha256': policy_export_patch_sha256,
              'targets': ['security/selinux/ss/policydb.h', 'security/selinux/ss/services.c'],
          }]}
if variant == 'bakasu':
    bakasu = json.loads((Path(sys.argv[2]).with_name('bakasu.json')).read_text())
    report['bakasu'] = {**bakasu, 'resolved_ref': bakasu_ref, 'commit': bakasu_commit}
(output / 'dist/build.json').write_text(json.dumps(report, indent=2) + '\n')
PY
printf 'Kernel artifacts are in %s/dist\n' "$out_dir"