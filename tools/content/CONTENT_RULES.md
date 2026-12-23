# Quy tắc nội dung website CTAS

File này là chuẩn duy nhất cho mọi dữ liệu nội dung trên website. Người sửa và agent đều phải tuân theo.

---

## 0. Tên chương trình đào tạo (bắt buộc dùng đúng)

| Mã | Tên đầy đủ (tiếng Việt) | Tiếng Anh |
|---|---|---|
| `cs` | Khoa học máy tính và Phân tích dữ liệu trong Kinh tế Kinh doanh | Computer Science and Data Analytics in Economics and Business |
| `ds` | Khoa học dữ liệu cho đổi mới sáng tạo trong kinh tế và kinh doanh | Data Science for Innovation in Economics and Business |
| `ai` | Trí tuệ nhân tạo cho đổi mới sáng tạo trong kinh tế và kinh doanh | Artificial Intelligence for Innovation in Economics and Business |

**KHÔNG** viết rút gọn (ví dụ "ngành Khoa học máy tính", "ngành Khoa học dữ liệu", "ngành Trí tuệ nhân tạo") — luôn dùng tên đầy đủ ở trên.

Tên Khoa (đơn vị quản lý) giữ nguyên: "Khoa Khoa học máy tính", "Khoa Khoa học dữ liệu và Trí tuệ nhân tạo".

---

## 0.1. File dữ liệu

| File | Nội dung | Trang sử dụng |
|---|---|---|
| `assets/people.js` | Hồ sơ giảng viên (`window.PEOPLE`) | giang-vien.html, khoa.html |
| `assets/news/data.js` | Danh sách bài viết (`window.POSTS`) | tin-tuc.html, khoa.html, index.html |
| `assets/programs.js` | Dữ liệu chương trình đào tạo (`window.PROGRAMS`, `window.PROGRAMS_EN`) | nganh.html, khoa.html |
| `assets/khoa-data.js` | Dữ liệu khoa (`window.DEPARTMENTS`) | khoa.html |

Khi sửa file dữ liệu, phải cập nhật tham số `?v=` trong tất cả trang HTML tham chiếu (cache bust).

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

---

## 3. Chương trình đào tạo (`assets/programs.js`)

### 3.1. Cấu trúc

`window.PROGRAMS` là object, mỗi khoá là mã ngành (`cs`, `ds`, `ai`, `qt`).

| Trường | Ý nghĩa |
|---|---|
| `name` | Tên đầy đủ tiếng Việt (xem mục 0) |
| `short` | Tên viết tắt: `KHMT`, `KHDL`, `AI` |
| `khoa` | Khoa quản lý (tên tiếng Việt) |
| `prog` | Tên chương trình (thường trùng `name`) |
| `code` | Mã ngành Bộ GD&ĐT, ví dụ `480101` |
| `role` | Một câu mô tả vai trò (HTML cho phép `<em>`) |
| `intro` | Đoạn giới thiệu ngắn |
| `st` | Mảng 5 giai đoạn học tập, mỗi giai đoạn: `{k, t, h, p, l:[]}` |
| `dept` | Chỉ có ở khoa (qt): `dept:1` nghĩa là đây là đơn vị, không phải ngành |

`window.PROGRAMS_EN` cùng cấu trúc, chứa bản tiếng Anh. `st` trong EN là mảng `[t, h, p, l[]]`.

### 3.2. Quy tắc sửa

1. Luôn sửa cả `window.PROGRAMS` và `window.PROGRAMS_EN` cùng lúc.
2. `name` và `prog` phải dùng đúng tên đầy đủ ở mục 0.
3. `code` lấy từ Đề án chính thức, không bịa.
4. `st` luôn có 5 giai đoạn, mỗi giai đoạn có `k` (mã icon), `t` (tiêu đề), `h` (phụ đề), `p` (mô tả), `l` (danh sách kỹ năng).
5. Khi thêm ngành mới: tạo khoá mới (ví dụ `fin`), thêm cả VN và EN, cập nhật footer tất cả HTML.

---

## 4. Khoa (`assets/khoa-data.js`)

### 4.1. Cấu trúc

`window.DEPARTMENTS` là object, mỗi khoá là mã khoa (`qt`, `cs`, `dsai`, `ln`).

Chuỗi song ngữ dùng mảng `[tiếng Việt, tiếng Anh]`.

| Trường | Định dạng |
|---|---|
| `name` | `[tên VN, tên EN]` |
| `short` | `[viết tắt VN, viết tắt EN]` |
| `lead` | `[mô tả VN, mô tả EN]` — 1 câu giới thiệu |
| `serve` | Mảng mã ngành mà khoa phụ trách: `['cs']`, `['ds','ai']`… |
| `rel` | Object: `{mã_ngành: [mô tả quan hệ VN, EN]}` |
| `facts` | Mảng `[giá_trị, [nhãn VN, nhãn EN]]` — số liệu nổi bật |
| `people` | Mảng `[tên, chức_vụ, lĩnh_vực, pid]` — xem 4.2 |
| `courses` | Mảng `[tên VN, tên EN]` — học phần phụ trách |
| `acts` | Mảng hoạt động (hiện để trống) |

### 4.2. Danh sách giảng viên trong khoa

Mỗi phần tử của `people`:
```
[tên_đầy_đủ, chức_vụ, lĩnh_vực, pid]
```
- `tên_đầy_đủ`: chuỗi, ví dụ `'TS GVC Nguyễn Văn Tăng'`
- `chức_vụ`: chuỗi đơn ngữ `''` hoặc mảng `[VN, EN]`, ví dụ `['Trưởng khoa','Head of Department']`
- `lĩnh_vực`: mảng `[VN, EN]`
- `pid`: số (id liên kết với people.js) hoặc `null` nếu chưa có hồ sơ riêng

### 4.3. Quy tắc sửa

1. Khi thêm/xoá giảng viên khỏi `people`, phải cập nhật tương ứng trong `assets/people.js` (trường `k` và `unit`).
2. `name` khoa phải dùng đúng tên ở mục 1.3 (hồ sơ giảng viên).
3. `facts` chỉ chứa số liệu thực tế, không bịa.
4. Khi thêm khoa mới: chọn mã ngắn (ví dụ `fin`), thêm vào `DEPARTMENTS`, cập nhật bảng khoa ở mục 1.3, và thêm `UNITS` trong trang quản trị.
5. Thứ tự `people`: lãnh đạo trước (Hiệu trưởng, Phó Hiệu trưởng, Trưởng khoa), rồi giảng viên theo thứ tự bảng chữ cái.
