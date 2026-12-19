// 신청서 — 아이디 확인, 사진 줄이기, 보내기. 같은 확인을 서버(worker.js clean)가 한 번 더 한다.
const $ = id => document.getElementById(id);
$('host').textContent = location.host + '/';
let photo = '', timer;

$('id').addEventListener('input', () => {
  const el = $('id');
  el.value = el.value.toLowerCase().replace(/[^a-z0-9-]/g, '');
  clearTimeout(timer);
  timer = setTimeout(async () => {
    if (!el.value) return ($('idmsg').textContent = '');
    const r = await fetch('/api/check-id?id=' + encodeURIComponent(el.value)).then(r => r.json()).catch(() => null);
    $('idmsg').className = 'fp-hint ' + (r && r.ok ? 'fp-ok' : 'fp-bad');
    $('idmsg').textContent = r ? (r.ok ? `쓸 수 있습니다 → ${location.host}/${el.value}` : r.why) : '';
  }, 350);
});

$('photo').addEventListener('change', async () => {
  const f = $('photo').files[0];
  photo = '';
  if (!f) return;
  try {
    const img = await createImageBitmap(f);
    const k = Math.min(1, 800 / Math.max(img.width, img.height));
    const c = document.createElement('canvas');
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    for (const q of [0.85, 0.7, 0.55, 0.4]) {
      photo = c.toDataURL('image/jpeg', q);
      if (photo.length < 380000) break;
    }
    $('photomsg').textContent = photo.length < 380000 ? `사진 준비됨 (${Math.round(photo.length * 0.75 / 1024)}KB)` : '사진이 너무 큽니다. 다른 사진을 골라 주세요.';
    if (photo.length >= 380000) photo = '';
  } catch { $('photomsg').textContent = '사진을 읽지 못했습니다. jpg나 png로 골라 주세요.'; }
});

$('f').addEventListener('submit', async e => {
  e.preventDefault();
  const msg = (t, ok) => { $('msg').innerHTML = ''; const d = document.createElement('p'); d.className = 'fp-msg ' + (ok ? 'ok' : 'err'); d.textContent = t; $('msg').append(d); };
  if ($('password').value !== $('password2').value) return msg('비밀번호 두 칸이 다릅니다.');
  if (!$('c1').checked || !$('c2').checked) return msg('필수 동의 두 가지에 체크해 주세요.');
  const body = { photo, c1: $('c1').checked, c2: $('c2').checked, c3: $('c3').checked, website: $('website').value };
  for (const k of ['id', 'name', 'region', 'phone', 'email', 'kakao', 'tagline', 'intro', 'agency', 'agency_reg', 'reg', 'review', 'review_valid', 'password']) body[k] = $(k).value;
  $('go').disabled = true;
  try {
    const r = await fetch('/api/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok || !j.ok) return msg(j.error || '신청이 되지 않았습니다.');
    const home = `${location.origin}/${j.id}/`;
    $('home').href = $('home').textContent = home;
    $('adm').href = $('adm').textContent = home + 'admin';
    $('f').classList.add('fp-hide'); $('done').classList.remove('fp-hide');
    scrollTo(0, 0);
  } catch { msg('연결이 끊겼습니다. 잠시 후 다시 눌러 주세요.'); }
  finally { $('go').disabled = false; }
});
