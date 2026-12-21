# `bahira/.github` — Account-Wide Workflows & Shift-Left Engine

Central reusable workflows and zero-dependency Shift-Left checks shared across the **13-site XENO Observatory**.

## Workflows

- **[`.github/workflows/shift-left.yml`](.github/workflows/shift-left.yml)** (`workflow_call`): blocks secrets, stray binaries/build artifacts, disallowed `MITNC-1.0` copies, global `-mavx512f` flags, external CDN/broken links/JS errors in GitHub Pages HTML, Python syntax errors (plus optional zero-NumPy import guard), and optional C99 `-fsyntax-only -Wall -Wextra -Werror` checks.
- **[`.github/workflows/ecosystem-parity.yml`](.github/workflows/ecosystem-parity.yml)** (daily + manual): verifies **12/12 MD5 parity** between `bahira/xeno` and `bahira/xeno-osfs`, **3/3 MD5 + ABI `0x00040101u` parity** for `xl_v04_bucket_xpv4.h` across `xeno`/`xeno-lang`/`SpearVM`, and `HTTP 200` on all 13 Observatory GitHub Pages.
- **[`.github/workflows/community.yml`](.github/workflows/community.yml)**: account-wide community automation.

## Local Pre-Commit Setup (1 command per clone)

```bash
git config core.hooksPath .githooks
```

Every repository ships `.githooks/pre-commit` (Python 3 stdlib only, zero pip packages required). It delegates to `shift_left/shift_left.py` when `bahira/.github` is checked out beside the repo, and otherwise runs the exact same core fast checks inline.

## Per-Repo Configuration (`.shift-left.json`)

Optional keys: `allow_binaries`, `max_file_bytes`, `allow_cdn`, `allow_avx512`, `skip_paths`, `skip_avx512_paths`, `skip_python_paths`, `skip_pages`, `no_numpy_import_check`, `c_syntax_checks`.
