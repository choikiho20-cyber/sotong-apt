// 소식 카드 — 업무 도구 첫 화면(/<아이디>/tools/) 위에 하나. 닫거나 단추를 누르면 이 기기에서 다시 안 뜨고 「읽음」이 남는다.
(async () => {
  const id = location.pathname.split('/')[1];
  const r = await fetch(`/${id}/api/notice`).then(r => r.json()).catch(() => null);
  const n = r && r.notice, ad = r && r.ad;
  if (ad) {   // 광고 칸(12/27) — 소식과 달리 닫히지 않고 기간 내내 보인다. 단추를 누른 설계사 수가 운영자 화면 「읽음·누름」에 남는다.
    const b = document.createElement('div');
    b.id = 'fp-ad';
    Object.assign(b.style, { margin: '14px 0', padding: '12px 16px', border: '1px solid #d4af37', borderRadius: '16px', background: '#fffaf0', color: '#111827', fontSize: '14.5px', lineHeight: '1.6' });
    const h = document.createElement('div');
    h.textContent = '소통마케팅센터 안내';
    Object.assign(h.style, { fontSize: '12px', fontWeight: '700', color: '#7d6114', marginBottom: '2px' });
    const t = document.createElement('div');
    t.textContent = ad.body;
    t.style.whiteSpace = 'pre-line';
    b.append(h, t);
    if (ad.link) {
      const a = document.createElement('a');
      a.textContent = (ad.link_label || '자세히 보기') + ' ›';
      a.href = ad.link;
      if (/^https:/.test(ad.link)) { a.target = '_blank'; a.rel = 'noopener'; }
      Object.assign(a.style, { display: 'inline-block', marginTop: '8px', background: '#111827', color: '#f3e2a4', fontWeight: '700', fontSize: '14px', padding: '8px 16px', borderRadius: '99px', textDecoration: 'none' });
      a.addEventListener('click', () => fetch(`/${id}/api/notice-read`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: ad.id }), keepalive: true }));
      b.append(a);
    }
    const spot = document.querySelector('.today');
    spot ? spot.before(b) : document.body.prepend(b);
  }
  const seenKey = `fp-notice-${id}-${n && n.id}`;
  if (!n || localStorage.getItem(seenKey)) return;
  const read = () => { localStorage.setItem(seenKey, '1'); fetch(`/${id}/api/notice-read`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: n.id }) }); };
  const box = document.createElement('div');
  Object.assign(box.style, { position: 'relative', margin: '12px auto', width: 'calc(100% - 40px)', maxWidth: '720px', background: '#0b1120', color: '#fff', borderRadius: '18px',   // 12/26 도구 화면 리모델링: 남색·금색, 본문 칸과 같은 폭
    padding: '16px 44px 16px 18px', fontSize: '15px', lineHeight: '1.6', boxShadow: '0 4px 14px rgba(0,0,0,.15)', zIndex: '5' });
  const head = document.createElement('div');
  head.textContent = `📣 소통에서 온 소식 · ${n.kind || ''} · ${String(n.created_at).slice(5, 10).replace('-', '월 ')}일`;
  Object.assign(head.style, { color: '#f3e2a4', fontWeight: '700', fontSize: '13px', marginBottom: '4px' });
  const body = document.createElement('div');
  body.textContent = n.body;
  body.style.whiteSpace = 'pre-line';
  box.append(head, body);
  if (n.link) {
    const a = document.createElement('a');
    a.textContent = n.link_label || '열기';
    a.href = n.link;
    if (/^https:/.test(n.link)) { a.target = '_blank'; a.rel = 'noopener'; }
    Object.assign(a.style, { display: 'inline-block', marginTop: '10px', background: '#d4af37', color: '#0b1120', fontWeight: '700', padding: '8px 16px', borderRadius: '99px', textDecoration: 'none' });
    a.addEventListener('click', read);
    box.append(a);
  }
  const x = document.createElement('button');
  x.textContent = '✕';
  x.setAttribute('aria-label', '소식 닫기');
  Object.assign(x.style, { position: 'absolute', top: '8px', right: '10px', background: 'none', border: '0', color: '#aaa', fontSize: '18px', cursor: 'pointer' });
  x.addEventListener('click', () => { read(); box.remove(); });
  box.append(x);
  (document.querySelector('main') || document.body).prepend(box);
})();

