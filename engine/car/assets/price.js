// 실구매가 계산기 (11/30) — 홈페이지 #calc 와 손님별 견적 페이지(q.html)가 같이 쓴다.
// 법·조례 값은 맨 위 RULE 한 곳에만 있다. 세율·감면·공채가 바뀌면 여기만 고치면 모든 영업사원 홈페이지가 다음 빌드에서 바뀐다.
// 기한(until)이 지난 감면은 고치지 않아도 저절로 빠진다.
(function () {
  var RULE = {
    checked: '2026-11-30',
    acq: { car: 0.07, light: 0.04 },   // 취득세 — 지방세법 제12조①2호 (비영업용 승용 7%, 경차 4%)
    cut: {                             // 취득세 감면 한도 — 지방세특례제한법
      light: [750000, '2027-12-31'],   // 제67조 경차
      ev: [1400000, '2026-12-31'],     // 제66조 전기차
      fcev: [1400000, '2027-12-31'],   // 제66조 수소차 (하이브리드는 2024년 말 종료)
      kids3: [1400000, '2027-12-31', 1],   // 제22조의2 18세 미만 3자녀 이상 (6인승 이하 승용 한도)
      kids2: [700000, '2027-12-31', 0.5]   // 같은 조 2자녀 50%
    },
    // 공채(지역개발채권) 매입 — 시도 조례마다 다르다. 들어 있는 시도만 계산하고 나머지는 '상담 때 계산'.
    bond: { '충북': { tiers: [[2000, 0.12], [1600, 0.08]], src: '충청북도 지역개발기금 설치 조례 별표1 (2025.12.12)' } },
    carTax: [[1000, 80], [1600, 140], [Infinity, 200]],   // 자동차세 1cc당 — 지방세법 제127조 비영업용 승용
    evTax: 100000                                          // 전기·수소 10만 원 (+지방교육세 30%)
  };
  var today = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10);
  var live = function (k) { return RULE.cut[k] && today <= RULE.cut[k][1]; };
  var ECO = { ev: 1, fcev: 1 };

  // v: price·down·subsidy·etc 는 원, months 개월, rate 연 %, cc, kind(car|light|hev|ev|fcev), kids(0|2|3), bond(시도)
  function calc(v) {
    var price = v.price || 0, eco = !!ECO[v.kind];
    var base = price / 1.1;   // 취득세 과세표준 = 부가세를 뺀 공급가액
    var acq = Math.floor(base * (v.kind === 'light' ? RULE.acq.light : RULE.acq.car) / 10) * 10;
    var cuts = [0];
    if (v.kind === 'light' && live('light')) cuts.push(Math.min(acq, RULE.cut.light[0]));
    if (eco && live(v.kind)) cuts.push(Math.min(acq, RULE.cut[v.kind][0]));
    var kk = v.kids >= 3 ? 'kids3' : v.kids == 2 ? 'kids2' : '';
    if (kk && live(kk)) cuts.push(Math.min(acq * RULE.cut[kk][2], RULE.cut[kk][0]));
    var cut = Math.floor(Math.max.apply(null, cuts));   // 지특법 제180조: 감면이 겹치면 큰 것 하나만
    var tax = acq - cut, sub = eco ? (v.subsidy || 0) : 0, etc = v.etc || 0;
    var r = {
      price: price, acq: acq, cut: cut, tax: tax, sub: sub, etc: etc, total: price + tax + etc - sub,
      loan: Math.max(0, price - sub - (v.down || 0)), months: v.months || 36, rate: v.rate
    };
    // 할부 — 원리금 균등. 취득세·기타는 보통 현금이라 할부 원금에서 뺀다
    if (r.loan > 0 && isFinite(v.rate)) {
      var i = v.rate / 100 / 12, n = r.months;
      r.monthly = i ? r.loan * i / (1 - Math.pow(1 + i, -n)) : r.loan / n;
      r.interest = r.monthly * n - r.loan;
    }
    // 공채
    var b = RULE.bond[v.bond];
    if (!b) r.bondNote = '지역마다 매입률이 달라 상담 때 계산해 드립니다';
    else if (eco) r.bondNote = '전기·수소차는 감면이 있어 차종에 따라 달라집니다 — 상담 때 계산';
    else if (v.kind === 'light' || (v.cc && v.cc < 1600)) r.bond = 0;
    else if (v.cc) {
      var t = b.tiers.filter(function (x) { return v.cc >= x[0]; })[0];
      r.bond = t ? Math.floor(base * t[1] / 1e4) * 1e4 : 0;   // 1만 원 미만 버림
      if (v.kind === 'hev') r.bondNote = '하이브리드 감면 여부는 상담 때 확인';
    } else r.bondNote = '배기량을 넣으면 계산됩니다';
    // 자동차세 1년
    if (eco) r.carTax = RULE.evTax * 1.3;
    else if (v.cc) r.carTax = v.cc * RULE.carTax.filter(function (x) { return v.cc <= x[0]; })[0][1] * 1.3;
    return r;
  }
  // 월 납입금 → 할부로 감당되는 원금
  function loanFor(monthly, months, rate) {
    var i = rate / 100 / 12;
    return i ? monthly * (1 - Math.pow(1 + i, -months)) / i : monthly * months;
  }
  var won = function (n) { return Math.round(n).toLocaleString('ko-KR') + '원'; };
  var man = function (n) { return (Math.round(n / 1e4)).toLocaleString('ko-KR') + '만 원'; };
  var KIND = { car: '일반 승용', light: '경차', hev: '하이브리드', ev: '전기차', fcev: '수소차' };

  // 영수증 모양 결과 (q.html 도 같은 모양을 쓴다)
  function receipt(r, opt) {
    opt = opt || {};
    var row = function (k, v, c) { return '<div' + (c ? ' class="' + c + '"' : '') + '><dt>' + k + '</dt><dd>' + v + '</dd></div>'; };
    var h = '<dl class="receipt">' + row('차량 가격', won(r.price)) +
      row('취득세' + (r.cut ? ' <small>감면 ' + won(r.cut) + ' 반영</small>' : ''), '+ ' + won(r.tax)) +
      (r.sub ? row('보조금', '− ' + won(r.sub)) : '') + (r.etc ? row('탁송·번호판 등', '+ ' + won(r.etc)) : '') +
      row('실제 내는 돈', '<strong data-n="' + Math.round(r.total) + '">' + won(r.total) + '</strong>', 'total') + '</dl>';
    if (r.monthly) {
      h += '<p class="calc-line">할부 원금 ' + won(r.loan) + ' · ' + r.months + '개월 · 연 ' + r.rate + '% → 월 약 <strong data-n="' + Math.round(r.monthly) + '">' + won(r.monthly) + '</strong></p>' +
        '<div class="calc-bar" aria-hidden="true"><i class="p" style="flex:' + r.loan + '"></i><i class="r" style="flex:' + Math.max(r.interest, 0) + '"></i></div>' +
        '<p class="calc-legend" aria-hidden="true"><span><b class="lp"></b>원금</span><span><b class="lr"></b>이자 약 ' + won(r.interest) + '</span></p>';
    } else if (r.loan > 0 && !opt.noLoanHint) h += '<p class="calc-line">금리를 넣으면 할부 월 납입금이 나옵니다.</p>';
    var notes = [];
    if (r.bond != null) notes.push('공채 매입 ' + won(r.bond) + (r.bond ? ' — 사서 바로 되팔면 할인율만큼만 부담합니다(할인율은 날마다 바뀜). 실제 총액은 그만큼 더 커집니다' : '') + (r.bondNote ? ' · ' + r.bondNote : ''));
    else if (r.bondNote) notes.push('공채: ' + r.bondNote);
    if (r.carTax) notes.push('매년 자동차세 약 ' + won(r.carTax) + ' (지방교육세 포함, 3년차부터 줄어듦)');
    if (notes.length) h += '<ul class="calc-notes">' + notes.map(function (n) { return '<li>' + n + '</li>'; }).join('') + '</ul>';
    return h;
  }
  // 숫자가 굴러 올라간다 (모션 최소화면 바로)
  var slow = matchMedia('(prefers-reduced-motion: reduce)').matches, last = {};
  function roll(box) {
    box.querySelectorAll('strong[data-n]').forEach(function (el, k) {
      var to = +el.dataset.n, from = last[k] || 0, t0 = performance.now();
      last[k] = to;
      if (slow || from === to) return;
      (function step(t) {
        var p = Math.min((t - t0) / 650, 1);
        el.textContent = won(from + (to - from) * (1 - Math.pow(1 - p, 3)));
        if (p < 1) requestAnimationFrame(step);
      })(t0);
    });
  }
  window.CarPrice = { calc: calc, loanFor: loanFor, receipt: receipt, roll: roll, won: won, man: man, KIND: KIND, RULE: RULE };

  // ── 홈페이지 계산기 화면 ──
  var f = document.getElementById('calc-form');
  if (!f) return;
  var out = f.querySelector('.calc-out'), mode = 'price', summary = '';
  var num = function (el) { return el ? parseFloat(String(el.value).replace(/[^\d.]/g, '')) : NaN; };
  var show = function (sel, on) { f.querySelectorAll(sel).forEach(function (el) { el.hidden = !on; }); };
  function input() {
    var eco = !!ECO[f.kind.value];
    show('.m-price', mode === 'price'); show('.m-budget', mode === 'budget');
    show('.cc-row', !eco); show('.sub-row', eco);
    var v = {
      kind: f.kind.value, cc: eco ? 0 : num(f.cc) || 0, down: (num(f.down) || 0) * 1e4, months: +f.months.value,
      rate: num(f.rate), kids: +f.kids.value, subsidy: (num(f.subsidy) || 0) * 1e4, etc: (num(f.etc) || 0) * 1e4, bond: f.dataset.bond
    };
    var head = '';
    if (mode === 'budget') {
      var m = num(f.monthly) * 1e4;
      if (!(m > 0) || !isFinite(v.rate)) { out.innerHTML = '<p class="calc-line">한 달에 낼 수 있는 돈과 금리를 넣으면, 보실 수 있는 차값이 나옵니다.</p>'; summary = ''; return; }
      v.price = Math.floor((loanFor(m, v.months, v.rate) + v.down + (eco ? v.subsidy : 0)) / 1e4) * 1e4;
      head = '<p class="calc-head">월 ' + man(m) + '이면 차값 <strong data-n="' + v.price + '">' + won(v.price) + '</strong>까지 보실 수 있습니다</p>';
    } else {
      v.price = num(f.price) * 1e4;
      if (!(v.price > 0)) { out.innerHTML = '<p class="calc-line">차량 가격을 넣으면 실제로 내는 돈이 계산됩니다.</p>'; summary = ''; return; }
    }
    var r = calc(v);
    out.innerHTML = head + receipt(r, { noLoanHint: mode === 'budget' });
    roll(out);
    summary = '[실구매가 계산] ' + KIND[v.kind] + ' 차량가 ' + man(r.price) + ' → 실제 ' + man(r.total) +
      (r.monthly ? ', 할부 ' + r.months + '개월 연 ' + r.rate + '% 월 약 ' + man(r.monthly) : '') +
      (mode === 'budget' ? ' (월 ' + man(num(f.monthly) * 1e4) + ' 예산으로 찾음)' : '');
  }
  document.querySelectorAll('.calc-tab').forEach(function (b) {
    b.addEventListener('click', function () {
      mode = b.dataset.mode;
      document.querySelectorAll('.calc-tab').forEach(function (x) { x.classList.toggle('is-on', x === b); x.setAttribute('aria-selected', x === b); });
      input();
    });
  });
  f.addEventListener('input', input);
  f.addEventListener('change', input);
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var msg = document.querySelector('#inq-form textarea[name="message"]'), model = document.getElementById('inq-model');
    if (msg && summary) msg.value = summary + (msg.value ? '\n' + msg.value : '');
    if (model && f.model.value) model.value = f.model.value;
    document.getElementById('contact').scrollIntoView({ behavior: slow ? 'auto' : 'smooth' });
  });
  input();
})();
