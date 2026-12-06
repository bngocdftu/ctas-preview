// Máy chủ trung gian cho ctas.ftu.edu.vn/quan-tri.html.
// Giữ bí mật: ADMIN_PASSWORD, SESSION_SECRET, LLM_KEY, GH_TOKEN (wrangler secret put ...).
// Trình duyệt chỉ có phiên đăng nhập ký HMAC, không bao giờ thấy key.
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function hmac(env, s) {
  const k = await crypto.subtle.importKey('raw', enc.encode(env.SESSION_SECRET), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', k, enc.encode(s)));
}
function same(a, b) { if (a.length !== b.length) return false; let r = 0; for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i); return r === 0; }
async function authed(req, env) {
  const t = (req.headers.get('Authorization') || '').replace(/^Bearer /, ''), [exp, sig] = t.split('.');
  return !!exp && +exp > Date.now() / 1000 && same(sig || '', await hmac(env, exp));
}
function cors(req, env) {
  const o = req.headers.get('Origin') || '', ok = env.ORIGINS.split(',').includes(o);
  return ok ? { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Headers': 'authorization,content-type,accept',
    'Access-Control-Allow-Methods': 'GET,POST,PATCH,OPTIONS', 'Access-Control-Max-Age': '600', Vary: 'Origin' } : {};
}
export default {
  async fetch(req, env) {
    const H = cors(req, env), u = new URL(req.url);
    const out = (body, status = 200, h = {}) => new Response(body, { status, headers: { ...H, ...h } });
    const json = (o, s = 200) => out(JSON.stringify(o), s, { 'Content-Type': 'application/json' });
    if (req.method === 'OPTIONS') return out(null, 204);
    if (!H['Access-Control-Allow-Origin']) return json({ error: 'origin' }, 403);

    if (u.pathname === '/login' && req.method === 'POST') {
      const { password } = await req.json().catch(() => ({}));
      if (!password || !same(String(password), env.ADMIN_PASSWORD)) {
        await new Promise(r => setTimeout(r, 1500));
        return json({ error: 'Sai mật khẩu' }, 401);
      }
      const exp = String(Math.floor(Date.now() / 1000) + 7 * 86400);
      return json({ token: exp + '.' + (await hmac(env, exp)) });
    }
    if (!(await authed(req, env))) return json({ error: 'Phiên đăng nhập hết hạn' }, 401);

    if (u.pathname === '/llm' && req.method === 'POST') {
      const body = await req.json();
      body.model = env.LLM_MODEL;
      const r = await fetch(env.LLM_URL, { method: 'POST', body: JSON.stringify(body),
        headers: { Authorization: 'Bearer ' + env.LLM_KEY, 'Content-Type': 'application/json' } });
      return out(r.body, r.status, { 'Content-Type': 'application/json' });
    }
    if (u.pathname === '/gh' || u.pathname.startsWith('/gh/')) {
      // chỉ cho phép đúng một repo, chỉ các API nội dung/git
      const p = u.pathname.slice(3);
      if (p && !/^\/(contents|git)\//.test(p)) return json({ error: 'path' }, 403);
      const r = await fetch('https://api.github.com/repos/' + env.REPO + p + u.search, {
        method: req.method, body: ['POST', 'PATCH'].includes(req.method) ? await req.text() : undefined,
        headers: { Authorization: 'Bearer ' + env.GH_TOKEN, Accept: req.headers.get('Accept') || 'application/vnd.github+json',
          'User-Agent': 'ctas-admin', 'Content-Type': 'application/json' } });
      return out(r.body, r.status, { 'Content-Type': r.headers.get('Content-Type') || 'application/json' });
    }
    return json({ error: 'not found' }, 404);
  },
};
