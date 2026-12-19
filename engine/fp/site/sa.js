// 운영자 화면 — 명단 · 확인/정지/연장/삭제 · 엑셀 붙여넣기 · 소식 쓰기. 글자는 전부 textContent 로 넣는다(신청자가 쓴 글).
const $ = id => document.getElementById(id);
const api = (sub, body) => fetch('/api/sa/' + sub, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  .then(async r => ({ ok: r.ok, ...(await r.json().catch(() => ({}))) }));
const msg = (t, ok) => { $('msg').innerHTML = ''; if (!t) return; const d = document.createElement('p'); d.className = 'fp-msg ' + (ok ? 'ok' : 'err'); d.textContent = t; $('msg').append(d); };
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const day = s => (s ? String(s).slice(0, 10) : '');
const ago = s => Math.floor((Date.now() - Date.parse(s)) / 86400000);
const COLS = [['id', '아이디'], ['name', '이름'], ['region', '지역'], ['phone', '휴대폰'], ['email', '메일'], ['kakao', '카카오톡'], ['tagline', '한줄소개'],
  ['intro', '소개글'], ['agency', '대리점명'], ['agency_reg', '대리점등록번호'], ['reg', '설계사등록번호'], ['review', '확인필번호'], ['review_valid', '확인필유효기간']];
const STATE = { open: '열림', need_consent: '동의 대기', expired: '무료 끝', idle: '미접속 잠김', suspended: '정지' };
let DATA = { planners: [], notices: [] }, TAB = 'all', LAST = [];

const TABS = {
  all: ['전체', () => true],
  wait: ['확인 대기', p => p.state === 'open' && !p.verified_at],
  open: ['공개', p => p.state === 'open' && p.verified_at],
  consent: ['동의 대기', p => p.state === 'need_consent'],
  warn: ['90일 미접속(알림)', p => p.state === 'open' && ago(p.last_login) >= 90],
  soon: ['무료 30일 안 끝', p => p.state === 'open' && (Date.parse(p.expires_at) - Date.now()) < 30 * 86400000],
  locked: ['잠김', p => ['idle', 'expired', 'suspended'].includes(p.state)],
  cleanup: ['정리 대상', p => p.cleanup],
};

async function load() {
  const r = await api('list');
  if (!r.ok) { $('login').classList.remove('fp-hide'); $('main').classList.add('fp-hide'); return; }
  $('login').classList.add('fp-hide'); $('main').classList.remove('fp-hide');
  DATA = r; draw();
}

function draw() {
  $('tabs').innerHTML = '';
  for (const [k, [label, f]] of Object.entries(TABS)) {
    const b = el('button', `${label} ${DATA.planners.filter(f).length}`, k === TAB ? 'on' : '');
    b.onclick = () => { TAB = k; draw(); };
    $('tabs').append(b);
  }
  LAST = DATA.planners.filter(TABS[TAB][1]);
  $('count').textContent = `전체 ${DATA.planners.length}명`;
  const tb = $('rows'); tb.innerHTML = '';
  for (const p of LAST) {
    const tr = el('tr');
    const a = el('a', p.id); a.href = `/${p.id}/`; a.target = '_blank'; a.rel = 'noopener';
    const td0 = el('td'); td0.append(a, el('div', p.source === 'import' ? '엑셀' : '신청', 'fp-hint'));
    const st = el('td'); st.append(el('span', STATE[p.state] || p.state, 'fp-tag st-' + p.state)); if (p.cleanup) st.append(el('div', '정리 대상', 'fp-bad'));
    tr.append(td0, el('td', `${p.name} · ${p.region}`), el('td', `${p.agency} / 대리점 ${p.agency_reg} / 설계사 ${p.reg}`),
      el('td', `${p.phone}\n${p.email}`), st, el('td', p.verified_at ? '공개 ' + day(p.verified_at) : '대기'),
      el('td', p.consent_mkt ? '예' : '-'), el('td', day(p.expires_at)), el('td', `${day(p.last_login)} (${ago(p.last_login)}일 전)`));
    const act = el('td');
    const btn = (label, a, cls = 'l', ask) => { const b = el('button', label, 'fp-btn s ' + cls); b.onclick = () => doAct(p.id, a, ask); act.append(b); };
    p.verified_at ? btn('확인 취소', 'unverify') : btn('확인', 'verify', 'y', `${p.name}(${p.reg}) 등록번호를 확인하셨나요? 검색엔진에 공개됩니다.`);
    btn('+1년', 'extend', 'l', `${p.id} 무료 기간을 1년 늘릴까요?`);
    p.status === 'suspended' ? btn('복구', 'restore') : btn('정지', 'suspend', 'l', `${p.id} 홈페이지를 정지할까요?`);
    btn('삭제', 'delete', 'd', `${p.id} (${p.name})를 지웁니다. 되돌릴 수 없습니다. 지울까요?`);
    tr.append(act); tb.append(tr);
  }
  const nb = $('nrows'); nb.innerHTML = '';
  for (const n of DATA.notices) {
    const tr = el('tr');
    const del = el('button', '내리기', 'fp-btn s l'); del.onclick = async () => { if (confirm('이 소식을 내릴까요?')) { await api('notice-del', { id: n.id }); load(); } };
    const td = el('td'); td.append(del);
    tr.append(el('td', n.id), el('td', n.kind), el('td', n.body), el('td', n.target), el('td', `${day(n.starts_at)} ~ ${day(n.ends_at)}`), el('td', n.reads), td);
    nb.append(tr);
  }
}

async function doAct(id, act, ask) {
  if (ask && !confirm(ask)) return;
  const r = await api('act', { id, act });
  msg(r.ok ? '처리했습니다.' : r.error, r.ok); load();
}

const save = (name, text, type) => { const a = el('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + text], { type })); a.download = name; a.click(); };
const csv = rows => rows.map(r => r.map(v => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\r\n');

function parsePaste() {
  const lines = $('paste').value.replace(/\r/g, '').split('\n').filter(l => l.trim());
  if (lines.length < 2) return null;
  const head = lines[0].split('\t').map(h => h.trim());
  const keyOf = h => (COLS.find(([k, label]) => h === k || h === label) || [])[0];
  const keys = head.map(keyOf);
  return lines.slice(1).map(l => { const cells = l.split('\t'); const o = {}; keys.forEach((k, i) => { if (k) o[k] = (cells[i] || '').trim(); }); return o; });
}
async function runImport(dry) {
  const rows = parsePaste();
  if (!rows) return msg('머리줄(아이디·이름…)과 한 줄 이상을 붙여 넣어 주세요.');
  if (!dry && !confirm(`${rows.length}명을 만들까요?`)) return;
  const r = await api('import', { rows, dry });
  if (!r.ok) return msg(r.error);
  const box = $('impres'); box.innerHTML = '';
  const t = el('table', null, 'fp-t'); const tb = el('tbody');
  for (const x of r.results) {
    const tr = el('tr'); tr.append(el('td', x.id), el('td', x.ok ? (dry ? '통과' : '만듦') : '안 됨', x.ok ? 'fp-ok' : 'fp-bad'), el('td', x.ok ? (x.temp ? '임시 비밀번호 ' + x.temp : '') : x.errs.join(' · ')));
    tb.append(tr);
  }
  t.append(tb); box.append(t);
  const okN = r.results.filter(x => x.ok).length;
  msg(`${dry ? '검사' : '만들기'}: ${okN}명 ${dry ? '통과' : '만듦'}, ${r.results.length - okN}명 고칠 것`, okN === r.results.length);
  window.IMPORT = r.results.filter(x => x.temp);
  $('copyres').classList.toggle('fp-hide', !window.IMPORT.length);
  if (!dry) load();
}

$('lf').onsubmit = async e => { e.preventDefault(); const r = await api('login', { password: $('pw').value }); if (!r.ok) return msg(r.error); msg(''); load(); };
$('out').onclick = async () => { await api('logout', {}); load(); };
$('reload').onclick = load;
$('mails').onclick = async () => { await navigator.clipboard.writeText(LAST.map(p => p.email).join(', ')); msg(`${LAST.length}명 메일 주소를 복사했습니다.`, true); };
$('mkt').onclick = () => save('소식동의자.csv', csv([['아이디', '이름', '지역', '휴대폰', '메일', '동의일'],
  ...DATA.planners.filter(p => p.consent_mkt).map(p => [p.id, p.name, p.region, p.phone, p.email, day(p.consent_at)])]), 'text/csv');
$('tpl').onclick = () => save('설계사_일괄등록_틀.csv', csv([COLS.map(c => c[1]), ['choisujin', '최수진', '제천', '010-1234-5678', 'me@example.com',
  'https://open.kakao.com/o/xxxx', '제천에서 보험금 청구부터 보장 정리까지', '', '○○보험대리점', '제2020-00000호', '1234567890', '', '']]), 'text/csv');
$('dry').onclick = () => runImport(true);
$('make').onclick = () => runImport(false);
$('copyres').onclick = async () => {
  await navigator.clipboard.writeText(['주소\t임시 비밀번호', ...window.IMPORT.map(x => `${location.origin}/${x.id}/admin\t${x.temp}`)].join('\n'));
  msg('지점에 보낼 주소와 임시 비밀번호를 복사했습니다. 첫 로그인 뒤 본인이 바꾸도록 안내해 주세요.', true);
};
$('nsend').onclick = async () => {
  const r = await api('notice', { kind: $('nkind').value, body: $('nbody').value, link: $('nlink').value, link_label: $('nlabel').value, target: $('ntarget').value, days: $('ndays').value });
  msg(r.ok ? '보냈습니다. 지금부터 업무 도구 첫 화면에 뜹니다.' : r.error, r.ok);
  if (r.ok) { $('nbody').value = ''; load(); }
};
load();
