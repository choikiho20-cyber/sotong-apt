// 신청서 — 아이디 확인, 사진 줄이기, 서약·안내 영상 끝까지 보기, 보내기. 같은 확인을 서버(worker.js clean)가 한 번 더 한다.
const $ = id => document.getElementById(id);
$('host').textContent = location.host + '/';
let photo = '', timer;
const MUST = ['c1', 'c2', 'c4', 'c5', 'c6'];   // worker.js MUST 와 같아야 한다
// 안내 영상 유튜브 id. 비어 있으면 영상 단계 없이 신청된다. 넣으면 끝까지 봐야 「신청하기」가 켜진다.
// ponytail: 브라우저에서만 막는다(서버는 봤는지 알 수 없음) — 개발자 도구를 아는 사람은 건너뛸 수 있다. 목적은 '안 읽고 신청'을 줄이는 것.
const VIDEO = '';
let watched = !VIDEO;
if (VIDEO) {
  $('vsec').classList.remove('fp-hide');
  $('go').disabled = true;
  document.head.append(Object.assign(document.createElement('script'), { src: 'https://www.youtube.com/iframe_api' }));
  window.onYouTubeIframeAPIReady = () => {
    let seen = 0;
    const finish = () => { watched = true; $('go').disabled = false; $('vmsg').className = 'fp-hint fp-ok'; $('vmsg').textContent = '끝까지 보셨습니다. 아래 「신청하기」를 눌러 주세요.'; };
    const pl = new YT.Player('player', { videoId: VIDEO, host: 'https://www.youtube-nocookie.com', playerVars: { rel: 0, playsinline: 1 },
      events: { onStateChange: e => { if (e.data === YT.PlayerState.ENDED && seen >= pl.getDuration() - 3) finish(); } } });
    setInterval(() => {
      if (watched || !pl.getCurrentTime) return;
      const t = pl.getCurrentTime(), d = pl.getDuration() || 0;
      if (t > seen + 3) pl.seekTo(seen, true);   // 건너뛰면 본 데까지로 되돌린다(2배속 재생은 통과)
      else if (t > seen) seen = t;
      if (d) $('vmsg').textContent = `${Math.floor(seen / d * 100)}% 봤습니다 — 끝까지 보시면 「신청하기」가 켜집니다.`;
    }, 500);
  };
}

// 맨 위 네 가지를 읽고 체크해야 아래 칸이 열린다(12/27). fieldset disabled 라 칸·단추가 한 번에 잠기고, 잠긴 곳을 누르면 체크 칸으로 데려간다.
// ponytail: 브라우저에서만 잠근다(regok 과 같은 식) — 서버는 읽었는지 모른다. 목적은 한 번 읽고 넘어가게 하는 것.
const syncLock = () => { $('lock').disabled = !$('whyok').checked; $('lockmsg').classList.toggle('fp-hide', $('whyok').checked); };
$('whyok').addEventListener('change', syncLock);
syncLock();
$('lockwrap').addEventListener('click', () => {
  if (!$('lock').disabled) return;
  const ok = $('whyok').closest('label');
  ok.scrollIntoView({ behavior: 'smooth', block: 'center' });
  ok.classList.remove('nudge'); void ok.offsetWidth; ok.classList.add('nudge');   // 같은 움직임을 다시 틀려면 한 번 떼었다 붙인다
});

// 아이디 중복 확인: 치는 동안 저절로(0.35초 뒤), 「중복 확인」 단추로는 바로. 신청할 때 서버가 한 번 더 본다.
const checkId = async () => {
  const v = $('id').value, say = (cls, t) => { $('idmsg').className = 'fp-hint ' + cls; $('idmsg').textContent = t; };
  if (!v) return say('fp-bad', '영문 아이디를 먼저 적어 주세요.');
  const r = await fetch('/api/check-id?id=' + encodeURIComponent(v)).then(r => r.json()).catch(() => null);
  if ($('id').value !== v) return;   // 답이 오는 사이 글자가 바뀌었으면 버린다
  if (!r) return say('fp-bad', '확인하지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
  say(r.ok ? 'fp-ok' : 'fp-bad', r.ok ? `쓸 수 있습니다 → ${location.host}/${v}` : r.why);
};
$('id').addEventListener('input', () => {
  const el = $('id');
  el.value = el.value.toLowerCase().replace(/[^a-z0-9-]/g, '');
  clearTimeout(timer);
  timer = setTimeout(checkId, 350);
});
$('idchk').addEventListener('click', () => { clearTimeout(timer); checkId(); });

// 고유번호: 친 숫자를 4자리씩 끊어 되보여 주고(빠진 자리가 보이게), 번호를 고치면 확인 칸을 다시 받는다.
// ponytail: 확인 칸(regok)은 브라우저에서만 받는다 — 14자리와 사실 책임(c6)은 서버가 본다. 목적은 번호 앞에서 한 번 멈추게 하는 것.
const regDigits = () => $('reg').value.replace(/\D/g, '');
$('reg').addEventListener('input', () => {
  const d = regDigits(), ok = d.length === 14;
  $('regok').checked = false;
  $('regmsg').className = 'fp-hint ' + (ok ? 'fp-ok' : 'fp-bad');
  $('regmsg').textContent = !d ? '' : `입력하신 번호: ${d.match(/.{1,4}/g).join(' ')} ` + (ok ? '(14자리)' : `— 지금 ${d.length}자리입니다. 14자리여야 합니다.`);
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
  if (regDigits().length !== 14) return msg('설계사 고유번호는 숫자 14자리입니다. 자릿수를 다시 확인해 주세요.');
  if (!$('regok').checked) return msg('3번 「설계사 고유번호」 아래 확인 칸에 체크해 주세요.');
  if (!MUST.every(k => $(k).checked)) return msg('서약서의 [필수] 다섯 가지에 모두 체크해 주세요.');
  if ($('sign').value.replace(/\s/g, '') !== $('name').value.replace(/\s/g, '')) return msg('서명 칸에는 2번에 적은 이름을 그대로 적어 주세요.');
  if (!watched) return msg('안내 영상을 끝까지 보시면 신청할 수 있습니다.');
  const body = { photo, c3: $('c3').checked, sign: $('sign').value, website: $('website').value };
  for (const k of MUST) body[k] = true;
  for (const k of ['id', 'name', 'region', 'phone', 'email', 'kakao', 'tagline', 'intro', 'agency', 'agency_reg', 'reg', 'review', 'review_valid', 'password']) body[k] = $(k).value;
  $('go').disabled = true;
  try {
    const r = await fetch('/api/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok || !j.ok) return msg(j.error || '신청이 되지 않았습니다.');
    const home = `${location.origin}/${j.id}/`;
    $('home').textContent = home;
    $('adm').href = $('adm').textContent = home + 'admin';
    $('f').classList.add('fp-hide'); $('done').classList.remove('fp-hide');
    scrollTo(0, 0);
  } catch { msg('연결이 끊겼습니다. 잠시 후 다시 눌러 주세요.'); }
  finally { $('go').disabled = !watched; }
});
