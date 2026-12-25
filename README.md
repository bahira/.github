<div align="center">

# `bahira/.github`

**Account-Wide Reusable Workflows, Shift-Left v2.1 Gate & 20-Site Ecosystem Parity Checker**

[![Shift-Left](https://github.com/bahira/.github/actions/workflows/shift-left.yml/badge.svg)](https://github.com/bahira/.github/actions/workflows/shift-left.yml)
[![Ecosystem Parity](https://github.com/bahira/.github/actions/workflows/ecosystem-parity.yml/badge.svg)](https://github.com/bahira/.github/actions/workflows/ecosystem-parity.yml)
[![Ground Claims](https://github.com/bahira/.github/actions/workflows/ground-claims.yml/badge.svg)](https://github.com/bahira/.github/actions/workflows/ground-claims.yml)
[![Observatory](https://img.shields.io/badge/Observatory-20--Site%20Parity-22c55e?logo=github)](https://bahira.github.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Ko-fi](https://img.shields.io/badge/Support-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white)](https://ko-fi.com/bahira)

**[Workflows](#workflows)** · **[Architecture](#architecture)** · **[Local Quickstart](#local-quickstart)** · **[Configuration](#per-repo-configuration-shift-leftjson)** · **[Honest Limits](#honest-limits)** · **[Observatory (20 Sites)](#xeno-20-site-ecosystem-observatory)**

</div>

---

Central reusable GitHub Actions workflows and zero-dependency Python 3 stdlib Shift-Left checks shared across the **20-site XENO Ecosystem Observatory**.

## Architecture

```mermaid
flowchart LR
    DEV["Local Commit<br/>.githooks/pre-commit"] --> SL["shift_left/shift_left.py<br/>secrets · binaries · cleanroom<br/>license-mit · AVX-512 · Pages · C99"]
    SL --> CI["shift-left.yml<br/>(workflow_call)"]
    CI --> EP["ecosystem-parity.yml<br/>12/12 MD5 · ABI 0x00040101u<br/>20-Site HTTP 200"]
    CI --> GC["ground-claims.yml<br/>Receipt Grounding Hard-Veto"]
```

## Workflows

| Workflow | Trigger | Checks |
| :--- | :--- | :--- |
| **[`.github/workflows/shift-left.yml`](.github/workflows/shift-left.yml)** | `workflow_call` | Blocks secrets, stray binaries/build artifacts, disallowed `MITNC-1.0` copies, MIT license frontier violations (`license-mit`), global `-mavx512f` flags, external CDN/broken links/JS errors in GitHub Pages HTML, Python syntax errors (plus optional zero-NumPy import guard), and optional C99 `-fsyntax-only -Wall -Wextra -Werror` checks. |
| **[`.github/workflows/ecosystem-parity.yml`](.github/workflows/ecosystem-parity.yml)** | daily + manual + push | Verifies **12/12 MD5 parity** between `bahira/xeno` and `bahira/xeno-osfs`, **3/3 MD5 + ABI `0x00040101u` parity** for `xl_v04_bucket_xpv4.h` across `xeno`/`xeno-lang`/`SpearVM`, `xeno-arch` shared WASM hashes, and `HTTP 200` on all **20 Observatory GitHub Pages**. |
| **[`.github/workflows/ground-claims.yml`](.github/workflows/ground-claims.yml)** | reusable / push | Runs offline receipt-grounding claim verification against committed JSON receipts. |
| **[`.github/workflows/community.yml`](.github/workflows/community.yml)** | scheduled | Account-wide community health automation. |

## Local Quickstart

```bash
# Enable stdlib-only pre-commit hook in any bahira/* clone
git config core.hooksPath .githooks

# Run Shift-Left v2.1 directly against any local repo
python3 /path/to/.github/shift_left/shift_left.py --mode ci --repo /path/to/<repo>

# Run cross-repo MD5/ABI & 20-site parity check
python3 shift_left/ecosystem_parity.py \
  --xeno ../xeno --xeno-osfs ../xeno-osfs --xeno-lang ../xeno-lang --spearvm ../SpearVM
```

Every repository ships `.githooks/pre-commit` (Python 3 stdlib only, zero pip packages required). It delegates to `shift_left/shift_left.py` when `bahira/.github` is checked out beside the repo, and otherwise runs the exact same core fast checks inline.

## Per-Repo Configuration (`.shift-left.json`)

Optional keys: `allow_binaries`, `max_file_bytes`, `allow_cdn`, `allow_avx512`, `skip_paths`, `skip_avx512_paths`, `skip_python_paths`, `skip_pages`, `no_numpy_import_check`, `c_syntax_checks`.

## Honest Limits

- Static syntax, hygiene, license-boundary, and parity checks do not replace runtime test suites, ASan/UBSan, or hardware benchmarks inside individual repositories.
- External CDN checks respect repo-level allowlists in `.shift-left.json` (for example, `bahira/bahira/docs/index.html` retains Google Fonts CDN links with local system fallbacks).
- `ecosystem_parity.py --check-pages` requires outbound network access to probe `HTTP 200` on `bahira.github.io`.

## XENO 20-Site Ecosystem Observatory

| Repository | Layer | Live GitHub Pages |
| :--- | :--- | :--- |
| **[`bahira/bahira.github.io`](https://github.com/bahira/bahira.github.io)** | Central Silicon Studio Hub (14 zero-import WASMs) | **[bahira.github.io](https://bahira.github.io/)** |
| **[`bahira/xeno`](https://github.com/bahira/xeno)** | Lossless `BF16`, `DS41-Fast`, `SimpleLoop` `LoopKV`, CUDA | **[bahira.github.io/xeno](https://bahira.github.io/xeno/)** |
| **[`bahira/xeno-lang`](https://github.com/bahira/xeno-lang)** | `XL v1.6.0` (`@packed`, `@warp_reduce`, `@kulisch`, `--cuda-graph`, `wasm32`) | **[bahira.github.io/xeno-lang](https://bahira.github.io/xeno-lang/)** |
| **[`bahira/xeno-osfs`](https://github.com/bahira/xeno-osfs)** | Transparent VFS (`LD_PRELOAD` / Win32 IAT) & `XVM v1`–`v6` | **[bahira.github.io/xeno-osfs](https://bahira.github.io/xeno-osfs/)** |
| **[`bahira/SpearVM`](https://github.com/bahira/SpearVM)** | CPU SIMD math, `SPUR-TERNLOG` W^X JIT, DFlash2 & LFlash | **[bahira.github.io/SpearVM](https://bahira.github.io/SpearVM/)** |
| **[`bahira/xeno-browser`](https://github.com/bahira/xeno-browser)** | Auto-hybrid browser, `PDF-SHIELD`, `GSUB-SHIELD`, `XMVP` | **[bahira.github.io/xeno-browser](https://bahira.github.io/xeno-browser/)** |
| **[`bahira/kernel-forge`](https://github.com/bahira/kernel-forge)** | Exact Bernstein minimax proofs, `KILO-PDF`, `S1` | **[bahira.github.io/kernel-forge](https://bahira.github.io/kernel-forge/)** |
| **[`bahira/xeno-kernel`](https://github.com/bahira/xeno-kernel)** | Bare-metal UEFI x86-64 microkernel (QEMU/OVMF) | **[bahira.github.io/xeno-kernel](https://bahira.github.io/xeno-kernel/)** |
| **[`bahira/Vaektor`](https://github.com/bahira/Vaektor)** | SE(3) `exp`/`log`/6×6 Jacobian (`AGPL-3.0-only`) | **[bahira.github.io/Vaektor](https://bahira.github.io/Vaektor/)** |
| **[`bahira/omega-inference`](https://github.com/bahira/omega-inference)** | Exact integer decision certs + `S3` router (`Apache-2.0`) | **[bahira.github.io/omega-inference](https://bahira.github.io/omega-inference/)** |
| **[`bahira/xeno-jepa`](https://github.com/bahira/xeno-jepa)** | BF16 JEPA + `S4` block-SO(3) + `S5` certified rollouts | **[bahira.github.io/xeno-jepa](https://bahira.github.io/xeno-jepa/)** |
| **[`bahira/xeno-video`](https://github.com/bahira/xeno-video)** | `.xv v2` (`I-LZ`/`P-LZ`), `XSV1 v2`, `S6` GF(2) self-healing | **[bahira.github.io/xeno-video](https://bahira.github.io/xeno-video/)** |
| **[`bahira/xeno-db`](https://github.com/bahira/xeno-db)** | Columnar OLAP + `S7` exact `TOP-K` + `S8 PLATO-DB` | **[bahira.github.io/xeno-db](https://bahira.github.io/xeno-db/)** |
| **[`bahira/superspear`](https://github.com/bahira/superspear)** | Symbolic regression (`143` kernels / `90` fast slots) + PULSE v2 | **[bahira.github.io/superspear](https://bahira.github.io/superspear/)** |
| **[`bahira/experiments`](https://github.com/bahira/experiments)** | Open lab & Paper 1 track (`TMLR`/`ICML 2027`) | **[bahira.github.io/experiments](https://bahira.github.io/experiments/)** |
| **[`bahira/xeno-showcase`](https://github.com/bahira/xeno-showcase)** | Public showcase — every claim with raw command/stdout | **[bahira.github.io/xeno-showcase](https://bahira.github.io/xeno-showcase/)** |
| **[`bahira/xeno-audit-cli`](https://github.com/bahira/xeno-audit-cli)** | Readiness audit & receipt-grounding hard-veto CLI | **[bahira.github.io/xeno-audit-cli](https://bahira.github.io/xeno-audit-cli/)** |
| **[`bahira/xeno-arch`](https://github.com/bahira/xeno-arch)** | `XIB-v4` breakthroughs B1–B9 (`AGPL-3.0-only`) | **[bahira.github.io/xeno-arch](https://bahira.github.io/xeno-arch/)** |
| **[`bahira/xeno-olap-wasm`](https://github.com/bahira/xeno-olap-wasm)** | Browser-native compressed columnar OLAP WASM | **[bahira.github.io/xeno-olap-wasm](https://bahira.github.io/xeno-olap-wasm/)** |
| **[`bahira/xpv4-quantum-d128`](https://github.com/bahira/xpv4-quantum-d128)** | Exact Pauli-Z ground state & Gibbs (`AGPL-3.0-only`) | **[bahira.github.io/xpv4-quantum-d128](https://bahira.github.io/xpv4-quantum-d128/)** |
