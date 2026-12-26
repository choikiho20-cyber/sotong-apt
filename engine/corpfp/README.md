# sotongcorp — 법인 경영 컨설턴트 홈페이지 한 곳에 여럿 (12/27 1차)

소통FP(`engine/fp`)를 **복사해** 법인판으로 바꾼 것이다(12/27 대표님: 「소통FP의 모집 과정·방식·운영 방식을 법인에도 똑같이」).
사람마다 따로 짓지 않는다. 법인 엔진(`engine/corp/build.py`)으로 **빈칸 틀 하나**를 짓고(`out/t/`),
접속할 때 일꾼(`worker.js`)이 명단(D1 `sotongcorp`)의 값으로 빈칸을 채워 `/<아이디>/` 로 내준다.

| 파일 | 하는 일 |
|---|---|
| `build_corpfp.py` | 견본 설정(`units/demo-corp`)에 표본값을 넣어 짓고 → 표본값을 `⟦name⟧` 같은 빈칸으로 바꿔 `out/` 에 둔다. 빈칸이 인라인 스크립트 안에 있거나, 공개 화면 틀에 보험·설계사·소속이라는 말이 있으면 멈춘다 |
| `worker.js` | 빈칸 채우기·잠금(승인 대기/동의 대기/무료 끝/120일 미접속/정지)·본인 로그인·운영자 창구·소식 카드·글해줌 글 받기·사이트맵 |
| `schema.sql` | 명단·소식·읽음·잠금 기록·글 표 (소통FP와 같고 `planners.years` 한 칸이 더 있다) |
| `site/` | 첫 화면, `/apply` 신청서, `/terms` 약관 초안, `/<아이디>/admin` 본인 관리, `/super-admin`, 소식 카드 |
| `deploy_corpfp.py` | 짓기 → (처음이면) 명단 DB·Pages 프로젝트·비밀값 → 표 → 올리기 |
| `put_secrets_corpfp.py` | 신청 알림(텔레그램) 열쇠 넣기 — 대표님이 한 번 실행 |
| `test_corpfp.py` | 자체검사 144항목. 로컬: `wrangler pages dev` 뒤 그냥 실행 / 실주소: `test_corpfp.py https://sotongcorp.pages.dev` (가짜 신청자 `@example.com` 을 만들고 끝에 지운다) |
| `audit_corpfp.py` | 실제로 나가는 화면을 받아 놓고 homepage-seo 점검(`audit.py`)을 돌린다. `audit.py out` 으로 직접 재면 일꾼이 내주는 것(robots·sitemap·보안 머리글)을 「없음」으로 잘못 읽는다 |
| `site/<32자리>.txt` | IndexNow 열쇠(공개 파일). 검색 공개된 사람의 새 글이 올라오면 일꾼이 빙·네이버 등에 알린다 — 임시 주소(pages.dev)에서는 알리지 않는다 |

## 지금 상태 (12/27)

- 임시 주소 **https://sotongcorp.pages.dev** 에 올라가 있다(Pages 프로젝트 `sotongcorp`, 명단 D1 `sotongcorp`). 명단은 비어 있다.
- 로컬·실주소 자체검사 144/144, 받아서 잰 점검 FAIL 0, Mozilla Observatory A+ 125.
- 로컬 시험 DB는 `wrangler.toml` 의 DB 번호마다 따로다 — 번호가 바뀌면(다른 PC·처음 올린 직후) `npx wrangler d1 execute sotongcorp --local --file schema.sql` 을 다시 한다(안 하면 「no such table」 500).
- 텔레그램 신청 알림은 아직 안 켰다(`put_secrets_corpfp.py` 를 대표님이 한 번 실행). 그 전에는 신청이 와도 알림 없이 `/super-admin` 「승인 대기」에만 쌓인다.

## 소통FP와 다른 곳 (고칠 때 헷갈리지 말 것)

- **공개 화면에 소속·등록번호·보험 이야기를 싣지 않는다.** 소속·대리점 등록번호·고유번호는 운영자 확인용으로만 받는다(`worker.js` `fill` 에 넣지 말 것).
  한 줄 소개·소개 글·글해줌 글은 법인 심의 규칙(`POST_RULES` = `engine/corp/build.py` `compliance_check`)으로 거른다.
- 신청 칸에 **경력 연수**(선택)가 있고, 준법감시 확인필 번호 칸은 없다.
- 서약 다섯째(c5)는 「AI 키와 비용」이 아니라 「도구의 숫자는 참고용, 세무·법률 판단은 자격 전문가」다.
- **AI 창구(`tools/api/`)·블로그 목록 화면·아침 소식 창구(`/api/news`)가 없다.** 법인 도구는 브라우저 안에서만 돌고, 법령 소식은 도구 안 `lawnews.js` 가 법인 감시기 결과를 직접 읽는다.
- 법인 틀은 전부 상대 주소라 일꾼이 주소를 옮겨 쓰지 않는다. 도구 첫 화면의 「← 홈페이지」 링크만 짓는 단계에서 `../../` 로 바꾼다.
- ponytail: 도구가 브라우저에 저장하는 값(내 이름·정책자금 입력값·나레이션 키)은 아이디별로 나누지 않았다 — 같은 PC·같은 브라우저를 두 사람이 같이 쓰면 서로 보인다. 나누려면 도구(`법인도구/web`) 쪽 저장 열쇠에 아이디를 붙여야 한다.

## 비밀값·DB — 소통FP와 전부 따로

`~/.sotong/sotongcorp_admin.txt`(운영자 비밀번호) · `~/.sotong/sotongcorp_sign.txt`(쿠키 서명·비밀번호 후추, **절대 바꾸지 말 것**).
소통FP 의 서명 열쇠를 같이 쓰면 한쪽의 쿠키·글해줌 연결 코드가 다른 쪽에서도 통한다.

## 남은 것

- 도메인(sotongcorp.com)을 붙이면: `site/index.html`·`apply.html` 의 canonical 이 그 주소인지 확인, Cloudflare 영역의 AI 로봇 막기·관리형 robots.txt 끄기, `audit_corpfp.py https://sotongcorp.com`, 검색엔진 등록, 확인된 사람의 첫 글로 IndexNow 알림이 실제로 나가는지(실주소에서만 나가서 아직 못 봤다).
- 모집 첫 화면(`site/index.html`·`apply.html`)에는 구조화 데이터(JSON-LD)가 없다 — 소통FP 와 같다. 도메인 붙일 때 같이 넣을 것.
- 판매 페이지(sotong-corp.pages.dev)의 「창립 멤버 · 제작 49만 원」과 체험판의 「창립 멤버 신청 →」 문구는 아직 옛것이다 — 신청을 실제로 받기 시작할 때 이 사이트 `/apply` 로 바꾼다.
- 도구는 로그인 뒤 화면 7곳이 열리고 콘솔 막힘이 없는 것까지 봤다. 이 사이트 안에서 보고서 PDF 를 넣어 엑셀·PPT 를 받아 보는 것은 아직 안 했다(도구 파일은 다른 세대와 같은 빌드).
- 글해줌이 이 사이트로 글을 보내게 하는 연결(주소 = `/api/posts`, 본인 「글해줌 연결 코드」)은 글해줌 담당 세션 몫.
- 안내 영상(`site/apply.js` 의 `VIDEO`), 약관 법무 검토(`site/terms.html` 맨 위 「초안」).
