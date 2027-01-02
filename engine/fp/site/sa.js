// 운영자 화면 — 명단(관리대장) · 승인/확인/정지/연장/삭제 · 엑셀 붙여넣기 · 소식 쓰기. 글자는 전부 textContent 로 넣는다(신청자가 쓴 글).
const $ = id => document.getElementById(id);
const api = (sub, body) => fetch('/api/sa/' + sub, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
  .then(async r => ({ ok: r.ok, ...(await r.json().catch(() => ({}))) }));
const msg = (t, ok) => { $('msg').innerHTML = ''; if (!t) return; const d = document.createElement('p'); d.className = 'fp-msg ' + (ok ? 'ok' : 'err'); d.textContent = t; $('msg').append(d); };
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const day = s => (s ? String(s).slice(0, 10) : '');
const ago = s => Math.floor((Date.now() - Date.parse(s)) / 86400000);
const COLS = [['id', '아이디'], ['name', '이름'], ['region', '지역'], ['phone', '휴대폰'], ['email', '메일'], ['kakao', '카카오톡'], ['tagline', '한줄소개'],
  ['intro', '소개글'], ['agency', '대리점명'], ['agency_reg', '대리점등록번호'], ['reg', '설계사고유번호'], ['review', '확인필번호'], ['review_valid', '확인필유효기간']];
const STATE = { pending: '승인 대기', open: '열림', need_consent: '동의 대기', expired: '기간 끝(닫힘)', suspended: '정지' };
// 요금제(1/2) — worker.js PLANS 와 같아야 한다. 1/2 전에 신청한 사람은 적어 두지 않아도 「옛 약속(1년)」으로 본다
const PLAN = { '': '미정', m10: '월 1만 원', y10: '연 10만 원', m49: '글해줌 월 49,000원', y49: '글해줌 연 49만 원', old: '옛 약속(1년)' };
const planOf = p => p.plan || (p.created_at < '2027-01-02' ? 'old' : '');
let DATA = { planners: [], notices: [] }, TAB = 'all', LAST = [];

const TABS = {
  all: ['전체', () => true],
  pending: ['승인 대기', p => p.state === 'pending'],
  wait: ['확인 대기', p => p.state === 'open' && !p.verified_at],
  open: ['공개', p => p.state === 'open' && p.verified_at],
  consent: ['동의 대기', p => p.state === 'need_consent'],
  soon: ['7일 안 끝(사용료 확인)', p => p.state === 'open' && (Date.parse(p.expires_at) - Date.now()) < 7 * 86400000],   // 이 탭 사람에게 연락, 사용료가 확인되면 「+1달」·「+1년」
  noplan: ['요금제 미정', p => p.state !== 'pending' && !planOf(p)],
  geul: ['글해줌', p => ['m49', 'y49'].includes(planOf(p))],
  locked: ['잠김', p => ['expired', 'suspended'].includes(p.state)],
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
  $('count').textContent = `전체 ${DATA.planners.length}명 · ` + Object.entries(PLAN).map(([k, v]) => `${v} ${DATA.planners.filter(p => planOf(p) === k).length}`).join(' · ');
  const tb = $('rows'); tb.innerHTML = '';
  for (const p of LAST) {
    const tr = el('tr');
    const a = el('a', p.id); a.href = `/${p.id}/`; a.target = '_blank'; a.rel = 'noopener';
    const view = el('a', '홈페이지 보기', 'fp-btn l'); view.href = a.href; view.target = '_blank'; view.rel = 'noopener'; view.style.whiteSpace = 'nowrap';   // 확인·승인 전에 미리 보기
    const td0 = el('td'); td0.append(a, el('div', p.source === 'import' ? '엑셀' : '신청', 'fp-hint'), view);
    const st = el('td'); st.append(el('span', STATE[p.state] || p.state, 'fp-tag st-' + p.state)); if (p.cleanup) st.append(el('div', '정리 대상', 'fp-bad'));
    tr.append(td0, el('td', `${p.name} · ${p.region}`), el('td', `${p.agency} / 대리점 ${p.agency_reg} / 설계사 ${p.reg}`),
      el('td', `${p.phone}\n${p.email}`), st, el('td', p.verified_at ? '공개 ' + day(p.verified_at) : '대기'),
      el('td', p.consent_mkt ? '예' : '-'), el('td', `${day(p.created_at)}\n${ago(p.created_at) + 1}일째`), planCell(p), el('td', day(p.expires_at)), el('td', `${day(p.last_login)} (${ago(p.last_login)}일 전)`));
    const act = el('td');
    const btn = (label, a, cls = 'l', ask) => { const b = el('button', label, 'fp-btn s ' + cls); b.onclick = () => doAct(p.id, a, ask); act.append(b); };
    // 조회: 고유번호를 복사해 두고 e-클린보험서비스를 연다(거기서 이름·고유번호 붙여 넣기). 자동 조회는 안 한다 — 사람 확인이 있는 사이트
    const look = el('button', '조회', 'fp-btn s l');
    look.onclick = async () => { await navigator.clipboard.writeText(p.reg).catch(() => {}); msg(`${p.name} 고유번호 ${p.reg} 를 복사했습니다. 열린 창의 「보험설계사 정보조회」에 붙여 넣으세요.`, true); window.open('https://www.e-cleanins.or.kr', '_blank', 'noopener'); };
    act.append(look);
    if (p.state === 'pending') btn('승인', 'approve', 'y', `${p.name}(${p.reg}) — 승인하면 홈페이지가 열립니다.\n검색엔진 공개는 「조회」로 확인한 뒤 「확인」을 눌러야 됩니다.`);
    else p.verified_at ? btn('확인 취소', 'unverify') : btn('확인', 'verify', 'y', `${p.name}(${p.reg}) — e-클린에서 조회해 정상 설계사인지 확인하셨나요?\n「확인」하면 검색엔진에 공개됩니다.`);
    btn('+1달', 'extend', 'l', `${p.id} 사용료(월 결제)를 확인하셨나요? 이용 기간을 한 달(30일) 늘립니다.`);
    btn('+1년', 'extend_year', 'l', `${p.id} 사용료(연 결제)를 확인하셨나요? 이용 기간을 1년 늘립니다.`);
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

// 요금제 칸: 고르면 바로 저장. 메모(결제일·지점·소개한 분 등)는 단추를 눌러 적는다
function planCell(p) {
  const td = el('td'), sel = el('select');
  for (const [k, v] of Object.entries(PLAN)) { const o = el('option', v); o.value = k; sel.append(o); }
  sel.value = planOf(p); sel.style.minWidth = '10.5em';
  const put = async memo => { const r = await api('plan', { id: p.id, plan: sel.value, memo }); msg(r.ok ? '적었습니다.' : r.error, r.ok); load(); };
  sel.onchange = () => put(p.memo);
  const m = el('button', '메모', 'fp-btn s l');
  m.onclick = () => { const v = prompt(`${p.id} 메모 (결제일·지점·소개한 분 등, 200자 안)`, p.memo); if (v != null) put(v); };
  td.append(sel, el('div', p.memo, 'fp-hint'), m);
  return td;
}

async function doAct(id, act, ask) {
  if (ask && !confirm(ask)) return;
  const r = await api('act', { id, act });
  if (r.ok && act === 'approve') {   // 승인 알림은 대표님이 직접 보낸다(문자·카톡) — 보낼 글을 복사해 둔다
    const p = DATA.planners.find(x => x.id === id);
    await navigator.clipboard.writeText(`${p.name} 설계사님, 소통FP 홈페이지가 승인되어 열렸습니다.\n내 홈페이지: ${location.origin}/${id}/\n업무 도구·관리: ${location.origin}/${id}/admin (신청 때 정한 비밀번호)\n- 소통마케팅센터`).catch(() => {});
    msg(`승인했습니다. ${p.name} 님께 보낼 안내 글을 복사했습니다(${p.phone}).`, true);
  } else msg(r.ok ? '처리했습니다.' : r.error, r.ok);
  load();
}

const save = (name, text, type) => { const a = el('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + text], { type })); a.download = name; a.click(); };
// 엑셀은 = + - @ 로 시작하는 칸을 수식으로 돌린다 — 신청자가 적은 값이 관리대장을 여는 PC 에서 실행되지 않게 앞에 ' 를 붙인다(12/27 보안 검토)
const csv = rows => rows.map(r => r.map(v => `"${String(v ?? '').replace(/^[=+\-@\t\r]/, "'$&").replace(/"/g, '""')}"`).join(',')).join('\r\n');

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
$('ledger').onclick = () => save(`소통FP_관리대장_${day(new Date().toISOString())}.csv`, csv([
  ['아이디', '이름', '지역', '휴대폰', '메일', '대리점', '대리점등록번호', '설계사고유번호', '상태', '신청일', '며칠째', '승인(검색 공개)일', '이용 끝', '마지막 로그인', '소식 동의', '경로', '요금제', '메모'],
  ...DATA.planners.map(p => [p.id, p.name, p.region, p.phone, p.email, p.agency, p.agency_reg, p.reg, STATE[p.state] || p.state, day(p.created_at), ago(p.created_at) + 1,
    day(p.verified_at), day(p.expires_at), day(p.last_login), p.consent_mkt ? '예' : '', p.source === 'import' ? '엑셀' : '신청', PLAN[planOf(p)], p.memo])]), 'text/csv');
$('tpl').onclick = () => save('설계사_일괄등록_틀.csv', csv([COLS.map(c => c[1]), ['choisujin', '최수진', '제천', '010-1234-5678', 'me@example.com',
  'https://open.kakao.com/o/xxxx', '제천에서 보험금 청구부터 보장 정리까지', '', '○○보험대리점', '제2020-00000호', '20201234567890', '', '']]), 'text/csv');
$('dry').onclick = () => runImport(true);
$('make').onclick = () => runImport(false);
$('copyres').onclick = async () => {
  await navigator.clipboard.writeText(['주소\t임시 비밀번호', ...window.IMPORT.map(x => `${location.origin}/${x.id}/admin\t${x.temp}`)].join('\n'));
  msg('지점에 보낼 주소와 임시 비밀번호를 복사했습니다. 첫 로그인 뒤 본인이 바꾸도록 안내해 주세요.', true);
};
$('nkind').onchange = () => { $('ndays').value = $('nkind').value === '광고' ? 365 : 7; };   // 광고는 닫히지 않는 칸이라 기본을 길게
$('nsend').onclick = async () => {
  const r = await api('notice', { kind: $('nkind').value, body: $('nbody').value, link: $('nlink').value, link_label: $('nlabel').value, target: $('ntarget').value, days: $('ndays').value });
  msg(r.ok ? '보냈습니다. 지금부터 업무 도구 첫 화면에 뜹니다.' : r.error, r.ok);
  if (r.ok) { $('nbody').value = ''; load(); }
};
load();
