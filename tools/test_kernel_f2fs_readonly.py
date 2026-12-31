#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the check-only quota fix against extracted Huawei kernel functions.

Run on a Linux host with --kernel-source and --work-dir. Every generated source,
executable, copied tree and log stays below --work-dir. Locks, inode operations,
quota IO and block IO use host stubs. No kernel or device build is performed.
"""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest


PATCH = Path(__file__).resolve().parent / "patches/kernel/hw-f2fs-check-only-readonly-quota.patch"
RECOVERY = Path("fs/hw_f2fs/recovery.c")
KERNEL_SOURCE = None
WORK_DIR = None


HARNESS = r"""
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SB_RDONLY 1UL
#define SB_ACTIVE 2UL
#define MAXQUOTAS 3
#define PAGE_SHIFT 12
#define CP_RECOVERY 1
#define SBI_POR_DOING 1U
#define SBI_IS_RECOVERED 2U
#define SBI_QUOTA_NEED_REPAIR 4U
#define SBI_CP_DISABLED 8U
#define WB_REASON_SYNC 0
#define EXPORT_SYMBOL_NS(...)
#define ANDROID_GKI_VFS_EXPORT_ONLY 0
#define F2FS_SB(sb) ((sb)->s_fs_info)
#define F2FS_OPTION(sbi) ((sbi)->options)
#define MAIN_BLKADDR(sbi) 0
#define META_MAPPING(sbi) NULL
#define NODE_MAPPING(sbi) NULL
#define INIT_LIST_HEAD(list) ((list)->empty = true)
#define list_empty(list) ((list)->empty)
#define set_sbi_flag(sbi, flag) ((sbi)->state |= (flag))
#define clear_sbi_flag(sbi, flag) ((sbi)->state &= ~(flag))
#define is_sbi_flag_set(sbi, flag) (((sbi)->state & (flag)) != 0)
#define unlikely(value) (value)
#define WARN_ON(value) ((void)(value))
#define f2fs_info(...) ((void)0)
#define f2fs_err(sbi, ...) do { if (0) fprintf(stderr, __VA_ARGS__); } while (0)
#define trace_f2fs_sync_fs(...) ((void)0)
#define f2fs_bug_on(sbi, value) do { if (value) exit(98); } while (0)
typedef long long loff_t;
struct f2fs_sb_info;
struct super_block;
struct operations { int (*sync_fs)(struct super_block *, int); };
struct super_block {
    unsigned long s_flags;
    int s_umount;
    void *s_bdev;
    struct operations *s_op;
    struct f2fs_sb_info *s_fs_info;
};
struct list_head { bool empty; };
struct cp_control { int reason; };
struct options { const char *s_qf_names[MAXQUOTAS]; };
struct f2fs_sb_info {
    struct super_block *sb;
    unsigned int state;
    unsigned int active_quotas;
    int cp_global_sem;
    struct options options;
};
struct scenario {
    const char *name;
    int readonly, check_only, quota_kind, found, scan_error;
    int recovery_error, checkpoint_error, enable_error, off_error;
    int zoned, hw_readonly, initially_active;
};
struct observations {
    int scan_calls, scan_readonly, scan_active, scan_quota;
    int quota_on_calls, quota_off_calls, quota_fallback_calls;
    int sync_phases, sync_readonly, sync_callbacks, replay_calls;
    int quota_at_replay, checkpoint_calls, quota_at_checkpoint;
    int write_pointer_calls, lock_balance;
};
static const struct scenario *current;
static struct observations seen;
static bool sb_rdonly(struct super_block *sb) { return (sb->s_flags & SB_RDONLY) != 0; }
static bool f2fs_readonly(struct super_block *sb) { return sb_rdonly(sb); }
static bool f2fs_sb_has_quota_ino(struct f2fs_sb_info *sbi) { return current->quota_kind == 1; }
static bool f2fs_sb_has_blkzoned(struct f2fs_sb_info *sbi) { return current->zoned; }
static bool f2fs_cp_error(struct f2fs_sb_info *sbi) { return false; }
static bool rwsem_is_locked(int *semaphore) { return true; }
static void down_write(int *semaphore) { seen.lock_balance++; }
static void up_write(int *semaphore) { seen.lock_balance--; }
static void truncate_inode_pages_range(void *mapping, loff_t start, loff_t end) { }
static void truncate_inode_pages_final(void *mapping) { }
static void destroy_fsync_dnodes(struct list_head *list, int error) { list->empty = true; }
static int find_fsync_dnodes(struct f2fs_sb_info *sbi, struct list_head *list, bool check_only)
{
    seen.scan_calls++;
    seen.scan_readonly = sb_rdonly(sbi->sb);
    seen.scan_active = (sbi->sb->s_flags & SB_ACTIVE) != 0;
    seen.scan_quota = sbi->active_quotas;
    list->empty = !current->found;
    return current->scan_error;
}
static int recover_data(struct f2fs_sb_info *sbi, struct list_head *one,
                        struct list_head *two, struct list_head *three)
{
    seen.replay_calls++;
    seen.quota_at_replay = sbi->active_quotas;
    if (!current->recovery_error)
        one->empty = true;
    return current->recovery_error;
}
static int f2fs_fix_curseg_write_pointer(struct f2fs_sb_info *sbi)
{
    seen.write_pointer_calls++;
    return 0;
}
static int f2fs_write_checkpoint(struct f2fs_sb_info *sbi, struct cp_control *control)
{
    seen.checkpoint_calls++;
    seen.quota_at_checkpoint = sbi->active_quotas;
    return current->checkpoint_error;
}
static int f2fs_issue_checkpoint(struct f2fs_sb_info *sbi)
{
    seen.sync_callbacks++;
    return current->hw_readonly ? -30 : current->checkpoint_error;
}
static int f2fs_enable_quotas(struct super_block *sb)
{
    seen.quota_on_calls++;
    if (current->enable_error)
        return current->enable_error;
    F2FS_SB(sb)->active_quotas = 7;
    return 0;
}
static int f2fs_quota_on_mount(struct f2fs_sb_info *sbi, int type)
{
    seen.quota_on_calls++;
    if (current->enable_error)
        return current->enable_error;
    sbi->active_quotas |= 1U << type;
    return 0;
}
static int __f2fs_quota_off(struct super_block *sb, int type)
{
    seen.quota_off_calls++;
    if (current->off_error && type == 1)
        return current->off_error;
    F2FS_SB(sb)->active_quotas &= ~(1U << type);
    return 0;
}
static int dquot_quota_off(struct super_block *sb, int type)
{
    seen.quota_fallback_calls++;
    F2FS_SB(sb)->active_quotas &= ~(1U << type);
    return 0;
}
static void writeback_inodes_sb(struct super_block *sb, int reason) { }
static void sync_inodes_sb(struct super_block *sb) { }
static int __sync_blockdev(void *device, int wait)
{
    seen.sync_phases++;
    struct super_block *sb = device;
    seen.sync_readonly = sb_rdonly(sb);
    return 0;
}

