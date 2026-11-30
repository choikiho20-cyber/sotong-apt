// 손님별 견적 페이지(q.html?k=열쇠, 11/30). 견적은 car-track 서버에 있고, 이 페이지는 읽어서 그리기만 한다.
// 글자는 전부 esc() 를 거친다 — 견적 칸은 영업사원이 쓰지만, 화면에 그대로 꽂으면 안 되는 바깥 자료로 다룬다.
(function () {
  var b = document.body, qs = new URLSearchParams(location.search), k = qs.get('k') || '';
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var P = window.CarPrice;
  var STAGES = ['상담 중', '계약', '생산 배정', '생산 중', '탁송 중', '출고 완료'];
  // 영업 시연용 견본 (k=demo) — 서버 없이 그린다
  var DEMO = { who: '(견본) 김민수', model: '카니발 하이브리드', trim: '9인승 · 견본 트림', price: '4800', kind: 'hev', cc: '1598', down: '1000', months: '36', rate: '4.9',
    note: '이달 조건(견본): 재구매 혜택 적용 여부를 확인하고 있습니다.', eta: '1월 중순 예상', stage: '생산 배정', msg: '말씀하신 3열 공간을 기준으로 트림을 골랐습니다. 궁금하신 건 편하게 물어보세요.' };
  var CHECK = ['밝은 곳에서 차 둘레를 돌며 흠집·찍힘·도장 얼룩 확인', '유리·램프에 금이나 깨진 곳이 없는지', '타이어·휠에 긁힌 곳이 없는지',
    '시트·천장·바닥이 깨끗한지', '계약한 색상·트림·옵션이 그대로인지', '주행거리가 탁송 거리 정도인지 (많이 나와 있으면 물어보세요)',
    '차대번호가 계약서·등록 서류와 같은지', '매트·충전 케이블 등 구성품', '이상이 보이면 인수 서명 전에 사진을 찍고 바로 저에게 알려 주세요'];
  var AFTER = ['자동차보험은 차를 받기 전에 들어 두셔야 운행할 수 있습니다 (자동차손해배상 보장법).', '하이패스 단말기에 새 차 정보를 등록하셔야 합니다.',
    '블랙박스·썬팅은 출고일에 맞춰 시공 일정을 잡습니다.', '제조사가 안내하는 무상 점검 시기를 확인해 두세요.',
    '비사업용 승용 신차의 첫 정기검사는 출고 4년 뒤입니다. 때가 되면 제가 먼저 연락드리겠습니다.'];

  function fail(t) { $('q-title').textContent = t; $('q-body').innerHTML = '<p class="sec-desc">링크가 지났거나 지워졌을 수 있습니다. 아래 버튼으로 연락 주시면 다시 보내 드리겠습니다.</p>'; }

  function draw(q) {
    var n = function (v) { var x = parseFloat(String(v || '').replace(/[^\d.]/g, '')); return isFinite(x) ? x : 0; };
    $('q-title').textContent = (q.who || '손님') + ' 님을 위한 견적';
    document.title = (q.who || '손님') + ' 님 견적 · ' + b.dataset.name;
    var h = '';
    if (q.model) h += '<p class="q-model">' + esc(q.model) + (q.trim ? ' <span>' + esc(q.trim) + '</span>' : '') + '</p>';
    if (n(q.price) && P) {
      var r = P.calc({ price: n(q.price) * 1e4, kind: P.KIND[q.kind] ? q.kind : 'car', cc: n(q.cc), down: n(q.down) * 1e4, months: n(q.months) || 36,
        rate: q.rate === '' || q.rate == null ? NaN : n(q.rate), kids: n(q.kids), subsidy: n(q.subsidy) * 1e4, etc: n(q.etc) * 1e4, bond: b.dataset.bond });
      h += '<section class="q-sec"><h2>금액</h2>' + P.receipt(r, { noLoanHint: true }) + '</section>';
    }
    if (q.note) h += '<section class="q-sec"><h2>조건·혜택</h2><p class="q-note">' + esc(q.note) + '</p></section>';
    var at = STAGES.indexOf(q.stage);
    if (at >= 0 || q.eta) {
      h += '<section class="q-sec"><h2>진행 상황</h2>' + (q.eta && at < 5 ? '<p class="q-eta">예상 출고 <b>' + esc(q.eta) + '</b></p>' : '') +
        (q.delivered ? '<p class="q-eta">출고 <b>' + esc(q.delivered) + '</b></p>' : '') +
        '<ol class="q-steps">' + STAGES.map(function (s, i) { return '<li class="' + (i < at ? 'done' : i === at ? 'now' : '') + '">' + s + '</li>'; }).join('') + '</ol></section>';
    }
    var yt = String(q.video || '').match(/(?:youtu\.be\/|v=|shorts\/|embed\/)([\w-]{11})/);
    if (yt) h += '<section class="q-sec"><h2>영상으로 설명드립니다</h2><button type="button" class="btn btn-line q-play" data-yt="' + yt[1] + '">영상 보기</button></section>';
    if (q.msg) h += '<blockquote class="q-msg">' + esc(q.msg) + '<cite>— ' + esc(b.dataset.name) + '</cite></blockquote>';
    h += '<details class="q-sec q-check"' + (at >= 4 ? ' open' : '') + '><summary>차 받으시는 날 확인할 것</summary><ul>' +
      CHECK.map(function (c, i) { return '<li><label><input type="checkbox" data-i="' + i + '"> ' + c + '</label></li>'; }).join('') + '</ul></details>';
    h += '<details class="q-sec q-check"' + (at >= 5 ? ' open' : '') + '><summary>차 받은 뒤 할 일</summary><ul class="q-after">' +
      AFTER.map(function (c) { return '<li>' + c + '</li>'; }).join('') + '</ul></details>';
    if (q.updated) h += '<p class="legal">견적 작성 ' + esc(String(q.updated).slice(0, 10)) + '</p>';
    $('q-body').innerHTML = h;
    if (P) P.roll($('q-body'));
    // 체크 표시는 이 폰에만 남는다
    var key = 'qcheck:' + k, saved = [];
    try { saved = JSON.parse(localStorage.getItem(key) || '[]'); } catch (e) {}
    document.querySelectorAll('.q-check input').forEach(function (c) {
      c.checked = saved.indexOf(+c.dataset.i) >= 0;
      c.addEventListener('change', function () {
        var on = [].slice.call(document.querySelectorAll('.q-check input:checked')).map(function (x) { return +x.dataset.i; });
        try { localStorage.setItem(key, JSON.stringify(on)); } catch (e) {}
      });
    });
    var play = document.querySelector('.q-play');
    if (play) play.addEventListener('click', function () {
      var box = document.createElement('div');
      box.className = 'feature-player';
      box.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + play.dataset.yt + '?rel=0&playsinline=1" title="견적 설명 영상" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>';
      play.replaceWith(box);
    });
  }

  if (k === 'demo') return draw(DEMO);
  if (!/^[a-z0-9]{12}$/.test(k) || !b.dataset.track) return fail('견적을 찾을 수 없습니다');
  fetch(b.dataset.track + '/quote?site=' + encodeURIComponent(b.dataset.site) + '&k=' + k + (qs.get('p') ? '&p=1' : ''), { cache: 'no-store' })
    .then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(draw, function () { fail('견적을 찾을 수 없습니다'); });
})();
