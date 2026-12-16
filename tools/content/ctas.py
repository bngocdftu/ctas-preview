#!/usr/bin/env python3
"""Công cụ quản lý nội dung CTAS: kiểm tra, chuẩn hoá, cập nhật hồ sơ và bài viết.

Quy tắc chi tiết: tools/content/CONTENT_RULES.md
Chạy từ thư mục gốc repo:  python3 tools/content/ctas.py <lệnh> ...
"""
import argparse, datetime, html.parser, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PEOPLE = os.path.join(ROOT, 'assets/people.js')
POSTS = os.path.join(ROOT, 'assets/news/data.js')
BODY = os.path.join(ROOT, 'assets/news/body')

UNITS = {
    'qt': 'Khoa Khoa học tính toán và định lượng',
    'cs': 'Khoa Khoa học máy tính',
    'dsai': 'Khoa Khoa học dữ liệu và Trí tuệ nhân tạo',
    'ln': 'Khoa Công nghệ liên ngành',
}
CATS = ['Thông báo', 'Thành tích', 'Sự kiện', 'Nghiên cứu', 'Đào tạo', 'Doanh nghiệp', 'Giảng viên']
TITLES = {'GS', 'PGS', 'TS', 'ThS', 'CN', 'GVC', 'NCS'}
LIST_KEYS = ['interests', 'projects', 'awards', 'courses']
SEC_KEYS = ['dao-tao', 'cong-tac', 'cong-trinh']
EN_KEYS = ['role', 'field', 'intro', 'interests', 'projects', 'awards', 'courses', 'dao-tao', 'cong-tac']
DEG_VI = ('Tiến sĩ', 'Thạc sĩ', 'Cử nhân', 'Kỹ sư', 'Nghiên cứu sinh', 'Sau tiến sĩ')
DEG_EN = ('PhD', 'MSc', 'MA', 'MBA', 'MEng', 'BSc', 'BA', 'BEng', 'Postdoc')
VN = re.compile('[ăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹĩũ]', re.I)
NUMBERING = re.compile(r'^\s*(\d+\s*[.)]\s+|\d+\s+·\s+|[-+•*]\s+)')
FORM_JUNK = re.compile(r'^(QUÁ TRÌNH|LÝ LỊCH|CÁC CÔNG TRÌNH|Lưu ý|TT\s*·|Thời gian\s*·|Bậc đào tạo)', re.I)
ALLOWED_TAGS = {'p', 'h2', 'h3', 'h4', 'strong', 'b', 'em', 'i', 'u', 'a', 'ul', 'ol', 'li', 'img', 'figure',
                'figcaption', 'blockquote', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'br', 'sup', 'sub',
                'code', 'pre', 'span', 'div', 'hr', 'picture', 'source', 'h1'}
NEW_TAGS = ALLOWED_TAGS - {'span', 'div', 'h1', 'h4', 'b', 'i', 'u', 'code', 'pre', 'hr', 'picture', 'source', 'sup', 'sub'}
BANNED = re.compile(r'cnkhdl|khoacoban|KHOACNKHDL', re.I)


# ---------- đọc / ghi ----------
def load_js(path):
    s = open(path, encoding='utf-8').read()
    return s[:s.index('[')], json.loads(s[s.index('['):s.rindex(']') + 1])


def save_js(path, prefix, data):
    open(path, 'w', encoding='utf-8').write(prefix + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')


def img_size(path):
    from PIL import Image
    with Image.open(path) as im:
        return im.size


# ---------- chuẩn hoá ----------
def cap(s):
    m = re.match(r'^([^\w]*)(\w)', s)
    if m and m.group(2).islower():
        return s[:m.start(2)] + m.group(2).upper() + s[m.end(2):]
    return s


def clean_line(s, numbering=True):
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'\b(Tiến|Thạc) sỹ\b', r'\1 sĩ', s)
    s = re.sub(r'(\d) - (nay|\d)', r'\1 – \2', s)
    if numbering:
        s = NUMBERING.sub('', s)
    return cap(s.strip())


