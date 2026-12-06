#!/usr/bin/env python3
"""Trang chat admin để sửa nội dung website CTAS bằng Qwen.

Chạy trên máy V100 (đã clone repo, có quyền push lên cả 2 remote):
  pip install fastapi uvicorn httpx pillow python-multipart
  export ADMIN_PASSWORD='...'                # mật khẩu đăng nhập duy nhất
  export LLM_API_KEY='sk-...'   # API key swarm.ftds.online (Settings > Account > API Keys)
  uvicorn tools.agent.server:app --host 0.0.0.0 --port 8080
"""
import hashlib, hmac, json, os, re, secrets, subprocess, time
import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CTAS = ['python3', os.path.join(ROOT, 'tools/content/ctas.py')]
UPLOADS = os.path.join(ROOT, '.agent-uploads')
os.makedirs(UPLOADS, exist_ok=True)
PASSWORD = os.environ.get('ADMIN_PASSWORD') or ''
LLM_URL = os.environ.get('LLM_URL', 'https://swarm.ftds.online/api')
LLM_MODEL = os.environ.get('LLM_MODEL', 'Qwen3.8-27B')
LLM_KEY = os.environ.get('LLM_API_KEY', '')
SECRET = os.environ.get('SESSION_SECRET') or secrets.token_hex(32)
RULES = open(os.path.join(ROOT, 'tools/content/CONTENT_RULES.md'), encoding='utf-8').read()

SYSTEM = f"""Bạn là trợ lý biên tập website CTAS (ctas.ftu.edu.vn). Bạn chỉ làm việc qua các công cụ được cấp.

Nguyên tắc bắt buộc:
- Luôn trả lời bằng tiếng Việt, ngắn gọn.
- Trước khi sửa hồ sơ, gọi show_person để xem dữ liệu hiện tại. Chỉ gửi các trường cần đổi.
- Mỗi khi đổi một trường tiếng Việt, phải gửi kèm bản dịch tiếng Anh tương ứng trong "en" (cùng số dòng).
- Không bịa thông tin. Thiếu thì hỏi lại admin.
- Nếu công cụ trả về lỗi, đọc lỗi, sửa dữ liệu và gọi lại. Không được bỏ qua lỗi.
- Không tự đăng lên web. Sau khi sửa xong, tóm tắt thay đổi và nhắc admin bấm "Đăng lên web".
- Ảnh do admin tải lên có tên dạng upload:<tên file>; dùng đúng tên đó khi gọi set_photo hoặc add_post.

Quy tắc nội dung (bắt buộc tuân theo y hệt):

{RULES}
"""

TOOLS = [
    {'type': 'function', 'function': {'name': 'list_people', 'description': 'Danh sách id và tên giảng viên',
                                      'parameters': {'type': 'object', 'properties': {}}}},
    {'type': 'function', 'function': {'name': 'show_person', 'description': 'Xem hồ sơ đầy đủ (JSON)',
                                      'parameters': {'type': 'object', 'properties': {'id': {'type': 'string'}}, 'required': ['id']}}},
    {'type': 'function', 'function': {
        'name': 'update_person',
        'description': 'Cập nhật hồ sơ. patch gồm id và các trường cần đổi (sec, en được gộp theo khoá). Đặt is_new=true để tạo hồ sơ mới.',
        'parameters': {'type': 'object', 'properties': {'patch': {'type': 'object'}, 'is_new': {'type': 'boolean'}}, 'required': ['patch']}}},
    {'type': 'function', 'function': {
        'name': 'set_photo', 'description': 'Tạo ảnh chân dung (3:4 và tròn) cho giảng viên từ ảnh đã tải lên. face="cx,cy,w" (0–1) nếu cần căn lại.',
        'parameters': {'type': 'object', 'properties': {'id': {'type': 'string'}, 'upload': {'type': 'string'}, 'face': {'type': 'string'}},
                       'required': ['id', 'upload']}}},
    {'type': 'function', 'function': {
        'name': 'add_post',
        'description': 'Thêm bài viết mới. post: {iso, t, te, c, html, he, pe, ex?, src?}. images: danh sách upload:..., ảnh đầu là ảnh bìa.',
        'parameters': {'type': 'object', 'properties': {'post': {'type': 'object'}, 'images': {'type': 'array', 'items': {'type': 'string'}}},
                       'required': ['post']}}},
    {'type': 'function', 'function': {'name': 'check', 'description': 'Kiểm tra toàn bộ dữ liệu theo quy tắc',
                                      'parameters': {'type': 'object', 'properties': {}}}},
]


def run(args, stdin=None):
    r = subprocess.run(CTAS + args, cwd=ROOT, capture_output=True, text=True, input=stdin, timeout=120)
    return (r.stdout + r.stderr).strip()[-6000:]


def upload_path(name):
    name = (name or '').removeprefix('upload:')
    p = os.path.join(UPLOADS, os.path.basename(name))
    if not os.path.exists(p):
        raise ValueError(f'Không có ảnh {name}')
    return p


def tmp_json(obj):
    p = os.path.join(UPLOADS, f'_{time.time_ns()}.json')
    json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return p


