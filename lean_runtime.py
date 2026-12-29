"""Nạp bảng quyết định đã được Lean kiểm chứng. Không gửi dữ liệu hội thoại cho Lean."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path

LEAN_FILE = Path(__file__).resolve().parent / "lean" / "Policy.lean"
EVIDENCE_FILE = LEAN_FILE.with_name("Evidence.lean")
_LOCK = threading.Lock()
_STATE = {}
_EXPECTED = ("block", "repair", "pass", "pass")
_ACTIONS = tuple("block" if n & 64 else "pass" if (n & 7) == 7 else
                 "repair" if (n & 56) == 56 else "block" for n in range(128))


def _executable():
    explicit = os.getenv("BVBT_LEAN_BIN")
    if explicit:
        return shutil.which(explicit)
    local = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Programs/BinhTanAI/lean-4.37.1-windows/bin/lean.exe"
    return str(local) if local.is_file() else shutil.which("lean")


def _revision(binary):
    try:
        return (binary, Path(binary).stat().st_mtime_ns, LEAN_FILE.stat().st_mtime_ns,
                EVIDENCE_FILE.stat().st_mtime_ns)
    except (OSError, TypeError):
        return None


def lean_status():
    exe = _executable()
    state = _STATE
    verified = bool(state.get("ok") and state["revision"] == _revision(exe))
    return {"configured": bool(exe), "binary": Path(exe).name if exe else "",
            "envVar": "BVBT_LEAN_BIN hoặc Lean 4 trong PATH", "verified": verified,
            "file": "lean/Policy.lean", "evidencePolicy": "lean/Evidence.lean",
            "fileExists": LEAN_FILE.is_file() and EVIDENCE_FILE.is_file(), "evidenceCases": 128 if verified else 0,
            "note": "Đã kiểm chứng quy tắc lịch hẹn, ý định, nguồn và xung đột." if verified else
                    "Chưa kiểm chứng được quy tắc. Tạm chặn bản sửa tự động."}


def lean_check(timeout: int = 60, *, refresh=True):
    global _STATE
    with _LOCK:
        binary = _executable()
        revision = _revision(binary)
        if refresh or not _STATE or revision != _STATE.get("revision"):
            ran, ok, table = False, False, ()
            detail = "Thiếu Lean 4 hoặc tệp quy tắc."
            if revision:
                try:
                    proc = subprocess.run([binary, "-DwarningAsError=true", str(LEAN_FILE)],
                        cwd=LEAN_FILE.parent, timeout=timeout, capture_output=True, encoding="utf-8",
                        errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    ran = True
                    table = tuple(proc.stdout.strip().split()[1:])
                    ok = (proc.returncode == 0 and proc.stdout.startswith("BTAI_REPLY ")
                          and table == _EXPECTED and revision == _revision(binary))
                    if ok:
                        proc = subprocess.run([binary, "-DwarningAsError=true", str(EVIDENCE_FILE)],
                            cwd=EVIDENCE_FILE.parent, timeout=timeout, capture_output=True, encoding="utf-8",
                            errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                        table = tuple(proc.stdout.strip().split()[1:])
                        ok = (proc.returncode == 0 and proc.stdout.startswith("BTAI_EVIDENCE ")
                              and table == _ACTIONS and revision == _revision(binary))
                    detail = ("Đạt quy tắc lịch hẹn và 128 tổ hợp kiểm tra bản gốc, bản sửa và xung đột." if ok else
                              (proc.stdout + proc.stderr).strip()[:600] or "Bảng quyết định không hợp lệ.")
                except (subprocess.SubprocessError, OSError) as exc:
                    detail = f"Lỗi khi chạy Lean 4 ({type(exc).__name__})."
            _STATE = dict(revision=revision, ran=ran, ok=ok, detail=detail, table=table if ok else ())
        return {**lean_status(), **{k: _STATE[k] for k in ("ok", "ran", "detail")}}


def release_action(original_ok, repaired_ok, *, aligned=True, supported=True,
                   repair_aligned=True, repair_supported=True, conflict=False):
    state = _STATE
    if not state or state["revision"] != _revision(_executable()):
        lean_check(refresh=False)
        state = _STATE
    if not state["ok"]:
        # Vẫn trả hướng dẫn an toàn đã đạt ngay lần đầu, kể cả tình huống khẩn cấp.
        return ("pass" if original_ok and aligned and supported and not conflict else "block"), False
    flags = (original_ok, aligned, supported, repaired_ok, repair_aligned, repair_supported, conflict)
    index = sum(1 << i for i, flag in enumerate(flags) if flag)
    return state["table"][index], True
