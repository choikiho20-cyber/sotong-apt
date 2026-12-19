// 설계사 홈페이지(법인·보험 단지 공용) — /tools/ 글해줌 구독 문. 나머지 주소는 정적 파일 그대로.
// 원본: sotong-apt/engine/tools_gate.js — 각 단지 build.py 가 자리표시자(두 밑줄로 싸인 HOME·ADMIN_REPO·TOOLS_HOME·TRIAL_*)를 채워 dist/_worker.js 로 쓴다(보험은 AI 창구와 묶어서).
// ponytail: 틀린 비밀번호 횟수 제한은 글해줌 서버 rate_limit(30/시간)에 맡긴다.
const GATE = `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>업무 도구 · 글해줌 로그인</title>
<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#eef1f5;font-family:Pretendard,-apple-system,"Malgun Gothic",sans-serif}form{width:min(360px,90vw);background:#141c30;border:1px solid rgba(199,204,212,.18);border-radius:14px;padding:32px 28px;box-sizing:border-box}h1{font-size:18px;margin:0 0 6px}p{margin:0 0 18px;font-size:14px;color:#c7ccd4;line-height:1.6}input{width:100%;box-sizing:border-box;font-size:16px;padding:12px 14px;border-radius:8px;border:1px solid rgba(199,204,212,.3);background:#0f172a;color:#fff;margin-top:8px}button{width:100%;margin-top:12px;padding:12px;font-size:15px;font-weight:700;border:0;border-radius:8px;background:#eef1f5;color:#0f172a;cursor:pointer}.err{color:#f6b4b4;font-size:13px;min-height:18px;margin:8px 0 0}a{color:#c7ccd4;font-size:13px}.eye{display:flex;align-items:center;gap:6px;margin:10px 0 0;font-size:13px;color:#c7ccd4;cursor:pointer}.eye input{width:18px;height:18px;margin:0}</style></head>
<body><form method="post">{{form}}<label class="eye"><input type="checkbox" id="eye"> 입력한 글자 보기</label><button type="submit">들어가기</button><p class="err">{{msg}}</p><a href="/">홈으로</a></form>
<script>document.getElementById('eye').addEventListener('change',function(){var p=document.querySelector('input[name=pw]');if(p)p.type=this.checked?'text':'password'});</script></body></html>`;
// 위 스크립트(글자 보기)의 지문 — 바꾸면 GATE_SEC·trialGate 의 script-src 도 같이(12/2 대표님 "글씨 볼 수 있게 눈도 달아줘")
const EYE_SHA = "'sha256-SJ6DMr/XbZonpyqMna+1/OsbofCyeK3UbZasbS/L1BU='";
const FORM_GEUL = `<h1>업무 도구 · 글해줌 로그인</h1><p>글해줌 구독 계정으로 들어갑니다. 한 번 들어오면 30일 동안 유지됩니다.</p><input type="email" name="email" autofocus autocomplete="username" placeholder="글해줌 이메일"><input type="password" name="pw" autocomplete="current-password" placeholder="비밀번호"><p style="margin:2px 0 12px;font-size:13px">비밀번호는 글해줌과 같습니다. <a href="https://geulhaejum.kr/forgot-password" target="_blank" rel="noopener" style="color:#93c5fd;white-space:nowrap">비밀번호를 잊으셨나요?</a></p>`;
const FORM_PW = `<h1>업무 도구</h1><p>이 홈페이지 주인 전용 공간입니다. 비밀번호를 넣어 주세요. 한 번 들어오면 30일 동안 유지됩니다.</p><input type="password" name="pw" autofocus autocomplete="current-password" placeholder="비밀번호">`;
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
// 견본처럼 비밀번호 문인 곳에서 무료 체험판으로 보내는 한 줄 — Pages 변수 TOOLS_TRIAL_URL 이 있는 사이트만(고객 사이트엔 안 넣는다, 11/20)
const trialLink = env => env.TOOLS_TRIAL_URL ? `<p style="margin:12px 0 0"><a href="${esc(env.TOOLS_TRIAL_URL)}" style="color:#fde68a;font-weight:700;font-size:14px">비밀번호가 없으신가요? 무료로 체험해 보기 →</a></p>` : '';

