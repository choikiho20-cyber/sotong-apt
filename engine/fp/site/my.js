// 설계사 본인 관리 화면 (/<아이디>/admin) — 로그인 · 첫 동의 · 상태 · 정보 고치기
const $ = id => document.getElementById(id);
const ID = location.pathname.split('/')[1];
const api = (sub, body) => fetch(`/${ID}/api/${sub}`, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  .then(async r => ({ ok: r.ok, ...(await r.json().catch(() => ({}))) }));
const msg = (t, ok) => { $('msg').innerHTML = ''; if (!t) return; const d = document.createElement('p'); d.className = 'fp-msg ' + (ok ? 'ok' : 'err'); d.textContent = t; $('msg').append(d); };
const show = id => ['login', 'consent', 'main'].forEach(k => $(k).classList.toggle('fp-hide', k !== id));
const day = s => s ? s.slice(0, 10) : '';
const EDIT = ['region', 'phone', 'kakao', 'tagline', 'intro', 'review', 'review_valid'];
$('who').textContent = `/${ID}`;
$('tools').href = `/${ID}/tools/`;
$('home').href = `/${ID}/`;

async function load() {
  const me = await api('me');
  if (!me.ok) { show('login'); return; }
  if (me.state === 'need_consent') { show('consent'); return; }
  show('main');
  const left = Math.ceil((Date.parse(me.expires_at) - Date.now()) / 86400000);
  const lines = {
    open: `열려 있습니다. 무료 기간은 ${day(me.expires_at)}까지(${left}일 남음)입니다.`,
    expired: `무료 기간이 ${day(me.expires_at)}에 끝나 홈페이지가 닫혀 있습니다. 계속 쓰시려면 소통마케팅센터에 연락해 주세요.`,
    suspended: '운영자가 홈페이지 공개를 멈춰 두었습니다. 소통마케팅센터에 문의해 주세요.',
  };
  $('state').textContent = (lines[me.state] || lines.open) + (me.verified_at ? ' 검색엔진에 공개되어 있습니다.' : ' 검색 공개는 등록번호 확인 뒤에 됩니다.');
  $('tools').classList.toggle('fp-hide', me.state !== 'open');
  for (const k of EDIT) $(k).value = me[k] || '';
  if (new URLSearchParams(location.search).get('next') === 'tools' && me.state === 'open') location.href = `/${ID}/tools/`;
}

$('lf').addEventListener('submit', async e => {
  e.preventDefault();
  const r = await api('login', { password: $('pw').value });
  if (!r.ok) return msg(r.error || '들어가지 못했습니다.');
  msg(''); load();
});
$('cgo').addEventListener('click', async () => {
  if (!$('c1').checked || !$('c2').checked) return msg('필수 동의 두 가지에 체크해 주세요.');
  const r = await api('consent', { c1: true, c2: true, c3: $('c3').checked });
  if (!r.ok) return msg(r.error);
  msg('고맙습니다. 홈페이지가 열렸습니다. 비밀번호를 내 것으로 바꿔 두세요.', true); load();
});
$('ef').addEventListener('submit', async e => {
  e.preventDefault();
  const body = Object.fromEntries(EDIT.map(k => [k, $(k).value]));
  if ($('new_password').value) { body.new_password = $('new_password').value; body.password = $('cur_password').value; }
  const r = await api('me', body);
  msg(r.ok ? (body.new_password ? '저장했습니다. 다른 기기에서는 새 비밀번호로 다시 들어가야 합니다.' : '저장했습니다. 홈페이지에 바로 반영됩니다.') : r.error, r.ok);
  if (r.ok) $('new_password').value = $('cur_password').value = '';
});
$('out').addEventListener('click', async () => { await api('logout', {}); show('login'); });
load();
