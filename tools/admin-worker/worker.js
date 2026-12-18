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

    // Nhận thông báo từ watcher (không cần auth/CORS, chỉ cần NOTIFY_KEY)
    if (u.pathname === '/notify' && req.method === 'POST') {
      const body = await req.json().catch(() => ({}));
      if (!body.key || !env.NOTIFY_KEY || body.key !== env.NOTIFY_KEY)
        return json({ error: 'invalid key' }, 403);
      const msg = String(body.message || '').slice(0, 2000);
      if (!msg) return json({ error: 'empty message' }, 400);
      // Gửi email qua Resend API
      if (env.RESEND_KEY) {
        const to = env.NOTIFY_EMAIL || 'minh@viai.io';
        const r = await fetch('https://api.resend.com/emails', {
          method: 'POST', headers: { Authorization: 'Bearer ' + env.RESEND_KEY, 'Content-Type': 'application/json' },
          body: JSON.stringify({ from: 'CTAS Watcher <onboarding@resend.dev>', to, subject: '[CTAS] ' + msg.slice(0, 100),
            text: msg + '\n\nGửi từ ctas-admin worker.' }),
        });
        const rj = await r.json().catch(() => ({}));
        return json({ ok: r.ok, email: rj });
      }
      console.log('[NOTIFY]', msg);
      return json({ ok: true, note: 'logged (RESEND_KEY chưa cấu hình — chưa gửi email)' });
    }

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

    if (u.pathname === '/fb-sync' && req.method === 'POST') return json(await fbSync(env));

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
  // Cron (wrangler.toml [triggers]): đưa bài mới của fanpage lên Tin tức
  async scheduled(ev, env, ctx) { ctx.waitUntil(fbSync(env).then(r => console.log('fb-sync', JSON.stringify(r)))); },
};

/* ============ Facebook watcher ============
   Secrets: FB_PAGE_ID, FB_PAGE_TOKEN (Page access token dài hạn). Var: FB_SINCE (YYYY-MM-DD, bỏ bài cũ hơn).
   Chỉ lấy bài gốc có chữ; bài share / không chữ bị bỏ; bài đã đăng nhận ra qua trường fb trong data.js. */
const CATS = ['Thông báo', 'Thành tích', 'Sự kiện', 'Nghiên cứu', 'Đào tạo', 'Doanh nghiệp', 'Giảng viên'];
const USES = 'bai-viet cloud co-cau dao-tao dinh-huong du-an-sinh-vien ftullm giang-vien gioi-thieu hoi-thao index khoa khong-gian lms nganh nghien-cuu techlab tin-tuc tuyen-dung'.split(' ').map(x => x + '.html');
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const b64 = buf => { let s = ''; const a = new Uint8Array(buf); for (let i = 0; i < a.length; i += 0x8000) s += String.fromCharCode(...a.subarray(i, i + 0x8000)); return btoa(s); };
const b64utf8 = str => b64(enc.encode(str));
const fromB64 = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\s/g, '')), c => c.charCodeAt(0)));

