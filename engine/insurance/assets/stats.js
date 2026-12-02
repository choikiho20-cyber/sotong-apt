// 업무 도구 · 광고용 페이지 「주소 복사」(11/23) — 당근·인스타용은 ?a= 꼬리표까지 붙여 복사
document.addEventListener('click', function (e) {
  var b = e.target.closest && e.target.closest('.cp'); if (!b) return;
  var done = function () { var o = b.textContent; b.textContent = '✓ 복사됨'; b.classList.add('done'); setTimeout(function () { b.textContent = o; b.classList.remove('done'); }, 1600); };
  var fallback = function () { var t = document.createElement('textarea'); t.value = b.dataset.u; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); done(); };
  if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.u).then(done, fallback); else fallback();
});
// 업무 도구 · 광고 성적표: /api/track 에서 꼬리표·페이지별 숫자를 받아 표로. 비밀번호는 상품설명 도구와 같은 것(이 탭에만 기억).
(function () {
  var f = document.getElementById('st-form'); if (!f) return;
  var pw = document.getElementById('st-pw'), out = document.getElementById('st-out');
  try { pw.value = sessionStorage.getItem('pt-pw') || ''; } catch (e) {}
  var esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  f.addEventListener('submit', function (e) {
    e.preventDefault(); out.textContent = '불러오는 중…';
    try { sessionStorage.setItem('pt-pw', pw.value.trim()); } catch (e2) {}
    var gk = ''; try { gk = localStorage.getItem('pt-gk') || ''; } catch (e3) {}   // 11/23: 상품설명 도구에 넣은 설계사 본인 키
    var hd = pw.value.trim() || !gk ? { 'x-tool-password': encodeURIComponent(pw.value.trim()) } : { 'x-gemini-key': gk };
    if (!pw.value.trim() && !gk) { out.textContent = '도구 비밀번호를 넣거나, 상품설명 도구 2번 칸에 구글 AI 키를 먼저 넣어 주세요.'; return; }
    fetch('/api/track?days=' + document.getElementById('st-days').value, { headers: hd })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || '불러오기 실패'); return d; }); })
      .then(function (d) {
        var g = {};
        d.rows.forEach(function (r) { var k = (r.ad || '(꼬리표 없음)') + '|' + r.path; (g[k] = g[k] || { visit: 0, tel: 0, kakao: 0, form: 0, calc: 0 })[r.type] = r.n; });
        var keys = Object.keys(g).sort(function (a, b) { return g[b].visit - g[a].visit; });
        if (!keys.length) { out.innerHTML = '<p class="note">아직 기록이 없습니다. 광고 주소 끝에 ?a=이름 을 붙여 돌리면 여기에 쌓입니다.</p>'; return; }
        var rate = function (x) { return x.visit ? (100 * (x.tel + x.kakao + x.form) / x.visit).toFixed(1) + '%' : '—'; };
        out.innerHTML = '<p class="note">최근 ' + d.days + '일 · 연락 비율 = (전화+카톡+문의) ÷ 방문. 같은 사람이 여러 번 들어와도 한 번씩 셉니다.</p>' +
          '<div style="overflow-x:auto"><table class="st-tb"><thead><tr><th>광고 꼬리표</th><th>페이지</th><th>방문</th><th>계산기</th><th>전화</th><th>카톡</th><th>문의</th><th>연락 비율</th></tr></thead><tbody>' +
          keys.map(function (k) { var x = g[k], p = k.split('|');
            return '<tr><td>' + esc(p[0]) + '</td><td>' + esc(p[1]) + '</td><td>' + x.visit + '</td><td>' + x.calc + '</td><td>' + x.tel + '</td><td>' + x.kakao + '</td><td><b>' + x.form + '</b></td><td>' + rate(x) + '</td></tr>'; }).join('') +
          '</tbody></table></div><p class="note">문의 0건인 광고는 문구를 바꾸거나 끄세요. 문의 내용(이름·연락처)은 여기 없고 설계사님 폰 문자로만 갑니다.</p>';
      })
      .catch(function (err) { out.textContent = err.message; });
  });
})();