def call_tool(name, a):
    try:
        if name == 'list_people':
            s = open(os.path.join(ROOT, 'assets/people.js'), encoding='utf-8').read()
            P = json.loads(s[s.index('['):s.rindex(']') + 1])
            return '\n'.join(f"{p['id']}: {p['name']}" for p in P)
        if name == 'show_person':
            return run(['show-person', a['id']])
        if name == 'update_person':
            return run(['update-person', tmp_json(a['patch'])] + (['--new'] if a.get('is_new') else []))
        if name == 'set_photo':
            return run(['photo', a['id'], upload_path(a['upload'])] + (['--face', a['face']] if a.get('face') else []))
        if name == 'add_post':
            return run(['add-post', tmp_json(a['post'])] + [upload_path(x) for x in a.get('images') or []])
        if name == 'check':
            return run(['check'])
    except Exception as e:
        return f'LỖI: {e}'
    return f'Không có công cụ {name}'


# ---------- phiên đăng nhập ----------
def sign(v):
    return v + '.' + hmac.new(SECRET.encode(), v.encode(), hashlib.sha256).hexdigest()


def authed(req):
    c = req.cookies.get('s', '')
    v = c.rsplit('.', 1)[0]
    return bool(c) and hmac.compare_digest(sign(v), c) and int(v) > time.time()


app = FastAPI()
HISTORY = []  # một admin nên giữ một cuộc hội thoại


@app.post('/login')
async def login(password: str = Form(...)):
    if not PASSWORD or not hmac.compare_digest(password, PASSWORD):
        time.sleep(1)
        raise HTTPException(401, 'Sai mật khẩu')
    r = JSONResponse({'ok': True})
    r.set_cookie('s', sign(str(int(time.time()) + 7 * 86400)), httponly=True, samesite='strict', max_age=7 * 86400)
    return r


@app.post('/upload')
async def upload(req: Request, f: UploadFile = File(...)):
    if not authed(req):
        raise HTTPException(401)
    ext = os.path.splitext(f.filename or '')[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.heic'):
        raise HTTPException(400, 'Chỉ nhận ảnh')
    name = f'{time.strftime("%Y%m%d%H%M%S")}-{secrets.token_hex(3)}{ext}'
    open(os.path.join(UPLOADS, name), 'wb').write(await f.read())
    return {'name': f'upload:{name}'}


@app.post('/chat')
async def chat(req: Request):
    if not authed(req):
        raise HTTPException(401)
    msg = (await req.json())['message']
    HISTORY.append({'role': 'user', 'content': msg})
    steps = []
    async with httpx.AsyncClient(timeout=600, headers={'Authorization': f'Bearer {LLM_KEY}'} if LLM_KEY else {}) as cli:
        for _ in range(12):
            r = await cli.post(f'{LLM_URL}/chat/completions', json={
                'model': LLM_MODEL, 'temperature': 0.2, 'tools': TOOLS,
                'messages': [{'role': 'system', 'content': SYSTEM}] + HISTORY[-40:]})
            r.raise_for_status()
            m = r.json()['choices'][0]['message']
            HISTORY.append({k: v for k, v in m.items() if k in ('role', 'content', 'tool_calls') and v})
            if not m.get('tool_calls'):
                return {'reply': m.get('content') or '', 'steps': steps}
            for tc in m['tool_calls']:
                fn = tc['function']['name']
                try:
                    args = json.loads(tc['function'].get('arguments') or '{}')
                except json.JSONDecodeError:
                    args, out = {}, 'LỖI: arguments không phải JSON hợp lệ'
                else:
                    out = call_tool(fn, args)
                steps.append({'tool': fn, 'out': out[:1500]})
                HISTORY.append({'role': 'tool', 'tool_call_id': tc['id'], 'content': out})
    return {'reply': 'Dừng vì quá nhiều bước, hãy nói rõ hơn yêu cầu.', 'steps': steps}


@app.post('/reset')
async def reset(req: Request):
    if not authed(req):
        raise HTTPException(401)
    HISTORY.clear()
    return {'ok': True}


def git(*a):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


@app.get('/diff')
async def diff(req: Request):
    if not authed(req):
        raise HTTPException(401)
    return {'status': git('status', '--short', '--', 'assets', '*.html')[1], 'check': run(['check'])[-800:]}


@app.post('/publish')
async def publish(req: Request):
    if not authed(req):
        raise HTTPException(401)
    out = run(['check'])
    if not out.rstrip().endswith(': 0 lỗi.'):
        return {'ok': False, 'log': 'Chưa đăng vì còn lỗi:\n' + out}
    msg = (await req.json()).get('message') or 'Cập nhật nội dung qua trang quản trị'
    code, o = git('pull', '--rebase', '--autostash', 'origin', 'main')
    if code:
        return {'ok': False, 'log': 'Không kéo được bản mới nhất:\n' + o}
    git('add', 'assets', '*.html')
    code, o = git('commit', '-m', msg)
    if code:
        return {'ok': False, 'log': o}
    log = [o]
    for remote in ('origin', 'ftulabs'):
        code, o = git('push', remote, 'HEAD:main')
        log.append(f'{remote}: {o}')
        if code:
            return {'ok': False, 'log': '\n'.join(log)}
    return {'ok': True, 'log': '\n'.join(log) + '\nĐã đăng. Web cập nhật sau 1–2 phút.'}


@app.post('/discard')
async def discard(req: Request):
    if not authed(req):
        raise HTTPException(401)
    git('checkout', '--', 'assets', '*.html')
    git('clean', '-fd', 'assets')
    return {'ok': True}


@app.get('/', response_class=HTMLResponse)
async def index(req: Request):
    return open(os.path.join(os.path.dirname(__file__), 'index.html'), encoding='utf-8').read()
