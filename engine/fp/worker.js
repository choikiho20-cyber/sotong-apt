// 설계사 홈페이지 한 곳(sotongfp) 일꾼 — build_fp.py 가 out/_worker.js 로 복사하면서 보안 머리글 표를 채운다.
// /<아이디>/… 는 out/t/ 의 빈칸 틀을 명단(D1 planners)의 값으로 채워 내준다. 신청하면 「승인 대기」, 운영자가 승인하면 열리고, 고치면 바로 바뀐다.
// 비밀값: SA_PASSWORD(운영자 화면) · SIGN_KEY(쿠키 서명·비밀번호 후추) · TG_TOKEN·TG_CHAT(신청 알림, 없으면 알림만 빠짐 — put_secrets_fp.py). 바인딩: DB(D1), ASSETS.
const HEADERS = /*HEADERS*/[];
const INSURERS = /*INSURERS*/[];
// 보험 세대 일꾼의 AI 창구 묶음({TOOL_API, call}) — build_fp.py 가 _build/unit/dist/_worker.js 를 통째로 감싸 넣는다(창구 코드를 두 벌로 두지 않는다)
const UNIT_API = /*UNIT_API*/null;
const AI_OFF = ['drawer', 'track'];   // 상품 서랍·방문 기록은 세대마다 따로 둔 DB 표를 쓴다 — 소통FP 명단 DB 엔 없다   // 보험사 이름(긴 것부터) — build_fp.py 가 insurers.json 에서 채운다

const DAY = 86400000;
const MONTH_DAYS = 30;            // 한 달(1/2 사용료) — 승인하면 30일이 열리고, 사용료를 확인할 때마다 운영자가 「+1달」·「+1년」
const CLEANUP_AFTER_DAYS = 30;    // 잠긴 뒤 이만큼 지나면 운영자 화면 「정리 대상」
const TERMS_VER = '2027-01-02';   // 1/2 제작 무료 · 사용료 월 1만 원/월 49,000원(월·연 결제) — 옛 판으로 동의한 사람은 관리 화면에서 새로 동의해야 도구가 열린다
const PLANS = ['', 'm10', 'y10', 'm49', 'y49', 'old'];   // 요금제: 미정 · 월 1만 · 연 10만 · 글해줌 월 4.9만 · 글해줌 연 49만 · 옛 약속(1년). 글자는 sa.js PLAN
const SHOW_COUNT_FROM = 10;       // 「지금 N명이 씁니다」는 이만큼 넘어야 보인다(적을 때 숫자는 오히려 깎아 먹는다)
const RESERVED = new Set(['apply', 'super-admin', 'api', 't', 'assets', 'tools', 'admin', 'index', 'robots', 'sitemap',
  'fp', 'og', 'www', 'blog', 'posts', 'privacy', 'login', 'logout', 'about', 'help', 'static', 'favicon', 'my', 'sa', 'notice',
  'terms', 'fp-notice', 'sotong', 'sotongfp', 'support', 'contact']);   // site/ 의 화면 이름은 전부 여기 있어야 한다(build_fp.py 가 검사)
const ID_RE = /^[a-z][a-z0-9-]{2,29}$/;
const SAFE = /^[^<>"'`\\&\u0000-\u001f]*$/;   // 화면·속성·구조화 데이터 어디에 들어가도 안전한 글자만
// cloudflareinsights 두 주소: Cloudflare 가 화면마다 끼워 넣는 방문 통계. 막혀 있어 첫 화면·신청서 방문이 안 세어졌다(12/27)
const ROOT_CSP = "default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; " +
  "font-src 'self' data: https://cdn.jsdelivr.net; img-src 'self' data: blob:; connect-src 'self' https://cloudflareinsights.com; frame-ancestors 'none'; " +
  "base-uri 'none'; form-action 'self'; object-src 'none'";
// 신청서만: 안내 영상(유튜브)을 끝까지 봤는지 알아야 해서 플레이어 스크립트·틀을 연다
const APPLY_CSP = ROOT_CSP.replace("script-src 'self'", "script-src 'self' https://www.youtube.com")
  .replace('frame-ancestors', 'frame-src https://www.youtube.com https://www.youtube-nocookie.com; frame-ancestors');
const SEC = {
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains', 'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY', 'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()',
  'Cross-Origin-Opener-Policy': 'same-origin',
};

const iso = (d = new Date()) => d.toISOString();
const later = days => iso(new Date(Date.now() + days * DAY));
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const json = (o, status = 200, extra = {}) => new Response(JSON.stringify(o), {
  status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...SEC, ...extra } });
const ipOf = req => req.headers.get('CF-Connecting-IP') || 'x';

// ---------- 확인(신청·일괄 등록·본인 수정이 같은 규칙) ----------
const FIELDS = {   // [필수, 최대 길이, 모양, 안내]
  name: [1, 20, /^[가-힣a-zA-Z ]{2,20}$/, '이름(한글·영문 2~20자)'],
  region: [1, 20, /^[가-힣a-zA-Z0-9 ·]{1,20}$/, '지역(예: 제천)'],
  phone: [1, 13, /^01[016789]-?\d{3,4}-?\d{4}$/, '휴대폰 번호(010-0000-0000)'],
  email: [1, 100, /^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i, '메일 주소'],
  kakao: [1, 120, /^https:\/\/(open|pf)\.kakao\.com\/[A-Za-z0-9_/]+$/, '카카오톡 주소(https://open.kakao.com/… 또는 https://pf.kakao.com/…)'],
  tagline: [1, 60, /^.{5,60}$/, '한 줄 소개(5~60자)'],
  intro: [0, 400, null, '소개 글(400자 안)'],
  agency: [1, 40, /^.{2,40}$/, '소속 대리점명'],
  agency_reg: [1, 30, /^.{3,30}$/, '대리점 등록번호'],
  // 12/26 정확히 14자리 — e-클린보험서비스 「보험설계사 정보조회」 칸이 14자리다(13자리로 들어온 신청은 조회가 안 됐다)
  reg: [1, 14, /^\d{14}$/, '설계사 고유번호(숫자 14자리)'],
  review: [0, 60, null, '준법감시 확인필 번호'],
  review_valid: [0, 40, null, '확인필 유효기간'],
};
const ALL = Object.keys(FIELDS);
const MUST = ['c1', 'c2', 'c4', 'c5', 'c6'];   // 필수 서약: 개인정보 · 약관(승인제·기간) · 광고 게재 · AI 키와 비용 · 게시 책임. c3 = 소식 수신(선택)
const EDITABLE = ['region', 'phone', 'kakao', 'tagline', 'intro', 'review', 'review_valid', 'agency', 'agency_reg'];   // 12/26 소속도 본인이 바꾼다(회사를 옮겨도 홈페이지는 이어진다)
function clean(input, keys, partial = false) {
  const out = {}, errs = [];
  for (const k of keys) {
    let v = String(input[k] ?? '').replace(/\s+/g, ' ').trim();
    if (k === 'reg') v = v.replace(/[-\s]/g, '');
    const [req, max, re, label] = FIELDS[k];
    if (!v) { if (req) errs.push(label); else out[k] = ''; continue; }
    if (!SAFE.test(v)) { errs.push(label + ' — 꺾쇠·따옴표·&·역슬래시는 못 씁니다'); continue; }
    if (v.length > max || (re && !re.test(v))) { errs.push(label); continue; }
    if (k === 'phone') v = v.replace(/-/g, '').replace(/^(\d{3})(\d{3,4})(\d{4})$/, '$1-$2-$3');
    if (k === 'email') v = v.toLowerCase();
    out[k] = v;
  }
  return { out, errs };
}
const okId = id => ID_RE.test(id) && !id.includes('--') && !id.endsWith('-') && !RESERVED.has(id);

