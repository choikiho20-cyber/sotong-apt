# sotong-apt — 소통 홈페이지 단지

## 폴더
- engine/fp        소통FP(sotongfp.com) 본체: 신청서·관리대장·서버(worker.js)
- engine/insurance 설계사 홈페이지 틀 — 소통FP·견본·본인 홈페이지가 같이 쓴다
- engine/corpfp    법인판 — 법인영업 담당 세션의 것. 여기서 고치지 않는다
- units/           세대별 설정(본인 홈페이지 = units/boheom-jecheon-choi)
- engine/fp/out    지어진 결과물. 직접 고치지 않는다(다시 지으면 덮인다)

## 명령 (sotong-apt 에서)
- 짓기:   python -X utf8 engine/fp/build_fp.py
- 검사:   python -X utf8 engine/fp/test_fp.py   (내 PC 시험 서버에서만, 약 4분)
- 올리기: python -X utf8 engine/fp/deploy_fp.py
- 검사 전마다 engine/fp 에서 잠금 기록 비우기:
  npx wrangler d1 execute sotongfp --local --command "DELETE FROM fails"
- worker.js 를 고쳤으면 짓고 나서 시험 서버를 껐다 켠다(안 그러면 옛 코드를 검사한다)

## 지킬 것
- 공개 저장소다. 비밀번호·열쇠·실제 신청자 정보(이름·전화·고유번호)를 파일에 넣지 않는다
- 서명 열쇠(SIGN_KEY)는 절대 바꾸지 않는다 — 바꾸면 모든 설계사 로그인·연결 코드가 죽는다
- 실제 신청자 홈페이지에는 시험 글·시험 신청을 넣지 않는다
- 실제 사이트의 운영자 로그인은 대표님만 한다. 실제 사이트에는 자체검사를 돌리지 않는다
- 새 화면·글 주소는 영문·숫자만(한글·공백·% 가 든 주소는 서버가 404 로 막는다)
- 고치면 자체검사 통과 → 올리기 → 실주소 확인 → 커밋·푸시까지 한 번에
- 본인 홈페이지에 올리는 것은 먼저 묻는다
- 손대기 전에 무엇을 왜 하는지 먼저 말한다. 큰 일은 대화로 정한 뒤 만든다
- 영상·글에는 가격·무료 얘기를 넣지 않는다

## 더 읽을 것
- engine/fp/README.md, 세대주소_정하는법.md
- 인수인계: C:\Users\user\Desktop\pdf작업\인수인계_소통FP_리모델링_1226.md
