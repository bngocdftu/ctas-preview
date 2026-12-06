# Quy tắc nội dung website CTAS

File này là chuẩn duy nhất cho **hồ sơ giảng viên** và **bài viết**. Người sửa và agent đều phải tuân theo.

Các quy tắc được thực thi bằng `tools/content/ctas.py`. Mọi thay đổi phải chạy `python3 tools/content/ctas.py check` không lỗi rồi mới được đưa lên web.

Agent **không** sửa HTML/CSS/JS. Agent chỉ được gọi các lệnh của `ctas.py`:

| Lệnh | Việc |
|---|---|
| `check` | Kiểm tra toàn bộ dữ liệu, in lỗi |
| `fix` | Tự chuẩn hoá những lỗi sửa được (viết hoa, khoảng trắng, số thứ tự…) |
| `show-person <id>` | Xem hồ sơ dạng JSON |
| `update-person <patch.json>` | Cập nhật hồ sơ, chuẩn hoá rồi kiểm tra; lỗi thì không ghi |
| `photo <id> <ảnh> [--face cx,cy,w]` | Tạo ảnh dọc 3:4 và ảnh tròn từ ảnh gốc |
| `add-post <post.json> [ảnh...]` | Thêm bài mới, tạo id, ảnh bìa, ảnh thu nhỏ |
| `preview` | In danh sách file đã thay đổi so với git |

---

## 1. Hồ sơ giảng viên (`assets/people.js`)

### 1.1. Các trường

| Trường | Bắt buộc | Định dạng |
|---|---|---|
| `id` | có | slug không dấu từ họ tên, ví dụ `nguyen-van-tang`. Không bao giờ đổi. |
| `name` | có | Học hàm/học vị viết tắt không dấu chấm, cách nhau bằng dấu cách, rồi họ tên. Ví dụ `PGS TS Lê Hồng Phương`, `ThS NCS Phạm Ngọc Mai`, `TS GVC Nguyễn Văn Tăng`. Chỉ dùng: `GS`, `PGS`, `TS`, `ThS`, `CN`, `GVC`, `NCS`. |
| `role` / `role_en` | không | Chức vụ, ví dụ `Trưởng khoa` / `Head of Department`. Để trống nếu không có. |
| `unit` | có | Một trong 4 khoa ở mục 1.3. |
| `k` | có | Mã khoa ứng với `unit`: `qt`, `cs`, `dsai`, `ln`. |
| `email` | không | Email công vụ `@ftu.edu.vn`, chữ thường. |
| `photo` | không | `assets/people/<id>.jpg`, **600×800** (3:4). |
| `av` | có nếu có `photo` | `assets/people/av/<id>.jpg`, **300×300**, mặt nằm giữa. |
| `field` | có | Lĩnh vực nghiên cứu, các mục cách nhau bằng `; `. |
| `intro` | không | Giới thiệu, một đoạn văn. |
| `interests`, `projects`, `awards`, `courses` | không | Danh sách, mỗi phần tử một dòng. |
| `sec.dao-tao`, `sec.cong-tac`, `sec.cong-trinh` | không | Danh sách. |
| `links` | không | URL đầy đủ, link đầu tiên hiện thành dòng "Web". |
| `en` | có | Bản tiếng Anh: `role`, `field`, `intro`, `interests`, `projects`, `awards`, `courses`, `dao-tao`, `cong-tac`. |

### 1.2. Quy tắc viết

1. **Mỗi dòng bắt đầu bằng chữ hoa**, ở cả tiếng Việt và tiếng Anh, và với mọi mục của `field`.
2. **Không đánh số thủ công** (`1.`, `2)`, `-`, `+`, `•`). Trang web tự đánh số.
3. **Không có tiêu đề biểu mẫu** trong danh sách, ví dụ "QUÁ TRÌNH ĐÀO TẠO", "Lưu ý:", "TT · Tên công trình".
4. **Không dùng chữ "bộ môn"** cho đơn vị hiện tại (chức vụ, lĩnh vực, giới thiệu); dùng tên khoa. Quá trình công tác và tên công trình cũ giữ nguyên như thực tế.
5. **Quá trình đào tạo**: mỗi bằng một dòng, bằng mới nhất trước.
   - Tiếng Việt: `Học vị (Ngành, Nơi đào tạo, Quốc gia nếu ở nước ngoài, Năm)`. Học vị chỉ dùng: `Tiến sĩ`, `Thạc sĩ`, `Cử nhân`, `Kỹ sư`, `Nghiên cứu sinh`.
   - Tiếng Anh: `PhD (…)`, `MSc (…)`, `BSc (…)`, `BA (…)`, `BEng (…)`, `PhD candidate (…)`.