export function fbKeep(p, since, known) {
  if (!p.message || !p.message.trim()) return false;
  if (p.status_type === 'shared_story' || p.parent_id) return false;
  if (since && p.created_time.slice(0, 10) < since) return false;
  return !known.has(p.id);
}
export function fbImages(p) {
  const out = [], add = u => u && !out.includes(u) && out.push(u);
  for (const a of p.attachments?.data || []) {
    for (const s of a.subattachments?.data || []) add(s.media?.image?.src);
    add(a.media?.image?.src);
  }
  if (!out.length) add(p.full_picture);
  return out.slice(0, 20);
}
export function fbToPost(p, meta, id) {
  const lines = p.message.split(/\n+/).map(x => x.trim()).filter(Boolean);
  const iso = p.created_time.slice(0, 10), [y, m, d] = iso.split('-');
  const plain = lines.join(' ').replace(/[<>]/g, '');
  let t = (meta.t || lines[0]).replace(/[<>]/g, '');
  if (t.length > 160) t = t.slice(0, 157).replace(/\s\S*$/, '') + '...';
  const exSrc = meta.t ? plain : lines.slice(1).join(' ').replace(/[<>]/g, '') || plain;
  const ex = exSrc.length > 220 ? exSrc.slice(0, 217).replace(/\s\S*$/, '') + '...' : exSrc;
  return {
    post: { id, d: `${d}.${m}.${y}`, iso, t, te: meta.te || '', c: CATS.includes(meta.c) ? meta.c : 'Sự kiện', cover: '', ex,
      pe: meta.pe || '', src: p.permalink_url || '', news: true, n: 0, fb: p.id },
    body: { html: lines.map(x => '<p>' + esc(x) + '</p>').join(''), he: '', imgs: [] },
  };
}
async function fbMeta(env, msg) {
  if (!env.LLM_URL || !env.LLM_KEY) return {};
  try {
    const r = await fetch(env.LLM_URL, { method: 'POST', headers: { Authorization: 'Bearer ' + env.LLM_KEY, 'Content-Type': 'application/json' },
      body: JSON.stringify({ model: env.LLM_MODEL, temperature: 0, messages: [{ role: 'user', content:
        'Bài đăng fanpage của Trường Công nghệ và Khoa học ứng dụng (CTAS), ĐH Ngoại thương. Trả về DUY NHẤT JSON {"t":"tiêu đề tiếng Việt ngắn gọn, viết hoa chữ đầu câu","te":"English title","c":"một trong ' + CATS.join(', ') + '","pe":"English summary, 1-2 sentences"}.\n\n' + msg.slice(0, 6000) }] }) });
    const j = await r.json(), txt = j.choices?.[0]?.message?.content || '';
    return JSON.parse(txt.replace(/<think>[\s\S]*?<\/think>/g, '').match(/\{[\s\S]*\}/)[0]);
  } catch (e) { return {}; }
}
export async function fbSync(env) {
  if (!env.FB_PAGE_ID || !env.FB_PAGE_TOKEN) return { skipped: 'chưa cấu hình FB_PAGE_ID / FB_PAGE_TOKEN' };
  const gh = async (p, o = {}) => {
    const r = await fetch('https://api.github.com/repos/' + env.REPO + p, { ...o, headers: { Authorization: 'Bearer ' + env.GH_TOKEN,
      Accept: 'application/vnd.github+json', 'User-Agent': 'ctas-admin', 'Content-Type': 'application/json' } });
    if (!r.ok) throw new Error('GitHub ' + p + ' ' + r.status); return r.json();
  };
  const getFile = async p => fromB64((await gh('/contents/' + p + '?ref=main')).content);
  const fields = 'id,message,created_time,full_picture,permalink_url,status_type,parent_id,attachments{media,type,subattachments{media,type}}';
  const fr = await fetch(`https://graph.facebook.com/v21.0/${env.FB_PAGE_ID}/posts?limit=15&fields=${encodeURIComponent(fields)}&access_token=${env.FB_PAGE_TOKEN}`);
  const fj = await fr.json();
  if (!fr.ok) return { error: 'Facebook: ' + (fj.error?.message || fr.status) };

  const dataSrc = await getFile('assets/news/data.js'), at = dataSrc.indexOf('['), pre = dataSrc.slice(0, at);
  const POSTS = JSON.parse(dataSrc.slice(at).replace(/;\s*$/, ''));
  const known = new Set(POSTS.map(p => p.fb).filter(Boolean));
  const fresh = (fj.data || []).filter(p => fbKeep(p, env.FB_SINCE, known)).reverse(); // cũ trước, mới sau
  if (!fresh.length) return { added: [] };

  const files = {}, added = [];
  for (const p of fresh) {
    const base = 'fb' + p.created_time.slice(0, 10).replace(/-/g, '');
    let seq = 1; while (POSTS.some(x => x.id === base + String(seq).padStart(2, '0'))) seq++;
    const id = base + String(seq).padStart(2, '0');
    const { post, body } = fbToPost(p, await fbMeta(env, p.message), id);
    let k = 0;
    for (const url of fbImages(p)) {
      const r = await fetch(url); if (!r.ok) continue;
      const rel = `assets/news/${id}/${String(++k).padStart(2, '0')}.jpg`;
      files[rel] = { content: b64(await r.arrayBuffer()), b64: true }; body.imgs.push(rel);
      body.html += `<figure><img src="${rel}" alt="" loading="lazy"></figure>`;
    }
    post.cover = body.imgs[0] || ''; post.n = body.imgs.length;
    const pos = POSTS.findIndex(x => !x.feat && x.iso <= post.iso); POSTS.splice(pos < 0 ? POSTS.length : pos, 0, post);
    files[`assets/news/body/${id}.json`] = { content: JSON.stringify(body) };
    added.push(id + ' ' + post.t);
  }
  files['assets/news/data.js'] = { content: pre + JSON.stringify(POSTS) + ';\n' };
  const v = new Date().toISOString().replace(/\D/g, '').slice(0, 12);
  for (const pg of USES) {
    const s = await getFile(pg), n = s.split('news/data.js?v=').map((x, i) => i ? x.replace(/^[0-9a-z]+/, v) : x).join('news/data.js?v=');
    if (n !== s) files[pg] = { content: n };
  }
  const ref = await gh('/git/ref/heads/main'), cm = await gh('/git/commits/' + ref.object.sha);
  const tree = await Promise.all(Object.entries(files).map(async ([path, f]) => ({ path, mode: '100644', type: 'blob',
    sha: (await gh('/git/blobs', { method: 'POST', body: JSON.stringify({ content: f.content, encoding: f.b64 ? 'base64' : 'utf-8' }) })).sha })));
  const t = await gh('/git/trees', { method: 'POST', body: JSON.stringify({ base_tree: cm.tree.sha, tree }) });
  const c = await gh('/git/commits', { method: 'POST', body: JSON.stringify({ message: 'Facebook: ' + added.map(x => x.split(' ').slice(1).join(' ')).join(' | ').slice(0, 200), tree: t.sha, parents: [ref.object.sha] }) });
  await gh('/git/refs/heads/main', { method: 'PATCH', body: JSON.stringify({ sha: c.sha }) });
  return { added, commit: c.sha };
}
