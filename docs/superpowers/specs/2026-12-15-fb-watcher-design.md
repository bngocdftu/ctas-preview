# Đưa bài từ fanpage Facebook lên mục Tin tức

## Mục đích
Bài trên fanpage CTAS lên web mà không phải gõ lại nội dung.

## Đã thử những gì, vì sao chốt như hiện nay
| Cách | Kết quả |
|---|---|
| Mở thẳng fanpage (www, m, mbasic) | Facebook bắt đăng nhập |
| Plugin trang, 4 biến thể | Bắt đăng nhập (fanpage khác thì xem được) |
| Tìm link bài qua DuckDuckGo, Bing | Không có bài nào được đánh chỉ mục |
| Tự tắt ô đăng nhập bằng script | **Không làm**: đi vòng qua kiểm soát truy cập của Facebook |
| Graph API + Page token | Hợp lệ, code đã viết, chờ admin fanpage cấp token |
| **Plugin bài viết, khi đã có link** | **Chạy được**: lấy đủ chữ và ảnh, không cần đăng nhập |

Khâu **phát hiện bài mới** không có cách hợp lệ nào nếu không đăng nhập.
Khâu **lấy nội dung** thì có. Nên chốt: người dùng đưa link, phần còn lại tự động.

## Hai nhánh đang có

### 1. Nhập theo link — `tools/agent/fb_import.py` (dùng được ngay)
Chạy trên máy của người dùng, nơi có sẵn repo, quyền push và Chrome.

```
tools/agent/.venv/bin/python tools/agent/fb_import.py <link bài> [--dry-run] [--no-push] [--date YYYY-MM-DD]
```

1. Render `plugins/post.php` bằng Chrome (Playwright). Nội dung đầy đủ nằm trong HTML
   nhưng bị nút "Xem thêm" che, nên đọc từ `page.content()` chứ không dùng `innerText`.
2. Lọc ảnh: bỏ ảnh dưới 320×240 (loại ảnh đại diện fanpage), tối đa 8 ảnh.
3. Ngày đăng: hiểu "N giờ trước", "Hôm qua", "N ngày trước", "d tháng m"; `--date` để ghi đè.
4. Qwen (vLLM trên máy `ml`, `http://100.64.0.22:8082`, không cần API key) dựng bài theo
   đúng định dạng của web: đoạn mở đầu, rồi các phần `<h2>`, **ảnh chèn xen giữa các phần**,
   đoạn chốt. Kèm bản tiếng Anh đầy đủ, tiêu đề, chuyên mục, tóm tắt.
5. Kiểm tra lại kết quả của Qwen; sai thì yêu cầu làm lại một lần, vẫn sai thì dừng.
6. Gọi `ctas.py add-post` (kiểm tra theo `CONTENT_RULES.md`), commit, push.

Ảnh được chèn bằng ký hiệu `IMG01`, `IMG02`… vì lúc soạn chưa biết id bài;
`cmd_add_post` trong `ctas.py` thay ký hiệu bằng đường dẫn thật.

Chỉ commit những file do lần nhập này tạo ra, không đụng tới file người dùng đang sửa dở.

**Giới hạn đã biết:** plugin chỉ cho thấy số ảnh nó hiển thị (bài thử có 11 ảnh trên
Facebook, lấy về được 5). Bài chia sẻ lại hoặc bài chỉ có ảnh thì không hợp.

### 2. Watcher tự động — `tools/admin-worker/worker.js` (chờ token)
Cron trên Cloudflare Worker, 12 tiếng một lần, gọi Graph API rồi commit thẳng.
Chưa cấu hình `FB_PAGE_ID` / `FB_PAGE_TOKEN` thì tự bỏ qua, không đụng gì vào web.
Bật lên khi admin fanpage cấp Page token dài hạn.

## Không làm
- Lách rào đăng nhập của Facebook dưới mọi hình thức.
- Đồng bộ ngược: sửa hay xoá bài trên Facebook thì web không tự đổi theo.
