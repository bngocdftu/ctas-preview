# Trang quản trị nội dung CTAS (chat với Qwen)

Một tài khoản admin chat với agent để sửa hồ sơ giảng viên và thêm bài viết.

Agent **chỉ** gọi được các lệnh trong `tools/content/ctas.py`. Lệnh đó chuẩn hoá và kiểm tra dữ liệu theo `tools/content/CONTENT_RULES.md`. Dữ liệu sai quy tắc sẽ không được ghi.

## Cài đặt

Mặc định gọi `Qwen3.8-27B` trên cụm V100 qua swarm.ftds.online (`https://swarm.ftds.online/api`). Chỉ cần API key, lấy ở Settings > Account > API Keys. Đổi model hoặc địa chỉ bằng `LLM_MODEL`, `LLM_URL`.

1. Clone repo và cấp quyền push lên cả `origin` và `ftulabs` (deploy key hoặc token):
   ```bash
   git clone git@github.com:bngocdftu/ctas-preview.git webctas && cd webctas
   git remote add ftulabs git@github.com:ftulabs/ctas-preview.git
   pip install fastapi uvicorn httpx pillow python-multipart
   ```

2. Chạy trang quản trị:
   ```bash
   export ADMIN_PASSWORD='mật-khẩu-dài'
   export SESSION_SECRET="$(openssl rand -hex 32)"
   export LLM_API_KEY='sk-...'
   uvicorn tools.agent.server:app --host 127.0.0.1 --port 8080
   ```
   Đưa ra ngoài qua nginx/Caddy có HTTPS. Không mở thẳng cổng 8080 ra Internet.

## Cách dùng

- Gõ yêu cầu, đính kèm ảnh bằng 📎.
- **Xem thay đổi**: xem danh sách file đã sửa và kết quả kiểm tra.
- **Huỷ thay đổi**: bỏ mọi sửa đổi chưa đăng.
- **Đăng lên web**: kiểm tra lại, commit, rồi push lên `origin` và `ftulabs`. Còn lỗi thì không đăng.

## Thử lệnh trực tiếp (không cần model)

```bash
python3 tools/content/ctas.py check
python3 tools/content/ctas.py show-person le-hong-phuong
python3 tools/content/ctas.py update-person patch.json
python3 tools/content/ctas.py photo le-hong-phuong anh.jpg
python3 tools/content/ctas.py add-post bai.json anh1.jpg anh2.jpg
```