// ---------- 비밀번호·쿠키 ----------
const te = new TextEncoder();
const b64 = buf => btoa(String.fromCharCode(...new Uint8Array(buf)));
async function hmac(env, msg) {
  const key = await crypto.subtle.importKey('raw', te.encode(env.SIGN_KEY), { name: 'HMAC', hash: 'SHA-512' }, false, ['sign']);
  return b64(await crypto.subtle.sign('HMAC', key, te.encode(msg))).replace(/[+/=]/g, c => ({ '+': '-', '/': '_', '=': '' })[c]);
}
// ponytail: 2만 회 — 무료 Workers CPU 한도 때문. 후추(SIGN_KEY)가 같이 들어가 저장값만 털려서는 못 푼다. 유료 플랜이면 10만 회로.
async function pbkdf2(env, pw, salt, iter) {
  const key = await crypto.subtle.importKey('raw', te.encode(pw + '\u0000' + env.SIGN_KEY), 'PBKDF2', false, ['deriveBits']);
  return b64(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-512', salt, iterations: iter }, key, 512));
}
async function hashPw(env, pw) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  return `pbkdf2$20000$${b64(salt)}$${await pbkdf2(env, pw, salt, 20000)}`;
}
async function checkPw(env, pw, stored) {
  const [, iter, salt, h] = String(stored).split('$');
  if (!h) return false;
  const got = await pbkdf2(env, pw, Uint8Array.from(atob(salt), c => c.charCodeAt(0)), +iter);
  return got.length === h.length && [...got].reduce((a, c, i) => a | (c.charCodeAt(0) ^ h.charCodeAt(i)), 0) === 0;
}
const cookieOf = (req, name) => (req.headers.get('Cookie') || '').split(/;\s*/).find(c => c.startsWith(name + '='))?.slice(name.length + 1) || '';
// bind = 저장된 비밀번호 해시 — 비밀번호를 바꾸면 다른 기기의 옛 쿠키가 전부 무효가 된다
async function makeTicket(env, who, hours, bind = '') {
  const exp = Date.now() + hours * 3600000;
  return `${who}.${exp}.${await hmac(env, `${who}.${exp}.${bind}`)}`;
}
async function readTicket(env, v, who, bind = '') {
  const [w, exp, sig] = decodeURIComponent(v).split('.');
  return !!sig && w === who && +exp > Date.now() && sig === await hmac(env, `${w}.${exp}.${bind}`);
}

// 같은 열쇠로 max 번 틀리면 mins 분 잠금 (운영자·설계사 로그인, 신청 남발)
async function isLocked(env, k, max = 5) {
  const r = await env.DB.prepare('SELECT n, until FROM fails WHERE k=?').bind(k).first();
  return !!r && r.until > iso() && r.n >= max;
}
// 한 문장으로 올리고(원자적) 올린 뒤의 횟수를 돌려준다. 읽고 나서 쓰면 한꺼번에 온 요청이 전부 「1번째」가 돼 영영 안 잠긴다
// (12/27 보안 검토 — 틀린 비밀번호 30개를 한꺼번에 보내니 30개 다 401, 잠금 0). 비밀번호 확인은 「먼저 세고 → 맞으면 되돌린다」(아래 sa 로그인·pwTry).
async function addFail(env, k, max = 5, mins = 30) {
  const r = await env.DB.prepare(`INSERT INTO fails(k, n, until) VALUES(?1, 1, ?2) ON CONFLICT(k) DO UPDATE SET
      until = CASE WHEN until <= ?3 OR n + 1 >= ?4 THEN ?2 ELSE until END, n = CASE WHEN until <= ?3 THEN 1 ELSE n + 1 END RETURNING n`)
    .bind(k, later(mins / 1440), iso(), max).first();
  return r.n;
}
const clearFail = (env, k) => env.DB.prepare('DELETE FROM fails WHERE k=?').bind(k).run();
const unFail = (env, ...ks) => env.DB.batch(ks.map(k => env.DB.prepare('UPDATE fails SET n = n - 1 WHERE k=? AND n > 0').bind(k)));   // 맞힌 사람이 방금 센 제 몫만 되돌린다

// ---------- 설계사 상태 ----------
function state(p) {
  const t = Date.now();
  if (p.status === 'suspended') return 'suspended';
  if (p.status === 'pending') return 'pending';
  if (!p.consent_at) return 'need_consent';
  if (Date.parse(p.expires_at) < t) return 'expired';
  return 'open';   // 1/2 사용료: 미접속 잠금은 없다 — 사용료를 내는 사람의 홈페이지를 로그인 안 했다고 닫지 않는다
}
function cleanupDue(p) {   // 잠긴 지 30일 넘음 → 운영자 화면 「정리 대상」
  return state(p) === 'expired' && Date.parse(p.expires_at) < Date.now() - CLEANUP_AFTER_DAYS * DAY;
}
// 승인된 설계사 수 — 10분에 한 번만 센다. SHOW_COUNT_FROM 아래면 0(숫자를 안 보여 준다). 지어낸 숫자 금지: 명단에서만.
let COUNT = { n: 0, at: 0 };
async function userCount(env) {
  if (Date.now() - COUNT.at > 600000) COUNT = { n: (await env.DB.prepare("SELECT COUNT(*) AS n FROM planners WHERE status='active' AND verified_at IS NOT NULL").first()).n, at: Date.now() };
  return COUNT.n >= SHOW_COUNT_FROM ? COUNT.n : 0;
}
const adBand = (origin, n) => `<p class="legal" style="margin-top:10px;padding-top:10px;border-top:1px solid rgba(128,128,128,.3)"><a href="${origin}/" rel="noopener"><b>소통FP</b> · 보험설계사 전용 홈페이지와 업무 도구${n ? ` · 설계사 ${n}명 사용 중` : ''} · 나도 만들기 →</a></p>`;
const getPlanner = (env, id) => env.DB.prepare('SELECT * FROM planners WHERE id=?').bind(id).first();
// 이메일 하나에 홈페이지 하나(1/2) — 결제(글해줌)가 이메일로 사람을 찾는다. 같은 이메일에 아이디가 둘이면 어느 쪽 기간을 늘릴지 알 수 없다
const emailTaken = (env, email) => env.DB.prepare('SELECT 1 FROM planners WHERE email=?').bind(email).first();
const touch = (env, id) => env.DB.prepare('UPDATE planners SET last_login=? WHERE id=?').bind(iso(), id).run();

// ---------- 틀 채우기 ----------
function fill(text, p, site) {
  const v = { name: p.name, region: p.region, phone: p.phone, phone_digits: p.phone.replace(/\D/g, ''), tagline: p.tagline,
    intro: p.intro || p.tagline, kakao: p.kakao, site, reg: p.reg, agency: p.agency, agency_reg: p.agency_reg,
    review: p.review || '소속사 준법감시 확인 진행 중', review_valid: p.review_valid || '확인 후 표기' };
  let t = text.replace(/⟦([a-z_]+)⟧/g, (m, k) => (k in v ? esc(v[k]) : m));
  if (p.photo) t = t.replaceAll('assets/hero.svg', 'photo.jpg');
  return t;
}
const TEXT = /^(text\/|application\/(json|xml|manifest\+json|javascript))/;

function headersFor(path) {   // build 가 준 _headers 표를 /<아이디>/ 뗀 경로로 맞춘다
  const h = {};
  for (const [pat, ops] of HEADERS) {
    const hit = pat === '/*' || pat === path || (pat.endsWith('/*') && path.startsWith(pat.slice(0, -1)));
    if (hit) for (const [k, val] of ops) { if (val === null) delete h[k]; else h[k] = val; }
  }
  return h;
}

