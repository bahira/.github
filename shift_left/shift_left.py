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
        ext_cdn: List[str] = []
        for m in re.finditer(r'<(script|link)\b[^>]*>', html, re.I):
            tag_name = m.group(1).lower()
            tag_str = m.group(0)
            if not re.search(r'(?<![\w-])(?:src|href)\s*=\s*["\']?https?://', tag_str, re.I):
                continue
            if tag_name == "link":
                rel_m = re.search(r'(?<![\w-])rel\s*=\s*(?:["\']([^"\']*)["\']|([^\s>]+))', tag_str, re.I)
                if rel_m:
                    rel_val = (rel_m.group(1) if rel_m.group(1) is not None else rel_m.group(2)).strip().lower()
                    if rel_val == "canonical":
                        continue
            ext_cdn.append(tag_str)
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
        # Duplicate HTML id check (strip <script>/<style> so JS template strings never false-trigger)
        stripped = re.sub(r"<(?:script|style)[^>]*>.*?</(?:script|style)>", "", html, flags=re.S | re.I)
        stripped = re.sub(r"<!--.*?-->", "", stripped, flags=re.S)
        seen_ids: Dict[str, int] = {}
        for m in re.finditer(r'\bid\s*=\s*"([^"]+)"', stripped):
            id_val = m.group(1)
            seen_ids[id_val] = seen_ids.get(id_val, 0) + 1
        dups = sorted(k for k, v in seen_ids.items() if v > 1)
        if dups:
            errs.append(f"{rel}: duplicate HTML id(s): {', '.join(dups[:8])}")
        skipped_js = False
        for idx, sm in enumerate(re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.S | re.I)):
            attrs, script = sm.group(1), sm.group(2)
            if not script.strip():
                continue
            type_m = re.search(r'(?<![\w-])type\s*=\s*(?:["\']([^"\']*)["\']|([^\s>]+))', attrs, re.I)
            script_type = (
                (type_m.group(1) if type_m.group(1) is not None else type_m.group(2)).split(";", 1)[0].strip().lower()
                if type_m else ""
            )
            if script_type in ("application/ld+json", "application/json"):
                try:
                    json.loads(script)
                except ValueError as exc:
                    errs.append(f"{rel}: inline script #{idx} invalid JSON ({script_type}): {str(exc)[:160]}")
                continue
            if not has_node:
                skipped_js = True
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
        if skipped_js:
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


def _wasm_import_count(data: bytes) -> Optional[int]:
    """Return number of imports in a wasm binary (section id 2), or None if malformed."""
    if len(data) < 8 or data[:4] != b"\x00asm":
        return None
    pos = 8
    n_bytes = len(data)

    def read_leb() -> Optional[int]:
        nonlocal pos
        res = 0
        shift = 0
        while pos < n_bytes:
            b = data[pos]
            pos += 1
            res |= (b & 0x7F) << shift
            if not (b & 0x80):
                return res
            shift += 7
            if shift > 35:
                return None
        return None

    while pos < n_bytes:
        sec_id = data[pos]
        pos += 1
        sec_size = read_leb()
        if sec_size is None or pos + sec_size > n_bytes:
            return None
        sec_end = pos + sec_size
        if sec_id == 2:  # Import section
            cnt = read_leb()
            return cnt
        pos = sec_end
    return 0


