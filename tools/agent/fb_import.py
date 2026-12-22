#!/usr/bin/env python3
"""Nhập một bài từ fanpage Facebook của CTAS vào mục Tin tức của web.

    tools/agent/.venv/bin/python tools/agent/fb_import.py <link bài Facebook> [tuỳ chọn]

Tuỳ chọn:
    --date YYYY-MM-DD   ngày đăng (mặc định lấy từ bài; không đọc được thì lấy hôm nay)
    --dry-run           chỉ dựng bài rồi in ra, không ghi vào web
    --no-push           ghi và commit nhưng không push
    --max-imgs N        số ảnh tối đa (mặc định 8)

Chỉ đọc qua plugin bài viết công khai của Facebook (plugins/post.php): không đăng nhập,
không vượt rào truy cập nào. Ảnh được chèn xen giữa các phần, không dồn xuống cuối bài.
"""
import argparse
import datetime
import html as htmllib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LLM_URL = os.environ.get('CTAS_LLM_URL', 'http://100.64.0.22:8082/v1/chat/completions')
LLM_MODEL = os.environ.get('CTAS_LLM_MODEL', 'Qwen4-35B-A3B')
CATS = ['Thông báo', 'Thành tích', 'Sự kiện', 'Nghiên cứu', 'Đào tạo', 'Doanh nghiệp', 'Giảng viên']
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/156.0 Safari/537.36')


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ---------- lấy bài từ Facebook ----------
def normalize(url):
    url = url.split('#')[0]
    u = urllib.parse.urlsplit(url)
    q = urllib.parse.parse_qs(u.query)
    keep = {k: v[0] for k, v in q.items() if k in ('story_fbid', 'id', 'fbid', 'v')}
    query = urllib.parse.urlencode(keep)
    return urllib.parse.urlunsplit(('https', 'www.facebook.com', u.path, query, ''))


def html_to_text(doc):
    """Đổi HTML sang văn bản, giữ cả phần bị nút "Xem thêm" che đi."""
    doc = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', doc, flags=re.S | re.I)
    doc = re.sub(r'<(br|/p|/div|/li|/h\d)[^>]*>', '\n', doc, flags=re.I)
    doc = htmllib.unescape(re.sub(r'<[^>]+>', ' ', doc))
    lines, out = [x.strip() for x in doc.split('\n')], []
    for ln in lines:
        ln = re.sub(r'[ \t\xa0]+', ' ', ln).strip()
        if ln and ln not in out[-3:]:
            out.append(ln)
    return '\n'.join(out)


def fetch_post(url, max_imgs):
    """Render plugin bài viết, trả về (văn bản thô, chuỗi thời gian, danh sách link ảnh)."""
    from playwright.sync_api import sync_playwright
    plugin = ('https://www.facebook.com/plugins/post.php?href='
              + urllib.parse.quote(url, safe='') + '&show_text=true&width=750&locale=vi_VN')
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome', headless=True)
        try:
            pg = b.new_page(viewport={'width': 820, 'height': 2600}, locale='vi-VN', user_agent=UA)
            pg.goto(plugin, wait_until='networkidle', timeout=90000)
            pg.wait_for_timeout(2500)
            for sel in ('text="Xem thêm"', 'text="See more"'):
                try:
                    pg.click(sel, timeout=1500)
                    pg.wait_for_timeout(800)
                except Exception:
                    pass
            text = html_to_text(pg.content())
            short = pg.inner_text('body')
            if len(short) > len(text):
                text = short
            when = pg.evaluate("""() => {
                const el = [...document.querySelectorAll('a[href*="/posts/"],abbr,[title]')]
                    .map(e => e.getAttribute('title') || e.getAttribute('aria-label') || '')
                    .filter(s => /\\d/.test(s));
                return el[0] || '';
            }""")
            imgs = pg.eval_on_selector_all('img', """els => els.map(e => ({
                src: e.currentSrc || e.src, w: e.naturalWidth, h: e.naturalHeight }))""")
        finally:
            b.close()
    if 'Sorry, something went wrong' in text or 'Error' == text.strip():
        sys.exit('Không mở được bài. Kiểm tra lại link, bài phải ở chế độ công khai.')
    good, seen = [], set()
    for im in imgs:
        src = im.get('src') or ''
        if 'scontent' not in src or im['w'] < 320 or im['h'] < 240:
            continue
        key = src.split('?')[0]
        if key in seen:
            continue
        seen.add(key)
        good.append(src)
    return text, when, good[:max_imgs]


