// 설계사 본인 관리 화면 (/<아이디>/admin) — 로그인 · 첫 동의 · 상태 · 정보 고치기
const $ = id => document.getElementById(id);
const ID = location.pathname.split('/')[1];
const api = (sub, body) => fetch(`/${ID}/api/${sub}`, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  .then(async r => ({ ok: r.ok, ...(await r.json().catch(() => ({}))) }));
const msg = (t, ok) => { $('msg').innerHTML = ''; if (!t) return; const d = document.createElement('p'); d.className = 'fp-msg ' + (ok ? 'ok' : 'err'); d.textContent = t; $('msg').append(d); };
const show = id => ['login', 'consent', 'main'].forEach(k => $(k).classList.toggle('fp-hide', k !== id));
const day = s => s ? s.slice(0, 10) : '';
const EDIT = ['region', 'phone', 'kakao', 'tagline', 'intro', 'review', 'review_valid', 'agency', 'agency_reg'];   // worker.js EDITABLE 과 같아야 한다
let ME = null;
$('who').textContent = `/${ID}`;
$('tools').href = `/${ID}/tools/`;
$('home').href = `/${ID}/`;

async function load() {
  const me = await api('me');
  if (!me.ok) { show('login'); return; }
  if (me.state === 'need_consent' || (me.state !== 'pending' && me.reconsent)) {   // 지점 일괄 등록의 첫 로그인, 또는 서약서가 바뀐 뒤
    $('cwhy').textContent = me.state === 'need_consent' ? '지점에서 한꺼번에 신청해 주신 경우, 본인이 직접 서약한 뒤에 홈페이지가 열립니다.'
      : '서약서가 바뀌었습니다(12/25 안내·광고 게재, AI 키 항목 추가 · 12/26 고유번호가 사실과 다르면 통보 없이 회수). 다시 확인해 주시면 업무 도구를 계속 쓰실 수 있습니다.';
    show('consent'); return;
  }
  show('main');
  const left = Math.ceil((Date.parse(me.expires_at) - Date.now()) / 86400000);
  const lines = {
    pending: '신청이 접수되어 승인을 기다리고 있습니다. 신청서를 확인하는 대로 열어 드립니다(보통 1~2일). 열리면 휴대폰으로 알려 드립니다. 그동안 아래 내 정보를 미리 다듬어 두셔도 됩니다.',
    open: `열려 있습니다. 이용 기간은 ${day(me.expires_at)}까지(${left}일 남음)입니다.` + (left <= 7 ? ' 곧 끝납니다. 사용료가 확인되지 않으면 그날 홈페이지와 업무 도구가 닫힙니다.' : ''),   // 1/2 사용료 — 7일 전부터 알림
    expired: `이용 기간이 ${day(me.expires_at)}에 끝나 홈페이지와 업무 도구가 닫혀 있습니다. 글과 설정은 그대로 있고, 사용료가 확인되면 다시 열립니다. 소통마케팅센터에 연락해 주세요.`,
    suspended: '운영자가 홈페이지 공개를 멈춰 두었습니다. 소통마케팅센터에 문의해 주세요.',
  };
  $('state').textContent = (lines[me.state] || lines.open) + (me.state === 'pending' ? '' : me.verified_at ? ' 검색엔진에 공개되어 있습니다.' : ' 검색 공개는 등록번호 확인 뒤에 됩니다.');
  $('home').classList.toggle('fp-hide', me.state === 'pending');
  $('tools').classList.toggle('fp-hide', me.state !== 'open');
  ME = me;
  for (const k of EDIT) $(k).value = me[k] || '';
  if (new URLSearchParams(location.search).get('next') === 'tools' && me.state === 'open') location.href = `/${ID}/tools/`;
  loadPosts();
  $('codesec').classList.toggle('fp-hide', me.state !== 'open');
  if (me.state === 'open') $('pcode').value = (await api('post-code')).code || '';
}
$('pcopy').addEventListener('click', async () => { await navigator.clipboard.writeText($('pcode').value); msg('글해줌 연결 코드를 복사했습니다.', true); });
$('pnew').addEventListener('click', async () => {
  if (!confirm('연결 코드를 새로 만들면 지금 코드는 못 쓰게 됩니다. 글해줌에 새 코드를 다시 붙여 넣어야 글이 올라갑니다. 새로 만들까요?')) return;
  const r = await api('post-code', {});
  if (r.ok) $('pcode').value = r.code;
  msg(r.ok ? '새 코드를 만들었습니다. 글해줌에 다시 붙여 넣어 주세요.' : r.error, r.ok);
});

// 내 글 — 글해줌이 올린 글 목록. 제목은 textContent 로만 넣는다.
async function loadPosts() {
  const r = await api('posts');
  const list = (r.ok && r.posts) || [];
  $('postsec').classList.toggle('fp-hide', !list.length);
  const tb = $('posts'); tb.innerHTML = '';
  const cell = (text, cls) => { const td = document.createElement('td'); td.textContent = text; if (cls) td.className = cls; return td; };
  for (const p of list) {
    const tr = document.createElement('tr'), act = document.createElement('td'), title = document.createElement('td');
    const a = document.createElement(p.status === 'published' ? 'a' : 'span'); a.textContent = p.title;
    if (p.status === 'published') { a.href = `/${ID}/posts/${p.slug}`; a.target = '_blank'; a.rel = 'noopener'; }
    title.append(a);
    const btn = (label, what, ask) => { const b = document.createElement('button'); b.className = 'fp-btn s l'; b.textContent = label;
      b.onclick = async () => { if (ask && !confirm(ask)) return; const x = await api('post-act', { slug: p.slug, act: what }); msg(x.ok ? '처리했습니다.' : x.error, x.ok); loadPosts(); }; act.append(b); };
    if (p.status === 'published') btn('내리기', 'hide');
    if (p.status === 'hidden') btn('다시 올리기', 'show');
    btn('지우기', 'delete', `「${p.title}」 글을 지웁니다. 되돌릴 수 없습니다.`);
    tr.append(cell(p.day), title, cell({ published: '올라감', hidden: '내림', held: '보류 — ' + p.hold_reason }[p.status] || p.status, p.status === 'held' ? 'fp-bad' : ''), act);
    tb.append(tr);
  }
}

$('lf').addEventListener('submit', async e => {
  e.preventDefault();
  const r = await api('login', { password: $('pw').value });
  if (!r.ok) return msg(r.error || '들어가지 못했습니다.');
  msg(''); load();
});
$('cgo').addEventListener('click', async () => {
  const MUST = ['c1', 'c2', 'c4', 'c5', 'c6'];   // worker.js MUST 와 같아야 한다
  if (!MUST.every(k => $(k).checked)) return msg('[필수] 다섯 가지에 모두 체크해 주세요.');
  const r = await api('consent', { ...Object.fromEntries(MUST.map(k => [k, true])), c3: $('c3').checked });
  if (!r.ok) return msg(r.error);
  msg('고맙습니다. 서약이 저장되었습니다.', true); load();
});
$('ef').addEventListener('submit', async e => {
  e.preventDefault();
  const body = Object.fromEntries(EDIT.map(k => [k, $(k).value]));
  if ($('new_password').value) { body.new_password = $('new_password').value; body.password = $('cur_password').value; }
  const moved = ME && ['agency', 'agency_reg'].some(k => body[k].trim() !== (ME[k] || ''));   // 회사를 옮긴 경우 — 검색 공개가 「확인 대기」로 돌아간다
  if (moved && ME.verified_at && !confirm('소속을 바꾸면 검색 공개가 잠시 멈추고, 소통마케팅센터가 다시 확인한 뒤 이어집니다.\n주소와 쌓인 글은 그대로입니다. 바꿀까요?')) return;
  const r = await api('me', body);
  msg(r.ok ? (r.reverify ? '저장했습니다. 소속이 바뀌어, 검색 공개는 다시 확인한 뒤 이어집니다.' : body.new_password ? '저장했습니다. 다른 기기에서는 새 비밀번호로 다시 들어가야 합니다.' : '저장했습니다. 홈페이지에 바로 반영됩니다.') : r.error, r.ok);
  if (r.ok) $('new_password').value = $('cur_password').value = '';
  if (r.ok && r.reverify) { const m = $('msg').innerHTML; await load(); $('msg').innerHTML = m; }   // 상태 줄을 새로 읽는다(안내 글은 남긴다)
});
$('out').addEventListener('click', async () => { await api('logout', {}); show('login'); });
load();
