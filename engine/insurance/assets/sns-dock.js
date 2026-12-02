// 오른쪽 SNS 독: 스크롤하면 화면과 같이 끌려갔다가(한 박자 늦게) 제자리로 스르르 돌아온다. 움직임 줄이기 설정이면 돌지 않는다.
(function () {
  var dock = document.querySelector(".sns-dock");
  if (!dock || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var last = scrollY, target = 0, cur = 0, raf = 0;
  function tick() {
    cur += (target - cur) * 0.1;   // 목표를 천천히 따라간다(한 박자 늦게)
    target *= 0.88;                // 목표 자체는 제자리(0)로 돌아간다
    dock.style.setProperty("--lag", cur.toFixed(2) + "px");
    if (Math.abs(cur) > 0.2 || Math.abs(target) > 0.2) raf = requestAnimationFrame(tick);
    else { raf = 0; dock.style.setProperty("--lag", "0px"); }
  }
  addEventListener("scroll", function () {
    var dy = scrollY - last; last = scrollY;
    target = Math.max(-90, Math.min(90, target - dy * 0.7));   // 내용이 올라가면 독도 끌려 올라간다
    if (!raf) raf = requestAnimationFrame(tick);
  }, { passive: true });
})();
