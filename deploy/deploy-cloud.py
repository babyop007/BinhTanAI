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


def _save_cloud_login_credentials(admin_pw: str, staff_pw: str) -> Path:
    data_dir = Path(os.getenv("LOCALAPPDATA", Path.home())) / "BinhTanAI"
    data_dir.mkdir(parents=True, exist_ok=True)
    out = data_dir / "cloud-admin-login.txt"
    fd = os.open(str(out), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, f"admin = {admin_pw}\nstaff = {staff_pw}\n".encode("utf-8"))
    finally:
        os.close(fd)
    return out


def ensure_render_free_service(
    api_key: str,
    gateway_secret: str,
    gemini_key: str,
    public_origin: str,
    mongo_url: str = "",
    image_path: str = "ghcr.io/babyop007/binhtan-ai-vm:latest",
) -> tuple[str, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=25, headers=headers) as client:
        existing = client.get("https://api.render.com/v1/services?name=binhtan-ai-vm&limit=5")
        existing.raise_for_status()
        for row in existing.json():
            svc = row.get("service", row)
            if svc.get("type") == "web_service" and svc.get("name") == "binhtan-ai-vm":
                url = (svc.get("serviceDetails") or {}).get("url", "")
                print(f"Reusing existing Render service: {svc['id']} -> {url}")
                return svc["id"], url

        owners_res = client.get("https://api.render.com/v1/owners?limit=5")
        owners_res.raise_for_status()
        owners = owners_res.json()
        if not owners:
            raise RuntimeError("Không tìm thấy Render owner/workspace trong tài khoản.")
        owner_id = owners[0]["owner"]["id"]

        admin_pw = secrets.token_urlsafe(12)
        staff_pw = secrets.token_urlsafe(12)
        login_file = _save_cloud_login_credentials(admin_pw, staff_pw)
        print(f"Saved initial cloud admin/staff login credentials to {login_file}")

        env_map = {
            "BVBT_GATEWAY_SECRET": gateway_secret,
            "BVBT_TRUST_PROXY": "1",
            "BVBT_CLOUD": "1",
            "BVBT_ALLOWED_HOSTS": "*",
            "BVBT_ADMIN_PASSWORD": admin_pw,
            "BVBT_STAFF_PASSWORD": staff_pw,
        }
        if public_origin:
            env_map["BVBT_PUBLIC_ORIGINS"] = public_origin
        if gemini_key:
            env_map["GEMINI_API_KEY"] = gemini_key
        if mongo_url:
            env_map["BVBT_MONGO_URL"] = mongo_url
        env_vars = [{"key": k, "value": v} for k, v in env_map.items()]

        payload = {
            "type": "web_service",
            "name": "binhtan-ai-vm",
            "ownerId": owner_id,
            "image": {"ownerId": owner_id, "imagePath": image_path},
            "envVars": env_vars,
            "serviceDetails": {
                "runtime": "image",
                "plan": "free",
                "region": "singapore",
                "healthCheckPath": "/healthz",
            },
        }
        resp = client.post("https://api.render.com/v1/services", json=payload)
        if resp.status_code == 400 and any(tok in resp.text for tok in ("imagePath", "env")):
            fallback = {
                "type": "web_service",
                "name": "binhtan-ai-vm",
                "ownerId": owner_id,
                "imagePath": image_path,
                "envVars": env_vars,
                "serviceDetails": {
                    "env": "image",
                    "plan": "free",
                    "region": "singapore",
                    "healthCheckPath": "/healthz",
                },
            }
            resp = client.post("https://api.render.com/v1/services", json=fallback)
        resp.raise_for_status()
        data = resp.json()
        svc = data.get("service", data)
        svc_id = svc["id"]
        svc_url = (svc.get("serviceDetails") or {}).get("url", "")
        print(f"Created Render Free web service: {svc_id} -> {svc_url}")
        return svc_id, svc_url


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
        if "BVBT_ADMIN_PASSWORD" not in existing or "BVBT_STAFF_PASSWORD" not in existing:
            admin_pw = existing.get("BVBT_ADMIN_PASSWORD") or secrets.token_urlsafe(12)
            staff_pw = existing.get("BVBT_STAFF_PASSWORD") or secrets.token_urlsafe(12)
            login_file = _save_cloud_login_credentials(admin_pw, staff_pw)
            updates["BVBT_ADMIN_PASSWORD"] = admin_pw
            updates["BVBT_STAFF_PASSWORD"] = staff_pw
            print(f"Saved initial cloud admin/staff login credentials to {login_file}")
        if "BVBT_DATA_KEY" not in existing:
            updates["BVBT_DATA_KEY"] = secrets.token_hex(32)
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
    parser.add_argument("--create-render-free", action="store_true", help="Provision or reuse binhtan-ai-vm on Render Free (ghcr.io/babyop007/binhtan-ai-vm:latest)")
    parser.add_argument("--public-origin", default="", help="Public Cloudflare Worker origin for BVBT_PUBLIC_ORIGINS")
    parser.add_argument("--mongo-url", default="", help="Optional MongoDB Atlas URL (or env BVBT_MONGO_URL)")
    parser.add_argument("--skip-smoke", action="store_true", help="Skip live HTTP verification after deploy")
    args = parser.parse_args()

    if args.sync_assets:
        sync_assets()
        if not args.vm_url and not args.render_service_id and not args.create_render_free:
            return

    render_key = (args.render_api_key or os.getenv("RENDER_API_KEY") or "").strip()
    mongo_url = (args.mongo_url or os.getenv("BVBT_MONGO_URL") or "").strip()
    gateway_secret = (args.gateway_secret or os.getenv("BVBT_GATEWAY_SECRET") or "").strip() or secrets.token_hex(32)
    gemini_key = read_gemini_key_in_memory()

    vm_url = args.vm_url.strip().rstrip("/")
    render_service_id = args.render_service_id.strip()

    if args.create_render_free:
        if not render_key:
            raise SystemExit("Cần truyền --render-api-key (hoặc biến RENDER_API_KEY) khi dùng --create-render-free.")
        render_service_id, created_url = ensure_render_free_service(
            render_key,
            gateway_secret,
            gemini_key,
            args.public_origin.strip().rstrip("/"),
            mongo_url=mongo_url,
        )
        if not vm_url:
            vm_url = created_url.strip().rstrip("/")

    if not vm_url:
        raise SystemExit("Cần truyền --vm-url <https://...> để triển khai Cloudflare Worker.")

    sync_assets()
    wrangler_cmd = find_wrangler()
    cf_env = dict(os.environ)

    run_wrangler_secret(wrangler_cmd, "GATEWAY_SECRET", gateway_secret, cf_env)
    deployed_url = deploy_worker(wrangler_cmd, vm_url, cf_env)

    if render_service_id and render_key:
        origin = (args.public_origin or deployed_url).rstrip("/")
        configure_render_env(
            render_service_id,
            render_key,
            gateway_secret,
            gemini_key,
            origin,
            mongo_url=mongo_url,
        )
    else:
        print("Lưu ý: Đặt BVBT_GATEWAY_SECRET (trùng giá trị đã nạp lên Worker) và GEMINI_API_KEY trên máy ảo Docker.")

    if deployed_url and not args.skip_smoke:
        smoke_check(deployed_url)


if __name__ == "__main__":
    main()