// 아침 소식 — 서버 감시기(watch/fpwatch.py)가 매일 아침 법제처에서 찾은 새 법령·감독규정·판례. 제목 + 한두 줄 + 원문 링크.
// 고객 앞에서 여는 화면이라 접힌 한 줄로 뜬다. 글자는 전부 textContent, 링크는 법제처 주소만.
(async () => {
  const d = await fetch('/api/news').then(r => r.json()).catch(() => null);
  const list = d && Array.isArray(d.notices) ? d.notices.slice(0, 12) : [];
  if (!list.length) return;
  const KEY = 'fp-news-seen';
  let seen = [];
  try { seen = JSON.parse(localStorage.getItem(KEY)) || []; } catch { /* 사생활 보호 창 */ }
  const fresh = list.filter(n => !seen.includes(n.id)).length;
  const el = (tag, text, style) => { const e = document.createElement(tag); if (text) e.textContent = text; Object.assign(e.style, style || {}); return e; };
  const at = new Date(d.checkedAt), old = Math.floor((Date.now() - at) / 864e5);
  const stamp = isNaN(at) ? '' : ` · ${at.getMonth() + 1}월 ${at.getDate()}일 확인${old >= 2 ? ` (${old}일 전)` : ''}`;
  const box = el('details', '', { margin: '14px 0', border: '1px solid #e4ded2', borderRadius: '16px', background: '#fff', color: '#111827', fontSize: '15px', lineHeight: '1.6' });
  box.id = 'fp-news';
  const head = el('summary', `📰 아침 소식 ${list.length}건${stamp}`, { cursor: 'pointer', padding: '12px 16px', fontWeight: '700' });
  const badge = el('span', fresh ? `새 ${fresh}` : '', { marginLeft: '8px', padding: '1px 9px', borderRadius: '999px', background: '#111827', color: '#d4af37', fontSize: '12px', display: fresh ? 'inline-block' : 'none' });
  head.append(badge);
  box.append(head);
  for (const n of list) {
    const item = el('div', '', { padding: '12px 16px', borderTop: '1px solid #efe9dd' });
    const meta = el('div', '', { fontSize: '12.5px', color: '#4b5362' });
    meta.append(el('span', n.kind, { display: 'inline-block', marginRight: '6px', padding: '0 8px', borderRadius: '999px', background: '#efeae0', color: '#7d6114', fontWeight: '700' }),
      document.createTextNode([n.when, n.ref].filter(Boolean).join(' · ')));
    item.append(meta, el('div', n.title, { fontWeight: '700', marginTop: '4px' }), el('div', n.summary, { marginTop: '2px', fontSize: '14px' }));
    if (/^https:\/\/www\.law\.go\.kr\//.test(n.link || '')) {
      const a = el('a', '법제처에서 원문 보기 ›', { display: 'inline-block', marginTop: '6px', fontSize: '13.5px', fontWeight: '700', color: '#111827', textDecorationColor: '#d4af37', textUnderlineOffset: '3px' });
      a.href = n.link; a.target = '_blank'; a.rel = 'noopener';
      item.append(a);
    }
    box.append(item);
  }
  box.append(el('div', '요약은 자동으로 정리한 것입니다. 고객에게 안내하기 전에 원문으로 확인하세요.', { padding: '10px 16px', borderTop: '1px solid #efe9dd', fontSize: '12.5px', color: '#4b5362' }));
  box.addEventListener('toggle', () => {
    if (!box.open) return;
    badge.style.display = 'none';
    try { localStorage.setItem(KEY, JSON.stringify(list.map(n => n.id))); } catch { /* 사생활 보호 창 */ }
  });
  const anchor = document.getElementById('fp-ad') || document.querySelector('.today');   // 아침 소식이 위, 광고 칸이 아래
  anchor ? anchor.before(box) : document.body.prepend(box);
})();
