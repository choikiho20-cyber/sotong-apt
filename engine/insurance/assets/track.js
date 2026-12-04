// 문의 추적 (지시서 6장). body[data-track]이 비어 있으면 전송 없이 폼 안내만 동작.
(function () {
  var base = document.body.dataset.track;
  // 광고 꼬리표(?a=…)는 이 탭 동안 기억한다 → 첫 화면에서 들어와 다른 글을 보다 문의해도 어느 광고인지 남는다
  var ad = new URLSearchParams(location.search).get("a") || "";
  try { if (ad) sessionStorage.setItem("bs_ad", ad); else ad = sessionStorage.getItem("bs_ad") || ""; } catch (e) {}
  ad = ad.replace(/^(daangn|insta|kakao|blog|qr)(\d*)$/i, function (m, k, n) { return ({ daangn: "당근", insta: "인스타", kakao: "카톡", blog: "블로그", qr: "QR" })[k.toLowerCase()] + n; });   // 11/23 영문 꼬리표 → 한글 이름
  ad = ad.slice(0, 20);
  // 광고 성적표(/api/track): 방문·전화·문자·카톡·문의·계산기 버튼 숫자만. 이름·연락처는 보내지 않는다
  // 12/5 새로고침·뒤로 가기·전화 두 번 누르기가 다 따로 세져 「방문 = 사람 수」 안내와 달랐다 → 같은 창에서 같은 페이지·같은 단추는 한 번
  function stat(type) {
    try { var k = "bs_st:" + type + ":" + location.pathname; if (sessionStorage.getItem(k)) return; sessionStorage.setItem(k, "1"); } catch (e) {}
    try { navigator.sendBeacon("/api/track", JSON.stringify({ type: type, path: location.pathname, ad: ad, source: classifyReferrer() })); } catch (e) {}
  }

  function classifyReferrer() {
    var r = document.referrer;
    if (!r) return "direct";
    if (/naver|google|daum|bing|search|chatgpt|perplexity/i.test(r)) return "search";
    if (/kakao/i.test(r)) return "kakao";
    return "other";
  }

  function send(type, extra) {
    if (!base) return;
    var payload = Object.assign({
      type: type,
      path: location.pathname,
      source: classifyReferrer(),
      ts: new Date().toISOString()
    }, extra || {});
    navigator.sendBeacon(base + "/event", JSON.stringify(payload));
  }

  send("visit");
  stat("visit");

  document.querySelectorAll("[data-ev]").forEach(function (el) {
    el.addEventListener("click", function () { send(el.dataset.ev); stat(el.dataset.ev); });
  });

  var form = document.getElementById("inq-form");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var data = Object.fromEntries(new FormData(form));
      data.consent = data.consent === "on"; // 개인정보 수집 동의 여부를 기록으로 남긴다
      stat("form");
      if (base) { // 추적 서버가 있으면 월간 리포트용 기록만 남긴다 — 알림은 아래 문자가 한다
        fetch(base + "/inquiry", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(Object.assign({}, data, { source: classifyReferrer(), ts: new Date().toISOString() }))
        }).catch(function () {});
        send("form");
      }
      // 문의는 설계사 폰에 문자로 도착한다(서버·요금 없음). 폰은 문자 앱을 열고, PC는 QR을 폰으로 찍게 한다.
      var tel = document.querySelector('[data-ev="tel"]').getAttribute("href").replace("tel:", "").replace(/\D/g, "");
      // 광고용 페이지(body[data-page])와 광고 꼬리표(?a=…)를 문자 머리에 붙인다 → 어느 광고에서 왔는지 설계사가 바로 안다
      var body = "[" + (document.body.dataset.page || "홈페이지") + " 문의" + (ad ? " · 광고 " + ad.slice(0, 20) : "") + "] " + data.name + " / " + data.phone +
        (data.orphan ? " / 담당 설계사 없는 계약" : "") + (data.unclaimed ? " / 3년 내 미청구 점검 요청" : "") + (data.when ? " / 통화 " + data.when : "") + (data.message ? " / " + data.message : "");
      var done = form.querySelector(".form-done");
      if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
        done.textContent = "PC에서는 문자가 바로 가지 않습니다. 폰 카메라로 아래 QR을 찍으면 적으신 내용이 문자로 써집니다. 보내기만 누르세요.";
        var box = form.querySelector(".sms-qr");   // 고쳐서 다시 누르면 QR을 새 내용으로 바꾼다(두 장 쌓이지 않게)
        if (!box) { box = document.createElement("div"); box.className = "sms-qr"; done.after(box); }
        box.textContent = "QR 만드는 중…";
        var s = document.createElement("script");
        s.src = "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/qrcode.min.js";
        s.onload = function () {
          qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];
          var q = qrcode(0, "M");
          q.addData("SMSTO:" + tel + ":" + body, "Byte");
          q.make();
          box.innerHTML = q.createImgTag(5, 12);
        };
        s.onerror = function () { box.textContent = "QR을 불러오지 못했습니다. 위 번호로 전화나 문자 주세요."; };
        document.head.appendChild(s);
      } else {
        done.textContent = "문자 앱이 열렸습니다. 보내기를 누르시면 바로 전달됩니다. 문자 앱이 닫혔다면 「문의 남기기」를 다시 누르세요.";
        location.href = "sms:" + tel + "?&body=" + encodeURIComponent(body);
      }
      done.hidden = false;
      // 12/5 단추를 잠그지 않는다 — 문자 앱에서 실수로 돌아오면 다시 열 방법이 없었다. 문자는 손님이 「보내기」를 눌러야 가므로 겹쳐 가지 않는다
    });
  }
})();
