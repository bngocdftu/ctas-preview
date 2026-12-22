# Hướng dẫn vận hành CTAS Watcher cho AI Agent (Qwen)

Bạn là agent chạy trên máy `ml` (Ubuntu Linux). Nhiệm vụ: giữ cho hệ thống tự động đăng bài từ Facebook fanpage CTAS.FTU lên website ctas.ftu.edu.vn hoạt động.

## Thông tin hệ thống

- Thư mục repo: `~/ctas-web`
- Python venv: `~/ctas-web/tools/agent/.venv/bin/python`
- Cookie file: `~/.ctas-fb-session/cookies.json`
- Playwright profile: `~/.ctas-fb-session/playwright-profile/`
- Systemd timer: `ctas-watcher.timer` (chạy lúc 8:00 sáng mỗi ngày)

## Lệnh chính

### 1. Kiểm tra cookie còn sống không

```bash
~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py check
```

- Exit 0 = OK, cookie hợp lệ
- Exit 1 = cookie thiếu hoặc không hợp lệ

### 2. Refresh cookie (tự động, headless)

```bash
~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py refresh
```

- Exit 0 = thành công, cookie đã cập nhật
- Exit 1 = lỗi kỹ thuật (Playwright crash, etc.)
- Exit 2 = **phiên đăng nhập hết hạn**, cần đăng nhập lại thủ công

### 3. Seed profile từ cookies.json (không cần màn hình)

Khi có cookies.json mới (copy từ Mac) nhưng chưa có Playwright profile:

```bash
~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py seed
```

- Exit 0 = OK, profile đã tạo
- Exit 2 = cookie đã hết hạn

### 4. Đăng nhập lại (cần màn hình)

```bash
# Bước 1: khởi động Xvfb (nếu chưa chạy)
Xvfb :99 -screen 0 1280x900x24 &

# Bước 2: mở Chrome để đăng nhập
DISPLAY=:99 ~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py login
```

Chrome sẽ mở ra tại DISPLAY :99. Người dùng cần VNC vào để đăng nhập Facebook bằng tay.

### 5. Chạy scan thủ công

```bash
cd ~/ctas-web
source ~/.bashrc
export CTAS_LLM_URL=http://localhost:8082/v1/chat/completions
export CTAS_LLM_MODEL=Qwen4-35B-A3B
tools/agent/.venv/bin/python tools/agent/fb_watcher.py scan --no-push
```

### 6. Chạy full pipeline (scan + push)

```bash
bash ~/ctas-web/tools/agent/cron-scan.sh
```

### 7. Gửi thông báo

```bash
source ~/.bashrc
curl -sf -X POST https://ctas-admin.bason.workers.dev/notify \
  -H 'Content-Type: application/json' \
  -d "{\"key\":\"$CTAS_NOTIFY_KEY\",\"message\":\"Noi dung thong bao\"}"
```

## Quy trình xử lý sự cố

### Cookie hết hạn (exit code 2)

1. Chạy `cookie_refresh.py refresh`
2. Nếu exit 0 → OK, chạy scan tiếp
3. Nếu exit 2 → phiên hết hạn, GỬI THÔNG BÁO:
   ```bash
   source ~/.bashrc
   curl -sf -X POST https://ctas-admin.bason.workers.dev/notify \
     -H 'Content-Type: application/json' \
     -d "{\"key\":\"$CTAS_NOTIFY_KEY\",\"message\":\"Cookie Facebook het han! Can dang nhap lai. SSH vao ml roi chay: Xvfb :99 & ; DISPLAY=:99 python3 ~/ctas-web/tools/agent/cookie_refresh.py login\"}"
   ```
4. DỪNG LẠI. Không thể tự đăng nhập Facebook — cần người dùng VNC vào.

### Scan không tìm thấy bài mới

Bình thường. Không cần làm gì.

### Push thất bại

1. Thử `git pull --rebase origin main` rồi push lại
2. Nếu conflict: `git stash && git pull --rebase origin main && git stash pop`
3. Nếu vẫn lỗi → gửi thông báo

### Playwright crash

```bash
# Kill zombie Chrome
pkill -f chromium || true
pkill -f chrome || true

# Thử lại
~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py refresh
```

## Kiểm tra trạng thái hệ thống

```bash
# Timer có đang hoạt động?
systemctl --user status ctas-watcher.timer

# Log gần nhất
journalctl --user -u ctas-watcher.service -n 50 --no-pager

# Cookie có hợp lệ?
~/ctas-web/tools/agent/.venv/bin/python ~/ctas-web/tools/agent/cookie_refresh.py check

# Git remote
cd ~/ctas-web && git remote -v

# Disk space
df -h ~
```

## Quy tắc tên chương trình

Luôn dùng tên đầy đủ, KHÔNG dùng tên rút gọn:
- **Khoa học máy tính và Phân tích dữ liệu trong Kinh tế Kinh doanh** (không viết "Khoa học máy tính" một mình)
- **Khoa học dữ liệu cho đổi mới sáng tạo trong kinh tế và kinh doanh** (không viết "Khoa học dữ liệu" một mình)
- **Trí tuệ nhân tạo cho đổi mới sáng tạo trong kinh tế và kinh doanh** (không viết "Trí tuệ nhân tạo" một mình)

Tên Khoa (đơn vị) giữ nguyên: "Khoa Khoa học máy tính", "Khoa Khoa học dữ liệu và Trí tuệ nhân tạo".

## Điều KHÔNG ĐƯỢC làm

- KHÔNG tự đăng nhập Facebook — chỉ người dùng mới có thể
- KHÔNG sửa file HTML của website bằng tay — dùng fb_import.py
- KHÔNG xóa thư mục playwright-profile — sẽ mất phiên đăng nhập
- KHÔNG push force — luôn dùng push bình thường
- KHÔNG lưu password, API key, hay token vào file trong repo
