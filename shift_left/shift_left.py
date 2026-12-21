#!/usr/bin/env python3
"""Zero-dependency XENO Ecosystem Shift-Left gate engine (Python 3 stdlib only).

Runs identically in local `.githooks/pre-commit` (`--mode pre-commit`) and in
GitHub Actions reusable workflow `bahira/.github/.github/workflows/shift-left.yml`
(`--mode ci`).

Blocking checks:
  1. Secrets & credential hygiene (private keys, GitHub PATs, AWS keys, token paths)
  2. Stray binaries / build artifacts & oversized files (> 5 MiB) unless allowlisted
  3. Clean-room MITNC-1.0 guard (allows explicit disclaimers like "zero MITNC-1.0")
  4. Global `-mavx512f` ban in build files & CI workflows (prevents SIGILL)
  5. GitHub Pages HTML/JS integrity (zero external CDN, balanced tags, assets, node --check)
  6. Python syntax (`py_compile`) + optional zero-NumPy import guard
  7. Optional fast C99 `-fsyntax-only -Wall -Wextra -Werror` syntax checks

Non-blocking warnings:
  - Missing `Honest Limits` section in root README.md (informational)
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Regexes constructed via string concatenation so this file never self-triggers.
_SECRET_PATTERNS = [
    ("private_key", re.compile("-----BEGIN " + r"(?:RSA|EC|OPENSSH|PGP) PRIVATE KEY-----")),
    ("github_pat_classic", re.compile(r"\bgh" + r"p_[A-Za-z0-9]{36}\b")),
    ("github_pat_fine", re.compile(r"\bgithub_" + r"pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAK" + r"IA[0-9A-Z]{16}\b")),
    ("vm_token_path", re.compile("/opt/" + "antigravity/tokens")),
]

_STRAY_EXTS = (".so", ".dll", ".dylib", ".o", ".obj", ".a", ".exe", ".pyc", ".out")
_STRAY_NAMES = {"prof2.out"}
_MAX_BYTES_DEFAULT = 5 * 1024 * 1024  # 5 MiB

_BUILD_FILES_AVX512 = {"makefile", "cmakelists.txt", "setup.py", "pyproject.toml"}
_CLEANROOM_MARKER = "MIT" + "NC-1.0"
_CLEANROOM_ALLOWED_CTX = re.compile(
    r"(zero|no|without|avoid|never|clean[- ]room|non[- ]copied|not\s+copied|disclaimer|license\s+guard|guard|ban)",
    re.I,
)
_MAVX_TOKEN = "-mavx" + "512f"
_WEIRD_MARKER = "alesha-pro/" + "weird-silicon"

_PAGES_CANDIDATES = ("index.html", "docs/index.html")
_CORE_TAGS = ("html", "head", "body", "main", "style", "script", "header", "footer")


def _load_config(repo: Path) -> Dict:
    cfg_path = repo / ".shift-left.json"
    if not cfg_path.exists():
        return {}
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def _match_any(rel: str, patterns: List[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(rel, pat) or rel == pat:
            return True
    return False


def _git_files(repo: Path, mode: str) -> List[str]:
    if mode == "pre-commit":
        r = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            cwd=repo, capture_output=True, text=True,
        )
        staged = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
        if staged:
            return staged
    r = subprocess.run(
        ["git", "ls-files"], cwd=repo, capture_output=True, text=True, check=False
    )
    if r.returncode != 0:
        return []
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def _is_binary_bytes(data: bytes) -> bool:
    return b"\x00" in data[:4096]


def _read_text_safe(path: Path) -> Optional[str]:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if _is_binary_bytes(raw):
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="ignore")


def check_secrets(repo: Path, files: List[str], skip: List[str]) -> Tuple[List[str], List[str]]:
    errs: List[str] = []
    for rel in files:
        if _match_any(rel, skip) or rel.endswith("shift_left.py"):
            continue
        p = repo / rel
        if not p.is_file() or p.stat().st_size > 2 * 1024 * 1024:
            continue
        txt = _read_text_safe(p)
        if txt is None:
            continue
        for label, rx in _SECRET_PATTERNS:
            if rx.search(txt):
                errs.append(f"{rel}: potential secret ({label})")
    return errs, []


def check_binaries(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    errs: List[str] = []
    allow = cfg.get("allow_binaries", [])
    max_bytes = int(cfg.get("max_file_bytes", _MAX_BYTES_DEFAULT))
    for rel in files:
        if _match_any(rel, allow):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        low = rel.lower()
        base = os.path.basename(low)
        if base in _STRAY_NAMES or low.endswith(_STRAY_EXTS):
            errs.append(f"{rel}: stray build/binary artifact (allowlist in .shift-left.json if intentional)")
            continue
        sz = p.stat().st_size
        if sz > max_bytes:
            errs.append(f"{rel}: {sz / (1024*1024):.2f} MiB exceeds {max_bytes / (1024*1024):.1f} MiB limit")
    return errs, []


def check_cleanroom(repo: Path, files: List[str], skip: List[str]) -> Tuple[List[str], List[str]]:
    errs: List[str] = []
    warns: List[str] = []
    for rel in files:
        if _match_any(rel, skip) or rel.endswith("shift_left.py"):
            continue
        p = repo / rel
        if not p.is_file() or p.stat().st_size > 2 * 1024 * 1024:
            continue
        txt = _read_text_safe(p)
        if txt is None:
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            if _CLEANROOM_MARKER in line and not _CLEANROOM_ALLOWED_CTX.search(line):
                errs.append(f"{rel}:{lineno}: disallowed {_CLEANROOM_MARKER} reference outside disclaimer")
            elif _WEIRD_MARKER in line and not _CLEANROOM_ALLOWED_CTX.search(line):
                warns.append(f"{rel}:{lineno}: mentions {_WEIRD_MARKER} (verify clean-room status)")
    return errs, warns


def check_avx512_flags(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    if cfg.get("allow_avx512", False):
        return [], []
    skip = cfg.get("skip_avx512_paths", [])
    errs: List[str] = []
    for rel in files:
        if _match_any(rel, skip) or rel.endswith("shift_left.py"):
            continue
        low = rel.lower()
        base = os.path.basename(low)
        is_build = base in _BUILD_FILES_AVX512 or low.endswith(".cmake")
        is_wf = low.startswith(".github/workflows/") and low.endswith((".yml", ".yaml"))
        if not (is_build or is_wf):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        txt = _read_text_safe(p)
        if txt is None:
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("#"):
                continue
            if _MAVX_TOKEN in line:
                errs.append(f"{rel}:{lineno}: global {_MAVX_TOKEN} banned (use runtime CPU dispatch)")
    return errs, []


def check_pages_html(repo: Path, cfg: Dict) -> Tuple[List[str], List[str]]:
    if cfg.get("allow_cdn", False):
        return [], []
    skip = cfg.get("skip_pages", [])
    errs: List[str] = []
    warns: List[str] = []
    has_node = shutil.which("node") is not None
    for rel in _PAGES_CANDIDATES:
        if _match_any(rel, skip):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        html = _read_text_safe(p)
        if html is None:
            continue
        ext_cdn = re.findall(r'<(?:script|link)[^>]+(?:src|href)=["\']https?://[^"\']+', html, re.I)
        if ext_cdn:
            errs.append(f"{rel}: external CDN reference(s) found: {ext_cdn[0][:80]}")
        for tag in _CORE_TAGS:
            opens = len(re.findall(rf"<{tag}[\s>]", html, re.I))
            closes = len(re.findall(rf"</{tag}>", html, re.I))
            if opens != closes:
                errs.append(f"{rel}: unbalanced <{tag}> ({opens} open vs {closes} close)")
        from urllib.parse import unquote
        for _, target in re.findall(r'(href|src)="([^"]+)"', html):
            if target.startswith(("http://", "https://", "#", "mailto:", "data:", "${")):
                continue
            clean = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if clean and not (p.parent / clean).exists():
                errs.append(f"{rel}: missing local asset {target!r}")
        if has_node:
            for idx, script in enumerate(re.findall(r"<script[^>]*>(.*?)</script>", html, re.S | re.I)):
                if not script.strip():
                    continue
                with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                    tf.write(script)
                    tmp_path = tf.name
                try:
                    r = subprocess.run(["node", "--check", tmp_path], capture_output=True, text=True)
                    if r.returncode != 0:
                        errs.append(f"{rel}: inline script #{idx} JS syntax error: {r.stderr.strip()[:160]}")
                finally:
                    Path(tmp_path).unlink(missing_ok=True)
        elif re.search(r"<script[^>]*>.*?</script>", html, re.S | re.I):
            warns.append(f"{rel}: node not on PATH; skipped inline JS syntax check")
    return errs, warns


def check_python(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    skip = cfg.get("skip_python_paths", [])
    errs: List[str] = []
    warns: List[str] = []
    for rel in files:
        if not rel.endswith(".py") or _match_any(rel, skip):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        try:
            with tempfile.NamedTemporaryFile(suffix=".pyc", delete=False) as tf:
                cfile = tf.name
            try:
                py_compile.compile(str(p), cfile=cfile, doraise=True)
            finally:
                Path(cfile).unlink(missing_ok=True)
        except (py_compile.PyCompileError, SyntaxError, UnicodeDecodeError) as exc:
            errs.append(f"{rel}: Python syntax error: {str(exc)[:180]}")

    no_np = cfg.get("no_numpy_import_check")
    if no_np:
        env = dict(os.environ)
        src_dir = repo / "src"
        if src_dir.is_dir():
            env["PYTHONPATH"] = str(src_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        code = f"import sys; sys.modules['numpy']=None; import {no_np}; print('OK')"
        r = subprocess.run([sys.executable, "-c", code], cwd=repo, env=env, capture_output=True, text=True)
        if r.returncode != 0:
            errs.append(f"no_numpy_import_check({no_np}): failed without numpy: {r.stderr.strip()[:200]}")
    return errs, warns


def check_c_syntax(repo: Path, cfg: Dict) -> Tuple[List[str], List[str]]:
    checks = cfg.get("c_syntax_checks", [])
    if not checks:
        return [], []
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        return [], ["cc/gcc not on PATH; skipped c_syntax_checks"]
    errs: List[str] = []
    for entry in checks:
        src = entry["file"]
        flags = entry.get("flags", ["-std=c99", "-Wall", "-Wextra", "-Werror"])
        p = repo / src
        if not p.is_file():
            errs.append(f"c_syntax_check missing file: {src}")
            continue
        cmd = [cc, "-fsyntax-only", *flags, str(p)]
        r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True)
        if r.returncode != 0:
            errs.append(f"{src}: C syntax check failed: {(r.stderr or r.stdout).strip()[:220]}")
    return errs, []


def check_readme_advisory(repo: Path) -> Tuple[List[str], List[str]]:
    warns: List[str] = []
    readme = repo / "README.md"
    if readme.is_file():
        txt = _read_text_safe(readme) or ""
        if "honest limit" not in txt.lower() and "what is proven" not in txt.lower():
            warns.append("README.md: consider adding an 'Honest Limits' section")
    return [], warns


def main() -> int:
    ap = argparse.ArgumentParser(description="XENO Ecosystem Shift-Left gate runner")
    ap.add_argument("--mode", choices=("pre-commit", "ci"), default="ci")
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    cfg = _load_config(repo)
    skip = cfg.get("skip_paths", [])
    files = _git_files(repo, args.mode)

    results = [
        ("secrets", *check_secrets(repo, files, skip)),
        ("binaries", *check_binaries(repo, files, cfg)),
        ("cleanroom", *check_cleanroom(repo, files, skip)),
        ("avx512-ban", *check_avx512_flags(repo, files, cfg)),
        ("pages-html", *check_pages_html(repo, cfg)),
        ("python", *check_python(repo, files, cfg)),
        ("c-syntax", *check_c_syntax(repo, cfg)),
        ("readme-note", *check_readme_advisory(repo)),
    ]

    total_err = 0
    total_warn = 0
    print(f"=== XENO Shift-Left [{args.mode}] {repo.name} ({len(files)} files) ===")
    for name, errs, warns in results:
        status = "FAIL" if errs else ("WARN" if warns else "PASS")
        print(f"  [{status:4s}] {name:12s} errors={len(errs)} warnings={len(warns)}")
        for e in errs:
            print(f"         ERROR: {e}")
        for w in warns:
            print(f"         WARN : {w}")
        total_err += len(errs)
        total_warn += len(warns)

    print(f"=== SUMMARY: errors={total_err} warnings={total_warn} ===")
    return 1 if total_err > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