def check_wasm_zero_imports(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    allow = cfg.get("allow_wasm_imports", [])
    errs: List[str] = []
    for rel in files:
        if not rel.lower().endswith(".wasm") or _match_any(rel, allow):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        imp_cnt = _wasm_import_count(data)
        if imp_cnt is None:
            errs.append(f"{rel}: malformed WASM binary header/section")
        elif imp_cnt > 0:
            errs.append(f"{rel}: {imp_cnt} JS import(s) found (expected 0; allowlist in .shift-left.json if intentional)")
    return errs, []


def check_js_syntax(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    skip = cfg.get("skip_paths", [])
    js_files = [
        rel for rel in files
        if rel.lower().endswith(".js") and "node_modules/" not in rel and not _match_any(rel, skip)
    ]
    if not js_files:
        return [], []
    if shutil.which("node") is None:
        return [], [f"node not on PATH; skipped js-syntax check ({len(js_files)} file(s))"]
    errs: List[str] = []
    for rel in js_files:
        p = repo / rel
        if not p.is_file():
            continue
        r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
        if r.returncode != 0:
            errs.append(f"{rel}: JS syntax error: {(r.stderr or r.stdout).strip()[:180]}")
    return errs, []


def _strip_lean_comments(src: str) -> str:
    # Remove nested /- ... -/ block comments and -- ... line comments
    out: List[str] = []
    i = 0
    n = len(src)
    depth = 0
    while i < n:
        if depth == 0 and src[i : i + 2] == "--":
            j = src.find("\n", i)
            if j == -1:
                break
            out.append("\n")
            i = j + 1
        elif src[i : i + 2] == "/-":
            depth += 1
            i += 2
        elif depth > 0 and src[i : i + 2] == "-/":
            depth -= 1
            i += 2
        else:
            if depth == 0:
                out.append(src[i])
            elif src[i] == "\n":
                out.append("\n")
            i += 1
    return "".join(out)


def check_lean4_integrity(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    skip = cfg.get("skip_paths", [])
    errs: List[str] = []
    for rel in files:
        if not rel.lower().endswith(".lean") or _match_any(rel, skip):
            continue
        p = repo / rel
        if not p.is_file():
            continue
        txt = _read_text_safe(p)
        if txt is None:
            continue
        cleaned = _strip_lean_comments(txt)
        for lineno, line in enumerate(cleaned.splitlines(), 1):
            if re.search(r"\bsorry\b", line):
                errs.append(f"{rel}:{lineno}: Lean 4 'sorry' placeholder forbidden")
            if re.search(r"\baxiom\b", line):
                errs.append(f"{rel}:{lineno}: Lean 4 'axiom' declaration forbidden")
    return errs, []


def check_readme_advisory(repo: Path) -> Tuple[List[str], List[str]]:
    warns: List[str] = []
    readme = repo / "README.md"
    if readme.is_file():
        txt = _read_text_safe(readme) or ""
        if "honest limit" not in txt.lower() and "what is proven" not in txt.lower():
            warns.append("README.md: consider adding an 'Honest Limits' section")
    return [], warns


def _detect_repo_license(repo: Path, cfg: Dict) -> str:
    explicit = str(cfg.get("license") or "").strip()
    if explicit:
        return explicit.upper()
    for fname in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        p = repo / fname
        if p.is_file():
            txt = (_read_text_safe(p) or "")[:800].upper()
            if "AFFERO" in txt:
                return "AGPL-3.0"
            if "APACHE LICENSE" in txt:
                return "APACHE-2.0"
            if "MIT LICENSE" in txt or "PERMISSION IS HEREBY GRANTED, FREE OF CHARGE" in txt:
                return "MIT"
            if "GNU GENERAL PUBLIC LICENSE" in txt:
                return "GPL"
    for fname in ("pyproject.toml", "package.json"):
        p = repo / fname
        if p.is_file():
            txt = (_read_text_safe(p) or "")[:2000].upper()
            if "AGPL" in txt:
                return "AGPL-3.0"
            if "APACHE-2.0" in txt or "APACHE 2.0" in txt:
                return "APACHE-2.0"
            if re.search(r'["\']MIT["\']', txt):
                return "MIT"
    return "UNKNOWN"


_LIC_SRC_EXTS = (".c", ".h", ".cpp", ".cu", ".py", ".rs", ".ts", ".js", ".xl", ".s", ".sh", ".cmake")
_LIC_SRC_NAMES = {"makefile", "cmakelists.txt", "pyproject.toml", "package.json"}
# Regexes built via concatenation so shift_left.py never self-triggers.
_COPYLEFT_HDR_RX = re.compile(
    "(?:SPDX-License-Identifier:[^\\n]*(?:A?" + "GPL)"
    "|GNU " + "AFFERO GENERAL PUBLIC LICENSE"
    "|GNU " + "GENERAL PUBLIC LICENSE)",
    re.I,
)


_LIC_ALLOWED_CTX = re.compile(
    r"\b(?:zero|no|without|avoid|never|clean[- ]room|non[- ]copied|not\s+copied|disclaimer|guard|ban|license\s+check)\b",
    re.I,
)


def check_license_boundary(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    lic = _detect_repo_license(repo, cfg)
    if lic == "AGPL-3.0":
        return ["LICENSE: AGPL-3.0 is disallowed in XENO ecosystem (MIT-only policy)"], []
    if lic not in ("MIT", "APACHE-2.0"):
        return [], []
    allow_refs = cfg.get("allow_license_refs", [])
    errs: List[str] = []
    for rel in files:
        low = rel.lower()
        base = os.path.basename(low)
        if (
            rel.endswith("shift_left.py")
            or rel.endswith("test_shift_left.py")
            or low.startswith("docs/")
            or base.startswith("readme")
            or _match_any(rel, allow_refs)
        ):
            continue
        if not (low.endswith(_LIC_SRC_EXTS) or base in _LIC_SRC_NAMES):
            continue
        p = repo / rel
        if not p.is_file() or p.stat().st_size > 2 * 1024 * 1024:
            continue
        txt = _read_text_safe(p)
        if txt is None:
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            if _LIC_ALLOWED_CTX.search(line):
                continue
            if _COPYLEFT_HDR_RX.search(line):
                errs.append(f"{rel}:{lineno}: copyleft license marker inside {lic} repo")
    return errs, []


def _strip_c_comments(src: str) -> str:
    """Replace C/C++ comments with spaces while preserving newlines for line numbering."""
    out: List[str] = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            j = src.find("\n", i)
            if j == -1:
                break
            out.append("\n")
            i = j + 1
        elif ch == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            if j == -1:
                out.append("\n" * src[i:].count("\n"))
                break
            out.append("\n" * src[i : j + 2].count("\n"))
            i = j + 2
        elif ch in ('"', "'"):
            # Preserve string/char literals so comment tokens inside strings don't corrupt stripping
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = src[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


_LOCAL_INCLUDE_RX = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.M)
_FORBID_ENV_RX = re.compile(r"\b(?:std::)?(?:getenv|setenv|putenv)\s*\(")


def check_arch_dag(repo: Path, files: List[str], cfg: Dict) -> Tuple[List[str], List[str]]:
    """Opt-in C/C++ include-DAG cycle check, level monotonicity, and getenv ban."""
    dag_cfg = cfg.get("arch_dag")
    if not dag_cfg or not isinstance(dag_cfg, dict):
        return [], []

    errs: List[str] = []
    cycle_dirs = [str(d).strip("/") for d in dag_cfg.get("header_cycle_dirs", []) if str(d).strip("/")]
    header_levels: Dict[str, int] = {
        str(k): int(v) for k, v in (dag_cfg.get("header_levels") or {}).items()
    }
    forbid_env_pats: List[str] = [str(p) for p in dag_cfg.get("forbid_getenv_paths", [])]

    file_set = set(files)
    # Build header map for cycle checking and level validation
    target_headers = set()
    for rel in files:
        if not rel.endswith((".h", ".hpp")):
            continue
        if any(rel.startswith(d + "/") for d in cycle_dirs) or rel in header_levels:
            target_headers.add(rel)

    graph: Dict[str, List[str]] = {}
    for rel in sorted(target_headers):
        p = repo / rel
        if not p.is_file():
            continue
        raw = _read_text_safe(p)
        if raw is None:
            continue
        cleaned = _strip_c_comments(raw)
        base_dir = rel.rsplit("/", 1)[0] if "/" in rel else ""
        deps: List[str] = []
        seen_deps = set()
        for m in _LOCAL_INCLUDE_RX.finditer(cleaned):
            inc = m.group(1)
            resolved: Optional[str] = None
            cands = []
            if base_dir:
                cands.append(os.path.normpath(f"{base_dir}/{inc}").replace("\\", "/"))
            else:
                cands.append(os.path.normpath(inc).replace("\\", "/"))
            for d in cycle_dirs:
                cands.append(os.path.normpath(f"{d}/{inc}").replace("\\", "/"))
            for cand in cands:
                if cand in target_headers or cand in file_set:
                    resolved = cand
                    break
            if resolved is not None and resolved not in seen_deps:
                seen_deps.add(resolved)
                deps.append(resolved)
        graph[rel] = deps

    # Sub-rule 1: circular #include detection via deterministic 3-color DFS
    if cycle_dirs:
        cycle_headers = {h for h in target_headers if any(h.startswith(d + "/") for d in cycle_dirs)}
        state: Dict[str, int] = {}
        reported_cycles = set()

        def dfs(u: str, path: List[str]) -> None:
            state[u] = 1
            for v in graph.get(u, []):
                if v not in cycle_headers:
                    continue
                st = state.get(v, 0)
                if st == 1:
                    idx = path.index(v)
                    cyc = path[idx:] + [v]
                    # Canonicalize rotation so each cycle is reported once
                    core = cyc[:-1]
                    min_i = min(range(len(core)), key=lambda k: core[k])
                    canon = tuple(core[min_i:] + core[:min_i] + [core[min_i]])
                    if canon not in reported_cycles:
                        reported_cycles.add(canon)
                        errs.append(f"arch-dag: circular #include cycle: {' -> '.join(cyc)}")
                elif st == 0:
                    dfs(v, path + [v])
            state[u] = 2

        for h in sorted(cycle_headers):
            if state.get(h, 0) == 0:
                dfs(h, [h])

    # Sub-rule 2: strict header level monotonicity (level N may only include level < N)
    if header_levels:
        for rel in sorted(header_levels):
            lvl_n = header_levels[rel]
            for dep in graph.get(rel, []):
                if dep in header_levels:
                    lvl_m = header_levels[dep]
                    if lvl_m >= lvl_n:
                        errs.append(
                            f"{rel} (level {lvl_n}) includes {dep} (level {lvl_m}); expected strictly lower level"
                        )

    # Sub-rule 3: forbid getenv/setenv/putenv in pure kernel paths
    if forbid_env_pats:
        for rel in sorted(files):
            if not _match_any(rel, forbid_env_pats):
                continue
            p = repo / rel
            if not p.is_file():
                continue
            raw = _read_text_safe(p)
            if raw is None:
                continue
            cleaned = _strip_c_comments(raw)
            for lineno, line in enumerate(cleaned.splitlines(), 1):
                if _FORBID_ENV_RX.search(line):
                    errs.append(
                        f"{rel}:{lineno}: env-var call forbidden in pure kernel (inject config via DI)"
                    )

    return errs, []


def main() -> int:
    ap = argparse.ArgumentParser(description="XENO Ecosystem Shift-Left gate runner v2.2")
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
        ("license-mit", *check_license_boundary(repo, files, cfg)),
        ("avx512-ban", *check_avx512_flags(repo, files, cfg)),
        ("pages-html", *check_pages_html(repo, cfg)),
        ("wasm-0imp", *check_wasm_zero_imports(repo, files, cfg)),
        ("js-syntax", *check_js_syntax(repo, files, cfg)),
        ("lean4", *check_lean4_integrity(repo, files, cfg)),
        ("python", *check_python(repo, files, cfg)),
        ("c-syntax", *check_c_syntax(repo, cfg)),
        ("arch-dag", *check_arch_dag(repo, files, cfg)),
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
