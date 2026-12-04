// 업무 도구 · 광고용 페이지 「주소 복사」(11/23) — 당근·인스타용은 ?a= 꼬리표까지 붙여 복사
document.addEventListener('click', function (e) {
  var b = e.target.closest && e.target.closest('.cp'); if (!b) return;
  var done = function () { var o = b.textContent; b.textContent = '✓ 복사됨'; b.classList.add('done'); setTimeout(function () { b.textContent = o; b.classList.remove('done'); }, 1600); };
  var fallback = function () { var t = document.createElement('textarea'); t.value = b.dataset.u; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); done(); };
  if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.u).then(done, fallback); else fallback();
});
// 업무 도구 · 광고 성적표: /tools/api/track(도구 문 안)에서 꼬리표·페이지별 숫자를 받아 표로.
// 12/5 도구에 들어와 있으면 그걸로 충분 — 예전 비밀번호·구글 키 칸은 없앴다(문 밖 창구는 아무 키로나 열렸음).
(function () {
  var f = document.getElementById('st-form'); if (!f) return;
  var out = document.getElementById('st-out');
  var esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var COLS = ['visit', 'calc', 'tel', 'sms', 'kakao', 'form'];
  var page = function (p) { return p === '/' ? '첫 화면' : p.indexOf('/posts/') === 0 ? '글 ' + p.slice(7) : p; };
  f.addEventListener('submit', function (e) {
    e.preventDefault(); out.textContent = '불러오는 중…';
    fetch('/tools/api/track?days=' + document.getElementById('st-days').value, { credentials: 'same-origin' })
      .then(function (r) {
        if (r.status === 401) throw new Error('도구 로그인 시간이 끝났습니다. 이 화면을 새로고침해 다시 들어와 주세요.');
        return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || '불러오기 실패'); return d; });
      })
      .then(function (d) {
        var g = {};
        d.rows.forEach(function (r) { var k = (r.ad || '(꼬리표 없음)') + '|' + r.path; var x = g[k] = g[k] || { visit: 0, calc: 0, tel: 0, sms: 0, kakao: 0, form: 0 }; if (r.type in x) x[r.type] = r.n; });
        var keys = Object.keys(g).sort(function (a, b) { return g[b].visit - g[a].visit; });
        if (!keys.length) { out.innerHTML = '<p class="note">최근 ' + d.days + '일 기록이 없습니다. 광고 주소 끝에 ?a=이름 을 붙여 돌리면 여기에 쌓입니다.</p>'; return; }
        var rate = function (x) { return x.visit ? (100 * (x.tel + x.sms + x.kakao + x.form) / x.visit).toFixed(1) + '%' : '—'; };
        out.innerHTML = '<p class="note">최근 ' + d.days + '일 · 같은 사람이 같은 창에서 다시 열거나 단추를 여러 번 눌러도 한 번으로 셉니다.</p>' +
          // 12/5 폰에서 표를 밀지 않아도 판단할 숫자가 보이게 — 페이지는 꼬리표 아래 작은 글씨, 연락 비율은 방문 바로 옆
          '<div style="overflow-x:auto"><table class="st-tb"><thead><tr><th>광고 꼬리표 · 페이지</th><th>방문</th><th>연락 비율</th><th>계산 뒤 상담</th><th>전화</th><th>문자</th><th>카톡</th><th>문의</th></tr></thead><tbody>' +
          keys.map(function (k) { var x = g[k], p = k.split('|');
            return '<tr><td><b>' + esc(p[0]) + '</b><br><small>' + esc(page(p[1])) + '</small></td><td>' + x.visit + '</td><td><b>' + rate(x) + '</b></td>' + COLS.slice(1).map(function (c) { return '<td>' + x[c] + '</td>'; }).join('') + '</tr>'; }).join('') +
          '</tbody></table></div><p class="note">연락 비율 = (전화+문자+카톡+문의) ÷ 방문. 방문이 수십인데 연락이 0이면 그 광고는 문구·사진을 바꾸거나 끄세요. 문의 내용(이름·연락처)은 여기 없고 설계사님 폰 문자로만 갑니다.</p>';
      })
      .catch(function (err) { out.textContent = err instanceof TypeError ? '인터넷 연결을 확인하고 「성적 보기」를 다시 눌러 주세요.' : err.message; });
  });
})();
