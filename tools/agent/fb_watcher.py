#!/usr/bin/env python3
"""Watcher: quét fanpage Facebook CTAS.FTU định kỳ, tự nhập bài mới vào web.

Export cookie từ Chrome (cần pycookiecheat):
    .venv/bin/python fb_watcher.py refresh-cookies

Quét bài mới (chạy tay hoặc cron/launchd):
    .venv/bin/python fb_watcher.py scan
    .venv/bin/python fb_watcher.py scan --dry-run   # chỉ liệt kê, không nhập

Tuỳ chọn chung:
    --profile DIR    thư mục lưu dữ liệu (mặc định ~/.ctas-fb-session)

Tuỳ chọn scan:
    --dry-run        chỉ liệt kê bài mới, không nhập
    --no-push        nhập nhưng không push
    --max-imgs N     số ảnh tối đa mỗi bài (mặc định 8)
    --limit N        nhập tối đa N bài mới mỗi lần quét (mặc định 3)

Cookie Facebook lưu ở cookies.json, export từ Chrome qua pycookiecheat.
Mỗi lần scan, cron nên chạy refresh-cookies trước để cookie luôn mới.
"""
import argparse
import datetime
import html as htmllib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FANPAGE_URL = 'https://www.facebook.com/CTAS.FTU'
DEFAULT_PROFILE = os.path.expanduser('~/.ctas-fb-session')
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/156.0 Safari/537.36')
LOG_FILE = None


def log(*a):
    msg = datetime.datetime.now().strftime('[%H:%M:%S] ') + ' '.join(str(x) for x in a)
    print(msg, file=sys.stderr, flush=True)
    if LOG_FILE:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(msg + '\n')


def cookies_path(profile):
    return os.path.join(profile, 'cookies.json')


def seen_path(profile):
    return os.path.join(profile, 'seen.json')


def load_cookies(profile):
    try:
        return json.load(open(cookies_path(profile)))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_cookies(profile, cookies):
    os.makedirs(profile, exist_ok=True)
    json.dump(cookies, open(cookies_path(profile), 'w'), ensure_ascii=False, indent=1)


def load_seen(profile):
    try:
        return set(json.load(open(seen_path(profile))))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(profile, urls):
    os.makedirs(profile, exist_ok=True)
    json.dump(sorted(urls), open(seen_path(profile), 'w'), ensure_ascii=False, indent=1)


def known_sources():
    """Đọc data.js, trả về tập src đã có trên web."""
    path = os.path.join(ROOT, 'assets/news/data.js')
    txt = open(path, encoding='utf-8').read()
    m = re.search(r'\[.*\]', txt, re.S)
    if not m:
        return set()
    posts = json.loads(m.group(0))
    return {p['src'] for p in posts if p.get('src')}


def normalize_fb(url):
    """Chuẩn hoá link bài Facebook, bỏ tracking params."""
    url = url.split('#')[0]
    u = urllib.parse.urlsplit(url)
    q = urllib.parse.parse_qs(u.query)
    keep = {k: v[0] for k, v in q.items() if k in ('story_fbid', 'id', 'fbid', 'v')}
    query = urllib.parse.urlencode(keep)
    return urllib.parse.urlunsplit(('https', 'www.facebook.com', u.path, query, ''))


# ──── refresh-cookies ────

def cmd_refresh(args):
    """Export cookie Facebook từ Chrome (pycookiecheat) — không cần mở trình duyệt."""
    profile = args.profile
    os.makedirs(profile, exist_ok=True)
    chrome_profile = args.chrome_profile

    try:
        import pycookiecheat
    except ImportError:
        sys.exit('Cần cài pycookiecheat:\n  pip install pycookiecheat')

    cookie_db = os.path.expanduser(
        f'~/Library/Application Support/Google/Chrome/{chrome_profile}/Cookies')
    if not os.path.exists(cookie_db):
        sys.exit(f'Không tìm thấy cookie DB: {cookie_db}')

    httponly_names = {'xs', 'datr', 'sb', 'fr', 'ps_l', 'ps_n'}
    raw = pycookiecheat.chrome_cookies(
        'https://www.facebook.com', cookie_file=cookie_db, as_cookies=True)

    out = []
    for c in raw:
        out.append({
            'name': c.name, 'value': c.value,
            'domain': c.host_key, 'path': c.path,
            'secure': bool(c.is_secure),
            'httpOnly': c.name in httponly_names,
        })

    save_cookies(profile, out)
    names = [c['name'] for c in out]
    log(f'Đã export {len(out)} cookie: {", ".join(names)}')

    has_session = any(c['name'] in ('c_user', 'xs') for c in out)
    if not has_session:
        log('CẢNH BÁO: Không tìm thấy c_user hoặc xs — có thể chưa đăng nhập Facebook.')
        return 1
    return 0


