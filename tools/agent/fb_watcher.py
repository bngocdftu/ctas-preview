#!/usr/bin/env python3
"""Watcher: quét fanpage Facebook CTAS.FTU định kỳ, tự nhập bài mới vào web.

Lần đầu — đăng nhập thủ công (trình duyệt có giao diện):
    .venv/bin/python fb_watcher.py login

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

Cookie Facebook lưu ở cookies.json. Khi hết hạn, chạy "login" lại.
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
FANPAGE_MBASIC = 'https://mbasic.facebook.com/CTAS.FTU'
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


# ──── login ────

def cmd_login(args):
    """Mở Chrome để đăng nhập Facebook thủ công; lưu cookie sau khi đóng."""
    from playwright.sync_api import sync_playwright
    profile = args.profile
    os.makedirs(profile, exist_ok=True)

    log('Mở Chrome — đăng nhập Facebook trong cửa sổ trình duyệt.')
    log('Đăng nhập xong, BẤM NÚT X để đóng cửa sổ — cookie sẽ tự động lưu.')

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel='chrome',
            headless=False,
            args=['--disable-blink-features=AutomationControlled'],
        )
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 900},
            locale='vi-VN',
            user_agent=UA,
        )
        page = ctx.new_page()
        page.goto('https://www.facebook.com', wait_until='domcontentloaded')
        log('Trình duyệt đã mở. Đăng nhập rồi đóng cửa sổ.')

        try:
            page.wait_for_event('close', timeout=600000)
        except Exception:
            pass

        cookies = ctx.cookies()
        save_cookies(profile, cookies)
        log(f'Đã lưu {len(cookies)} cookie vào {cookies_path(profile)}')

        fb = [c for c in cookies if 'facebook.com' in c.get('domain', '')]
        log(f'  Trong đó {len(fb)} cookie facebook.com')

        ctx.close()
        browser.close()

    log('Xong. Giờ chạy "scan" để quét bài mới.')
    return 0


# ──── scan ────

def _extract_mbasic_posts(raw_html):
    """Trích link bài viết từ HTML của mbasic.facebook.com."""
    urls = set()
    for m in re.finditer(r'href="(/CTAS\.FTU/posts/[^"]+)"', raw_html):
        urls.add('https://www.facebook.com' + htmllib.unescape(m.group(1)))
    for m in re.finditer(r'href="(/story\.php\?[^"]*id=\d+[^"]*)"', raw_html):
        urls.add('https://www.facebook.com' + htmllib.unescape(m.group(1)))
    for m in re.finditer(r'href="(/permalink\.php\?[^"]*story_fbid=[^"]+)"', raw_html):
        urls.add('https://www.facebook.com' + htmllib.unescape(m.group(1)))
    return list(urls)


def cmd_scan(args):
    """Quét fanpage qua mbasic (nhẹ), tìm bài mới, nhập từng bài vào web."""
    from playwright.sync_api import sync_playwright
    profile = args.profile
    cookies = load_cookies(profile)
    if not cookies:
        sys.exit(f'Chưa có cookie. Chạy "login" trước:\n'
                 f'  {sys.executable} {__file__} login')

    seen = load_seen(profile)
    known = known_sources()
    all_known = seen | known

    log(f'Quét {FANPAGE_MBASIC} …')
    log(f'  Đã biết: {len(known)} bài trên web, {len(seen)} link đã quét')
    new_urls = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel='chrome',
            headless=True,
            args=['--disable-blink-features=AutomationControlled'],
        )
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 2400},
            locale='vi-VN',
            user_agent=UA,
        )
        ctx.add_cookies(cookies)
        try:
            page = ctx.new_page()
            log('  Đang tải trang…')
            page.goto(FANPAGE_MBASIC, wait_until='load', timeout=30000)
            final_url = page.url
            log(f'  URL: {final_url}')

            if '/login' in final_url or '/checkpoint' in final_url:
                log('Cookie hết hạn — cần chạy "login" lại.')
                ctx.close()
                browser.close()
                return 2

            has_login = page.query_selector('input[name="email"], input[name="pass"]')
            if has_login:
                log('Cookie hết hạn — cần chạy "login" lại.')
                ctx.close()
                browser.close()
                return 2

            log('  Đã đăng nhập, trích link bài…')
            raw_html = page.content()
            hrefs = _extract_mbasic_posts(raw_html)
            log(f'  Trang 1: {len(hrefs)} link')

            see_more = page.query_selector(
                'a[href*="/CTAS.FTU"][href*="sectionLoadingID"],'
                'a[href*="/CTAS.FTU"][href*="cursor"]'
            )
            if see_more:
                try:
                    see_more.click(timeout=10000)
                    page.wait_for_load_state('load', timeout=15000)
                    raw2 = page.content()
                    h2 = _extract_mbasic_posts(raw2)
                    hrefs.extend(h2)
                    log(f'  Trang 2: thêm {len(h2)} link')
                except Exception as e:
                    log(f'  Không tải thêm: {e}')

            log(f'  Tổng: {len(hrefs)} link bài viết')

            for href in hrefs:
                norm = normalize_fb(href)
                if norm not in all_known:
                    new_urls.append(norm)
                    all_known.add(norm)
        finally:
            ctx.close()
            browser.close()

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

    sub.add_parser('login', help='Mở trình duyệt để đăng nhập Facebook thủ công')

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

    if args.cmd == 'login':
        return cmd_login(args)
    elif args.cmd == 'scan':
        return cmd_scan(args)


if __name__ == '__main__':
    sys.exit(main() or 0)