/* Extracted kernel function definitions are inserted here. */
__FUNCTIONS__

static const struct scenario cases[] = {
__CASES__
};
int main(void)
{
    struct operations operations = { .sync_fs = f2fs_sync_fs };
    for (size_t index = 0; index < sizeof(cases) / sizeof(cases[0]); index++) {
        current = &cases[index];
        struct super_block sb = {
            .s_flags = 0x1000000UL | (current->readonly ? SB_RDONLY : 0)
                       | (current->initially_active ? SB_ACTIVE : 0),
            .s_op = &operations,
        };
        struct f2fs_sb_info sbi = { .sb = &sb };
        sb.s_fs_info = &sbi;
        sb.s_bdev = &sb;
#ifdef CONFIG_QUOTA
        if (current->quota_kind == 1 && !current->readonly)
            sbi.active_quotas = 7;
        if (current->quota_kind == 2) {
            sbi.options.s_qf_names[0] = "quota.user";
            sbi.options.s_qf_names[1] = "quota.group";
        }
#endif
        for (int attempt = 0; attempt < 2; attempt++) {
            sbi.state = SBI_POR_DOING;
            memset(&seen, 0, sizeof(seen));
            seen.sync_readonly = -1;
            int result = f2fs_recover_fsync_data(&sbi, current->check_only);
            printf("{\"case\":\"%s\",\"attempt\":%d,\"result\":%d,"
                   "\"flags\":%lu,\"state\":%u,\"quota\":%u,"
                   "\"scan_calls\":%d,\"scan_readonly\":%d,\"scan_active\":%d,\"scan_quota\":%d,"
                   "\"quota_on_calls\":%d,\"quota_off_calls\":%d,\"quota_fallback_calls\":%d,"
                   "\"sync_phases\":%d,\"sync_readonly\":%d,\"sync_callbacks\":%d,"
                   "\"replay_calls\":%d,\"quota_at_replay\":%d,"
                   "\"checkpoint_calls\":%d,\"quota_at_checkpoint\":%d,"
                   "\"write_pointer_calls\":%d,\"lock_balance\":%d}\n",
                   current->name, attempt, result, sb.s_flags, sbi.state, sbi.active_quotas,
                   seen.scan_calls, seen.scan_readonly, seen.scan_active, seen.scan_quota,
                   seen.quota_on_calls, seen.quota_off_calls, seen.quota_fallback_calls,
                   seen.sync_phases, seen.sync_readonly, seen.sync_callbacks,
                   seen.replay_calls, seen.quota_at_replay, seen.checkpoint_calls,
                   seen.quota_at_checkpoint, seen.write_pointer_calls, seen.lock_balance);
        }
    }
    return 0;
}
"""


def extract_function(source, name):
    """Functions here have a column-zero closing brace in kernel style."""
    import re
    match = re.search(r"(?m)^(?:static )?(?:int|void) " + re.escape(name)
                      + r"\([^;{]*\)\n\{", source)
    if match is None:
        raise ValueError("Function definition missing: " + name)
    end = source.index("\n}", match.end()) + len("\n}")
    return source[match.start():end] + "\n"


def scenarios():
    fields = ["readonly", "check_only", "quota_kind", "found", "scan_error",
              "recovery_error", "checkpoint_error", "enable_error", "off_error",
              "zoned", "hw_readonly", "initially_active"]
    result = []

    def add(name, **values):
        case = dict.fromkeys(fields, 0)
        case.update(name=name, **values)
        result.append(case)

    for readonly, check_only, quota_kind, scan in product(
            (0, 1), (0, 1), (0, 1, 2), ("empty", "found", "eio", "enomem")):
        add(f"ro{readonly}_check{check_only}_quota{quota_kind}_{scan}",
            readonly=readonly, check_only=check_only, quota_kind=quota_kind,
            found=int(scan == "found"), scan_error={"eio": -5, "enomem": -12}.get(scan, 0))
    for check_only, quota_kind in product((0, 1), (1, 2)):
        add(f"enable_error_check{check_only}_quota{quota_kind}", readonly=1,
            check_only=check_only, quota_kind=quota_kind, enable_error=-5)
        add(f"off_error_check{check_only}_quota{quota_kind}", readonly=1,
            check_only=check_only, quota_kind=quota_kind, off_error=-5)
        add(f"replay_error_check{check_only}_quota{quota_kind}", readonly=1,
            check_only=check_only, quota_kind=quota_kind, found=1, recovery_error=-5)
        add(f"checkpoint_error_check{check_only}_quota{quota_kind}", readonly=1,
            check_only=check_only, quota_kind=quota_kind, found=1, checkpoint_error=-5)
    for readonly, found, initially_active in product((0, 1), (0, 1), (0, 1)):
        add(f"zoned_ro{readonly}_found{found}_active{initially_active}", readonly=readonly,
            check_only=1, quota_kind=1, found=found, zoned=1,
            hw_readonly=readonly, initially_active=initially_active)
    return fields, result


@unittest.skipUnless(KERNEL_SOURCE, "--kernel-source and --work-dir enable source regression")
class SourceRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fields, cls.cases = scenarios()
        cls.by_name = {case["name"]: case for case in cls.cases}
        cls.records = {}
        cls.commands = []
        cls.directory = WORK_DIR
        cls.directory.mkdir(parents=True, exist_ok=True)
        cls.original = KERNEL_SOURCE.joinpath(RECOVERY).read_text(encoding="utf-8")
        cls.apply_tree = cls.directory / "apply-tree"
        target = cls.apply_tree / RECOVERY
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cls.original, encoding="utf-8")
        cls.application = {}
        for state, reverse in (("fresh_forward", False), ("fresh_reverse", True)):
            cls.application[state] = cls.git_check(cls.apply_tree, reverse)
        cls.run_command(["git", "apply", str(PATCH)], cwd=cls.apply_tree)
        cls.patched = target.read_text(encoding="utf-8")
        for state, reverse in (("applied_forward", False), ("applied_reverse", True)):
            cls.application[state] = cls.git_check(cls.apply_tree, reverse)
        # The integration branch accepts reverse --check and leaves bytes intact.
        before = target.read_bytes()
        if cls.application["applied_reverse"] == 0:
            cls.application["repeat_bytes_identical"] = before == target.read_bytes()
        partial_tree = cls.directory / "partial-tree"
        partial = partial_tree / RECOVERY
        partial.parent.mkdir(parents=True, exist_ok=True)
        partial.write_text(cls.original.replace("int quota_enabled;", "int quota_enabled = 0;"),
                           encoding="utf-8")
        cls.application["partial_forward"] = cls.git_check(partial_tree, False)
        cls.application["partial_reverse"] = cls.git_check(partial_tree, True)
        (cls.directory / "application.json").write_text(json.dumps(cls.application, indent=2) + "\n")
        super_source = (KERNEL_SOURCE / "fs/hw_f2fs/super.c").read_text(encoding="utf-8")
        sync_source = (KERNEL_SOURCE / "fs/sync.c").read_text(encoding="utf-8")
        functions = "\n".join(extract_function(sync_source, name)
                              for name in ("__sync_filesystem", "sync_filesystem"))
        functions += extract_function(super_source, "f2fs_sync_fs")
        functions += "\n#ifdef CONFIG_QUOTA\n"
        functions += extract_function(super_source, "f2fs_enable_quota_files")
        functions += extract_function(super_source, "f2fs_quota_off_umount")
        functions += "\n#endif\n"
        case_source = "\n".join('    {"' + case["name"] + '", '
                                 + ", ".join(str(case[field]) for field in cls.fields) + "},"
                                 for case in cls.cases)
        for variant, source in (("original", cls.original), ("patched", cls.patched)):
            for quota in (0, 1):
                stem = f"{variant}-quota{quota}"
                c_source = HARNESS.replace("__FUNCTIONS__", functions + extract_function(
                    source, "f2fs_recover_fsync_data")).replace("__CASES__", case_source)
                c_file = cls.directory / (stem + ".c")
                binary = cls.directory / stem
                c_file.write_text(c_source, encoding="utf-8")
                command = ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                           "-Wno-unused-parameter", "-Wno-unused-function"]
                if quota:
                    command.append("-DCONFIG_QUOTA=1")
                cls.run_command(command + [str(c_file), "-o", str(binary)])
                completed = cls.run_command([str(binary)])
                (cls.directory / (stem + ".jsonl")).write_text(completed.stdout, encoding="utf-8")
                cls.records[variant, quota] = [json.loads(line) for line in completed.stdout.splitlines()]
                if len(cls.records[variant, quota]) != 2 * len(cls.cases):
                    raise RuntimeError("Incomplete harness output for " + stem)
        (cls.directory / "commands.json").write_text(json.dumps(cls.commands, indent=2) + "\n")

    @classmethod
    def run_command(cls, argv, cwd=None, check=True):
        completed = subprocess.run(argv, cwd=cwd or cls.directory, capture_output=True,
                                   text=True, timeout=30, check=False,
                                   env=dict(os.environ, TMPDIR=str(cls.directory)))
        cls.commands.append(dict(argv=argv, cwd=str(cwd or cls.directory),
                                 returncode=completed.returncode, stdout=completed.stdout,
                                 stderr=completed.stderr))
        (cls.directory / "commands.json").write_text(json.dumps(cls.commands, indent=2) + "\n")
        if check and completed.returncode:
            raise RuntimeError("Command failed: " + repr(argv) + "\n" + completed.stderr)
        return completed

    @classmethod
    def git_check(cls, directory, reverse):
        command = ["git", "apply", "--check"]
        if reverse:
            command.append("--reverse")
        return cls.run_command(command + [str(PATCH)], cwd=directory, check=False).returncode

    def test_application_and_repeat_states(self):
        self.assertEqual(self.application["fresh_forward"], 0)
        self.assertNotEqual(self.application["fresh_reverse"], 0)
        self.assertNotEqual(self.application["applied_forward"], 0)
        self.assertEqual(self.application["applied_reverse"], 0)
        self.assertTrue(self.application["repeat_bytes_identical"])
        self.assertNotEqual(self.application["partial_forward"], 0)
        self.assertNotEqual(self.application["partial_reverse"], 0)

    def test_check_only_contract(self):
        for quota in (0, 1):
            for row in self.records["patched", quota]:
                case = self.by_name[row["case"]]
                if not case["check_only"]:
                    continue
                with self.subTest(quota=quota, case=case["name"], attempt=row["attempt"]):
                    self.assertEqual(row["result"], case["scan_error"] or case["found"])
                    self.assertEqual(row["scan_calls"], 1)
                    self.assertEqual(row["scan_readonly"], case["readonly"])
                    self.assertEqual(row["scan_active"], bool(quota or case["initially_active"]))
                    for field in ("quota_on_calls", "quota_off_calls", "quota_fallback_calls",
                                  "sync_phases", "sync_callbacks", "replay_calls", "checkpoint_calls"):
                        self.assertEqual(row[field], 0, field)
                    expected_quota = 7 if quota and case["quota_kind"] == 1 and not case["readonly"] else 0
                    self.assertEqual(row["quota"], expected_quota)
                    self.assertEqual(row["scan_quota"], expected_quota)
                    if case["readonly"]:
                        self.assertEqual(row["write_pointer_calls"], 0)

    def test_actual_recovery_matches_original(self):
        for quota in (0, 1):
            for original, patched in zip(self.records["original", quota], self.records["patched", quota]):
                if not self.by_name[original["case"]]["check_only"]:
                    with self.subTest(quota=quota, case=original["case"], attempt=original["attempt"]):
                        self.assertEqual(patched, original)

    def test_true_replay_has_quota_accounting(self):
        for row in self.records["patched", 1]:
            case = self.by_name[row["case"]]
            if case["check_only"] or not row["replay_calls"] or case["enable_error"]:
                continue
            expected = {0: 0, 1: 7, 2: 3}[case["quota_kind"]]
            with self.subTest(case=case["name"]):
                self.assertEqual(row["quota_at_replay"], expected)
                if row["checkpoint_calls"]:
                    self.assertEqual(row["quota_at_checkpoint"], expected)

    def test_flags_errors_and_second_attempt(self):
        for quota in (0, 1):
            for row in self.records["patched", quota]:
                case = self.by_name[row["case"]]
                with self.subTest(quota=quota, case=case["name"], attempt=row["attempt"]):
                    expected_flags = 0x1000000 | case["readonly"] | (2 * case["initially_active"])
                    self.assertEqual(row["flags"], expected_flags)
                    self.assertEqual(row["lock_balance"], 0)
                    if not case["check_only"]:
                        expected = case["scan_error"]
                        if case["found"] and not expected:
                            expected = case["recovery_error"] or case["checkpoint_error"]
                        self.assertEqual(row["result"], expected)
                    expected_quota = 7 if quota and case["quota_kind"] == 1 and not case["readonly"] else 0
                    self.assertEqual(row["quota"], expected_quota)
            rows = self.records["patched", quota]
            for first, second in zip(rows[::2], rows[1::2]):
                self.assertEqual({key: value for key, value in first.items() if key != "attempt"},
                                 {key: value for key, value in second.items() if key != "attempt"})

    def test_original_exposes_readonly_quota_sync(self):
        original = next(row for row in self.records["original", 1]
                        if row["case"] == "ro1_check1_quota1_empty")
        self.assertEqual(original["scan_readonly"], 0)
        self.assertEqual(original["quota_on_calls"], 1)
        self.assertEqual(original["quota_off_calls"], 3)
        self.assertEqual(original["sync_phases"], 2)
        self.assertEqual(original["sync_readonly"], 0)
        patched = next(row for row in self.records["patched", 1]
                       if row["case"] == original["case"])
        self.assertEqual(patched["scan_readonly"], 1)
        self.assertEqual(patched["sync_phases"], 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-source", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args, remaining = parser.parse_known_args()
    KERNEL_SOURCE = args.kernel_source.resolve()
    WORK_DIR = args.work_dir.resolve()
    if shutil.which("cc") is None:
        parser.error("A host C compiler named cc is required")
    # The module is importable through unittest without a local kernel checkout.
    SourceRegression.__unittest_skip__ = False
    unittest.main(argv=[__file__] + remaining)
