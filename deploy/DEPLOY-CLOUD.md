# Triển khai Bình Tân AI lên Cloudflare + Máy ảo đám mây (Web VM)

## Kiến trúc 2 tầng

1. **Cloudflare Workers Free (`deploy/cloudflare-worker/`)** — `https://binhtan-ai.<account>.workers.dev`
   - Phục vụ giao diện React + Three.js 3D tại edge Cloudflare (0đ, HTTPS sẵn).
   - Chuyển tiếp `/api/*`, `/claude-ai`, `/healthz` tới máy ảo backend kèm header bảo vệ `X-BT-Gateway-Key`.
   - Tự thử lại 1 lần khi máy ảo đang thức dậy từ trạng thái ngủ (`502`/`503`/`504`).
   - Cron Trigger mỗi 12 phút (`*/12 * * * *`) gửi ping `/healthz` để giữ máy ảo luôn sẵn sàng.

2. **Máy ảo Docker Linux (`Dockerfile` + `.github/workflows/build-vm-image.yml`)**
   - Chạy toàn bộ source Python FastAPI của **Bình Tân AI**.
   - **MongoDB 7.0** tích hợp sẵn (`/opt/mongodb/bin/mongod`) hoặc kết nối **MongoDB Atlas** qua biến môi trường `BVBT_MONGO_URL`.
   - **Lean 4.37.1** (`/opt/lean/bin/lean`) kiểm chứng `lean/Policy.lean` ngay lúc build Docker và lúc khởi động app.
   - **Rattle** (`claude_verify.py`) chặn mọi phản hồi sai/thiếu nguồn trước khi trả về.
   - **Gemini Decision** (`gemini-3.1-flash-lite`) đọc từ `GEMINI_API_KEY` (hoặc `GOOGLE_API_KEY`).
   - **MiniLM ONNX** (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`) tải tự động và xác thực SHA-256 lúc build image.
   - **Mã hóa dữ liệu di động**: trên Linux dùng `AES-256-GCM` (`cryptography`); trên Windows giữ nguyên **DPAPI** (`win32crypt`).

## Cách triển khai nhanh

### 1. Đẩy source lên GitHub để build & xuất Docker image tự động
```bash
git remote add origin https://github.com/babyop007/BinhTanAI.git
git push -u origin main
```
GitHub Actions sẽ tự build Docker image, kiểm thử trực tiếp **MongoDB + Lean 4 + Rattle**, và đẩy lên:
`ghcr.io/babyop007/binhtan-ai-vm:latest`.

### 2. Chạy máy ảo Docker (Render Free / VPS Linux)
Các biến môi trường chính trên máy ảo:
- `GEMINI_API_KEY`: khóa Gemini API (nếu không đặt sẽ dùng dữ liệu cục bộ + Rattle).
- `BVBT_GATEWAY_SECRET`: chuỗi bí mật dùng chung với Cloudflare Worker (`GATEWAY_SECRET`).
- `BVBT_PUBLIC_ORIGINS`: URL Worker, ví dụ `https://binhtan-ai.christina-web.workers.dev`.
- `BVBT_MONGO_URL`: *(tùy chọn)* chuỗi kết nối MongoDB Atlas M0 Free để dữ liệu bền vững vĩnh viễn khi container khởi động lại.
- `BVBT_ADMIN_PASSWORD` / `BVBT_STAFF_PASSWORD`: *(tùy chọn, ≥ 12 ký tự)* mật khẩu khởi tạo không ghi ra tệp.
- `BVBT_DATA_KEY`: *(tùy chọn)* khóa mã hóa AES-256-GCM cố định cho tài liệu nội bộ.

### 3. Triển khai Cloudflare Worker và nối với máy ảo
```powershell
python -X utf8 deploy/deploy-cloud.py --vm-url https://<url-may-ao>
```
Hoặc truyền thêm `--render-service-id <srv-...> --render-api-key <rnd_...>` để tự đồng bộ biến môi trường (`GEMINI_API_KEY`, `BVBT_GATEWAY_SECRET`, `BVBT_PUBLIC_ORIGINS`) và kích hoạt deploy Render.

### 4. Kiểm tra trạng thái sau khi triển khai
- Giao diện web: `https://binhtan-ai.<account>.workers.dev/`
- Trạng thái Worker + VM: `GET /api/cloud-status`
- Kiểm tra sức khỏe backend: `GET /healthz` (`ok`, `mongo`, `leanVerified`, `geminiConfigured`, `rattle`)
- Kiểm tra AI & Rattle: `POST /api/chat` với header `X-BT: 1`