# ──── scan ────

def _extract_www_posts(raw_html):
    """Trích link bài viết CTAS.FTU từ HTML của www.facebook.com."""
    urls = set()
    seen_ids = set()
    for m in re.finditer(r'/CTAS\.FTU/posts/(pfbid\w+)', raw_html):
        pid = m.group(1)
        urls.add(f'https://www.facebook.com/CTAS.FTU/posts/{pid}')
        seen_ids.add(pid)
    for m in re.finditer(r'href="(/CTAS\.FTU/posts/[^"]+)"', raw_html):
        urls.add('https://www.facebook.com' + htmllib.unescape(m.group(1)))
    for m in re.finditer(r'pfbid\w{30,}', raw_html):
        pfbid = m.group(0)
        if pfbid not in seen_ids:
            urls.add(f'https://www.facebook.com/CTAS.FTU/posts/{pfbid}')
            seen_ids.add(pfbid)
    for m in re.finditer(r'"post_id"\s*:\s*"(\d{15,})"', raw_html):
        nid = m.group(1)
        if nid not in seen_ids:
            urls.add(f'https://www.facebook.com/CTAS.FTU/posts/{nid}')
            seen_ids.add(nid)
    return list(urls)


PLAYWRIGHT_PROFILE = os.path.join(DEFAULT_PROFILE, 'playwright-profile')


def _fetch_fanpage_playwright():
    """Dùng Playwright persistent context để load fanpage, scroll lấy nhiều bài.
    Load trang 2 lần vì Facebook render bài khác nhau mỗi lần."""
    from playwright.sync_api import sync_playwright

    if not os.path.exists(PLAYWRIGHT_PROFILE):
        raise RuntimeError('Chưa có Playwright profile. Chạy cookie_refresh.py seed trước.')

    all_html_parts = []
    final_url = ''
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PLAYWRIGHT_PROFILE,
            channel='chrome',
            headless=True,
            viewport={'width': 1280, 'height': 900},
            locale='vi-VN',
            args=['--disable-blink-features=AutomationControlled',
                  '--no-sandbox'],
        )
        for attempt in range(2):
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(FANPAGE_URL, wait_until='domcontentloaded', timeout=30_000)
            time.sleep(4)

            final_url = page.url
            if '/login' in final_url or '/checkpoint' in final_url:
                ctx.close()
                return '', final_url

            for i in range(8):
                page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                time.sleep(2)

            all_html_parts.append(page.content())
            if attempt == 0:
                page.goto('about:blank', wait_until='domcontentloaded', timeout=10_000)
                time.sleep(1)

        ctx.close()
    return '\n'.join(all_html_parts), final_url


