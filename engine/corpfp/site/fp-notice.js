// 소식 카드 — 업무 도구 첫 화면(/<아이디>/tools/) 위에 하나. 닫거나 단추를 누르면 이 기기에서 다시 안 뜨고 「읽음」이 남는다.
// 소통FP 의 「아침 소식」 띠는 여기 없다 — 법령 소식은 도구 안(lawnews.js)이 법인 감시기 결과를 직접 읽어 보여 준다.
(async () => {
  const id = location.pathname.split('/')[1];
  const r = await fetch(`/${id}/api/notice`).then(r => r.json()).catch(() => null);
  const n = r && r.notice, ad = r && r.ad;
  if (ad) {   // 광고 칸(12/27) — 소식과 달리 닫히지 않고 기간 내내 보인다. 단추를 누른 사람 수가 운영자 화면 「읽음·누름」에 남는다.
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
    const spot = document.querySelector('.tfeat');   // 도구 모음 화면의 큰 카드 위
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