def parse_date(raw, text):
    """Đoán ngày đăng từ chuỗi thời gian của Facebook."""
    today = datetime.date.today()
    s = f'{raw} {text[:400]}'
    m = re.search(r'(\d{1,2})\s*tháng\s*(\d{1,2})(?:,?\s*(\d{4}))?', s, re.I)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3) or today.year)
        try:
            got = datetime.date(y, mo, d)
            return got if got <= today else got.replace(year=y - 1)
        except ValueError:
            pass
    m = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', s)
    if m:
        try:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    now = datetime.datetime.now()
    m = re.search(r'(\d+)\s*giờ trước', s, re.I)
    if m:
        return (now - datetime.timedelta(hours=int(m.group(1)))).date()
    if re.search(r'\d+\s*phút trước|vừa xong', s, re.I):
        return today
    if re.search(r'\bHôm qua\b', s, re.I):
        return today - datetime.timedelta(days=1)
    m = re.search(r'(\d+)\s*ngày trước', s, re.I)
    if m:
        return today - datetime.timedelta(days=int(m.group(1)))
    return today


def download(urls, folder):
    paths = []
    for k, u in enumerate(urls, 1):
        path = os.path.join(folder, f'{k:02d}.jpg')
        req = urllib.request.Request(u, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=45) as r, open(path, 'wb') as f:
                f.write(r.read())
        except Exception as e:
            log(f'  bỏ ảnh {k}: {e}')
            continue
        if os.path.getsize(path) < 8000:
            os.remove(path)
            continue
        paths.append(path)
    return paths


# ---------- dựng bài bằng Qwen ----------
PROMPT = """Bạn là biên tập viên của Trường Công nghệ và Khoa học ứng dụng (CTAS), Trường Đại học Ngoại thương (FTU).
Dưới đây là nội dung thô lấy từ một bài đăng trên fanpage của trường. Hãy viết lại thành một bài cho mục Tin tức của website.

QUY TẮC BẮT BUỘC
- Trả về DUY NHẤT một đối tượng JSON, không thêm lời dẫn, không bọc trong khối mã.
- Các khoá: t, te, c, ex, pe, html, he.
- t: tiêu đề tiếng Việt, tối đa 150 ký tự, viết hoa chữ cái đầu câu, KHÔNG viết hoa toàn bộ, không emoji, không hashtag.
- te: tiêu đề tiếng Anh. pe: tóm tắt tiếng Anh 1-2 câu.
- c: đúng một trong {cats}.
- ex: tóm tắt tiếng Việt, tối đa 220 ký tự, không emoji.
- html: nội dung tiếng Việt. he: BẢN DỊCH TIẾNG ANH ĐẦY ĐỦ của html, cùng cấu trúc, cùng vị trí ảnh.

CẤU TRÚC html (bắt buộc theo đúng thứ tự này)
1. Một đoạn <p> mở đầu tóm tắt sự việc.
2. Sau đó lần lượt các phần, mỗi phần gồm một <h2> tiêu đề phần rồi nội dung (<p>, hoặc <ul><li><strong>Tên</strong> …</li></ul> khi liệt kê).
3. CHÈN ẢNH XEN GIỮA CÁC PHẦN: đặt <figure><img src="IMGxx" alt="mô tả ảnh bằng tiếng Việt"></figure> sau đoạn mở đầu và sau mỗi phần nội dung.
   TUYỆT ĐỐI KHÔNG dồn toàn bộ ảnh xuống cuối bài. Ảnh phải rải đều từ đầu đến cuối.
4. Kết thúc bằng một đoạn <p> chốt lại ý nghĩa.

ẢNH: có đúng {n} ảnh, ký hiệu {tokens}. Mỗi ký hiệu phải xuất hiện ĐÚNG MỘT LẦN trong html, theo thứ tự tăng dần, và cũng xuất hiện đúng một lần ở vị trí tương ứng trong he.
Nếu không có ảnh nào thì không dùng thẻ figure.

CHỈ dùng các thẻ: p, h2, h3, strong, em, a, ul, ol, li, img, figure, figcaption, blockquote, br.
KHÔNG dùng thuộc tính style, class, onclick. Không dùng chữ "bộ môn" (gọi là "khoa"). Không nhắc tới fanpage hay website cũ (cnkhdl, khoacoban, KHOACNKHDL).
Giữ nguyên tên người, tên giải, tên đội, số liệu. Bỏ hashtag, emoji, lời kêu gọi like/share.

TÊN CHƯƠNG TRÌNH (bắt buộc dùng đúng tên đầy đủ, KHÔNG dùng tên rút gọn):
- Khoa học máy tính và Phân tích dữ liệu trong Kinh tế Kinh doanh (KHÔNG viết "Khoa học máy tính" một mình)
- Khoa học dữ liệu cho đổi mới sáng tạo trong kinh tế và kinh doanh (KHÔNG viết "Khoa học dữ liệu" một mình)
- Trí tuệ nhân tạo cho đổi mới sáng tạo trong kinh tế và kinh doanh (KHÔNG viết "Trí tuệ nhân tạo" một mình)
Tên Khoa (đơn vị) giữ nguyên: "Khoa Khoa học máy tính", "Khoa Khoa học dữ liệu và Trí tuệ nhân tạo".

NỘI DUNG THÔ:
{raw}
"""


