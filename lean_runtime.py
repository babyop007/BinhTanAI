"""Nạp bảng quyết định đã được Lean kiểm chứng. Không gửi dữ liệu hội thoại cho Lean."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path

LEAN_FILE = Path(__file__).resolve().parent / "lean" / "Policy.lean"
_LOCK = threading.Lock()
_STATE = {}
_EXPECTED = ("block", "repair", "pass", "pass")


def _executable():
    explicit = os.getenv("BVBT_LEAN_BIN")
    if explicit:
        return shutil.which(explicit)
    local = Path(os.getenv("LOCALAPPDATA", Path.home())) / "Programs/BinhTanAI/lean-4.37.1-windows/bin/lean.exe"
    return str(local) if local.is_file() else shutil.which("lean")


def _revision(binary):
    try:
        return binary, Path(binary).stat().st_mtime_ns, LEAN_FILE.stat().st_mtime_ns
    except (OSError, TypeError):
        return None


def lean_status():
    exe = _executable()
    state = _STATE
    verified = bool(state.get("ok") and state["revision"] == _revision(exe))
    return {"configured": bool(exe), "binary": Path(exe).name if exe else "",
            "envVar": "BVBT_LEAN_BIN hoặc Lean 4 trong PATH", "verified": verified,
            "file": "lean/Policy.lean", "fileExists": LEAN_FILE.is_file(),
            "note": "Đã kiểm chứng quy tắc lịch hẹn và bảng quyết định Rattle." if verified else
                    "Chưa kiểm chứng được quy tắc. Tạm chặn bản sửa tự động."}


def lean_check(timeout: int = 60, *, refresh=True):
    global _STATE
    with _LOCK:
        binary = _executable()
        revision = _revision(binary)
        if refresh or not _STATE or revision != _STATE.get("revision"):
            ran, ok, table = False, False, ()
            detail = "Thiếu Lean 4 hoặc lean/Policy.lean."
            if revision:
                try:
                    proc = subprocess.run([binary, "-DwarningAsError=true", str(LEAN_FILE)],
                        cwd=LEAN_FILE.parent, timeout=timeout, capture_output=True, encoding="utf-8",
                        errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    ran = True
                    table = tuple(proc.stdout.strip().split()[1:])
                    ok = (proc.returncode == 0 and proc.stdout.startswith("BTAI_REPLY ")
                          and table == _EXPECTED and revision == _revision(binary))
                    detail = ("Quy tắc lịch hẹn và 4 trường hợp trả lời đều đạt." if ok else
                              (proc.stdout + proc.stderr).strip()[:600] or "Bảng quyết định không hợp lệ.")
                except (subprocess.SubprocessError, OSError) as exc:
                    detail = f"Lỗi khi chạy Lean 4 ({type(exc).__name__})."
            _STATE = dict(revision=revision, ran=ran, ok=ok, detail=detail, table=table if ok else ())
        return {**lean_status(), **{k: _STATE[k] for k in ("ok", "ran", "detail")}}


def release_action(original_ok, repaired_ok):
    state = _STATE
    if not state or state["revision"] != _revision(_executable()):
        lean_check(refresh=False)
        state = _STATE
    if not state["ok"]:
        # Vẫn trả hướng dẫn an toàn đã đạt ngay lần đầu, kể cả tình huống khẩn cấp.
        return ("pass" if original_ok else "block"), False
    index = 2 * int(bool(original_ok)) + int(bool(repaired_ok))
    return state["table"][index], True
