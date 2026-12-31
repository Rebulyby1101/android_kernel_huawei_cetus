#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the policy export fix using the actual patched kernel functions.

Run on Linux with --kernel-source and --work-dir. The harness stubs policy
traversal, allocation and locking while retaining the source writer and export
functions. Source patch states and incremental-build integration are checked.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest

PATCH = Path(__file__).resolve().parent / "patches/kernel/selinux-policy-export-size.patch"
KERNEL_SOURCE = None
WORK_DIR = None

PRELUDE = r"""
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define check_mul_overflow(a, b, out) __builtin_mul_overflow(a, b, out)
#define rcu_dereference_protected(pointer, condition) (pointer)
#define lockdep_is_held(pointer) 1
struct policy_file { char *data; size_t len; };
struct policydb { size_t len; };
struct selinux_policy { struct policydb policydb; };
struct selinux_state { struct selinux_policy *policy; int policy_mutex; };
static size_t wire_length;
static int fail_write_call, write_calls, allocation_calls;
static bool allocation_failure, grow_second_pass;
static void *vmalloc_user(size_t len)
{
    allocation_calls++;
    if (allocation_failure || !len)
        return NULL;
    return calloc(1, len);
}
"""

WRITER = r"""
static int policydb_write(struct policydb *policy, void *output)
{
    struct policy_file *fp = output;
    unsigned char source[4096];
    size_t remaining = wire_length;
    int result;
    (void)policy;
    write_calls++;
    if (fail_write_call == write_calls)
        return -EIO;
    if (grow_second_pass && write_calls == 2)
        remaining++;
    memset(source, 0xa7, sizeof(source));
    while (remaining) {
        size_t bytes = remaining < sizeof(source) ? remaining : sizeof(source);
        result = put_entry(source, bytes, 1, fp);
        if (result)
            return result;
        remaining -= bytes;
    }
    return 0;
}
"""

CASES = r"""
static void writer_cases(void)
{
    unsigned char destination[16], source[16];
    struct policy_file fp;
    memset(destination, 0x5a, sizeof(destination));
    memset(source, 0xa7, sizeof(source));
    fp = (struct policy_file){(char *)destination, 8};
    assert(put_entry(source, 4, 2, &fp) == 0);
    assert(fp.data == (char *)destination + 8 && fp.len == 0);
    assert(!memcmp(destination, source, 8));
    assert(destination[8] == 0x5a);
    assert(put_entry(source, 1, 1, &fp) == -EINVAL);
    assert(fp.data == (char *)destination + 8 && fp.len == 0);
    fp = (struct policy_file){(char *)destination, 8};
    assert(put_entry(source, SIZE_MAX, 2, &fp) == -EINVAL);
    assert(put_entry(source, 4, -1, &fp) == -EINVAL);
    assert(fp.data == (char *)destination && fp.len == 8);
    assert(put_entry(source, SIZE_MAX, 0, &fp) == 0);
    assert(fp.data == (char *)destination && fp.len == 8);
}
static void measurement_cases(void)
{
    struct policy_file fp = {NULL, SIZE_MAX};
    assert(put_entry(NULL, 17, 3, &fp) == 0);
    assert(fp.data == NULL && fp.len == SIZE_MAX - 51);
    fp.len = 2;
    assert(put_entry(NULL, 3, 1, &fp) == -EINVAL);
    assert(fp.data == NULL && fp.len == 2);
    assert(put_entry(NULL, SIZE_MAX, 2, &fp) == -EINVAL);
    assert(fp.data == NULL && fp.len == 2);
}
int main(int argc, char **argv)
{
    struct selinux_policy policy = {{8192}};
    struct selinux_state state = {&policy, 1};
    void *data = NULL;
    size_t length = 0;
    int result;
    assert(argc == 2);
    if (!strcmp(argv[1], "writer")) {
        writer_cases();
    } else if (!strcmp(argv[1], "measure")) {
        measurement_cases();
    } else if (!strcmp(argv[1], "expanded")) {
        const size_t growth[] = {0, 1, 2292, 4096, 8193};
        for (size_t i = 0; i < sizeof(growth) / sizeof(growth[0]); i++) {
            wire_length = policy.policydb.len + growth[i];
            write_calls = allocation_calls = 0;
            data = NULL;
            result = security_read_policy(&state, &data, &length);
            assert(result == 0 && length == wire_length);
            assert(write_calls == 2 && allocation_calls == 1);
            for (size_t j = 0; j < length; j++)
                assert(((unsigned char *)data)[j] == 0xa7);
            assert(policy.policydb.len == 8192);
            free(data);
        }
    } else if (!strcmp(argv[1], "no-policy")) {
        state.policy = NULL;
        assert(security_read_policy(&state, &data, &length) == -EINVAL);
        assert(data == NULL && write_calls == 0 && allocation_calls == 0);
    } else if (!strcmp(argv[1], "measure-failure")) {
        fail_write_call = 1;
        assert(security_read_policy(&state, &data, &length) == -EIO);
        assert(data == NULL && write_calls == 1 && allocation_calls == 0);
    } else if (!strcmp(argv[1], "allocation-failure")) {
        wire_length = 10484;
        allocation_failure = true;
        assert(security_read_policy(&state, &data, &length) == -ENOMEM);
        assert(data == NULL && write_calls == 1 && allocation_calls == 1);
    } else if (!strcmp(argv[1], "write-failure")) {
        wire_length = 10484;
        fail_write_call = 2;
        assert(security_read_policy(&state, &data, &length) == -EIO);
        assert(data != NULL && write_calls == 2 && allocation_calls == 1);
        free(data);
    } else if (!strcmp(argv[1], "second-pass-growth")) {
        wire_length = 10484;
        grow_second_pass = true;
        assert(security_read_policy(&state, &data, &length) == -EINVAL);
        assert(data != NULL && write_calls == 2);
        free(data);
    } else {
        return 2;
    }
    puts("passed");
    return 0;
}
"""


