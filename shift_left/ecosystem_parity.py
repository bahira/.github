#!/usr/bin/env python3
"""Cross-repo ecosystem parity checker for XENO (Python 3 stdlib only).

Checks:
  1. 12/12 MD5 parity between bahira/xeno and bahira/xeno-osfs shared VFS/core files
  2. 3/3 MD5 parity + ABI 0x00040101u for xl_v04_bucket_xpv4.h across
     bahira/xeno, bahira/xeno-lang, and bahira/SpearVM
  3. Optional (--check-pages): HTTP 200 check on all 13 Observatory GitHub Pages
"""
from __future__ import annotations

import argparse
import hashlib
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

XENO_OSFS_SHARED = [
    "core/xeno_core.h",
    "core/crc32c.h",
    "core/xeno_crc32c_heal.h",
    "osfs/libxenofs.c",
    "osfs/xenofs_pack.c",
    "osfs/xeno_pte_adapter.h",
    "osfs/asm/xeno_v7_dec_blk_asm.S",
    "osfs/win/xenofs_win.c",
    "osfs/win/xenofs_launcher.c",
    "osfs/win/xeno_lazy.c",
    "osfs/linux/xeno_uffd.c",
    "tests/osfs_lazy_test.sh",
]

XPV4_HEADER_NAME = "xl_v04_bucket_xpv4.h"
EXPECTED_ABI = "0x00040101u"

OBSERVATORY_URLS = [
    "https://bahira.github.io/",
    "https://bahira.github.io/xeno/",
    "https://bahira.github.io/xeno-lang/",
    "https://bahira.github.io/xeno-osfs/",
    "https://bahira.github.io/SpearVM/",
    "https://bahira.github.io/xeno-browser/",
    "https://bahira.github.io/kernel-forge/",
    "https://bahira.github.io/xeno-kernel/",
    "https://bahira.github.io/Vaektor/",
    "https://bahira.github.io/omega-inference/",
    "https://bahira.github.io/xeno-jepa/",
    "https://bahira.github.io/xeno-video/",
    "https://bahira.github.io/xeno-db/",
    "https://bahira.github.io/superspear/",
    "https://bahira.github.io/experiments/",
    "https://bahira.github.io/xeno-showcase/",
    "https://bahira.github.io/xeno-audit-cli/",
    "https://bahira.github.io/xeno-arch/",
    "https://bahira.github.io/xeno-olap-wasm/",
    "https://bahira.github.io/xpv4-quantum-d128/",
]


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def _find_file(root: Path, filename: str) -> Optional[Path]:
    matches = sorted(p for p in root.rglob(filename) if ".git" not in p.parts)
    return matches[0] if matches else None


XENO_ARCH_WASM_SHARED = [
    "xib4_attn_spec.wasm",
    "xib4_fused_quant.wasm",
    "xib4_geom_lora.wasm",
    "xib4_lazarus_proof.wasm",
    "xib4_xl_simd128.wasm",
    "xeno_soma_mem.wasm",
    "xeno_soma_quant.wasm",
    "xl_v15_bench.wasm",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--xeno", default="xeno")
    ap.add_argument("--xeno-osfs", default="xeno-osfs")
    ap.add_argument("--xeno-lang", default="xeno-lang")
    ap.add_argument("--spearvm", default="SpearVM")
    ap.add_argument("--xeno-arch", default="")
    ap.add_argument("--pages-repo", default="")
    ap.add_argument("--check-pages", action="store_true")
    args = ap.parse_args()

    errors = 0
    xeno_dir = Path(args.xeno)
    osfs_dir = Path(args.xeno_osfs)
    xl_dir = Path(args.xeno_lang)
    sp_dir = Path(args.spearvm)

    print("=== 1. xeno <-> xeno-osfs Shared File MD5 Parity (12 files) ===")
    for rel in XENO_OSFS_SHARED:
        a = xeno_dir / rel
        b = osfs_dir / rel
        if not a.is_file() or not b.is_file():
            print(f"  [FAIL] missing {rel} (xeno={a.is_file()} osfs={b.is_file()})")
            errors += 1
            continue
        ha, hb = _md5(a), _md5(b)
        if ha != hb:
            print(f"  [FAIL] DRIFT {rel}: xeno={ha} osfs={hb}")
            errors += 1
        else:
            print(f"  [PASS] {rel} ({ha[:12]})")

    print(f"\n=== 2. {XPV4_HEADER_NAME} 3-Way Parity + ABI {EXPECTED_ABI} ===")
    hashes = {}
    for label, d in (("xeno", xeno_dir), ("xeno-lang", xl_dir), ("SpearVM", sp_dir)):
        f = _find_file(d, XPV4_HEADER_NAME)
        if f is None:
            print(f"  [FAIL] {label}: {XPV4_HEADER_NAME} not found")
            errors += 1
            continue
        h = _md5(f)
        txt = f.read_text(encoding="utf-8", errors="ignore")
        abi_ok = EXPECTED_ABI in txt
        hashes[label] = h
        status = "PASS" if abi_ok else "FAIL"
        if not abi_ok:
            errors += 1
        print(f"  [{status}] {label:10s} {f.relative_to(d)} md5={h} abi_ok={abi_ok}")
    if len(set(hashes.values())) > 1:
        print(f"  [FAIL] 3-way MD5 mismatch: {hashes}")
        errors += 1
    elif len(hashes) == 3:
        print(f"  [PASS] 3/3 identical MD5: {next(iter(hashes.values()))}")

    if args.check_pages:
        print(f"\n=== 3. Live {len(OBSERVATORY_URLS)}-Site Observatory HTTP Check ===")
        for url in OBSERVATORY_URLS:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "xeno-shift-left/1.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    code = resp.status
                if code == 200:
                    print(f"  [PASS] {code} {url}")
                else:
                    print(f"  [FAIL] {code} {url}")
                    errors += 1
            except (urllib.error.URLError, TimeoutError) as exc:
                print(f"  [FAIL] ERR {url}: {exc}")
                errors += 1

    if args.xeno_arch and args.pages_repo:
        print(f"\n=== 4. xeno-arch <-> bahira.github.io WASM Mirror MD5 Parity ({len(XENO_ARCH_WASM_SHARED)} files) ===")
        xa_dir = Path(args.xeno_arch) / "native"
        pg_dir = Path(args.pages_repo) / "wasm"
        for name in XENO_ARCH_WASM_SHARED:
            a = xa_dir / name
            b = pg_dir / name
            if not a.is_file() or not b.is_file():
                print(f"  [FAIL] missing {name} (xeno-arch={a.is_file()} pages={b.is_file()})")
                errors += 1
                continue
            ha, hb = _md5(a), _md5(b)
            if ha != hb:
                print(f"  [FAIL] DRIFT {name}: xeno-arch={ha} pages={hb}")
                errors += 1
            else:
                print(f"  [PASS] {name} ({ha[:12]})")

    print(f"\n=== ECOSYSTEM PARITY SUMMARY: errors={errors} ===")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