def ask_llm(raw, n):
    tokens = ', '.join(f'IMG{i:02d}' for i in range(1, n + 1)) or '(không có)'
    prompt = PROMPT.format(cats=CATS, n=n, tokens=tokens, raw=raw[:12000])
    body = json.dumps({
        'model': LLM_MODEL, 'temperature': 0.2, 'max_tokens': 8000,
        'messages': [{'role': 'user', 'content': prompt}],
        'chat_template_kwargs': {'enable_thinking': False},
    }).encode()
    req = urllib.request.Request(LLM_URL, data=body, headers={'Content-Type': 'application/json'})
    key = os.environ.get('CTAS_LLM_KEY')
    if key:
        req.add_header('Authorization', 'Bearer ' + key)
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.load(r)['choices'][0]['message']['content']
    out = re.sub(r'<think>.*?</think>', '', out, flags=re.S)
    m = re.search(r'\{.*\}', out, re.S)
    if not m:
        sys.exit('Qwen không trả về JSON:\n' + out[:600])
    return json.loads(m.group(0))


def _fix_img_tokens(text, n):
    """Sửa token IMG: giữ lần xuất hiện đầu tiên, xoá các lần sau; thêm nếu thiếu."""
    for k in range(1, n + 1):
        tok = f'IMG{k:02d}'
        count = text.count(tok)
        if count > 1:
            first = text.index(tok) + len(tok)
            text = text[:first] + text[first:].replace(tok, '')
        elif count == 0:
            insert = f'<figure><img src="{tok}" alt=""></figure>'
            last_p = text.rfind('</p>')
            if last_p > 0:
                text = text[:last_p] + insert + '\n' + text[last_p:]
            else:
                text += '\n' + insert
    return text


def check_spec(spec, n):
    E = []
    for k in ('t', 'te', 'c', 'ex', 'html', 'he'):
        if not (spec.get(k) or '').strip():
            E.append(f'thiếu "{k}"')
    if not (spec.get('pe') or '').strip():
        spec['pe'] = spec.get('ex', '')[:220]
    if spec.get('c') not in CATS:
        E.append(f'c="{spec.get("c")}" không nằm trong {CATS}')
    if len(spec.get('t', '')) > 150:
        E.append('tiêu đề quá 150 ký tự')
    if len(spec.get('ex', '')) > 220:
        spec['ex'] = spec['ex'][:217].rsplit(' ', 1)[0] + '...'
    for lang in ('html', 'he'):
        spec[lang] = _fix_img_tokens(spec.get(lang, ''), n)
    img_ok = True
    for k in range(1, n + 1):
        tok = f'IMG{k:02d}'
        for lang in ('html', 'he'):
            if spec.get(lang, '').count(tok) != 1:
                E.append(f'{lang}: {tok} phải xuất hiện đúng 1 lần '
                         f'(đang là {spec.get(lang, "").count(tok)})')
                img_ok = False
    tail = spec.get('html', '')[-400:]
    if n >= 3 and tail.count('<figure') >= n:
        E.append('ảnh bị dồn hết xuống cuối bài')
    return E


# ---------- chống trùng ----------
def _tokenize(text):
    return set(re.findall(r'[\w]+', text.lower()))


def _is_duplicate(title, raw_text):
    """So sánh tiêu đề + nội dung với bài đã có trên web."""
    path = os.path.join(ROOT, 'assets/news/data.js')
    txt = open(path, encoding='utf-8').read()
    m = re.search(r'\[.*\]', txt, re.S)
    if not m:
        return False
    posts = json.loads(m.group(0))
    title_tokens = _tokenize(title)
    raw_tokens = _tokenize(raw_text[:2000])
    for p in posts:
        pt = _tokenize(p.get('t', ''))
        if not pt:
            continue
        overlap = len(title_tokens & pt) / max(len(title_tokens | pt), 1)
        if overlap > 0.6:
            return True
        pex = _tokenize(p.get('ex', ''))
        if pex and raw_tokens:
            ex_overlap = len(raw_tokens & pex) / max(len(pex), 1)
            if ex_overlap > 0.7:
                return True
    return False