function page(title, body, status = 200) {
  return new Response(`<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>${esc(title)}</title><link rel="stylesheet" href="/fp.css"></head>
<body class="fp-plain"><main class="fp-box">${body}</main><p class="fp-foot">홈페이지 제작 <a href="https://sotongmk.com" rel="noopener">소통마케팅센터</a></p></body></html>`,
  { status, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex', 'Content-Security-Policy': ROOT_CSP, ...SEC } });
}
const lockPage = () => page('페이지 점검 중', '<h1>페이지를 점검하고 있습니다</h1><p>잠시 후 다시 들러 주세요.</p>');
const notFound = () => page('없는 주소', '<h1>없는 주소입니다</h1><p>주소를 다시 확인해 주세요.</p>', 404);

// ---------- 정적 파일 ----------
const asset = (env, req, path) => env.ASSETS.fetch(new Request(new URL(path, req.url), { headers: req.headers }));
function relocate(r, from, to) {   // Pages 의 .html 떼기·폴더 슬래시 넘김이 /t/… 를 가리키면 /<아이디>/… 로
  const u = new URL(r.headers.get('Location') || '', 'https://x');
  if (!u.pathname.startsWith(from)) return new Response(null, { status: 404 });
  return new Response(null, { status: r.status, headers: { Location: to + u.pathname.slice(from.length) + u.search } });
}
async function rootFile(env, req, path, extra = {}) {
  const r = await asset(env, req, path);
  const h = new Headers(r.headers);
  for (const [k, v] of Object.entries({ ...SEC, 'Content-Security-Policy': ROOT_CSP, ...extra })) h.set(k, v);
  return new Response(r.body, { status: r.status, headers: h });
}

function insertPlanner(env, id, f, pw, { source = 'apply', consent = false, mkt = 0, photo = null, status = 'active' } = {}) {
  const t = iso();
  return env.DB.prepare(`INSERT INTO planners(id,name,region,phone,email,kakao,tagline,intro,agency,agency_reg,reg,review,review_valid,photo,pw,
    consent_at,consent_mkt,terms_ver,status,source,created_at,expires_at,last_login) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
    .bind(id, f.name, f.region, f.phone, f.email, f.kakao, f.tagline, f.intro, f.agency, f.agency_reg, f.reg, f.review, f.review_valid,
      photo, pw, consent ? t : null, mkt, consent ? TERMS_VER : null, status, source, t, later(MONTH_DAYS), t).run();
}

// ---------- 운영자 ----------
async function saApi(env, req, sub) {
  const ip = ipOf(req);
  if (sub === 'login' && req.method === 'POST') {
    if (await isLocked(env, 'sa:' + ip)) return json({ error: '5번 틀려 30분 동안 잠겼습니다.' }, 429);
    const { password } = await req.json().catch(() => ({}));
    if (await addFail(env, 'sa:' + ip) > 5) return json({ error: '5번 틀려 30분 동안 잠겼습니다.' }, 429);   // 먼저 센다
    if (!env.SA_PASSWORD || password !== env.SA_PASSWORD) return json({ error: '비밀번호가 다릅니다.' }, 401);
    await clearFail(env, 'sa:' + ip);
    return json({ ok: true }, 200, { 'Set-Cookie': `sa=${await makeTicket(env, 'sa', 12)}; Path=/; Max-Age=43200; HttpOnly; Secure; SameSite=Strict` });
  }
  if (sub === 'logout') return json({ ok: true }, 200, { 'Set-Cookie': 'sa=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict' });
  if (!await readTicket(env, cookieOf(req, 'sa'), 'sa')) return json({ error: '로그인이 필요합니다.', login: true }, 401);

  if (sub === 'list') {
    const ps = (await env.DB.prepare(`SELECT id,name,region,phone,email,kakao,tagline,agency,agency_reg,reg,review,consent_at,consent_mkt,
      verified_at,status,source,created_at,expires_at,last_login, photo IS NOT NULL AS has_photo, COALESCE(plan,'') AS plan, COALESCE(memo,'') AS memo
      FROM planners LEFT JOIN plans ON planner_id=id ORDER BY created_at DESC`).all()).results;
    for (const p of ps) { p.state = state(p); p.cleanup = cleanupDue(p); }
    const ns = (await env.DB.prepare(`SELECT n.*, (SELECT COUNT(*) FROM notice_reads r WHERE r.notice_id=n.id) AS reads
      FROM notices n ORDER BY n.id DESC LIMIT 50`).all()).results;
    return json({ planners: ps, notices: ns });
  }
  if (req.method !== 'POST') return json({ error: '없는 창구' }, 404);
  const body = await req.json().catch(() => ({}));
  if (sub === 'act') {
    const p = await getPlanner(env, String(body.id || ''));
    if (!p) return json({ error: '없는 아이디' }, 404);
    const q = {
      // 승인 = 열기 + 30일을 승인일부터 셈. 검색 공개는 「확인」(e-클린 조회 뒤)에서 따로 — 12/26 사람이 많아져도 승인이 밀리지 않게
      approve: ["UPDATE planners SET status='active', expires_at=?, last_login=? WHERE status='pending' AND id=?", later(MONTH_DAYS), iso()],
      verify: ['UPDATE planners SET verified_at=? WHERE id=?', iso()],
      unverify: ['UPDATE planners SET verified_at=NULL WHERE id=?'],
      suspend: ["UPDATE planners SET status='suspended' WHERE id=?"],
      restore: ["UPDATE planners SET status='active', last_login=? WHERE id=?", iso()],
      // 사용료 확인 = 한 달/1년 늘림. 닫힌 뒤에 냈으면 오늘부터 — ponytail: 결제(글해줌)와 아직 안 이어져 운영자가 손으로 누른다, 이으면 결제 알림이 이 줄을 부른다
      extend: ['UPDATE planners SET expires_at=? WHERE id=?', iso(new Date(Math.max(Date.parse(p.expires_at), Date.now()) + MONTH_DAYS * DAY))],
      extend_year: ['UPDATE planners SET expires_at=? WHERE id=?', iso(new Date(Math.max(Date.parse(p.expires_at), Date.now()) + 365 * DAY))],
      delete: ['DELETE FROM planners WHERE id=?'],
    }[body.act];
    if (!q) return json({ error: '모르는 동작' }, 400);
    await env.DB.prepare(q[0]).bind(...q.slice(1), p.id).run();
    // 연결 코드 회차(post_codes)는 지우지 않고 올린다 — 지우면 0으로 돌아가, 같은 아이디로 새로 신청한 사람의 홈페이지에 옛 사람의 코드가 통했다(12/27 보안 검토).
    // 서명에 신청 시각을 넣는 방법(법인판)은 쓰지 않는다: 이미 글해줌에 코드를 넣어 둔 설계사의 코드가 전부 바뀐다.
    if (body.act === 'delete') await env.DB.batch([...['notice_reads', 'posts', 'plans'].map(tb => env.DB.prepare(`DELETE FROM ${tb} WHERE planner_id=?`).bind(p.id)),
      env.DB.prepare('INSERT INTO post_codes(planner_id, n) VALUES(?, 1) ON CONFLICT(planner_id) DO UPDATE SET n = n + 1').bind(p.id)]);
    return json({ ok: true });
  }
  if (sub === 'plan') {   // 요금제·메모(결제일·지점·소개한 분 등) — 결제와 이어지기 전까지 운영자가 손으로 적는다
    const id = String(body.id || ''), plan = String(body.plan || ''), memo = String(body.memo || '').trim();
    if (!PLANS.includes(plan) || memo.length > 200 || !SAFE.test(memo)) return json({ error: '요금제나 메모를 확인해 주세요(메모는 200자 안, 꺾쇠·따옴표·&는 못 씁니다).' }, 400);
    if (!await getPlanner(env, id)) return json({ error: '없는 아이디' }, 404);
    await env.DB.prepare('INSERT INTO plans(planner_id, plan, memo) VALUES(?1, ?2, ?3) ON CONFLICT(planner_id) DO UPDATE SET plan=?2, memo=?3').bind(id, plan, memo).run();
    return json({ ok: true });
  }
  if (sub === 'import') {   // 엑셀 붙여넣기 — 동의는 본인이 첫 로그인 때 직접 한다(지점이 대신 못 함)
    const rows = Array.isArray(body.rows) ? body.rows.slice(0, 300) : [];
    const res = [], seen = new Set();
    for (const row of rows) {
      const id = String(row.id || '').trim().toLowerCase();
      const { out, errs } = clean(row, ALL);
      if (!okId(id)) errs.unshift('영문 아이디(소문자·숫자·하이픈 3~30자)');
      else if (seen.has(id) || await getPlanner(env, id)) errs.unshift('이미 있는 아이디');
      if (out.email && (seen.has(out.email) || await emailTaken(env, out.email))) errs.push('이미 신청된 이메일(설계사마다 본인 이메일)');
      seen.add(id); seen.add(out.email);   // 아이디엔 @ 가 없어 한 묶음에 넣어도 안 섞인다
      if (errs.length) { res.push({ id, ok: false, errs }); continue; }
      if (body.dry) { res.push({ id, ok: true }); continue; }
      const temp = [...crypto.getRandomValues(new Uint8Array(8))].map(b => 'abcdefghjkmnpqrstuvwxyz23456789'[b % 31]).join('');
      await insertPlanner(env, id, out, await hashPw(env, temp), { source: 'import' });
      res.push({ id, ok: true, temp });
    }
    return json({ results: res });
  }
  if (sub === 'notice') {
    const text = String(body.body || '').trim(), kind = String(body.kind || '소식').trim();
    const link = String(body.link || '').trim(), label = String(body.link_label || '').trim();
    const target = String(body.target || '*').replace(/\s/g, '') || '*', days = Math.min(kind === '광고' ? 365 : 60, Math.max(1, +body.days || 7));   // 광고는 닫히지 않는 칸이라 길게 건다
    if (!text || text.length > 300 || !SAFE.test(text.replace(/\n/g, ' '))) return json({ error: '내용은 300자 안, 꺾쇠·따옴표·& 없이' }, 400);
    if (link && !/^(https:\/\/[^\s"'<>]+|[a-z0-9/_-]+\/?)$/.test(link)) return json({ error: '단추 주소는 https://… 또는 도구 안 경로(예: hidden/)' }, 400);
    if (!SAFE.test(label) || label.length > 20 || !SAFE.test(kind) || kind.length > 10) return json({ error: '단추 글자·종류를 확인하세요' }, 400);
    if (target !== '*' && !target.split(',').every(t => okId(t) || /^지역:[^,]{1,20}$/.test(t))) return json({ error: '받는 사람은 * 또는 아이디(쉼표로) 또는 지역:제천' }, 400);
    await env.DB.prepare('INSERT INTO notices(kind, body, link, link_label, target, starts_at, ends_at, created_at) VALUES(?,?,?,?,?,?,?,?)')
      .bind(kind, text, link, label, target, iso(), later(days), iso()).run();
    return json({ ok: true });
  }
  if (sub === 'notice-del') {
    await env.DB.prepare('DELETE FROM notices WHERE id=?').bind(+body.id).run();
    await env.DB.prepare('DELETE FROM notice_reads WHERE notice_id=?').bind(+body.id).run();
    return json({ ok: true });
  }
  return json({ error: '없는 창구' }, 404);
}

// ---------- 글해줌 글 (D1 posts) ----------
// 약속은 아파트 공용(engine/apt_publish.py)과 같다: {title, content(마크다운 ## 소제목, HTML 없음), summary, keywords[]} + 받는 사람 id.
// 저장소·토큰 없이 설계사별 「글해줌 연결 코드」로 받는다. 심의 자동점검(build.py compliance_check 와 같은 규칙)에 걸리면 held — 화면에 안 나간다.
// 연결 코드 = <아이디>.<서명 앞 40자>, 서명 = HMAC(SIGN_KEY, "posts:<아이디>:<회차>"). 저장하지 않고 매번 다시 계산해 맞춰 본다.
// 서버 열쇠 하나로 하지 않는 이유(12/25 글해줌 세션): 글해줌의 홈페이지 발행은 고객 PC 에서 돌아 열쇠가 PC 로 내려간다 — 하나면 전원의 홈페이지에 글을 올릴 수 있고,
// 아이디는 주소에 공개된 값이라 남의 아이디를 적어도 걸러지지 않는다. 코드는 본인이 로그인해야 보이고, 새면 그 한 명만 영향받으며 본인이 새로 만들 수 있다(회차 +1).
const postCode = async (env, id) => {
  const n = (await env.DB.prepare('SELECT n FROM post_codes WHERE planner_id=?').bind(id).first())?.n || 0;
  return `${id}.${(await hmac(env, `posts:${id}:${n}`)).slice(0, 40)}`;
};
const sameText = (a, b) => a.length === b.length && [...a].reduce((x, c, i) => x | (c.charCodeAt(0) ^ b.charCodeAt(i)), 0) === 0;   // 걸리는 시간이 내용과 무관한 비교
async function codeOwner(env, req) {   // 연결 코드의 주인(설계사) 또는 거절 응답
  const ip = ipOf(req), code = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '').trim();
  if (await isLocked(env, 'post:' + ip)) return json({ error: '연결 코드를 여러 번 틀려 30분 동안 잠겼습니다.' }, 429);
  const id = code.split('.')[0].toLowerCase(), p = okId(id) ? await getPlanner(env, id) : null;
  if (!p || !sameText(code, await postCode(env, p.id))) {
    await addFail(env, 'post:' + ip);
    return json({ error: '글해줌 연결 코드가 맞지 않습니다. 설계사 관리 화면의 「글해줌 연결 코드」를 다시 복사해 주세요.' }, 401);
  }
  await clearFail(env, 'post:' + ip);   // 맞는 코드가 오면 틀린 횟수를 지운다 — 한 PC 에서 코드를 고쳐 붙인 뒤에도 30분 잠기지 않게(로그인과 같은 방식)
  return p;
}
const POST_RULES = [   // [라벨, 패턴] — engine/insurance/build.py compliance_check 와 같이 고칠 것
  ['보험사 이름', INSURERS.length ? new RegExp(INSURERS.map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')) : /(?!)/],
  ['수익률·환급률 표현', /수익률|환급률/],
  ['보장 결과 단정 표현', /받으실 수 있습니다|보장해 드립|보장됩니다|확실히 받|무조건 받/],
  ['타사 비교 표현', /타사|다른 보험사보다/],
  ['최상급 표현', /1위|최고|최상급|유일한|업계 최|상위 ?\d+ ?%/],
  ['승환 유도 표현', /리모델링|갈아타/],
  ['근거 없는 만족도·비율 표현', /만족도|성공률|승인률|지급률/],
];
const SAFE_HREF = /^(https?:\/\/[^\s"'<>()]+|[\w./#?=-]+)$/;
// 제목·요약·키워드는 화면 속성과 구조화 데이터(JSON)에 그대로 들어간다 — 따옴표·꺾쇠·역슬래시·& 를 글자 단계에서 없앤다
const oneLine = s => String(s ?? '').replace(/[\s\u0000-\u001f]+/g, ' ').replace(/[<>\\`]/g, '').replace(/"/g, '”').replace(/'/g, '’').replace(/&/g, '＆').trim();
// 링크는 그리는 자리에서 한 번 더 검사한다 — 받을 때(cleanBody)와 그릴 때의 무늬가 달라 「[가]나](javascript:…)」가 걸러지지 않고 링크가 됐다(12/27 보안 검토). 두 곳 무늬를 같게.
const MD_LINK = /\[([^\[\]]+)\]\(([^)]*)\)/g;
const mdInline = s => s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  .replace(MD_LINK, (m, txt, href) => (SAFE_HREF.test(href) ? `<a href="${href}" target="_blank" rel="noopener">${txt}</a>` : txt));
function mdToHtml(md) {   // build.py md_to_html 과 같은 모양(## · ### · - · > · ---)
  const html = [], para = [], ul = [], quote = [];
  const flush = () => {
    if (para.length) html.push('<p>' + mdInline(para.join(' ')) + '</p>');
    if (ul.length) html.push('<ul>' + ul.map(i => `<li>${mdInline(i)}</li>`).join('') + '</ul>');
    if (quote.length) html.push('<blockquote><p>' + mdInline(quote.join(' ')) + '</p></blockquote>');
    para.length = ul.length = quote.length = 0;
  };
  for (const line of md.split('\n')) {
    const s = line.trim();
    if (!s) flush();
    else if (s.startsWith('### ')) { flush(); html.push(`<h3>${mdInline(s.slice(4))}</h3>`); }
    else if (s.startsWith('## ')) { flush(); html.push(`<h2>${mdInline(s.slice(3))}</h2>`); }
    else if (s === '---') { flush(); html.push('<hr>'); }
    else if (s.startsWith('> ')) { if (para.length || ul.length) flush(); quote.push(s.slice(2)); }
    else if (s.startsWith('- ')) { if (para.length || quote.length) flush(); ul.push(s.slice(2)); }
    else { if (ul.length || quote.length) flush(); para.push(s); }
  }
  flush();
  return html.join('\n');
}
function cleanBody(text) {   // apt_publish.clean + add 와 같은 기준: 해시태그·카드문구·사진 자리표 걷기, 태그 못 들어오게, 위험한 링크는 글자만
  let b = String(text ?? '').replace(/\r/g, '').trim().replace(/\[이미지[:：][^\]]*\]/g, '')
    .replace(/\n\s*해시태그\s*[:：][\s\S]*$/, '').replace(/\n(#\S+\s*)+$/, '').replace(/\n카드문구[:：]?\s*\n[\s\S]*$/, '').trim();
  b = b.replace(/[<"`\\]/g, c => ({ '<': '&lt;', '"': '”' })[c] || '');
  return b.replace(MD_LINK, (m, txt, href) => (SAFE_HREF.test(href) ? m : txt));
}
function postProblems(title, summary, body) {
  const hits = [];
  for (const [label, re] of POST_RULES) {
    const where = re.test(title + ' ' + summary) ? '제목·요약' : (body.split('\n').find(l => re.test(l)) || '').trim().slice(0, 40);
    if (where) hits.push(`${label}(${where})`);
  }
  return hits;
}
const kstDay = () => new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
async function receivePost(env, req) {
  const p = await codeOwner(env, req);
  if (p instanceof Response) return p;
  const b = await req.json().catch(() => ({}));
  if (b.id && String(b.id).trim().toLowerCase() !== p.id) return json({ error: '연결 코드의 주인과 글의 id 가 다릅니다.' }, 403);
  if (state(p) !== 'open') return json({ error: '이 설계사 홈페이지가 열려 있지 않습니다(승인 대기·정지·기간 끝).' }, 403);
  const title = oneLine(b.title).slice(0, 100), body = cleanBody(b.content);
  if (!title || body.replace(/[#>|*\-\s]/g, '').length < 100) return json({ error: '제목이 없거나 본문이 100자 미만입니다.' }, 400);   // 빈 글이 검색에 남으면 손해
  if (body.length > 30000) return json({ error: '본문이 너무 깁니다(3만 자 안).' }, 400);
  const summary = (oneLine(b.summary) || oneLine(body.replace(/[#>|*\-]/g, ' '))).slice(0, 150);
  const keywords = oneLine((Array.isArray(b.keywords) ? b.keywords : Array.isArray(b.tags) ? b.tags : []).join(', ')).slice(0, 200);
  // 보냈는데 답을 못 받아 다시 보내는 경우(글해줌 9/29 규칙) — 하루 안 같은 제목은 새로 넣지 않는다
  const dup = await env.DB.prepare('SELECT slug, status FROM posts WHERE planner_id=? AND title=? AND created_at>?').bind(p.id, title, later(-1)).first();
  if (dup) return json({ ok: dup.status === 'published', dup: true, slug: dup.slug, url: `${new URL(req.url).origin}/${p.id}/posts/${dup.slug}` });
  const hits = postProblems(title, summary, body), day = kstDay();
  const last = await env.DB.prepare('SELECT slug FROM posts WHERE planner_id=? AND slug LIKE ? ORDER BY id DESC LIMIT 1').bind(p.id, day + '-%').first();
  const slug = `${day}-${last ? +last.slug.slice(11) + 1 : 1}`;
  await env.DB.prepare('INSERT INTO posts(planner_id, slug, title, summary, keywords, body, day, status, hold_reason, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)')
    .bind(p.id, slug, title, summary, keywords, body, day, hits.length ? 'held' : 'published', hits.join(' · '), iso()).run();
  if (hits.length) return json({ ok: false, held: true, slug, error: '심의 자동점검에 걸려 보류했습니다(홈페이지에 안 나감): ' + hits.join(' · ') }, 422);
  return json({ ok: true, slug, url: `${new URL(req.url).origin}/${p.id}/posts/${slug}` });
}
const postRow = (p, reveal = '') => `<a class="post-row${reveal}" href="posts/${p.slug}.html"><span class="post-date">${p.day}</span><span class="post-title">${esc(p.title)}</span><span class="post-desc">${esc(p.summary)}</span></a>`;
// 틀의 글 빈칸 채우기. rest: '' = 첫 화면(최신 6편) · blog = 전체 · post = 글 한 편. 글이 없는 글 주소는 null.
async function fillPosts(env, t, p, site, kind, slug) {
  const list = (await env.DB.prepare(`SELECT slug, title, summary, keywords, day${kind === 'post' ? ', body' : ''} FROM posts WHERE planner_id=? AND status='published' ORDER BY id DESC LIMIT 500`).bind(p.id).all()).results;
  if (kind === 'post') {
    const one = list.find(x => x.slug === slug);
    if (!one) return null;
    const v = { post_title: esc(one.title), post_desc: esc(one.summary), post_keywords: esc(one.keywords), post_date: one.day, post_slug: one.slug, post_html: mdToHtml(one.body),
      post_related: list.filter(x => x.slug !== slug).slice(0, 3).map(o => `<li><a href="${o.slug}.html">${esc(o.title)}</a></li>`).join('') };
    return t.replace(/⟦(post_[a-z]+)⟧/g, (m, k) => (k in v ? v[k] : m));
  }
  const HOME = 6;
  const rows = kind === 'blog' ? list.map(x => postRow(x)).join('')
    : list.slice(0, HOME).map(x => postRow(x, ' reveal')).join('') + (list.length > HOME ? `<a class="btn btn-line posts-all reveal" href="blog.html">글 전체 보기 — ${list.length}편</a>` : '');
  // 치환값은 함수로 — 문자열로 넣으면 제목의 「$1」·「$&」 를 replace 가 해석한다(글해줌 10/19 사고와 같은 모양)
  return t.replace('⟦post_rows⟧', () => rows).replaceAll('⟦post_count⟧', String(list.length))
    .replace('⟦posts_ld⟧', () => JSON.stringify(list.map(x => ({ '@type': 'BlogPosting', headline: x.title, datePublished: x.day, url: `${site}/posts/${x.slug}` }))));
}

// ---------- 신청 ----------
// 운영자 알림(텔레그램 「글해줌 알림」 봇 — sotong-marketing 과 같은 방식). TG_CHAT 은 쉼표로 여러 명. 없거나 실패해도 신청은 그대로 된다.
async function tg(env, text) {
  if (!env.TG_TOKEN || !env.TG_CHAT) return;
  await Promise.all(String(env.TG_CHAT).split(',').map(c => c.trim()).filter(Boolean).map(chat_id =>
    fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/sendMessage`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id, text, disable_web_page_preview: true }) }).catch(() => null)));
}
async function apply(env, req, ctx) {
  const key = 'apply:' + ipOf(req);
  if (await isLocked(env, key, 5)) return json({ error: '신청이 너무 잦습니다. 한 시간 뒤 다시 해 주세요.' }, 429);
  const b = await req.json().catch(() => ({}));
  if (b.website) return json({ ok: true, id: '' });   // 사람 눈에 안 보이는 칸 — 채웠으면 기계
  const id = String(b.id || '').trim().toLowerCase();
  const { out, errs } = clean(b, ALL);
  if (!okId(id)) errs.unshift('영문 아이디(소문자·숫자·하이픈 3~30자, 예: choisujin)');
  const pw = String(b.password || '');
  if (pw.length < 8 || pw.length > 64) errs.push('비밀번호(8자 이상)');
  if (!MUST.every(k => b[k])) errs.push('필수 서약 다섯 가지');
  if (!out.name || String(b.sign || '').replace(/\s/g, '') !== out.name.replace(/\s/g, '')) errs.push('서명(위에 적은 이름을 그대로)');
  let photo = null;
  if (b.photo) {
    if (!/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(b.photo) || b.photo.length > 400000) errs.push('사진(jpg 300KB 안)');
    else photo = b.photo.split(',')[1];
  }
  if (errs.length) return json({ error: '확인해 주세요: ' + errs.join(' · ') }, 400);
  if (await getPlanner(env, id)) return json({ error: `이미 쓰는 아이디입니다. 지역이나 별명을 붙여 보세요(예: ${id}-jecheon).` }, 409);
  // 「이미 신청된 이메일」 답도 신청 한 건으로 센다 — 안 세면 이 창구로 남의 이메일이 가입돼 있는지 끝없이 물어볼 수 있다(1/2 보안 검토). 한 곳에서 한 시간 5번까지
  if (await emailTaken(env, out.email)) return await addFail(env, key, 5, 60) > 5 ? json({ error: '신청이 너무 잦습니다. 한 시간 뒤 다시 해 주세요.' }, 429)
    : json({ error: '이미 신청된 이메일입니다. 전에 신청하신 아이디로 로그인하시거나, 아이디를 바꾸시려면 소통마케팅센터에 알려 주세요.' }, 409);
  if (await addFail(env, key, 5, 60) > 5) return json({ error: '신청이 너무 잦습니다. 한 시간 뒤 다시 해 주세요.' }, 429);   // 한 곳에서 한 시간 5건까지 — 넣기 전에 세어, 한꺼번에 보내도 5건
  await insertPlanner(env, id, out, await hashPw(env, pw), { consent: true, mkt: b.c3 ? 1 : 0, photo, status: 'pending' });   // 운영자 승인 전엔 안 열린다
  // 자체검사(test_fp.py)의 가짜 신청(@example.com — 실제로 못 쓰는 예약 주소)은 알리지 않는다. 연락처는 싣지 않는다(관리대장에서 본다).
  if (!out.email.endsWith('@example.com')) ctx.waitUntil(tg(env, `🆕 소통FP 신청 — 승인 대기\n${out.name} (${out.region}) · ${out.agency}\n아이디 ${id}\n승인: ${new URL(req.url).origin}/super-admin`));
  return json({ ok: true, id });
}

// ---------- 설계사 본인 (/<아이디>/api/…) ----------
async function mine(env, req, p, sub) {
  const ck = 'fp_' + p.id.replace(/-/g, '_');
  const cookie = v => `${ck}=${v}; Path=/${p.id}/; Max-Age=${v ? 2592000 : 0}; HttpOnly; Secure; SameSite=Lax`;
  // 비밀번호 맞히기 잠금 세 겹 — (아이디·접속 위치) 5번/30분, 접속 위치 20번/30분, 아이디 전체 50번/1시간.
  // 한 곳에서 일부러 틀려도 본인은 안 막히고(첫 겹), 여러 곳에서 나눠 맞히기도 막힌다(셋째 겹). 로그인과 「지금 비밀번호」가 같이 쓴다.
  const kp = `pl:${p.id}:${ipOf(req)}`, ki = 'plip:' + ipOf(req), ka = 'pla:' + p.id;
  // ponytail: 아이디 전체 50번 겹은 남이 일부러 채우면 새 로그인이 1시간 막힌다(이미 로그인된 기기는 30일 쿠키라 그대로 씀).
  // 그 대가로 여러 곳에서 나눠 맞히기를 막는다. 실제로 당하면 Turnstile(사람 확인)로 바꿀 것.
  const pwLocked = async (all = true) => await isLocked(env, kp) || await isLocked(env, ki, 20) || (all && await isLocked(env, ka, 50));
  // 먼저 센다(확인하기 전에) — 한꺼번에 온 요청도 한도까지만 확인받는다. 하나라도 한도를 넘으면 true. all=false 는 「지금 비밀번호」 길(아이디 전체 겹을 문으로 쓰지 않는다).
  // 좁은 겹부터 차례로 세고 넘친 겹에서 멈춘다 — 셋을 한꺼번에 세면 한 곳에서 요청 수십 개를 동시에 보내는 것만으로 접속 위치·아이디 전체 겹이 차서
  // 남의 새 로그인이 막힌다(12/27 보안 검토, 로컬 재현). 이렇게 하면 한 곳이 넓은 겹에 보탤 수 있는 건 5번까지다.
  const pwTry = async (all = true) =>
    await addFail(env, kp) > 5 || await addFail(env, ki, 20) > 20 || (all && await addFail(env, ka, 50, 60) > 50);
  // 맞혔으면: 내 자리(kp)는 비우고, 접속 위치·아이디 겹은 방금 센 제 몫만 되돌린다 — 본인 로그인이 공격자 몫을 되돌려 주지 않게(1시간 지나면 저절로)
  const pwOk = (all = true) => Promise.all([clearFail(env, kp), unFail(env, ...(all ? [ki, ka] : [ki]))]);
  if (sub === 'login' && req.method === 'POST') {
    if (await pwLocked()) return json({ error: '여러 번 틀려 잠시 잠겼습니다. 30분 뒤 다시 해 주세요.' }, 429);
    const { password } = await req.json().catch(() => ({}));
    if (await pwTry()) return json({ error: '여러 번 틀려 잠시 잠겼습니다. 30분 뒤 다시 해 주세요.' }, 429);
    if (!await checkPw(env, String(password || ''), p.pw)) return json({ error: '비밀번호가 다릅니다.' }, 401);
    await pwOk();
    await touch(env, p.id);
    return json({ ok: true }, 200, { 'Set-Cookie': cookie(await makeTicket(env, p.id, 24 * 30, p.pw)) });
  }
  if (sub === 'logout') return json({ ok: true }, 200, { 'Set-Cookie': cookie('') });
  if (!await readTicket(env, cookieOf(req, ck), p.id, p.pw)) return json({ error: '로그인이 필요합니다.', login: true }, 401);

  if (sub === 'me' && req.method === 'GET') {
    await touch(env, p.id);   // 마지막 로그인 — 관리대장에 보인다
    const { pw, photo, ...pub } = p;
    return json({ ...pub, has_photo: !!photo, state: state({ ...p, last_login: iso() }), terms_ver: TERMS_VER, reconsent: p.terms_ver !== TERMS_VER });
  }
  if (sub === 'post-code' && req.method === 'GET') return json({ code: await postCode(env, p.id) });
  if (sub === 'posts' && req.method === 'GET')
    return json({ posts: (await env.DB.prepare('SELECT slug, title, day, status, hold_reason FROM posts WHERE planner_id=? ORDER BY id DESC LIMIT 200').bind(p.id).all()).results });
  if (sub === 'notice' && req.method === 'GET') {
    // 소식(닫으면 사라짐)과 광고(종류 「광고」, 기간 내내 보임)는 같은 표 — 각각 가장 새것 하나씩 (12/27)
    const pick = op => env.DB.prepare(`SELECT id, kind, body, link, link_label, created_at FROM notices
      WHERE kind${op}'광고' AND starts_at<=? AND ends_at>? AND (target='*' OR (','||target||',') LIKE ? OR (','||target||',') LIKE ?) ORDER BY id DESC LIMIT 1`)
      .bind(iso(), iso(), `%,${p.id},%`, `%,지역:${p.region},%`).first();
    const [n, ad] = await Promise.all([pick('<>'), pick('=')]);
    return json({ notice: n || null, ad: ad || null });
  }
  if (req.method !== 'POST') return json({ error: '없는 창구' }, 404);
  if (p.status === 'suspended') return json({ error: '정지된 홈페이지는 고칠 수 없습니다. 소통마케팅센터에 문의해 주세요.' }, 403);
  const b = await req.json().catch(() => ({}));
  if (sub === 'me') {
    const { out, errs } = clean(b, EDITABLE.filter(k => k in b), true);
    if (b.new_password && String(b.new_password).length < 8) errs.push('새 비밀번호(8자 이상)');
    if (b.new_password) {   // 열린 기기를 주운 사람이 비밀번호를 못 바꾸게 — 로그인과 같은 잠금
      // 로그인 쪽 아이디 전체 겹(ka) 대신 이 길 전용 아이디 전체 겹(kc, 10번/1시간) — 남이 로그인 잠금을 채워도 로그인된 본인은 바꿀 수 있게
      const kc = 'plc:' + p.id;
      if (await pwLocked(false) || await isLocked(env, kc, 10)) return json({ error: '여러 번 틀려 잠시 잠겼습니다. 30분 뒤 다시 해 주세요.' }, 429);
      // 먼저 센다 — 로그인과 같이 좁은 겹에서 넘치면 넓은 겹(kc)은 세지 않는다
      if (await pwTry(false) || await addFail(env, kc, 10, 60) > 10) return json({ error: '여러 번 틀려 잠시 잠겼습니다. 30분 뒤 다시 해 주세요.' }, 429);
      if (await checkPw(env, String(b.password || ''), p.pw)) await Promise.all([pwOk(false), unFail(env, kc)]);
      else { await addFail(env, ka, 50, 60); errs.push('지금 비밀번호'); }
    }
    if (errs.length) return json({ error: '확인해 주세요: ' + errs.join(' · ') }, 400);
    const keys = Object.keys(out);
    // 소속·대리점 등록번호가 바뀌면 검색 공개를 「확인 대기」로 돌리고 운영자에게 알린다 — 확인한 것은 옛 소속이었다
    const moved = ['agency', 'agency_reg'].some(k => k in out && out[k] !== p[k]);
    if (keys.length) await env.DB.prepare(`UPDATE planners SET ${keys.map(k => k + '=?').join(',')}${moved ? ',verified_at=NULL' : ''} WHERE id=?`).bind(...keys.map(k => out[k]), p.id).run();
    if (moved && !p.email.endsWith('@example.com')) await tg(env, `🔁 소통FP 소속 변경 — 확인 대기\n${p.name} (${p.id})\n${p.agency} → ${out.agency ?? p.agency}\n조회·확인: ${new URL(req.url).origin}/super-admin`);
    if (!b.new_password) return json({ ok: true, reverify: moved });
    const pw = await hashPw(env, String(b.new_password));
    await env.DB.prepare('UPDATE planners SET pw=? WHERE id=?').bind(pw, p.id).run();
    return json({ ok: true }, 200, { 'Set-Cookie': cookie(await makeTicket(env, p.id, 24 * 30, pw)) });   // 이 기기만 새 쿠키
  }
  if (sub === 'post-code') {   // 새로 만들기 — 회차를 올려 옛 코드를 못 쓰게 한다(글해줌에 새 코드를 다시 붙여야 한다)
    await env.DB.prepare('INSERT INTO post_codes(planner_id, n) VALUES(?, 1) ON CONFLICT(planner_id) DO UPDATE SET n = n + 1').bind(p.id).run();
    return json({ code: await postCode(env, p.id) });
  }
  if (sub === 'post-act') {   // 내 글 내리기·다시 올리기·지우기. 보류(held) 글은 다시 올릴 수 없다 — 지우고 글해줌에서 고쳐 다시 보낸다
    const q = { hide: "UPDATE posts SET status='hidden' WHERE status='published' AND planner_id=? AND slug=?",
      show: "UPDATE posts SET status='published' WHERE status='hidden' AND planner_id=? AND slug=?",
      delete: 'DELETE FROM posts WHERE planner_id=? AND slug=?' }[b.act];
    if (!q) return json({ error: '모르는 동작' }, 400);
    const r = await env.DB.prepare(q).bind(p.id, String(b.slug || '')).run();
    return r.meta.changes ? json({ ok: true }) : json({ error: '그 글을 찾지 못했습니다.' }, 404);
  }
  if (sub === 'consent') {
    if (!MUST.every(k => b[k])) return json({ error: '필수 서약 다섯 가지' }, 400);
    await env.DB.prepare('UPDATE planners SET consent_at=?, consent_mkt=?, terms_ver=? WHERE id=?').bind(iso(), b.c3 ? 1 : 0, TERMS_VER, p.id).run();
    return json({ ok: true });
  }
  if (sub === 'notice-read') {
    await env.DB.prepare('INSERT OR IGNORE INTO notice_reads(notice_id, planner_id, at) VALUES(?,?,?)').bind(+b.id, p.id, iso()).run();
    return json({ ok: true });
  }
  return json({ error: '없는 창구' }, 404);
}

// ---------- 설계사 페이지 (/<아이디>/…) ----------
async function planner(env, req, url, id, rest) {
  const p = await getPlanner(env, id);
  if (!p) return notFound();
  const site = `${url.origin}/${id}`;
  const s = state(p);

  if (rest.startsWith('api/')) return mine(env, req, p, rest.slice(4));
  if (rest === 'admin' || rest === 'admin/') return rootFile(env, req, '/my', { 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' });
  if (rest === 'photo.jpg') {
    // 닫힌 홈페이지는 사진도 안 내준다. no-store: 자기 도메인에선 앞단이 .jpg 의 404 도 몇 분 보관해, 승인 직후 사진이 안 나왔다(12/25 실주소 자체검사)
    if (!p.photo || s !== 'open') return new Response('없음', { status: 404, headers: { 'Cache-Control': 'no-store' } });
    // private: 자기 도메인(sotongfp.com)에선 Cloudflare 앞단이 public 사진을 보관해, 정지·삭제 뒤에도 5분간 내줬다(12/23 실주소 자체검사)
    return new Response(Uint8Array.from(atob(p.photo), c => c.charCodeAt(0)), { headers: { 'Content-Type': 'image/jpeg', 'Cache-Control': 'private, max-age=300', ...SEC } });
  }
  if (rest.startsWith('post-tpl')) return notFound();   // 글 화면 틀은 직접 못 연다
  const postM = rest.match(/^posts\/(\d{4}-\d{2}-\d{2}-\d+)(\.html)?$/);
  const isTools = rest === 'tools' || rest.startsWith('tools/');
  if (isTools) {
    if (!await readTicket(env, cookieOf(req, 'fp_' + id.replace(/-/g, '_')), id, p.pw)) return Response.redirect(`${site}/admin?next=tools`, 302);
    if (s !== 'open' || p.terms_ver !== TERMS_VER) return Response.redirect(`${site}/admin`, 302);   // 승인 대기·옛 서약도 관리 화면으로
    if (rest.startsWith('tools/api/')) {   // AI 창구 — 로그인한 본인만 여기까지 온다
      const name = rest.slice(10), mod = UNIT_API && !AI_OFF.includes(name) && Object.hasOwn(UNIT_API.TOOL_API, name) && UNIT_API.TOOL_API[name];
      if (!mod) return json({ error: '이 기능은 소통FP에서 준비 중입니다.' }, 501);
      if (!(req.headers.get('x-gemini-key') || '').trim()) return json({ error: '내 구글 AI 키를 넣어 주세요. 키 칸 아래 「키 받는 법」을 누르면 3분 안에 받을 수 있습니다.' }, 401);
      // env 를 넘기지 않는다 — 우리 비밀값·명단 DB 가 AI 창구에 닿지 않고, 설계사 본인 키로만 돈다(비용도 본인 구글 계정)
      return UNIT_API.call(mod, req, { TOOLS_GATED: true });
    }
  } else if (s === 'pending') return page('준비 중', '<h1>준비 중인 홈페이지입니다</h1><p>곧 열립니다. 조금만 기다려 주세요.</p>');
  else if (s !== 'open') return lockPage();

  const r = await asset(env, req, postM ? '/t/post-tpl' : '/t/' + rest);
  if (r.status >= 300 && r.status < 400) return relocate(r, '/t/', `/${id}/`);
  if (r.status === 404) return notFound();
  const h = new Headers(r.headers);
  for (const [k, v] of Object.entries({ ...SEC, ...headersFor('/' + rest) })) h.set(k, v);
  const noindex = isTools || !p.verified_at || url.hostname.endsWith('.pages.dev');
  if (noindex) h.set('X-Robots-Tag', 'noindex, nofollow');
  if (isTools) h.set('Cache-Control', 'no-store');
  const type = h.get('Content-Type') || '';
  if (r.status !== 200 || !TEXT.test(type)) return new Response(r.body, { status: r.status, headers: h });
  let t = await r.text();
  if (rest.endsWith('tools/common/store.js')) t = t.replaceAll('"boheom-tools"', `"boheom-tools-${id}"`);   // 같은 기기 두 설계사 자료 섞임 막기
  else t = fill(t, p, site);
  if (!isTools && t.includes('⟦post')) {   // 첫 화면·블로그·글 한 편 — 글해줌이 보낸 글로 채운다
    t = await fillPosts(env, t, p, site, postM ? 'post' : /^blog(\.html)?$/.test(rest) ? 'blog' : 'home', postM && postM[1]);
    if (t === null) return notFound();
  }
  t = t.replace(/(["'`(])\/(assets|tools|posts)\//g, `$1/${id}/$2/`);   // 도구 쪽 파일의 "/assets/…" 같은 맨앞 주소를 /<아이디>/ 아래로 (인라인 스크립트엔 없음 — CSP 지문 그대로)
  if (type.startsWith('text/html')) {
    if (noindex) t = t.replace('</head>', '<meta name="robots" content="noindex, nofollow"></head>');
    if (!isTools) t = t.replace('</footer>', adBand(url.origin, await userCount(env)) + '</footer>');   // 무료 제공 조건(서약 c4) — 소통 안내 띠
    if (rest === 'tools/' || rest === 'tools/index.html') t = t.replace('</body>', '<script src="/fp-notice.js" defer></script></body>');
  }
  h.delete('Content-Length'); h.delete('ETag');
  return new Response(t, { status: 200, headers: h });
}

// ---------- 검색 ----------
async function sitemap(env, url) {
  const ps = (await env.DB.prepare('SELECT id, consent_at, status, expires_at, last_login FROM planners WHERE verified_at IS NOT NULL').all()).results;
  const open = new Set(ps.filter(p => state(p) === 'open').map(p => p.id));
  const posts = (await env.DB.prepare("SELECT planner_id, slug FROM posts WHERE status='published' ORDER BY id DESC LIMIT 20000").all()).results;
  const locs = [...[...open].flatMap(id => [`${url.origin}/${id}/`, `${url.origin}/${id}/blog`]),
    ...posts.filter(x => open.has(x.planner_id)).map(x => `${url.origin}/${x.planner_id}/posts/${x.slug}`)];
  return new Response('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    locs.map(l => `  <url><loc>${l}</loc></url>\n`).join('') + '</urlset>\n', { headers: { 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'max-age=600' } });
}
function robots(url) {
  const body = url.hostname.endsWith('.pages.dev')
    ? 'User-agent: kakaotalk-scrap\nAllow: /\n\nUser-agent: *\nDisallow: /\n'
    : `User-agent: *\nAllow: /\nDisallow: /*/tools/\nDisallow: /*/admin\nDisallow: /super-admin\nDisallow: /api/\nSitemap: ${url.origin}/sitemap.xml\n`;
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const path = url.pathname;
    if (url.hostname === 'www.sotongfp.com') return Response.redirect(`https://sotongfp.com${path}${url.search}`, 301);   // www 는 맨주소 하나로(색인 주소가 둘로 갈리지 않게)
    // 주소·파일 이름은 전부 영문·숫자다. 아래 검사들(도구 문 tools/ · 틀 /t/ · 글 틀)은 글자 그대로 보는데 파일을 내주는 쪽은 %74 를 t 로 풀고 겹친 / 를 합친다 —
    // 「/<아이디>/%74ools/…」「/<아이디>//tools/…」로 로그인 없이 도구 화면이 내려왔다(12/27 보안 검토, 실서버 재현). 그런 주소는 아예 받지 않는다.
    if (/[%\\]|\/\//.test(path)) return notFound();
    try {
      if (path === '/robots.txt') return robots(url);
      if (path === '/sitemap.xml') return await sitemap(env, url);
      if (path === '/api/apply' && req.method === 'POST') return await apply(env, req, ctx);
      if (path === '/api/posts' && req.method === 'POST') return await receivePost(env, req);
      if (path === '/api/posts/check') {   // 글해줌 「연결 테스트」 — 글을 올리지 않고 코드가 맞는지만
        const p = await codeOwner(env, req);
        return p instanceof Response ? p : json({ ok: true, id: p.id, name: p.name, open: state(p) === 'open' });
      }
      if (path === '/api/news') {   // 아침 소식 — 글해줌 서버 감시기(watch/fpwatch.py)가 만든 공개 파일을 같은 주소로 건넨다(CSP connect-src 'self' 그대로)
        const r = await fetch('https://geulhaejum.kr/lawwatch/fpwatch.json', { cf: { cacheTtl: 600, cacheEverything: true } }).catch(() => null);
        return new Response(r && r.ok ? await r.text() : '{"notices":[]}',
          { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=600', ...SEC } });
      }
      if (path === '/api/check-id') {
        const id = (url.searchParams.get('id') || '').toLowerCase();
        if (!okId(id)) return json({ ok: false, why: '영문 소문자·숫자·하이픈 3~30자, 영문으로 시작' });
        return json({ ok: !await getPlanner(env, id), why: '이미 쓰는 아이디입니다' });
      }
      if (path.startsWith('/api/sa/')) return await saApi(env, req, path.slice(8));
      if (path === '/super-admin' || path === '/super-admin/') return await rootFile(env, req, '/super-admin', { 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' });
      if (path === '/t' || path.startsWith('/t/') || /^\/(my|super-admin)(\.html)?$/.test(path)) return notFound();
      const m = path.match(/^\/([a-z][a-z0-9-]{2,29})(\/.*)?$/);
      if (m && okId(m[1])) {
        if (!m[2]) return Response.redirect(`${url.origin}/${m[1]}/${url.search}`, 301);   // 틀 안 링크가 상대 경로라 끝 / 가 필요
        return await planner(env, req, url, m[1], m[2].slice(1));
      }
      if (path === '/apply' || path === '/apply.html') return await rootFile(env, req, path, { 'Content-Security-Policy': APPLY_CSP });
      if (path === '/') {   // 첫 화면에만 「지금 N명」 — SHOW_COUNT_FROM 명 넘을 때부터
        const r = await rootFile(env, req, path), n = await userCount(env);
        const h = new Headers(r.headers);
        h.delete('Content-Length'); h.delete('ETag');
        return new Response((await r.text()).replace('<!--count-->', n ? `<p class="fp-count">지금 설계사 <b>${n}명</b>이 쓰고 있습니다</p>` : ''), { status: r.status, headers: h });
      }
      return await rootFile(env, req, path);
    } catch (e) {
      console.log('fp error', e && e.stack);
      return page('잠시 문제', '<h1>잠시 문제가 생겼습니다</h1><p>조금 뒤 다시 열어 주세요.</p>', 500);
    }
  },
};
