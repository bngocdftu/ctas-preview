#!/usr/bin/env python3
"""Tự làm mới cookie Facebook trên máy ml (Linux).

Dùng Playwright persistent context — giữ phiên đăng nhập trong thư mục profile.
Mỗi lần chạy: mở trình duyệt headless, vào Facebook, cookie tự refresh, export ra JSON.

Lần đầu (cần VNC hoặc màn hình):
    python3 cookie_refresh.py login

Làm mới cookie (headless, chạy trong cron):
    python3 cookie_refresh.py refresh

Kiểm tra cookie còn sống:
    python3 cookie_refresh.py check
"""
import json
import os
import sys
import time
import datetime

PROFILE_DIR = os.path.expanduser('~/.ctas-fb-session/playwright-profile')
COOKIES_OUT = os.path.expanduser('~/.ctas-fb-session/cookies.json')
FB_URL = 'https://www.facebook.com/CTAS.FTU'


def log(msg):
    print(f'[{datetime.datetime.now():%H:%M:%S}] {msg}', flush=True)


def _export_cookies(context):
    """Lấy cookie Facebook từ Playwright context, ghi ra cookies.json."""
    all_cookies = context.cookies(['https://www.facebook.com'])
    out = []
    httponly_names = {'xs', 'datr', 'sb', 'fr', 'ps_l', 'ps_n'}
    for c in all_cookies:
        out.append({
            'name': c['name'], 'value': c['value'],
            'domain': c.get('domain', '.facebook.com'),
            'path': c.get('path', '/'),
            'secure': c.get('secure', True),
            'httpOnly': c['name'] in httponly_names,
        })
    os.makedirs(os.path.dirname(COOKIES_OUT), exist_ok=True)
    with open(COOKIES_OUT, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    names = [c['name'] for c in out]
    log(f'Export {len(out)} cookie: {", ".join(names)}')
    return out


def cmd_login():
    """Mở Chrome CÓ giao diện để đăng nhập thủ công. Cần DISPLAY (Xvfb/VNC)."""
    from playwright.sync_api import sync_playwright
    os.makedirs(PROFILE_DIR, exist_ok=True)

    display = os.environ.get('DISPLAY')
    if not display:
        log('CẢNH BÁO: Không có DISPLAY. Chạy Xvfb trước:')
        log('  Xvfb :99 -screen 0 1280x900x24 &')
        log('  export DISPLAY=:99')
        log('Hoặc dùng VNC.')
        sys.exit(1)

    log(f'Mở Chrome (DISPLAY={display}). Đăng nhập Facebook rồi đóng cửa sổ.')
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            channel='chrome',
            headless=False,
            viewport={'width': 1280, 'height': 900},
            locale='vi-VN',
            args=['--disable-blink-features=AutomationControlled'],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto('https://www.facebook.com', wait_until='domcontentloaded')
        log('Trình duyệt đã mở. Đăng nhập Facebook, xong thì ĐÓNG cửa sổ.')
        try:
            page.wait_for_event('close', timeout=600_000)
        except Exception:
            pass
        cookies = _export_cookies(ctx)
        ctx.close()

    has_session = any(c['name'] in ('c_user', 'xs') for c in cookies)
    if has_session:
        log('Đăng nhập thành công! Cookie đã lưu.')
    else:
        log('CẢNH BÁO: Không thấy c_user/xs — có thể chưa đăng nhập xong.')
    return 0 if has_session else 1


def cmd_refresh():
    """Mở Chrome headless với profile đã lưu, vào Facebook để refresh cookie."""
    from playwright.sync_api import sync_playwright

    if not os.path.exists(PROFILE_DIR):
        log('Chưa có profile. Chạy "login" trước.')
        return 1

    log('Refresh cookie (headless)...')
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            channel='chrome',
            headless=True,
            viewport={'width': 1280, 'height': 900},
            locale='vi-VN',
            args=['--disable-blink-features=AutomationControlled',
                  '--no-sandbox'],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto('https://www.facebook.com', wait_until='domcontentloaded',
                       timeout=30_000)
            time.sleep(3)
            final_url = page.url

            if '/login' in final_url or '/checkpoint' in final_url:
                log('Phiên đăng nhập hết hạn. Cần chạy "login" lại.')
                ctx.close()
                return 2

            has_login = page.query_selector('input[name="email"]')
            if has_login:
                log('Phiên đăng nhập hết hạn. Cần chạy "login" lại.')
                ctx.close()
                return 2

            cookies = _export_cookies(ctx)
            has_session = any(c['name'] in ('c_user', 'xs') for c in cookies)
            if not has_session:
                log('Không thấy c_user/xs — phiên có thể hết hạn.')
                ctx.close()
                return 2

            log('Cookie refresh thành công!')
            ctx.close()
            return 0

        except Exception as e:
            log(f'Lỗi: {e}')
            ctx.close()
            return 1


def cmd_check():
    """Kiểm tra cookies.json còn hợp lệ không (có c_user và xs)."""
    if not os.path.exists(COOKIES_OUT):
        log(f'Không tìm thấy {COOKIES_OUT}')
        return 1
    with open(COOKIES_OUT) as f:
        cookies = json.load(f)
    names = [c['name'] for c in cookies]
    log(f'Có {len(cookies)} cookie: {", ".join(names)}')
    if 'c_user' in names and 'xs' in names:
        log('OK — có c_user và xs.')
        return 0
    else:
        log('THIẾU c_user hoặc xs — cookie không hợp lệ.')
        return 1


def cmd_seed():
    """Tạo Playwright profile từ cookies.json đã có (không cần màn hình)."""
    from playwright.sync_api import sync_playwright

    if not os.path.exists(COOKIES_OUT):
        log(f'Không tìm thấy {COOKIES_OUT}. Copy cookie trước.')
        return 1

    with open(COOKIES_OUT) as f:
        raw_cookies = json.load(f)

    pw_cookies = []
    for c in raw_cookies:
        pw_cookies.append({
            'name': c['name'],
            'value': c['value'],
            'domain': c.get('domain', '.facebook.com'),
            'path': c.get('path', '/'),
            'secure': c.get('secure', True),
            'httpOnly': c.get('httpOnly', False),
            'sameSite': 'None',
        })

    os.makedirs(PROFILE_DIR, exist_ok=True)
    log(f'Seed {len(pw_cookies)} cookie vào profile...')

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE_DIR,
            channel='chrome',
            headless=True,
            viewport={'width': 1280, 'height': 900},
            locale='vi-VN',
            args=['--disable-blink-features=AutomationControlled',
                  '--no-sandbox'],
        )
        ctx.add_cookies(pw_cookies)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto('https://www.facebook.com', wait_until='domcontentloaded',
                       timeout=30_000)
            time.sleep(3)
            final_url = page.url
            if '/login' in final_url or '/checkpoint' in final_url:
                log('Cookie không hợp lệ hoặc đã hết hạn.')
                ctx.close()
                return 2
            log(f'Facebook loaded OK ({final_url})')
            _export_cookies(ctx)
            ctx.close()
            log('Seed thành công! Profile đã sẵn sàng cho refresh.')
            return 0
        except Exception as e:
            log(f'Lỗi: {e}')
            ctx.close()
            return 1


if __name__ == '__main__':
    cmds = ('login', 'refresh', 'check', 'seed')
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        print('  seed     — Tạo profile từ cookies.json (headless, không cần VNC)')
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == 'login':
        sys.exit(cmd_login())
    elif cmd == 'refresh':
        sys.exit(cmd_refresh())
    elif cmd == 'check':
        sys.exit(cmd_check())
    elif cmd == 'seed':
        sys.exit(cmd_seed())