# ---------- sort + cache bust ----------
def _sort_and_bust():
    """Sort data.js mới nhất lên đầu, cập nhật cache bust trong HTML."""
    path = os.path.join(ROOT, 'assets/news/data.js')
    txt = open(path, encoding='utf-8').read()
    m = re.search(r'\[.*\]', txt, re.S)
    if not m:
        return
    posts = json.loads(m.group(0))
    posts.sort(key=lambda p: p.get('iso', ''), reverse=True)
    arr = json.dumps(posts, ensure_ascii=False, separators=(',', ':'))
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'window.POSTS={arr}')
    stamp = datetime.datetime.now().strftime('%Y%m%d%H%M')
    for fn in os.listdir(ROOT):
        if fn.endswith('.html'):
            fp = os.path.join(ROOT, fn)
            h = open(fp, encoding='utf-8').read()
            h2 = re.sub(r'data\.js\?v=\d+', f'data.js?v={stamp}', h)
            if h2 != h:
                with open(fp, 'w', encoding='utf-8') as f:
                    f.write(h2)


# ---------- ghi vào web ----------
def git(*a, check=True):
    return subprocess.run(['git', *a], cwd=ROOT, text=True, capture_output=True, check=check)


def main():
    ap = argparse.ArgumentParser(description='Nhập bài từ fanpage Facebook vào mục Tin tức')
    ap.add_argument('url')
    ap.add_argument('--date')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-push', action='store_true')
    ap.add_argument('--max-imgs', type=int, default=8)
    a = ap.parse_args()

    url = normalize(a.url)
    log('1/5 Mở bài trên Facebook…')
    raw, when, img_urls = fetch_post(url, a.max_imgs)
    iso = a.date or parse_date(when, raw).isoformat()
    log(f'    {len(raw)} ký tự, {len(img_urls)} ảnh, ngày {iso}')

    tmp = tempfile.mkdtemp(prefix='fbimport-')
    log('2/5 Tải ảnh…')
    paths = download(img_urls, tmp)
    log(f'    tải được {len(paths)} ảnh')

    log('3/5 Qwen dựng bài…')
    spec = ask_llm(raw, len(paths))
    E = check_spec(spec, len(paths))
    if E:
        log('    Qwen trả về chưa đạt, thử lại lần 2: ' + '; '.join(E))
        spec = ask_llm(raw + '\n\nLƯU Ý: lần trước bị lỗi: ' + '; '.join(E), len(paths))
        E = check_spec(spec, len(paths))
        if E:
            sys.exit('Vẫn còn lỗi:\n- ' + '\n- '.join(E))
    spec['iso'] = iso
    spec['src'] = url

    if _is_duplicate(spec['t'], raw):
        log('⚠ Bài trùng với bài đã có trên web — bỏ qua.')
        return 0

    if a.dry_run:
        print(json.dumps(spec, ensure_ascii=False, indent=2))
        print(f'\n(thử nghiệm, chưa ghi gì; ảnh ở {tmp})')
        return 0

    log('4/5 Thêm bài vào web…')
    before = {l[3:] for l in git('status', '--porcelain').stdout.splitlines()}
    sp = os.path.join(tmp, 'post.json')
    json.dump(spec, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/content/ctas.py'),
                        'add-post', sp, *paths],
                       cwd=ROOT, text=True, capture_output=True)
    print(r.stdout + r.stderr)
    if r.returncode:
        return r.returncode

    _sort_and_bust()

    log('5/5 Commit…')
    after = {l[3:] for l in git('status', '--porcelain').stdout.splitlines()}
    touched = sorted(after - before)
    skipped = sorted(f for f in after & before if f.endswith('.html'))
    if skipped:
        log('    giữ nguyên, không commit (bạn đang sửa dở): ' + ', '.join(skipped))
    if not touched:
        sys.exit('Không có file nào thay đổi.')
    git('add', '--', *touched)
    git('commit', '-m', f'Facebook: {spec["t"]}\n\nNguồn: {url}')
    if a.no_push:
        log('    (không push theo yêu cầu)')
        return 0
    remotes = git('remote').stdout.strip().split('\n')
    for remote in remotes:
        remote = remote.strip()
        if not remote:
            continue
        p = git('push', remote, 'main', check=False)
        log(f'    push {remote}: {"ok" if p.returncode == 0 else p.stderr.strip()[:200]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
