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
                "pkg/mod.py": "# clean module\ndef ok():\n    return 1\n",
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

    def test_mit_repo_rejects_agpl_import(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": MIT_TEXT,
                "pkg/bad.py": "import xeno_arch\n",
                "src/bad.c": '#include "vaektor/se3.h"\n',
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(len(errs), 2)
            self.assertTrue(all("AGPL" in e for e in errs))

    def test_agpl_repo_allows_agpl_header_and_self_import(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            _init_repo(r, {
                "LICENSE": AGPL_TEXT,
                "src/ok.c": '// SPDX-License-Identifier: AGPL-3.0-only\n#include "vaektor/se3.h"\n',
                "pkg/ok.py": "import xeno_arch\n",
            })
            errs, _ = shift_left.check_license_boundary(r, shift_left._git_files(r, "ci"), {})
            self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
