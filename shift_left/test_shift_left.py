#!/usr/bin/env python3
"""Unit tests for Shift-Left v2.1 MIT/Apache-2.0 copyleft license boundary."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

import shift_left

MIT_TEXT = "MIT License\n\nCopyright (c) 2026 Test\nPermission is hereby granted, free of charge.\n"
AGPL_TEXT = "GNU AFFERO GENERAL PUBLIC LICENSE\nVersion 3, 19 November 2007\n"


def _init_repo(root: Path, files: dict[str, str]) -> None:
    subprocess.check_call(["git", "init", "-q"], cwd=root)
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    subprocess.check_call(["git", "add", "."], cwd=root)


class LicenseBoundaryTests(unittest.TestCase):
    def test_clean_mit_repo_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": MIT_TEXT,
                "src/main.c": "// SPDX-License-Identifier: MIT\nint main(void) { return 0; }\n",
                "pkg/mod.py": "import xeno_arch\n",
                "src/geom.c": '#include "vaektor/se3.h"\n',
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(errs, [])

    def test_mit_repo_rejects_agpl_header(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": MIT_TEXT,
                "src/bad.c": "// SPDX-License-Identifier: AGPL-3.0-only\nint f(void) { return 0; }\n",
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(len(errs), 1)
            self.assertIn("copyleft", errs[0])

    def test_mit_repo_rejects_gpl_header(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": MIT_TEXT,
                "src/bad.c": "// SPDX-License-Identifier: GPL-3.0-only\nint f(void) { return 0; }\n",
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(len(errs), 1)
            self.assertIn("copyleft", errs[0])

    def test_agpl_root_license_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": AGPL_TEXT,
                "src/ok.c": "int f(void) { return 0; }\n",
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(len(errs), 1)
            self.assertIn("AGPL-3.0 is disallowed", errs[0])


class ArchDagTests(unittest.TestCase):
    def test_absent_config_noop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {"core/a.h": '#include "b.h"\n', "core/b.h": '#include "a.h"\n'})
            errs, warns = shift_left.check_arch_dag(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(errs, [])
            self.assertEqual(warns, [])

    def test_acyclic_headers_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "core/base.h": "// #include \"top.h\"\nint x;\n",
                "core/mid.h": '#include "base.h"\n',
                "core/top.h": '#include "mid.h"\n#include "base.h"\n',
            })
            cfg = {"arch_dag": {"header_cycle_dirs": ["core"]}}
            errs, warns = shift_left.check_arch_dag(r, shift_left._git_files(r, "ci"), cfg)
            self.assertEqual(errs, [])
            self.assertEqual(warns, [])

    def test_detects_2_and_3_node_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "core/a.h": '#include "b.h"\n',
                "core/b.h": '#include "a.h"\n',
                "core/x.h": '#include "y.h"\n',
                "core/y.h": '#include "z.h"\n',
                "core/z.h": '#include "x.h"\n',
            })
            cfg = {"arch_dag": {"header_cycle_dirs": ["core"]}}
            errs, _ = shift_left.check_arch_dag(r, shift_left._git_files(r, "ci"), cfg)
            self.assertEqual(len(errs), 2)
            joined = "\n".join(errs)
            self.assertIn("core/a.h -> core/b.h -> core/a.h", joined)
            self.assertIn("core/x.h -> core/y.h -> core/z.h -> core/x.h", joined)

    def test_header_levels_monotonicity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "core/l0a.h": '#include "l1.h"\n',
                "core/l1.h": '#include "l1b.h"\n#include "l0b.h"\n',
                "core/l1b.h": "int ok;\n",
                "core/l0b.h": "int ok2;\n",
            })
            cfg = {
                "arch_dag": {
                    "header_levels": {
                        "core/l0a.h": 0,
                        "core/l0b.h": 0,
                        "core/l1.h": 1,
                        "core/l1b.h": 1,
                    }
                }
            }
            errs, _ = shift_left.check_arch_dag(r, shift_left._git_files(r, "ci"), cfg)
            self.assertEqual(len(errs), 2)
            self.assertTrue(any("core/l0a.h (level 0) includes core/l1.h (level 1)" in e for e in errs))
            self.assertTrue(any("core/l1.h (level 1) includes core/l1b.h (level 1)" in e for e in errs))

    def test_forbid_getenv_paths_ignores_comments_and_unlisted(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "core/pure.h": (
                    "// getenv(\"IGNORED\")\n"
                    "/* std::setenv(\"A\", \"B\", 1); */\n"
                    "const char *p = getenv(\"BAD\");\n"
                    "int s = setenv(\"K\", \"V\", 1);\n"
                ),
                "core/other.h": "const char *ok = getenv(\"ALLOWED\");\n",
            })
            cfg = {"arch_dag": {"forbid_getenv_paths": ["core/pure.h"]}}
            errs, _ = shift_left.check_arch_dag(r, shift_left._git_files(r, "ci"), cfg)
            self.assertEqual(len(errs), 2)
            self.assertTrue(any("core/pure.h:3:" in e for e in errs))
            self.assertTrue(any("core/pure.h:4:" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