// 무료 체험 문(11/20 대표님 "이름·전화·동의만 받고 2번까지"): 폼은 신청 서버(car-track /trial)로 바로 간다 — 그래야 서버가 진짜 손님 IP 로
// 도배를 막는다. 서버가 보관·텔레그램·노션 뒤 10분짜리 입장표(t)를 붙여 /tools/enter 로 돌려보내면 여기서 확인하고 7일 쿠키.
// Pages 비밀값 TOOLS_TRIAL_SECRET = car-track 비밀값 TRIAL_SECRET (같은 값). 체험판 표시·2건 제한은 trial.js(build.py 가 tools_trial 세대에만 붙임).
// 단지마다 다른 체험 문구·입장 뒤 가는 곳 — build.py 가 채운다(json.dumps 로, 문자열 밖으로 못 나감)
const TOOLS_HOME = __TOOLS_HOME__, TRIAL_WHAT = __TRIAL_WHAT__, TRIAL_NOTE = __TRIAL_NOTE__, TRIAL_PRIVACY = __TRIAL_PRIVACY__;
const TRIAL_MSG = { form: '성함·휴대폰 번호·동의를 확인해 주세요.', many: '잠시 뒤 다시 시도해 주세요.', expired: '입장표가 지났습니다. 다시 한 번 눌러 주세요.' };
async function hmac(key, msg) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(msg)))].map(x => x.toString(16).padStart(2, '0')).join('');
}
function trialGate(env, url, msg) {
  const track = (env.TRIAL_TRACK_URL || 'https://car-track.choikiho20.workers.dev').replace(/\/$/, '');
  const hid = [['site', url.host], ...['utm_source', 'utm_medium', 'utm_campaign', 'utm_content'].map(k => [k, url.searchParams.get(k) || ''])]
    .map(([k, v]) => `<input type="hidden" name="${k}" value="${esc(v.slice(0, 100))}">`).join('');
  const form = `<style>.ck{display:flex;gap:8px;align-items:flex-start;margin:12px 0 0;font-size:13px;color:#c7ccd4;line-height:1.5}.ck input{width:auto;margin:3px 0 0}</style>`
    + `<h1>업무 도구 무료 체험</h1><p>${TRIAL_WHAT}</p>`
    + `<input name="name" required maxlength="20" autocomplete="name" placeholder="성함"><input name="phone" type="tel" required inputmode="tel" maxlength="20" autocomplete="tel" placeholder="휴대폰 번호">`
    + `<label class="ck"><input type="checkbox" name="consent" required><span>개인정보 수집·이용 동의(필수) — 성함·휴대폰 번호를 체험 확인과 상담 전화에만 쓰고 90일 뒤 지웁니다. <a href="${TRIAL_PRIVACY}" target="_blank" rel="noopener">자세히</a></span></label>`
    + `<input name="website" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px">${hid}`
    + `<p style="margin:12px 0 0;font-size:13px">${TRIAL_NOTE}</p>`;
  const page = GATE.replace('<form method="post">', () => `<form method="post" action="${track}/trial">`).replace('{{form}}', () => form)
    .replace('{{msg}}', () => esc(msg)).replace('>들어가기<', '>무료 체험 시작<');
  return new Response(page, { status: 401, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', ...GATE_SEC,
    // form-action 은 서버가 돌려보내는 길(303 → 이 사이트 /tools/enter)에도 적용된다 — 'self' 가 없으면 크롬이 되돌아오는 길을 막는다(11/20 실물 시험)
    'Content-Security-Policy': `default-src 'none'; script-src ${EYE_SHA}; style-src 'unsafe-inline'; form-action 'self' ${new URL(track).origin}; base-uri 'none'; frame-ancestors 'none'` } });
}