def norm_field(s):
    parts = [clean_line(x) for x in re.split(r'\s*;\s*', s or '') if x.strip(' ;.')]
    return '; '.join(x.rstrip('.') for x in parts)


def normalize_person(p):
    p['name'] = re.sub(r'\s+', ' ', p['name'].replace('.', ' ').replace(',', ' ')).strip()
    if p.get('email'):
        p['email'] = p['email'].strip().lower()
    for k in ('field', 'field_en'):
        if p.get(k):
            p[k] = norm_field(p[k])
    for k in ('intro', 'role', 'role_en'):
        if p.get(k):
            p[k] = clean_line(p[k], numbering=False)
    for k in LIST_KEYS:
        if k in p:
            p[k] = [clean_line(x) for x in p[k] if x.strip()] or None
            if p[k] is None:
                del p[k]
    sec = p.setdefault('sec', {})
    for k in SEC_KEYS:
        if k in sec:
            sec[k] = [clean_line(x) for x in sec[k] if x.strip()]
            if not sec[k]:
                del sec[k]
    en = p.setdefault('en', {})
    for k in EN_KEYS:
        v = en.get(k)
        if isinstance(v, list):
            en[k] = [clean_line(x) for x in v if x.strip()]
        elif isinstance(v, str) and v:
            en[k] = norm_field(v) if k == 'field' else clean_line(v, numbering=False)
        if not en.get(k):
            en.pop(k, None)
    if en.get('field'):
        p['field_en'] = en['field']
    if en.get('role'):
        p['role_en'] = en['role']
    av = f"assets/people/av/{p['id']}.jpg"
    if p.get('photo') and os.path.exists(os.path.join(ROOT, av)):
        p['av'] = av
    return p