def _fetch_fanpage(cookie_str):
    """Fallback: GET bằng urllib khi không có Playwright profile."""
    import urllib.request
    headers = {
        'Cookie': cookie_str,
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.8',
        'Accept-Encoding': 'identity',
        'sec-ch-ua': '"Chromium";v="131", "Not_A Brand";v="24"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"macOS"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'none',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
    }
    req = urllib.request.Request(FANPAGE_URL, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace'), r.url


def cmd_scan(args):
    """Quét fanpage qua mbasic (urllib, nhẹ), tìm bài mới, nhập từng bài vào web."""
    profile = args.profile
    cookies = load_cookies(profile)
    if not cookies:
        sys.exit(f'Chưa có cookie. Chạy "login" trước:\n'
                 f'  {sys.executable} {__file__} login')

    seen = load_seen(profile)
    known = known_sources()
    all_known = seen | known

    log(f'Quét {FANPAGE_URL} …')
    log(f'  Đã biết: {len(known)} bài trên web, {len(seen)} link đã quét')
    new_urls = []

    cookie_str = '; '.join(f'{c["name"]}={c["value"]}' for c in cookies)
    try:
        if os.path.exists(PLAYWRIGHT_PROFILE):
            log('  Dùng Playwright (scroll để load thêm bài)...')
            raw_html, final_url = _fetch_fanpage_playwright()
        else:
            log('  Dùng urllib (chỉ HTML tĩnh)...')
            raw_html, final_url = _fetch_fanpage(cookie_str)
    except Exception as e:
        log(f'  Lỗi tải trang: {e}')
        return 1

    log(f'  URL: {final_url} ({len(raw_html)} bytes)')

    if '/login' in final_url or '/checkpoint' in final_url:
        log('Cookie hết hạn — cần export lại cookie từ Chrome.')
        return 2

    if 'name="email"' in raw_html and 'name="pass"' in raw_html:
        log('Cookie hết hạn — cần export lại cookie từ Chrome.')
        return 2

    hrefs = _extract_www_posts(raw_html)
    log(f'  Tìm thấy {len(hrefs)} link bài viết')

    for href in hrefs:
        norm = normalize_fb(href)
        if norm not in all_known:
            new_urls.append(norm)
            all_known.add(norm)

    unique = list(dict.fromkeys(new_urls))
    log(f'  → {len(unique)} bài chưa nhập')

    if not unique:
        log('Không có bài mới.')
        save_seen(profile, seen)
        return 0

    limit = args.limit
    if len(unique) > limit:
        log(f'  Giới hạn {limit} bài/lần (còn {len(unique) - limit} bài chờ lần sau)')
        rest = unique[limit:]
        unique = unique[:limit]
    else:
        rest = []

    imported = 0
    for i, url in enumerate(unique, 1):
        log(f'\n═══ Bài {i}/{len(unique)}: {url}')

        if args.dry_run:
            log('  (dry-run)')
            seen.add(url)
            continue

        cmd = [sys.executable, os.path.join(ROOT, 'tools/agent/fb_import.py'), url]
        if args.no_push:
            cmd.append('--no-push')
        if args.max_imgs:
            cmd.extend(['--max-imgs', str(args.max_imgs)])

        r = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=600)
        if r.stdout:
            print(r.stdout)
        if r.stderr:
            print(r.stderr, file=sys.stderr)

        if r.returncode == 0:
            seen.add(url)
            imported += 1
            log(f'  Đã nhập thành công')
        else:
            log(f'  Lỗi (exit {r.returncode}) — bỏ qua, thử lại lần sau')

        if i < len(unique):
            time.sleep(5)

    save_seen(profile, seen)
    log(f'\nTổng kết: nhập {imported}/{len(unique)} bài'
        + (f', còn {len(rest)} bài chờ lần sau' if rest else ''))
    return 0


# ──── main ────

def main():
    ap = argparse.ArgumentParser(
        description='Watcher: quét fanpage CTAS.FTU, tự nhập bài mới vào web')
    ap.add_argument('--profile', default=DEFAULT_PROFILE,
                    help=f'thư mục lưu dữ liệu (mặc định {DEFAULT_PROFILE})')
    sub = ap.add_subparsers(dest='cmd', required=True)

    r = sub.add_parser('refresh-cookies',
                       help='Export cookie Facebook từ Chrome (pycookiecheat)')
    r.add_argument('--chrome-profile', default='Profile 7',
                   help='Chrome profile chứa phiên Facebook (mặc định "Profile 7")')

    s = sub.add_parser('scan', help='Quét bài mới từ fanpage và nhập vào web')
    s.add_argument('--dry-run', action='store_true', help='chỉ liệt kê, không nhập')
    s.add_argument('--no-push', action='store_true', help='commit nhưng không push')
    s.add_argument('--max-imgs', type=int, default=8)
    s.add_argument('--limit', type=int, default=3,
                   help='nhập tối đa N bài mới mỗi lần quét (mặc định 3)')

    args = ap.parse_args()

    global LOG_FILE
    os.makedirs(args.profile, exist_ok=True)
    LOG_FILE = os.path.join(args.profile, 'watcher.log')

    if args.cmd == 'refresh-cookies':
        return cmd_refresh(args)
    elif args.cmd == 'scan':
        return cmd_scan(args)


if __name__ == '__main__':
    sys.exit(main() or 0)
