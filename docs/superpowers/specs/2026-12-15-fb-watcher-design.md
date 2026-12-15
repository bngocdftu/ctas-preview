# Facebook fanpage watcher — thiết kế ngắn

## Mục đích
Bài mới trên fanpage CTAS tự lên mục Tin tức của web, không ai phải nhập tay.

## Mục tiêu / không làm
- Có: tự động định kỳ, bài lên thẳng web, vẫn sửa/ẩn được trong `quan-tri.html`.
- Không: realtime webhook, đồng bộ sửa/xoá từ Facebook ngược về, cào HTML Facebook.
- Thất bại nếu: đăng trùng bài, đăng bài share/rỗng, làm hỏng `data.js`.

## Ràng buộc
- Cần Page access token dài hạn (admin fanpage cấp qua một Facebook App, quyền `pages_read_engagement`).
- Site tĩnh GitHub Pages, deploy từ `ftulabs/ctas-preview`.

## Các cách đã cân nhắc
- **A. Cron trên Worker `ctas-admin` (đã chọn)** — tái dùng quyền commit sẵn có, miễn phí, token nằm trong secret.
- B. GitHub Actions schedule — lịch hay trễ, tự tắt sau 60 ngày repo im.
- C. Webhook Facebook — cần App Review, lợi ích nhỏ.

## Thiết kế
- `wrangler.toml`: `[triggers] crons = ["*/15 * * * *"]`; secrets `FB_PAGE_ID`, `FB_PAGE_TOKEN`.
- `worker.js`: thêm `scheduled()`:
  1. Gọi Graph API `/{page}/posts?fields=id,message,created_time,full_picture,attachments{subattachments,media,type},status_type,permalink_url`.
  2. Lọc: bỏ bài không có `message`, bỏ `status_type` là shared_story; bỏ bài đã có (đánh dấu bằng `fb: <post id>` trong `data.js`).
  3. Mỗi bài mới: tải ảnh về `assets/news/<id>/`, tạo `assets/news/body/<id>.json` (`html` = đoạn văn + ảnh), thêm mục vào `POSTS` (tiêu đề = dòng đầu, `ex` = trích đoạn, `c` = "Tin tức", `news: true`, `fb`, link bài gốc).
  4. Commit tất cả trong một commit "Facebook: <tiêu đề>" qua GitHub API (Git Data API, cùng cách quản trị đang dùng).
- Lần chạy đầu chỉ lấy bài sau một mốc ngày (secret/var `FB_SINCE`) để không đổ cả lịch sử fanpage.

## Để builder tự quyết
Định dạng id bài, cách cắt tiêu đề, xử lý lỗi/log.