def extract_function(text, signature):
    start = text.index(signature)
    opening = text.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end] + "\n"


@unittest.skipUnless(KERNEL_SOURCE and WORK_DIR, "Select --kernel-source and --work-dir on Linux")
class PolicyExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = WORK_DIR / "policy-export-functions"
        cls.directory.mkdir(parents=True, exist_ok=False)
        cls.commands = []
        cls.source = cls.directory / "source"
        for relative in ("security/selinux/ss/policydb.h", "security/selinux/ss/services.c"):
            destination = cls.source / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(KERNEL_SOURCE / relative, destination)
        cls.run_command(["git", "apply", "--check", "--reverse", str(PATCH)], cls.source)
        cls.run_command(["git", "apply", "--reverse", str(PATCH)], cls.source)
        cls.run_command(["git", "apply", "--check", str(PATCH)], cls.source)
        cls.run_command(["git", "apply", str(PATCH)], cls.source)
        cls.run_command(["git", "apply", "--check", "--reverse", str(PATCH)], cls.source)
        for relative in ("security/selinux/ss/policydb.h", "security/selinux/ss/services.c"):
            if (cls.source / relative).read_bytes() != (KERNEL_SOURCE / relative).read_bytes():
                raise RuntimeError("Patch roundtrip differs from source " + relative)
        put_entry = extract_function((KERNEL_SOURCE / "security/selinux/ss/policydb.h").read_text(),
                                     "static inline int put_entry(")
        export = extract_function((KERNEL_SOURCE / "security/selinux/ss/services.c").read_text(),
                                  "int security_read_policy(")
        c_file = cls.directory / "policy-export.c"
        c_file.write_text(PRELUDE + put_entry + WRITER + export + CASES)
        cls.binary = cls.directory / "policy-export"
        cls.run_command(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O1",
                         "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                         str(c_file), "-o", str(cls.binary)])

    @classmethod
    def run_command(cls, argv, cwd=None):
        result = subprocess.run(argv, cwd=cwd or cls.directory, capture_output=True,
                                text=True, timeout=40, env={**os.environ, "TMPDIR": str(cls.directory)})
        cls.commands.append({"argv": list(map(str, argv)), "cwd": str(cwd or cls.directory),
                             "returncode": result.returncode, "stdout": result.stdout,
                             "stderr": result.stderr})
        (cls.directory / "commands.json").write_text(json.dumps(cls.commands, indent=2) + "\n")
        if result.returncode:
            raise RuntimeError("Command failed " + repr(argv) + "\n" + result.stderr)
        return result

    def test_writer_bounds_and_arithmetic(self):
        self.run_command([self.binary, "writer"])

    def test_measurement_without_output_buffer(self):
        self.run_command([self.binary, "measure"])

    def test_exact_sizes_after_policy_expansion(self):
        self.run_command([self.binary, "expanded"])

    def test_missing_policy(self):
        self.run_command([self.binary, "no-policy"])

    def test_measurement_error(self):
        self.run_command([self.binary, "measure-failure"])

    def test_allocation_error(self):
        self.run_command([self.binary, "allocation-failure"])

    def test_serialization_error_keeps_caller_cleanup(self):
        self.run_command([self.binary, "write-failure"])

    def test_second_pass_growth_fails_within_bounds(self):
        self.run_command([self.binary, "second-pass-growth"])

    def test_integrated_build_applies_patch_to_both_variants(self):
        script = (Path(__file__).resolve().parent / "build_kernel.sh").read_text()
        verifier = Path(__file__).resolve().parent / "cetus/verify_sources.py"
        if verifier.is_file():
            verification = verifier.read_text()
            self.assertIn("tools/patches/kernel/selinux-policy-export-size.patch", verification)
            self.assertIn("'selinux_policy_export_patch_applied': True", verification)
            self.assertIn("verify(REPO)", (verifier.parent / "build.py").read_text())
        else:
            block = script.index('policy_export_patch="$repo_dir/tools/patches/kernel/selinux-policy-export-size.patch"')
            variant = script.index('if [ "$variant" = bakasu ]; then', block)
            self.assertLess(block, variant)
            self.assertIn('git -C "$kernel_dir" apply --check --reverse "$policy_export_patch"', script)
            self.assertIn('"$policy_export_patch_sha256" <<\'PY\'', script)
        self.run_command(["bash", "-n", str(Path(__file__).resolve().parent / "build_kernel.sh")])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-source", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args, remaining = parser.parse_known_args()
    KERNEL_SOURCE = args.kernel_source.resolve()
    WORK_DIR = args.work_dir.resolve()
    if shutil.which("cc") is None:
        parser.error("A host C compiler named cc is required")
    PolicyExportTests.__unittest_skip__ = False
    unittest.main(argv=[__file__] + remaining)