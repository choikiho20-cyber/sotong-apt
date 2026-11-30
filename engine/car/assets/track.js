// 방문·버튼·문의 기록 → 공용 서버(car-track). body[data-track]이 비어 있으면 기록 없이 문자 연결만 동작.
(function () {
  var base = document.body.dataset.track;
  var site = document.body.dataset.site || location.host; // github.io/저장소 처럼 경로까지
  var qs = new URLSearchParams(location.search);
  // 고객별 링크(?to=홍길동)로 연 사람 — 영업사원에게 '누가 봤는지' 알림이 간다
  var to = (qs.get("to") || "").slice(0, 40);

  function classifyReferrer() {
    if (qs.get("from") === "qr") return "qr";          // 명함·전시장 QR
    var r = document.referrer;
    if (!r) return "direct";
    if (/naver|google|daum|bing|search|chatgpt|perplexity/i.test(r)) return "search";
    if (/kakao/i.test(r)) return "kakao";
    return "other";
  }

  function send(type, extra) {
    if (!base) return;
    var payload = Object.assign({ site: site, type: type, source: classifyReferrer() }, extra || {});
    navigator.sendBeacon(base + "/event", new Blob([JSON.stringify(payload)], { type: "text/plain" }));
  }

  // 같은 사람이 새로고침할 때마다 '봤다' 알림이 쌓이지 않게 한 탭에 한 번만
  var seen = false;
  try { seen = sessionStorage.getItem("seen") === "1"; sessionStorage.setItem("seen", "1"); } catch (e) {}
  if (!seen) send("visit", to ? { to: to } : null);

  // PC(마우스)엔 전화·문자 앱이 없다 — tel:/sms: 를 누르면 크롬이 '앱 선택' 창을 띄워 손님이 당황한다.
  // PC 에선 그 자리에 번호를 보여주고 복사해 둔다. 폰·태블릿(손가락)은 그대로 전화·문자 앱.
  var PC = !(window.matchMedia && matchMedia("(pointer: coarse)").matches);
  document.querySelectorAll("[data-ev]").forEach(function (el) {
    el.addEventListener("click", function (e) {
      send(el.dataset.ev);
      var href = el.getAttribute("href") || "";
      if (!PC || !/^(tel|sms):/.test(href)) return;
      e.preventDefault();
      var n = href.replace(/^(tel|sms):/, "").split("?")[0];
      try { navigator.clipboard.writeText(n); } catch (x) {}
      el.textContent = n.replace(/^(\d{2,3})(\d{3,4})(\d{4})$/, "$1-$2-$3");
      el.title = "번호를 복사했습니다";
    });
  });

  var form = document.getElementById("inq-form");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var data = Object.fromEntries(new FormData(form));
      data.consent = data.consent === "on"; // 개인정보 수집 동의 여부를 기록으로 남긴다
      // 숨겨진 칸(법인·시승 전용)은 빼고, 채운 칸만. 차종·날짜가 빠지면 되묻는 왕복이 생긴다.
      var LABEL = { inquiry_type: "구분", name: "성함", phone: "연락처", company: "회사", qty: "대수",
        deadline: "시기", visit_date: "희망 날짜", visit_time: "시간대", visit_kind: "방식", visit_place: "시승 장소",
        model: "차종", trade: "타던 차 정리", trade_car: "타던 차", trade_km: "주행거리", message: "내용" };
      if (data.trade) data.trade = "희망";
      var lines = ["[홈페이지 문의]"];
      Object.keys(LABEL).forEach(function (k) {
        var el = form.elements[k];
        if (!el || !data[k] || el.closest("[hidden]")) { delete data[k]; return; }
        lines.push(LABEL[k] + ": " + data[k]);
      });
      // 1) 서버 문의함에 보관(+텔레그램 알림)  2) 동시에 영업사원 폰으로 문자 —
      // 서버가 멈춰도 문의는 문자로 닿는다. 한국 손님에겐 문자 앱이 가장 확실한 길.
      var sent = !base ? null : fetch(base + "/inquiry", {
          method: "POST", keepalive: true, headers: { "Content-Type": "text/plain" },
          body: JSON.stringify(Object.assign(data, { site: site, source: classifyReferrer(), to: to }))
        }).then(function (r) { return r.ok; }, function () { return false; });
      // 서버가 받았으면 PC 에선 문자 앱을 열지 않는다(앱 선택 창). 서버가 없으면 문자가 유일한 길이라 연다.
      if (!base || !PC) {
        var tel = document.querySelector('[data-ev="tel"]').getAttribute("href").replace("tel:", "");
        location.href = "sms:" + tel + "?body=" + encodeURIComponent(lines.join("\n"));
      }
      var done = form.querySelector(".form-done");
      // PC 는 서버가 유일한 길 — 못 받았으면 '접수됐다'고 두지 말고 번호를 안내한다(문의 유실 방지)
      if (sent && PC) sent.then(function (ok) {
        if (!ok) done.textContent = "전송이 되지 않았습니다. 번거로우시겠지만 전화나 문자로 연락 부탁드립니다: " +
          document.querySelector('[data-ev="tel"]').getAttribute("href").replace("tel:", "").replace(/^(\d{2,3})(\d{3,4})(\d{4})$/, "$1-$2-$3");
      });
      done.hidden = false;
      form.querySelector("button").disabled = true;
    });
  }
})();
