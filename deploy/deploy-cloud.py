"""Automated deploy helper for BinhTanAI (Cloudflare Worker + Linux Cloud VM)."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
WORKER_DIR = ROOT / "deploy" / "cloudflare-worker"
PUBLIC_DIR = WORKER_DIR / "public"
STATIC_DIR = ROOT / "static"
CACHED_WRANGLER = Path(
    r"C:\Users\ADMIN\.gemini\antigravity\scratch\christina-web\node_modules\.bin\wrangler.cmd"
)


def sync_assets() -> int:
    if PUBLIC_DIR.exists():
        shutil.rmtree(PUBLIC_DIR)
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in STATIC_DIR.rglob("*"):
        if item.is_dir() or ".bak" in item.name:
            continue
        rel = item.relative_to(STATIC_DIR)
        dst = PUBLIC_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel.as_posix() == "sw.js":
            sw = item.read_text(encoding="utf-8")
            sw = sw.replace(
                "Máy chủ cục bộ chưa sẵn sàng. Mở MO-BINH-TAN.cmd trên máy này rồi thử lại.",
                "Máy chủ Bình Tân AI đang khởi động hoặc mất kết nối mạng. Vui lòng thử lại sau vài giây.",
            )
            dst.write_text(sw, encoding="utf-8")
        else:
            shutil.copy2(item, dst)
        count += 1
    print(f"Synced {count} static assets to {PUBLIC_DIR}")
    return count


def find_wrangler() -> list[str]:
    found = shutil.which("wrangler")
    if found:
        return [found]
    if CACHED_WRANGLER.is_file():
        return [str(CACHED_WRANGLER)]
    npx = shutil.which("npx")
    if npx:
        return [npx, "wrangler"]
    raise RuntimeError("Không tìm thấy wrangler CLI (cài npm install -g wrangler hoặc đăng nhập qua christina-web).")


def read_gemini_key_in_memory() -> str:
    sys.path.insert(0, str(ROOT))
    try:
        import gemini_decision

        return gemini_decision.gemini_key() or ""
    except Exception:
        return ""


def configure_render_env(
    service_id: str,
    api_key: str,
    gateway_secret: str,
    gemini_key: str,
    public_origin: str,
    mongo_url: str = "",
) -> None:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    url = f"https://api.render.com/v1/services/{service_id}/env-vars"
    with httpx.Client(timeout=20) as client:
        cur = client.get(url, headers=headers)
        cur.raise_for_status()
        existing = {row["envVar"]["key"]: row["envVar"]["value"] for row in cur.json()}
        updates = {
            **existing,
            "BVBT_GATEWAY_SECRET": gateway_secret,
            "BVBT_TRUST_PROXY": "1",
            "BVBT_CLOUD": "1",
            "BVBT_ALLOWED_HOSTS": "*",
            "BVBT_PUBLIC_ORIGINS": public_origin,
        }
        if gemini_key:
            updates["GEMINI_API_KEY"] = gemini_key
        if mongo_url:
            updates["BVBT_MONGO_URL"] = mongo_url
        payload = [{"key": k, "value": v} for k, v in updates.items()]
        resp = client.put(url, headers=headers, json=payload)
        resp.raise_for_status()
        dep = client.post(f"https://api.render.com/v1/services/{service_id}/deploys", headers=headers, json={})
        dep.raise_for_status()
        print("Render environment updated & deploy triggered (secrets not printed).")


def run_wrangler_secret(wrangler_cmd: list[str], name: str, value: str, env: dict[str, str]) -> None:
    proc = subprocess.run(
        [*wrangler_cmd, "secret", "put", name],
        cwd=str(WORKER_DIR),
        input=value,
        text=True,
        capture_output=True,
        env=env,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"wrangler secret put {name} failed: {proc.stderr[-300:]}")
    print(f"Uploaded Cloudflare Worker secret: {name}")


def deploy_worker(wrangler_cmd: list[str], vm_url: str, env: dict[str, str]) -> str:
    args = [*wrangler_cmd, "deploy", "--var", f"BACKEND_VM_URL:{vm_url}"]
    proc = subprocess.run(
        args,
        cwd=str(WORKER_DIR),
        capture_output=True,
        text=True,
        env=env,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"wrangler deploy failed:\n{proc.stdout[-500:]}\n{proc.stderr[-500:]}")
    match = re.search(r"https://[a-z0-9.-]+\.workers\.dev", proc.stdout, re.I)
    deployed_url = match.group(0) if match else ""
    print(f"Cloudflare Worker deployed: {deployed_url or '(check wrangler output)'}")
    return deployed_url


def smoke_check(worker_url: str) -> None:
    base = worker_url.rstrip("/")
    with httpx.Client(timeout=30) as client:
        h = client.get(f"{base}/healthz")
        print("/healthz ->", h.status_code, h.text[:240])
        home = client.get(f"{base}/api/home")
        print("/api/home ->", home.status_code)
        vs = client.get(f"{base}/api/claude/verify/status")
        print("/api/claude/verify/status ->", vs.status_code, vs.text[:240])
        chat = client.post(
            f"{base}/api/chat",
            headers={"X-BT": "1", "Origin": base, "Content-Type": "application/json"},
            json={"q": "BHYT là gì?"},
        )
        print("/api/chat ->", chat.status_code, chat.text[:240])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-assets", action="store_true", help="Copy static/* into Cloudflare Worker public/")
    parser.add_argument("--vm-url", default="", help="HTTPS URL of the deployed Cloud VM backend")
    parser.add_argument("--gateway-secret", default="", help="Optional shared gateway secret (defaults to random 32-byte hex)")
    parser.add_argument("--render-service-id", default="", help="Optional Render service ID to configure via API")
    parser.add_argument("--render-api-key", default="", help="Optional Render API key (or env RENDER_API_KEY)")
    parser.add_argument("--public-origin", default="", help="Public Cloudflare Worker origin for BVBT_PUBLIC_ORIGINS")
    parser.add_argument("--mongo-url", default="", help="Optional MongoDB Atlas URL (or env BVBT_MONGO_URL)")
    parser.add_argument("--skip-smoke", action="store_true", help="Skip live HTTP verification after deploy")
    args = parser.parse_args()

    if args.sync_assets:
        sync_assets()
        if not args.vm_url and not args.render_service_id:
            return

    if not args.vm_url:
        raise SystemExit("Cần truyền --vm-url <https://...> để triển khai Cloudflare Worker.")

    sync_assets()
    wrangler_cmd = find_wrangler()
    gateway_secret = (args.gateway_secret or os.getenv("BVBT_GATEWAY_SECRET") or "").strip() or secrets.token_hex(32)
    cf_env = dict(os.environ)

    run_wrangler_secret(wrangler_cmd, "GATEWAY_SECRET", gateway_secret, cf_env)
    deployed_url = deploy_worker(wrangler_cmd, args.vm_url.rstrip("/"), cf_env)

    render_key = (args.render_api_key or os.getenv("RENDER_API_KEY") or "").strip()
    if args.render_service_id and render_key:
        gemini_key = read_gemini_key_in_memory()
        origin = (args.public_origin or deployed_url).rstrip("/")
        configure_render_env(
            args.render_service_id,
            render_key,
            gateway_secret,
            gemini_key,
            origin,
            mongo_url=(args.mongo_url or os.getenv("BVBT_MONGO_URL") or "").strip(),
        )
    else:
        print("Lưu ý: Đặt BVBT_GATEWAY_SECRET (trùng giá trị đã nạp lên Worker) và GEMINI_API_KEY trên máy ảo Docker.")

    if deployed_url and not args.skip_smoke:
        smoke_check(deployed_url)


if __name__ == "__main__":
    main()