async function sha(s) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, '0')).join('');
}
const today = () => Math.floor(Date.now() / 86400000);
// 문 로그인은 폼(form) POST 만 — JSON POST 는 문 안 창구(/tools/api/*, 보험 단지)로 가는 요청이라 쿠키 검사로 넘긴다(12/2)
const isForm = r => /^(application\/x-www-form-urlencoded|multipart\/form-data)/i.test(r.headers.get('Content-Type') || '');
// 글해줌 서버에 묻는다. password 가 있으면 로그인, 없으면 key 로 구독 상태만.
async function ask(env, email, password) {
  if (!env.TOOLS_API_KEY) return { ok: false, reason: '설정이 아직 안 됐습니다(TOOLS_API_KEY). 운영자에게 문의하세요.' };
  if (!isOwner(env, email)) return { ok: false, reason: '이 홈페이지에 연결된 글해줌 계정이 아닙니다.' };
  try {
    const r = await fetch((env.GEULHAEJUM_URL || 'https://geulhaejum.kr') + '/api/tools/verify', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(password ? { email, password } : { email, key: env.TOOLS_API_KEY }) });
    const j = await r.json().catch(() => ({}));
    return { ok: r.ok && j.ok === true, reason: j.reason || '글해줌 서버가 응답하지 않습니다.' };
  } catch (e) { return { ok: false, reason: '글해줌 서버에 연결할 수 없습니다. 잠시 뒤 다시 시도해 주세요.' }; }
}
// 서명에 사이트 주소(host)를 넣는다: 설계사 사이트마다 같은 TOOLS_API_KEY 를 쓰므로, 넣지 않으면 A 사이트 쿠키가 B 사이트에서 통한다 (11/13 보안검토)
const sign = (env, host, email, day, tag = 'corp-tools-v3') => sha(tag + ':' + env.TOOLS_API_KEY + ':' + host + ':' + email + ':' + day);
const isOwner = (env, email) => !env.TOOLS_OWNER_EMAIL || email === env.TOOLS_OWNER_EMAIL.trim().toLowerCase();
// 문 화면은 일꾼이 직접 만들어 _headers 가 안 붙는다 → 보안 머리글을 여기서 붙인다(스크립트 없음, 스타일만 안에).
const GATE_SEC = {
  'Content-Security-Policy': "default-src 'none'; script-src " + EYE_SHA + "; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains', 'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'X-Robots-Tag': 'noindex, nofollow' };
function gate(msg, status, form = FORM_GEUL) {
  return new Response(GATE.replace('{{form}}', form).replace('{{msg}}', msg), { status, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', ...GATE_SEC } });
}
const cookie = (email, day, sig) => `tools_auth=${encodeURIComponent(email)}|${day}|${sig}; Path=/tools; Max-Age=2592000; HttpOnly; Secure; SameSite=Lax`;
// 비밀번호 대입 막기(11/17): 같은 곳(IP)에서 10분에 5번 틀리면 10분 잠금. 일꾼(isolate) 메모리라 완벽하진 않지만
// 한 곳에서 몰아치는 대입은 여기서 멈춘다. 근본은 긴 비밀번호 — 견본 비밀번호는 도구_비밀번호_bizsample.txt.
const FAILS = new Map(), WINDOW = 600000, MAX_FAILS = 5;
const blocked = ip => { const r = FAILS.get(ip); return !!r && Date.now() - r[1] < WINDOW && r[0] >= MAX_FAILS; };
function failed(ip) {
  const r = FAILS.get(ip);
  if (!r || Date.now() - r[1] >= WINDOW) FAILS.set(ip, [1, Date.now()]); else r[0]++;
  if (FAILS.size > 5000) FAILS.clear();
}
const TOO_MANY = '비밀번호를 여러 번 틀려 10분 동안 잠겼습니다. 잠시 뒤 다시 해 주세요.';

// ---- 관리 화면(/admin) 들어가기 = 도구 문과 같은 글해줌 로그인 (11/21 대표님 "원래 쓰던 비밀번호로 계속") ----
// 비밀번호를 따로 두지 않는다. 글해줌 로그인이 맞고 이 사이트 주인 계정(TOOLS_OWNER_EMAIL — 관리 화면엔 '구독자 누구나'가 없다)이면
// 글해줌 GitHub 앱(JWT RS256)으로 이 저장소만·contents write 1시간 열쇠를 발급해 화면에 준다. 사람이 만드는 토큰(PAT)·잠긴 열쇠 파일이 없다.
// 30일 쿠키(admin_auth, Path=/admin, HttpOnly)로는 비밀번호 없이 열쇠만 다시 받고, 날이 바뀌면 구독을 조용히 다시 확인한다(도구 문과 같음).
// Pages 비밀값: GH_APP_ID · GH_APP_KEY(앱 비밀키 PKCS#8 DER base64 한 줄 — deploy.py admin/login 이 넣음). 견본(ADMIN_REPO 없음)엔 이 문이 없다.
// 앱 비밀키는 글해줌 서버와 각 세대 Pages 두 곳에 있다 — 새면 GitHub 앱에서 키를 다시 만들고 deploy.py admin all.
// ADMIN_REPO 는 Actions 가 GitHub 에서 받는 저장소 이름(GITHUB_REPOSITORY)으로 고정된다(build.py admin_repo_of) — 고객이 config 에 남의 저장소를 적어도 그 열쇠는 안 나온다(11/21 보안 검토).
const ADMIN_REPO = __ADMIN_REPO__;
const json = (o, status, extra = {}) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...GATE_SEC, ...extra } });
const b64url = u => btoa(String.fromCharCode(...u)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
async function appToken(env) {
  const now = Math.floor(Date.now() / 1000), enc = s => b64url(new TextEncoder().encode(s));
  const head = enc(JSON.stringify({ alg: 'RS256', typ: 'JWT' })) + '.' + enc(JSON.stringify({ iat: now - 60, exp: now + 540, iss: String(env.GH_APP_ID) }));
  const key = await crypto.subtle.importKey('pkcs8', Uint8Array.from(atob(env.GH_APP_KEY), c => c.charCodeAt(0)), { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const jwt = head + '.' + b64url(new Uint8Array(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, new TextEncoder().encode(head))));
  const H = { Authorization: 'Bearer ' + jwt, Accept: 'application/vnd.github+json', 'User-Agent': 'sotong-apt-admin', 'X-GitHub-Api-Version': '2022-11-28' };
  const inst = await (await fetch(`https://api.github.com/repos/${ADMIN_REPO}/installation`, { headers: H })).json().catch(() => ({}));
  if (!inst.id) throw new Error('이 홈페이지에 글해줌 앱이 아직 연결되지 않았습니다. 운영자에게 문의하세요.');
  const r = await fetch(`https://api.github.com/app/installations/${inst.id}/access_tokens`, { method: 'POST', headers: H,
    body: JSON.stringify({ repositories: [ADMIN_REPO.split('/')[1]], permissions: { contents: 'write' } }) });
  const j = await r.json().catch(() => ({}));
  if (!j.token) throw new Error('홈페이지 열쇠를 받지 못했습니다(' + r.status + '). 잠시 뒤 다시 해 주세요.');
  return { token: j.token, exp: j.expires_at };
}
const acookie = (email, day, sig, age = 2592000) => `admin_auth=${encodeURIComponent(email)}|${day}|${sig}; Path=/admin; Max-Age=${age}; HttpOnly; Secure; SameSite=Strict`;
// 표시 쿠키(비밀값 없음, 화면 JS 가 읽는다): 있을 때만 화면이 /admin/token 재발급을 시도한다 — 쿠키 없는 첫 방문에 401 콘솔 오류가 안 남게(11/21 실측)
const amark = (age = 2592000) => `admin_has=1; Path=/admin; Max-Age=${age}; Secure; SameSite=Strict`;
const withCookies = (res, ...cs) => { for (const c of cs) res.headers.append('Set-Cookie', c); return res; };
async function admin(request, env, url, ip) {
  if (!ADMIN_REPO) return json({ reason: '견본에는 관리 화면 로그인이 없습니다.' }, 404);
  if (request.method !== 'POST') return json({ reason: 'POST' }, 405);
  const sfs = request.headers.get('Sec-Fetch-Site');
  if (sfs && sfs !== 'same-origin') return json({ reason: '다른 사이트에서는 들어올 수 없습니다.' }, 403);
  if (url.pathname === '/admin/logout') return withCookies(json({ ok: true }, 200), acookie('', 0, '', 0), amark(0));
  if (!env.TOOLS_OWNER_EMAIL) return json({ reason: '이 홈페이지에 연결된 글해줌 계정이 아직 지정되지 않았습니다. 운영자에게 문의하세요.' }, 401);
  if (!env.GH_APP_ID || !env.GH_APP_KEY) return json({ reason: '설정이 아직 안 됐습니다(GH_APP_KEY). 운영자에게 문의하세요.' }, 401);
  let email;
  if (url.pathname === '/admin/login') {
    if (blocked(ip)) return json({ reason: TOO_MANY }, 429);
    const b = await request.json().catch(() => ({}));
    email = String(b.email || '').trim().toLowerCase();
    const pw = String(b.pw || '');
    if (!email || !pw) return json({ reason: '이메일과 비밀번호를 넣어 주세요.' }, 401);
    const v = await ask(env, email, pw);
    if (!v.ok) { failed(ip); return json({ reason: v.reason }, 401); }
  } else if (url.pathname === '/admin/token') {   // 30일 쿠키로 열쇠만 재발급 — 날이 바뀌면 구독을 조용히 다시 확인
    const m = (request.headers.get('Cookie') || '').match(/(?:^|;\s*)admin_auth=([^|;]+)\|(\d+)\|([a-f0-9]+)/);
    if (!m) return json({ reason: '다시 들어가 주세요.' }, 401);
    email = decodeURIComponent(m[1]);
    const day = +m[2];
    if (!isOwner(env, email) || m[3] !== await sign(env, url.host, email, day, 'corp-admin-v1')) return json({ reason: '다시 들어가 주세요.' }, 401);
    if (day !== today()) { const v = await ask(env, email, ''); if (!v.ok) return json({ reason: v.reason }, 401); }
  } else return json({ reason: '없는 주소' }, 404);
  try {
    const t = await appToken(env);
    return withCookies(json(t, 200), acookie(email, today(), await sign(env, url.host, email, today(), 'corp-admin-v1')), amark());
  } catch (e) { return json({ reason: e.message }, 502); }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // www.주소 → 점 없는 주소로 301 — 검색엔진·AI 에 주소를 하나로 모은다
    if (url.hostname.startsWith('www.')) { url.hostname = url.hostname.slice(4); return Response.redirect(url.toString(), 301); }
    // 옛 임시 주소(<프로젝트>.pages.dev) → 정식 주소로 301. 옛 링크로 온 손님 문의도 들어가고(문의 서버는 보낸 주소 = 사이트 이름만 받는다),
    // 검색엔진엔 주소가 하나. 배포마다 생기는 미리보기 주소(<해시>.<프로젝트>.pages.dev)는 그대로. HOME 은 build.py 가 정식 주소일 때만 채운다.
    const HOME = __HOME__;
    if (HOME && /^[^.]+\.pages\.dev$/.test(url.hostname)) { url.hostname = HOME; return Response.redirect(url.toString(), 301); }
    const ip = request.headers.get('CF-Connecting-IP') || 'local';
    if (url.pathname.startsWith('/admin/')) return admin(request, env, url, ip);   // 관리 화면 들어가기(위 admin 주석) — /admin 화면 자체는 정적 파일
    if (!url.pathname.startsWith('/tools')) return env.ASSETS.fetch(request);
    // 문 없는 견본(12/19 대표님 "비밀번호 없이"): Pages 비밀값 TOOLS_OPEN=1 인 세대만. config 에 두지 않는다 — config 는 고객이 관리 화면에서 고칠 수 있어 구독 없이 열린다
    if (String(env.TOOLS_OPEN || '').trim() === '1') return env.ASSETS.fetch(request);
    if (env.TOOLS_TRIAL_SECRET) {                       // 무료 체험 세대(위 trialGate 주석). 정식·견본 세대엔 이 비밀값이 없다.
      const tok = await sha('corp-trial-v1:' + env.TOOLS_TRIAL_SECRET + ':' + url.host);
      if (url.pathname === '/tools/enter') {
        const [exp, sig] = String(url.searchParams.get('t') || '').split('.');
        if (+exp > Date.now() && sig && sig === await hmac(env.TOOLS_TRIAL_SECRET, url.host + '|' + exp))
          return new Response(null, { status: 303, headers: { 'Location': TOOLS_HOME,
            'Set-Cookie': `tools_auth=${tok}; Path=/tools; Max-Age=604800; HttpOnly; Secure; SameSite=Lax` } });
        return trialGate(env, url, TRIAL_MSG.expired);
      }
      const c = (request.headers.get('Cookie') || '').match(/(?:^|;\s*)tools_auth=([a-f0-9]+)(?:;|$)/);
      return c && c[1] === tok ? env.ASSETS.fetch(request) : trialGate(env, url, TRIAL_MSG[url.searchParams.get('e')] || '');
    }
    if (env.TOOLS_PASSWORD) {                           // 단순 비밀번호 문(견본·시연). 팔 때는 이 변수를 지운다.
      const tok = await sha('corp-tools-v1:' + env.TOOLS_PASSWORD);
      const FORM_PW_T = FORM_PW + trialLink(env);
      if (request.method === 'POST' && isForm(request)) {
        if (blocked(ip)) return gate(TOO_MANY, 429, FORM_PW_T);
        const form = await request.formData();
        if (String(form.get('pw') || '') !== env.TOOLS_PASSWORD) { failed(ip); return gate('비밀번호가 틀렸습니다.', 401, FORM_PW_T); }
        return new Response(null, { status: 303, headers: {
          'Location': url.pathname.endsWith('/') || url.pathname.endsWith('.html') ? url.pathname : '/tools/',
          'Set-Cookie': `tools_auth=${tok}; Path=/tools; Max-Age=2592000; HttpOnly; Secure; SameSite=Lax` } });
      }
      const c = (request.headers.get('Cookie') || '').match(/(?:^|;\s*)tools_auth=([a-f0-9]+)(?:;|$)/);
      return c && c[1] === tok ? env.ASSETS.fetch(request) : gate('', 401, FORM_PW_T);
    }
    if (request.method === 'POST' && isForm(request)) {
      if (blocked(ip)) return gate(TOO_MANY, 429);
      const form = await request.formData();
      const email = String(form.get('email') || '').trim().toLowerCase();
      const pw = String(form.get('pw') || '');
      if (!email || !pw) return gate('이메일과 비밀번호를 넣어 주세요.', 401);   // 빈 비밀번호가 key 재확인 경로로 새지 않게(11/7 보안검토)
      const v = await ask(env, email, pw);
      if (!v.ok) { failed(ip); return gate(v.reason, 401); }
      const day = today();
      return new Response(null, { status: 303, headers: {
        'Location': url.pathname.endsWith('/') || url.pathname.endsWith('.html') ? url.pathname : '/tools/',
        'Set-Cookie': cookie(email, day, await sign(env, url.host, email, day)) } });
    }
    const m = (request.headers.get('Cookie') || '').match(/(?:^|;\s*)tools_auth=([^|;]+)\|(\d+)\|([a-f0-9]+)/);
    if (m && env.TOOLS_API_KEY) {
      const email = decodeURIComponent(m[1]), day = +m[2];
      if (isOwner(env, email) && m[3] === await sign(env, url.host, email, day)) {   // 소유자 확인은 쿠키 경로에서도 (TOOLS_OWNER_EMAIL 을 나중에 넣어도 옛 쿠키가 못 들어오게)
        if (day === today()) return env.ASSETS.fetch(request);
        const v = await ask(env, email, '');           // 날이 바뀜 → 구독이 아직 살아 있나 조용히 다시 확인
        if (v.ok) {
          const res = await env.ASSETS.fetch(request);
          const out = new Response(res.body, res);
          out.headers.append('Set-Cookie', cookie(email, today(), await sign(env, url.host, email, today())));
          return out;
        }
        return gate(v.reason, 401);
      }
    }
    return gate('', 401);
  }
};