6. **Quá trình công tác**: `Thời gian · Chức vụ · Đơn vị`, mới nhất trước, ví dụ `3/2024 – nay · Giảng viên · Trường Đại học Ngoại thương`. Dùng dấu `–`; tiếng Anh dùng `present`.
7. **Học phần**: `MÃ, Tên học phần` nếu có mã, ví dụ `TIN210, Công nghệ số và ứng dụng trí tuệ nhân tạo`. Bản tiếng Anh giữ mã, dịch tên.
8. **Công trình**: giữ nguyên ngôn ngữ gốc của bài báo, không dịch. Dạng `Tác giả, "Tên bài", Nơi đăng, Năm`.
9. **Dự án**: `Tên dự án (Cấp/nhà tài trợ, năm; vai trò)`.
10. **Phần `en` không được chứa chữ tiếng Việt có dấu**, trừ tên người và mã đề tài.
11. Tên trường bằng tiếng Anh: Trường Đại học Ngoại thương = *Foreign Trade University*; Trường Công nghệ và Khoa học ứng dụng = *College of Technology and Applied Sciences* (không dùng "School"); Hiệu trưởng = *Rector*, Phó Hiệu trưởng = *Vice Rector*.
12. Không bịa thông tin. Thiếu thông tin thì để trống, trang web tự ghi "Đang cập nhật".

### 1.3. Khoa

| `k` | `unit` | Tiếng Anh |
|---|---|---|
| `qt` | Khoa Khoa học tính toán và định lượng | Department of Computational & Quantitative Science |
| `cs` | Khoa Khoa học máy tính | Department of Computer Science |
| `dsai` | Khoa Khoa học dữ liệu và Trí tuệ nhân tạo | Department of Data Science and AI |
| `ln` | Khoa Công nghệ liên ngành | Department of Interdisciplinary Technology |

### 1.4. Ảnh chân dung

- Ảnh gốc có cạnh ngắn **ít nhất 400px**; nhỏ hơn thì báo người gửi xin ảnh khác.
- `photo`: cắt 3:4 từ đỉnh đầu đến ngang ngực, mặt nằm giữa theo chiều ngang, khoảng trống phía trên đầu nhỏ.
- `av`: cắt vuông đầu và vai, mặt nằm giữa khung tròn.
- Nếu ảnh tự cắt bị lệch, chạy lại `photo` với `--face cx,cy,w`: tâm mặt và độ rộng mặt, tính theo tỉ lệ 0–1 của ảnh gốc.

---

## 2. Bài viết (`assets/news/data.js` + `assets/news/body/<id>.json`)

### 2.1. Thông tin bài (`data.js`)

| Trường | Định dạng |
|---|---|
| `id` | Bài mới: `nYYYYMMDDxx`, ví dụ `n2026120601`. `add-post` tự tạo. |
| `iso` / `d` | `2026-12-06` / `06.12.2026`, phải cùng một ngày. |
| `t` / `te` | Tiêu đề tiếng Việt / tiếng Anh, tối đa 150 ký tự, viết hoa chữ đầu câu, **không viết HOA toàn bộ**. |
| `c` | Một trong: `Thông báo`, `Thành tích`, `Sự kiện`, `Nghiên cứu`, `Đào tạo`, `Doanh nghiệp`, `Giảng viên`. |
| `cover` | `assets/news/<id>/01.jpg`, cạnh dài tối đa 1600px. |
| `th` | `assets/news/thumb/<id>.jpg`, **560×448**. |
| `ex` / `pe` | Tóm tắt tiếng Việt (tối đa 220 ký tự) / tiếng Anh (1–2 câu). |
| `src` | Link nguồn gốc nếu có, không thì `""`. |
| `news` | `true`. |
| `n` | Số ảnh trong `imgs`, do `add-post` tự tính. |
| `feat` | Chỉ bài ghim đầu trang mới có, mặc định không có. |

Bài mới được chèn theo ngày (`iso`) giảm dần, ngay sau bài đang ghim (`feat`).

### 2.2. Nội dung bài (`body/<id>.json`)

```json
{ "html": "<p>…</p>", "he": "<p>…</p>", "imgs": ["assets/news/<id>/01.jpg", "…"] }
```

- `html` là nội dung tiếng Việt, `he` là bản tiếng Anh đầy đủ (không chỉ tóm tắt).
- Chỉ dùng các thẻ `p`, `h2`, `h3`, `strong`, `em`, `a`, `ul`, `ol`, `li`, `img`, `figure`, `figcaption`, `blockquote`, `table`, `thead`, `tbody`, `tr`, `th`, `td`, `br`.
- **Không** dùng `script`, `style`, `iframe`, thuộc tính `style=`, `onclick=`, hay `class=` tự đặt.
- Link ra ngoài: `<a href="…" target="_blank" rel="noopener">`.
- Ảnh nằm trong `assets/news/<id>/`, đặt tên `01.jpg`, `02.jpg`… Ảnh không chèn trong bài sẽ tự hiện ở mục "Hình ảnh".
- Không nhắc tới website cũ (cnkhdl, khoacoban) hay fanpage KHOACNKHDL. Không dùng chữ "bộ môn".