# ---------- kiểm tra hồ sơ ----------
def check_person(p):
    E = []
    pid = p.get('id', '?')
    err = lambda m: E.append(f'[hồ sơ {pid}] {m}')
    if p.get('staff'):
        return E
    for k in ('id', 'name', 'unit', 'k', 'field'):
        if not p.get(k):
            err(f'thiếu trường "{k}"')
    if p.get('id') and not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', p['id']):
        err('id phải là slug không dấu, ví dụ nguyen-van-tang')
    words = p.get('name', '').split()
    pre = []
    for w in words:
        if w in TITLES:
            pre.append(w)
        else:
            break
    if '.' in p.get('name', '') or ',' in p.get('name', ''):
        err('tên không dùng dấu chấm/phẩy: "PGS TS Lê Hồng Phương"')
    if len(words) - len(pre) < 2:
        err('tên phải có học hàm/học vị rồi họ tên đầy đủ')
    if p.get('k') not in UNITS:
        err(f'k phải là một trong {list(UNITS)}')
    elif p.get('unit') != UNITS[p['k']]:
        err(f'unit phải là "{UNITS[p["k"]]}" khi k={p["k"]}')
    if p.get('email') and not re.fullmatch(r'[a-z0-9._%+-]+@ftu\.edu\.vn', p['email']):
        err(f'email không hợp lệ: {p["email"]}')
    if p.get('photo'):
        f = os.path.join(ROOT, p['photo'])
        if not os.path.exists(f):
            err(f'không thấy ảnh {p["photo"]}')
        elif p['photo'].startswith('assets/people/'):
            w, h = img_size(f)
            if h < 500 or not 0.6 <= w / h <= 1.0:
                err(f'ảnh dọc phải tỉ lệ khoảng 3:4, cao ≥500px (đang {w}×{h}); chạy lệnh photo')
        if not p.get('av'):
            err('có ảnh dọc nhưng thiếu ảnh tròn (chạy lệnh photo)')
    if p.get('av'):
        f = os.path.join(ROOT, p['av'])
        if not os.path.exists(f):
            err(f'không thấy ảnh tròn {p["av"]}')
        elif img_size(f) != (300, 300):
            err(f'ảnh tròn phải 300×300, đang là {img_size(f)}')

    def lines(label, arr):
        for x in arr or []:
            if not isinstance(x, str) or not x.strip():
                err(f'{label}: có dòng rỗng')
                continue
            if NUMBERING.match(x):
                err(f'{label}: không đánh số thủ công: "{x[:50]}"')
            m0 = re.match(r'^[^\w]*(\w)', x)
            if m0 and m0.group(1).islower():
                err(f'{label}: phải viết hoa đầu dòng: "{x[:50]}"')
            if FORM_JUNK.match(x):
                err(f'{label}: dòng tiêu đề biểu mẫu: "{x[:50]}"')
            if label in ('field', 'interests', 'role') and re.search(r'\bbộ môn\b', x, re.I):
                err(f'{label}: không dùng "bộ môn": "{x[:50]}"')

    lines('field', (p.get('field') or '').split('; '))
    for k in LIST_KEYS:
        lines(k, p.get(k))
    sec = p.get('sec', {})
    for k in SEC_KEYS:
        lines(f'sec.{k}', sec.get(k))
    for x in sec.get('dao-tao', []):
        if not x.startswith(DEG_VI):
            err(f'dao-tao phải bắt đầu bằng {DEG_VI}: "{x[:50]}"')
    if p.get('intro') and re.search(r'\bbộ môn\b', p['intro'], re.I):
        err('intro: không dùng "bộ môn"')

    en = p.get('en')
    if not isinstance(en, dict):
        err('thiếu bản tiếng Anh "en"')
        return E
    for k in ('field',):
        if p.get(k) and not en.get(k):
            err(f'thiếu en.{k}')
    if p.get('intro') and not en.get('intro'):
        err('có intro tiếng Việt nhưng thiếu en.intro')
    for k in LIST_KEYS + ['dao-tao', 'cong-tac']:
        vi = p.get(k) if k in LIST_KEYS else sec.get(k)
        if vi and len(en.get(k) or []) != len(vi):
            err(f'en.{k} phải có {len(vi)} dòng như bản tiếng Việt (đang {len(en.get(k) or [])})')
    for k in ('role', 'field', 'intro', 'interests', 'courses', 'dao-tao'):
        v = en.get(k)
        for x in (v if isinstance(v, list) else [v] if v else []):
            if VN.search(x):
                err(f'en.{k} còn chữ tiếng Việt: "{x[:60]}"')
    for x in en.get('dao-tao', []):
        if not x.startswith(DEG_EN) and not x.startswith('PhD candidate'):
            err(f'en.dao-tao phải bắt đầu bằng {DEG_EN}: "{x[:50]}"')
    for k in ('field', 'interests', 'projects', 'awards', 'courses', 'dao-tao', 'cong-tac'):
        v = en.get(k)
        lines(f'en.{k}', v.split('; ') if isinstance(v, str) else v)
    blob = json.dumps(en, ensure_ascii=False)
    if 'School of Technology' in blob:
        err('en: dùng "College of Technology and Applied Sciences", không dùng "School"')
    return E


