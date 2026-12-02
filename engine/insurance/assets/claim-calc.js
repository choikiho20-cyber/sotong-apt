// 청구 기한 계산기: 고른 날 + 3년(상법 제662조). 기간 계산은 민법대로 첫날을 빼고 세므로 3년 뒤 같은 날에 끝난다.
// 결과 아래 버튼을 누르면 상담 신청 칸에 날짜가 미리 적힌다 → 광고로 들어온 사람이 계산만 하고 나가지 않게.
(function () {
  var inp = document.getElementById('calc-date');
  if (!inp) return;
  var out = document.getElementById('calc-out'), cta = document.getElementById('calc-cta');
  var pad = function (n) { return (n < 10 ? '0' : '') + n; };
  var ymd = function (d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); };
  var kor = function (d) { return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일'; };
  var today = new Date(); today.setHours(0, 0, 0, 0);
  inp.max = ymd(today);
  var msg = '';
  inp.addEventListener('change', function () {
    var p = inp.value.split('-').map(Number);
    if (p.length !== 3 || !p[0]) { out.hidden = cta.hidden = true; return; }
    var from = new Date(p[0], p[1] - 1, p[2]);
    if (from > today) { out.textContent = '오늘 이후 날짜는 고를 수 없습니다.'; out.className = 'calc-out'; out.hidden = false; cta.hidden = true; return; }
    var end = new Date(p[0] + 3, p[1] - 1, p[2]);
    if (end.getMonth() !== p[1] - 1) end = new Date(p[0] + 3, p[1], 0);   // 2월 29일 → 3년 뒤 2월 말일
    var left = Math.round((end - today) / 864e5);
    if (left < 0) {
      out.innerHTML = '<b>3년이 지났습니다</b> (' + kor(end) + '까지였습니다). 사고를 나중에 알게 됐거나 보험사와 다투던 중이었다면 다르게 볼 수 있으니, 포기하기 전에 한 번 물어보세요.';
      out.className = 'calc-out late';
    } else {
      out.innerHTML = '<b>' + kor(end) + '까지</b> 청구할 수 있습니다 — <b>' + left.toLocaleString('ko-KR') + '일</b> 남았습니다.' +
        (left <= 90 ? ' 기한이 얼마 남지 않았습니다. 서류부터 서둘러 챙기세요.' : ' 진료비 영수증·세부내역서는 병원에서 다시 뗄 수 있습니다.');
      out.className = 'calc-out' + (left <= 90 ? ' soon' : '');
    }
    out.hidden = false; cta.hidden = false;
    msg = '청구 기한 확인: ' + ymd(from) + ' 일 → 기한 ' + ymd(end) + (left < 0 ? ' (지남)' : ' (' + left + '일 남음)');
  });
  cta.addEventListener('click', function () {
    var box = document.querySelector('#inq-form textarea[name="message"]');
    if (box && msg && box.value.indexOf(msg) < 0) box.value = msg + (box.value ? '\n' + box.value : '');
  });
})();
