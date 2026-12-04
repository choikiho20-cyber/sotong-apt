// 따라 하기 영상 (11/23 대표님 "법인도구처럼 옆에 유튜브로 넘어가는 버튼 — 보면서 따라 하게").
// 법인도구/web/howto.js 와 같은 모양. 영상은 마떠먹 채널 일부 공개 — 링크는 이 표 한 곳(video-tutorial/build.py YT 표와 같이 고침).
// PC: 화면 오른쪽에 영상 창(도구는 왼쪽에서 그대로 쓰며 따라 한다). 폰: 화면이 좁아 유튜브로 연다. 업무 도구·상품설명 도구에만 붙는다.
(() => {
  const V = [
    // [편, 유튜브 id, 제목, 이 영상을 먼저 띄우는 곳]
    [1, "T52BXIiUGD8", "손님이 보는 홈페이지 한 바퀴", "tools"],
    [2, "uLaI0SNCj1o", "관리 화면에서 직접 고치기", ""],
    [3, "ODUf2BylkDA", "광고용 페이지 만들고 주소 복사", ""],
    [4, "qWZGGtBVoHg", "광고 성적표 보는 법", ""],
    [5, "BXhx66PHJ0M", "상품설명서 넣고 AI로 읽히기", "product"],
    [6, "-msOcfuCAME", "금소법 점검하고 PPT 만들기", ""],
    [7, "NjCO7NSDTww", "고객 설명 영상 만들기", ""],
    [8, "6rHq6afK45M", "내 구글 AI 키 받기", ""],
  ].filter((v) => v[1]);
  if (!V.length) return;

  const here = () => (/\/tools\/product\//.test(location.pathname) ? "product" : "tools");
  const pick = () => V.find((v) => v[3] === here()) || V[0];
  const wide = () => matchMedia("(min-width: 900px) and (pointer: fine)").matches;

  // 12/5 대표님: 폰에선 단추가 화면 가운데에 다시 나타나 링크 글자를 가림 → 폰(좁거나 손가락 화면)은 오른쪽 아래 구석.
  // 이 단추가 붙는 두 화면(업무 도구·상품 설명)엔 아래 고정 줄이 없다
  const css = document.createElement("style");
  css.textContent = `
.ht-btn{position:fixed;right:16px;top:50%;z-index:35;display:flex;align-items:center;gap:8px;padding:10px 16px;border:0;border-radius:999px;background:#0f172a;color:#fff;font:600 14px/1.2 "Pretendard","Noto Sans KR",system-ui,sans-serif;box-shadow:0 6px 20px rgba(15,23,42,.28);cursor:pointer;transform:translateY(-50%);transition:transform .25s ease;animation:ht-bob 3s ease-in-out infinite}
.ht-btn[hidden]{display:none}
.ht-btn b{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#e11d48;font-size:10px}
.ht-btn small{opacity:.7;font-weight:500}
.ht-btn.ht-away{animation:none;transform:translate(calc(100% + 24px),-50%)}
@keyframes ht-bob{0%,100%{transform:translateY(-50%)}50%{transform:translateY(calc(-50% - 6px))}}
@media (prefers-reduced-motion:reduce){.ht-btn{animation:none}}
@media (max-width:899px),(pointer:coarse){.ht-btn{top:auto;bottom:calc(16px + env(safe-area-inset-bottom));transform:none;animation:none}.ht-btn.ht-away{transform:translateX(calc(100% + 24px))}}
.ht-panel{position:fixed;top:72px;right:16px;z-index:36;width:min(420px,34vw);max-height:calc(100vh - 96px);display:flex;flex-direction:column;background:#fff;border:1px solid #e2e8f0;border-radius:14px;box-shadow:0 18px 50px rgba(15,23,42,.25);overflow:hidden;font:14px/1.5 "Pretendard","Noto Sans KR",system-ui,sans-serif;color:#0f172a}
.ht-panel[hidden]{display:none}
.ht-head{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid #e2e8f0}
.ht-head strong{flex:1;font-size:14px}
.ht-head a,.ht-head button{border:0;background:none;color:#475569;font:inherit;font-size:13px;cursor:pointer;text-decoration:none;padding:2px 6px}
.ht-head button{font-size:20px;line-height:1}
.ht-frame{position:relative;aspect-ratio:16/9;background:#000}
.ht-frame iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.ht-list{overflow:auto;padding:6px 0;margin:0;list-style:none}
.ht-list button{display:flex;gap:8px;width:100%;padding:7px 14px;border:0;background:none;text-align:left;font:inherit;color:#334155;cursor:pointer}
.ht-list button:hover{background:#f1f5f9}
.ht-list button[aria-current="true"]{color:#0f172a;font-weight:700;background:#f8fafc}
.ht-list span{flex:none;width:34px;color:#94a3b8}
@media print{.ht-btn,.ht-panel{display:none!important}}`;
  document.head.appendChild(css);

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "ht-btn";
  const panel = document.createElement("aside");
  panel.className = "ht-panel";
  panel.hidden = true;
  panel.setAttribute("aria-label", "따라 하기 영상");
  panel.innerHTML = `<div class="ht-head"><strong></strong><a target="_blank" rel="noopener">유튜브에서 크게</a><button type="button" aria-label="닫기">×</button></div><div class="ht-frame"></div><ul class="ht-list"></ul>`;
  const title = panel.querySelector("strong"), big = panel.querySelector("a"), frame = panel.querySelector(".ht-frame"), list = panel.querySelector(".ht-list");
  list.innerHTML = V.map((v) => `<li><button type="button" data-ep="${v[0]}"><span>${v[0]}편</span>${v[2]}</button></li>`).join("");

  let cur = null;
  const close = () => { panel.hidden = true; frame.innerHTML = ""; btn.hidden = false; };   // 11/24 단추가 화면 가운데라 창이 열리면 가린다 → 열린 동안 숨김
  const play = (v) => {
    cur = v;
    title.textContent = `${v[0]}편 · ${v[2]}`;
    big.href = `https://youtu.be/${v[1]}`;
    frame.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${v[1]}?rel=0&modestbranding=1&playsinline=1" title="${v[0]}편 ${v[2]} 따라 하기 영상" allow="encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>`;
    list.querySelectorAll("button").forEach((b) => b.setAttribute("aria-current", String(+b.dataset.ep === v[0])));
  };
  const v0 = pick();
  btn.innerHTML = `<b>▶</b>따라 하기 영상 <small>${V.length}편</small>`;
  btn.title = `${v0[0]}편 ${v0[2]}부터`;
  btn.addEventListener("click", () => {
    const v = pick();
    if (!wide()) { window.open(`https://youtu.be/${v[1]}`, "_blank", "noopener"); return; }
    if (!panel.hidden) { close(); return; }
    play(cur || v);
    panel.hidden = false;
    btn.hidden = true;
  });
  panel.querySelector(".ht-head button").addEventListener("click", close);
  list.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-ep]");
    if (b) play(V.find((v) => v[0] === +b.dataset.ep));
  });
  addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) close(); });
  let lastY = scrollY;
  addEventListener("scroll", () => {
    const y = scrollY;
    btn.classList.toggle("ht-away", !wide() && y > lastY && y > 120);
    lastY = y;
  }, { passive: true });
  document.body.append(btn, panel);
})();