# ---------- kiểm tra bài viết ----------
class TagScan(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.bad_attrs, self.imgs = set(), [], []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        for k, v in attrs:
            if k.startswith('on') or k == 'style':
                self.bad_attrs.append(f'{tag}[{k}]')
        if tag == 'img':
            self.imgs.append(dict(attrs).get('src', ''))


def check_post(p, strict=False):
    E = []
    pid = p.get('id', '?')
    err = lambda m: E.append(f'[bài {pid}] {m}')
    for k in ('id', 'd', 'iso', 't', 'c', 'news') + (('ex',) if strict else ()):
        if p.get(k) in (None, ''):
            err(f'thiếu trường "{k}"')
    try:
        dt = datetime.date.fromisoformat(p.get('iso', ''))
        if not re.fullmatch(r'(\d{1,2}-)?' + re.escape(dt.strftime('%d.%m.%Y')), p.get('d', '')):
            err(f'd phải là {dt.strftime("%d.%m.%Y")} cho iso={p["iso"]}')
    except ValueError:
        err('iso phải dạng YYYY-MM-DD')
    if p.get('c') not in CATS:
        err(f'c phải là một trong {CATS}')
    if len(p.get('ex', '')) > 300:
        err('ex quá dài (tối đa 220 ký tự cho bài mới)')
    for k in ('cover', 'th'):
        v = p.get(k)
        if isinstance(v, str) and v and not os.path.exists(os.path.join(ROOT, v)):
            err(f'không thấy file {k}: {v}')
    bp = os.path.join(BODY, f'{pid}.json')
    if not os.path.exists(bp):
        err(f'thiếu file nội dung body/{pid}.json')
        return E
    b = json.load(open(bp, encoding='utf-8'))
    if not b.get('html'):
        err('body.html rỗng')
    if p.get('n') != len(b.get('imgs') or []):
        err(f'n={p.get("n")} phải bằng số ảnh trong imgs ({len(b.get("imgs") or [])})')
    for u in b.get('imgs') or []:
        if not os.path.exists(os.path.join(ROOT, u)):
            err(f'không thấy ảnh {u}')
    if strict:
        if not p.get('te') or not p.get('pe'):
            err('thiếu te/pe (tiêu đề, tóm tắt tiếng Anh)')
        if not b.get('he'):
            err('thiếu body.he (nội dung tiếng Anh)')
        if len(p.get('ex', '')) > 220:
            err('ex tối đa 220 ký tự')
        if len(p.get('t', '')) > 150:
            err('t tối đa 150 ký tự')
        if p.get('t', '') == p.get('t', '').upper() and re.search('[A-ZĐ]{4}', p.get('t', '')):
            err('tiêu đề không viết HOA toàn bộ')
        if p.get('th'):
            if img_size(os.path.join(ROOT, p['th'])) != (560, 448):
                err('ảnh thu nhỏ phải 560×448')
        for lang in ('html', 'he'):
            s = TagScan()
            s.feed(b.get(lang) or '')
            bad = s.tags - NEW_TAGS
            if bad:
                err(f'body.{lang} dùng thẻ không cho phép: {sorted(bad)}')
            if s.bad_attrs:
                err(f'body.{lang} dùng thuộc tính không cho phép: {s.bad_attrs[:5]}')
            if BANNED.search(b.get(lang) or ''):
                err(f'body.{lang} nhắc tới website/fanpage cũ')
            if re.search(r'\bbộ môn\b', b.get(lang) or '', re.I):
                err(f'body.{lang}: không dùng "bộ môn"')
    else:
        for lang in ('html', 'he'):
            s = TagScan()
            s.feed(b.get(lang) or '')
            bad = s.tags - ALLOWED_TAGS - {'iframe'}
            if bad:
                err(f'body.{lang} dùng thẻ không cho phép: {sorted(bad)}')
            if any(a.startswith('script') or '[on' in a for a in s.bad_attrs):
                err(f'body.{lang} có mã chạy được')
    return E


# ---------- ảnh ----------
def make_photos(pid, src, face=None):
    """Tạo assets/people/<id>.jpg (600×800) và assets/people/av/<id>.jpg (300×300)."""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    W, H = im.size
    if min(W, H) < 400:
        raise SystemExit(f'Ảnh quá nhỏ ({W}×{H}); cần cạnh ngắn ít nhất 400px.')
    if face:
        cx, cy, fw = face
    else:
        cx, cy, fw = 0.5, 0.30 if H > W else 0.38, 0.30 if H > W else 0.22
    fx, fy, fwp = cx * W, cy * H, fw * W

    def crop(w, h, top):
        x0 = min(max(0, fx - w / 2), max(0, W - w))
        y0 = min(max(0, top), max(0, H - h))
        return im.crop((int(x0), int(y0), int(x0 + w), int(y0 + h)))

    pw = min(W, fwp * 2.6, H * 3 / 4)
    ph = pw * 4 / 3
    crop(pw, ph, fy - fwp * 0.95).resize((600, 800), Image.LANCZOS).save(
        os.path.join(ROOT, f'assets/people/{pid}.jpg'), quality=88)
    side = min(W, H, fwp * 2.0)
    os.makedirs(os.path.join(ROOT, 'assets/people/av'), exist_ok=True)
    crop(side, side, fy - side * 0.45).resize((300, 300), Image.LANCZOS).save(
        os.path.join(ROOT, f'assets/people/av/{pid}.jpg'), quality=88)


def make_thumb(src, dst):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    ImageOps.fit(im, (560, 448), Image.LANCZOS, centering=(0.5, 0.4)).save(dst, quality=85)


def save_cover(src, dst):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    im.thumbnail((1600, 1600), Image.LANCZOS)
    im.save(dst, quality=86)


# ---------- lệnh ----------
def cmd_check(a):
    _, P = load_js(PEOPLE)
    _, N = load_js(POSTS)
    E = []
    ids = [p['id'] for p in P]
    if len(ids) != len(set(ids)):
        E.append('id hồ sơ bị trùng')
    for p in P:
        E += check_person(p)
    nids = [p['id'] for p in N]
    if len(nids) != len(set(nids)):
        E.append('id bài viết bị trùng')
    for p in N:
        E += check_post(p, strict=p['id'].startswith('n20') or a.strict)
    for e in E:
        print(e)
    print(f'\n{len(P)} hồ sơ, {len(N)} bài viết: {len(E)} lỗi.')
    return 1 if E else 0


def cmd_fix(a):
    pre, P = load_js(PEOPLE)
    before = json.dumps(P, ensure_ascii=False)
    P = [normalize_person(p) for p in P]
    if json.dumps(P, ensure_ascii=False) != before:
        save_js(PEOPLE, pre, P)
        print('Đã chuẩn hoá assets/people.js')
    else:
        print('Không có gì cần chuẩn hoá.')
    return 0


def cmd_show(a):
    _, P = load_js(PEOPLE)
    p = next((x for x in P if x['id'] == a.id), None)
    if not p:
        print(f'Không có hồ sơ {a.id}. Các id: ' + ', '.join(x['id'] for x in P))
        return 1
    print(json.dumps(p, ensure_ascii=False, indent=1))
    return 0


def cmd_update(a):
    pre, P = load_js(PEOPLE)
    patch = json.load(open(a.patch, encoding='utf-8'))
    pid = patch.get('id')
    i = next((j for j, x in enumerate(P) if x['id'] == pid), None)
    if i is None:
        if not a.new:
            print(f'Không có hồ sơ "{pid}". Thêm --new để tạo hồ sơ mới.')
            return 1
        P.append({'id': pid, 'sec': {}, 'en': {}})
        i = len(P) - 1
    p = json.loads(json.dumps(P[i]))
    for k, v in patch.items():
        if k in ('sec', 'en') and isinstance(v, dict):
            p.setdefault(k, {}).update(v)
        else:
            p[k] = v
    for k in [k for k, v in list(p.items()) if v is None]:
        del p[k]
    p = normalize_person(p)
    E = check_person(p)
    if E:
        print('KHÔNG ghi vì còn lỗi:')
        print('\n'.join(E))
        return 1
    P[i] = p
    save_js(PEOPLE, pre, P)
    bump_version()
    print(f'Đã cập nhật hồ sơ {pid}.')
    return 0


def cmd_photo(a):
    face = tuple(float(x) for x in a.face.split(',')) if a.face else None
    make_photos(a.id, a.src, face)
    pre, P = load_js(PEOPLE)
    for p in P:
        if p['id'] == a.id:
            p['photo'] = f'assets/people/{a.id}.jpg'
            p['av'] = f'assets/people/av/{a.id}.jpg'
    save_js(PEOPLE, pre, P)
    bump_version()
    print(f'Đã tạo assets/people/{a.id}.jpg và assets/people/av/{a.id}.jpg. Mở 2 file để kiểm tra mặt có nằm giữa không.')
    return 0


def cmd_add_post(a):
    pre, N = load_js(POSTS)
    spec = json.load(open(a.post, encoding='utf-8'))
    iso = spec['iso']
    dt = datetime.date.fromisoformat(iso)
    base = 'n' + dt.strftime('%Y%m%d')
    seq = 1 + sum(1 for p in N if p['id'].startswith(base))
    pid = f'{base}{seq:02d}'
    folder = os.path.join(ROOT, 'assets/news', pid)
    os.makedirs(folder, exist_ok=True)
    imgs = []
    for k, src in enumerate(a.images, 1):
        rel = f'assets/news/{pid}/{k:02d}.jpg'
        save_cover(src, os.path.join(ROOT, rel))
        imgs.append(rel)
    post = {'id': pid, 'd': dt.strftime('%d.%m.%Y'), 'iso': iso, 't': clean_line(spec['t'], False),
            'te': clean_line(spec['te'], False), 'c': spec['c'], 'cover': imgs[0] if imgs else '',
            'ex': spec.get('ex') or re.sub(r'<[^>]+>', ' ', spec['html']), 'pe': spec['pe'],
            'src': spec.get('src', ''), 'news': True, 'n': len(imgs)}
    post['ex'] = re.sub(r'\s+', ' ', post['ex']).strip()
    if len(post['ex']) > 220:
        post['ex'] = post['ex'][:217].rsplit(' ', 1)[0] + '...'
    if imgs:
        th = f'assets/news/thumb/{pid}.jpg'
        make_thumb(os.path.join(ROOT, imgs[0]), os.path.join(ROOT, th))
        post['th'] = th
    # Cho phép bài viết chèn ảnh bằng ký hiệu IMG01, IMG02… vì lúc soạn chưa biết id bài.
    for k, rel in enumerate(imgs, 1):
        for lang in ('html', 'he'):
            spec[lang] = (spec.get(lang) or '').replace(f'IMG{k:02d}', rel)
    body = {'html': spec['html'], 'he': spec['he'], 'imgs': imgs}
    json.dump(body, open(os.path.join(BODY, f'{pid}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    E = check_post(post, strict=True)
    if E:
        print('KHÔNG thêm bài vì còn lỗi:')
        print('\n'.join(E))
        os.remove(os.path.join(BODY, f'{pid}.json'))
        return 1
    pos = next((j for j, p in enumerate(N) if not p.get('feat') and p['iso'] <= iso), len(N))
    N.insert(pos, post)
    save_js(POSTS, pre, N)
    bump_version()
    print(f'Đã thêm bài {pid}: bai-viet.html?id={pid}')
    return 0


def bump_version():
    """Đổi tham số ?v= của people.js và data.js trong các trang để trình duyệt tải bản mới."""
    v = datetime.datetime.now().strftime('%Y%m%d%H%M')
    for f in os.listdir(ROOT):
        if f.endswith('.html'):
            path = os.path.join(ROOT, f)
            s = open(path, encoding='utf-8').read()
            n = re.sub(r'(people\.js|news/data\.js)\?v=[0-9a-z]+', lambda m: f'{m.group(1)}?v={v}', s)
            if n != s:
                open(path, 'w', encoding='utf-8').write(n)


def cmd_preview(a):
    print(subprocess.run(['git', 'status', '--short'], cwd=ROOT, capture_output=True, text=True).stdout or 'Không có thay đổi.')
    return 0


def main():
    ap = argparse.ArgumentParser(description='Quản lý nội dung CTAS')
    sp = ap.add_subparsers(dest='cmd', required=True)
    c = sp.add_parser('check'); c.add_argument('--strict', action='store_true', help='áp quy tắc bài mới cho mọi bài'); c.set_defaults(f=cmd_check)
    sp.add_parser('fix').set_defaults(f=cmd_fix)
    c = sp.add_parser('show-person'); c.add_argument('id'); c.set_defaults(f=cmd_show)
    c = sp.add_parser('update-person'); c.add_argument('patch'); c.add_argument('--new', action='store_true'); c.set_defaults(f=cmd_update)
    c = sp.add_parser('photo'); c.add_argument('id'); c.add_argument('src'); c.add_argument('--face'); c.set_defaults(f=cmd_photo)
    c = sp.add_parser('add-post'); c.add_argument('post'); c.add_argument('images', nargs='*'); c.set_defaults(f=cmd_add_post)
    sp.add_parser('preview').set_defaults(f=cmd_preview)
    a = ap.parse_args()
    sys.exit(a.f(a))


if __name__ == '__main__':
    main()
