# engine/insurance — 개인 보험설계사 홈페이지 엔진 (12/2 입주)

옛 단독주택 `sotong-sites/보험설계사 홈페이지/`(이제 영업 자료 보관)에서 옮겨 왔다. 법인 단지(`engine/corp`)와 같은 구조.

```
engine/insurance/
├ build.py            짓기 (세대 config.json + content/ + 이 폴더 templates/assets → 세대 dist/)
├ deploy.py           짓고 올리기·개통·로그인 — 본체는 ../apt_deploy.py(공용), 여기는 보험 단지 Kind 만
├ publish.py          글해줌 inbox → content/*.md — 본체는 ../apt_publish.py(공용)
├ worker_index.js     일꾼 입구: 도구 문(../tools_gate.js) + 상품 설명 도구 AI 창구(/tools/api/*) → build 가 esbuild 로 dist/_worker.js 한 파일
├ templates/ assets/  화면 틀·공용 CSS/JS(세대 assets 가 덮는다) · insurers.json 보험사 링크
├ make_og_card.py · make_og_image.py   카톡 카드·미리보기 사진 (python make_og_card.py <세대 폴더>)
├ unit_files/build.py 세대에 넣는 연결 파일
├ test_worker.mjs     일꾼 라우팅 자체검사 (문 자체는 ../test_tools_gate.mjs)
└ diff_dist.py        두 dist 비교(이사·리팩터 검증)
units/demo-insurance/  견본 세대 = boheom-sample.pages.dev (config.json·content/·assets/·IndexNow 키·도구_비밀번호.txt)
sotong-sites/보험도구/ 업무 도구 원본(비공개 저장소 insurance-tool): web/<도구 6개> + product/(상품 설명 도구 web·functions)
```

## 명령 (sotong-apt 에서)
```
python -X utf8 engine/insurance/deploy.py demo-insurance      견본 짓고 올리기 (도구·엔진 고친 뒤)
python -X utf8 engine/insurance/deploy.py all                 보험 단지 전부 (실고객은 그 저장소 Actions 에 다시 짓기 요청)
python -X utf8 engine/insurance/deploy.py open <세대> 받은값.json [도메인]   실고객 개통 한 줄
python -X utf8 engine/insurance/deploy.py login <세대> <글해줌 메일>         도구 문을 글해줌 로그인으로(판매)
cd units/demo-insurance && python -X utf8 build.py && node ../../engine/test_tools_gate.mjs && node ../../engine/insurance/test_worker.mjs
```

## 문·창구 (12/2)
- `/tools/*` 전부 글해줌 구독 문(공용 tools_gate.js). 견본은 Pages 비밀값 TOOLS_PASSWORD(값은 `units/demo-insurance/도구_비밀번호.txt`), 판매 세대는 `deploy.py login` 으로 TOOLS_API_KEY·TOOLS_OWNER_EMAIL.
- 상품 설명 도구 AI 창구는 `/tools/api/<extract|narrate|tts|coverage|drawer|keycheck>` — 문 안(구독 쿠키 Path=/tools) + 창구 자체 열쇠(설계사 본인 구글 키 또는 TOOL_PASSWORD). 옛 `/api/<창구>` 주소는 더 이상 창구가 아니다.
- `/api/track` 만 문 밖(홈페이지 beacon POST 만). 성적표 보기 GET 은 `/tools/api/track`(문 안, 12/5 — 문 밖 GET 은 아무 구글 키로나 열려 막음). D1(상품 서랍·성적표)은 세대 config `d1_database_id/name` → deploy 가 임시 wrangler.toml 로 바인딩.
- 보안 머리글 A+ 125(12/2 Observatory). 관리 화면(/admin) 경로별 예외·youtube-nocookie frame 은 12/2 에 수리(주석에 묻혀 있었음).

## 12/2 밤까지 된 것
- 관리 화면 = 글해줌 로그인(/admin/login, 12/2). 도구 13쪽: silson·claim·coverage·disclosure·compare·disease·product + crm·calc·messages·assistant·recording(12/2) + common(공용 조각 store.js·card.js·common.css). 실무 링크는 `links.json`.
- 고객용 한 장 그림(common/card.js) 5종, 홈 화면 앱(write_pwa: manifest·sw·아이콘). AI 창구에 `assistant`(상담 도우미·녹취 정리) 추가.
- 문(tools_gate.js)은 **폼 POST 만 로그인**으로 본다 — JSON POST 는 /tools/api 창구 요청(12/2 자체검사에서 잡음).

## 아직
- 실고객 `open` 때 D1 을 세대마다 새로 만들기(`wrangler d1 create` + 보험도구/product/schema.sql) — 지금은 견본 하나뿐.
- 무료 체험 세대(tools_trial) 의 trial.js 는 법인 것(PPT 워터마크)이라 보험용을 따로 만들 것.
- 관리 화면 글(format: html)은 apt_publish.post_problems 가 태그로 본다 — 관리 화면을 md 로 바꿀 때 같이.
