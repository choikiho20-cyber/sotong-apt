// 소식 카드 — 업무 도구 첫 화면(/<아이디>/tools/) 위에 하나. 닫거나 단추를 누르면 이 기기에서 다시 안 뜨고 「읽음」이 남는다.
(async () => {
  const id = location.pathname.split('/')[1];
  const r = await fetch(`/${id}/api/notice`).then(r => r.json()).catch(() => null);
  const n = r && r.notice;
  const seenKey = `fp-notice-${id}-${n && n.id}`;
  if (!n || localStorage.getItem(seenKey)) return;
  const read = () => { localStorage.setItem(seenKey, '1'); fetch(`/${id}/api/notice-read`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: n.id }) }); };
  const box = document.createElement('div');
  Object.assign(box.style, { position: 'relative', margin: '12px auto', maxWidth: '760px', background: '#111', color: '#fff', borderRadius: '14px',
    padding: '16px 44px 16px 18px', fontSize: '15px', lineHeight: '1.6', boxShadow: '0 4px 14px rgba(0,0,0,.15)', zIndex: '5' });
  const head = document.createElement('div');
  head.textContent = `📣 소통에서 온 소식 · ${n.kind || ''} · ${String(n.created_at).slice(5, 10).replace('-', '월 ')}일`;
  Object.assign(head.style, { color: '#ffd400', fontWeight: '700', fontSize: '13px', marginBottom: '4px' });
  const body = document.createElement('div');
  body.textContent = n.body;
  body.style.whiteSpace = 'pre-line';
  box.append(head, body);
  if (n.link) {
    const a = document.createElement('a');
    a.textContent = n.link_label || '열기';
    a.href = n.link;
    if (/^https:/.test(n.link)) { a.target = '_blank'; a.rel = 'noopener'; }
    Object.assign(a.style, { display: 'inline-block', marginTop: '10px', background: '#ffd400', color: '#111', fontWeight: '700', padding: '7px 14px', borderRadius: '9px', textDecoration: 'none' });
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
