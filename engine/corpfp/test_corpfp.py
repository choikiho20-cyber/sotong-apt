# -*- coding: utf-8 -*-
"""sotongcorp 자체검사 — 로컬 시험 서버(wrangler pages dev)에 가짜 신청자로 처음부터 끝까지.  (소통FP test_fp.py 를 법인판으로)
  0) python -X utf8 engine/corpfp/build_corpfp.py   그리고 처음 한 번:  cd engine/corpfp && npx wrangler d1 execute sotongcorp --local --file schema.sql
  1) cd engine/corpfp && npx wrangler pages dev --port 8798 --binding SA_PASSWORD=local-test-1234 --binding SIGN_KEY=local-sign-key-only-for-dev
  2) python -X utf8 engine/corpfp/test_corpfp.py [http://127.0.0.1:8798]
로컬 D1 에서만 돈다(실서버 명단을 건드리지 않음). 매번 시험용 아이디를 새로 지어 겹치지 않게 한다.
로컬은 돌릴 때마다 먼저 잠금 기록을 비운다(끝의 「한꺼번에 12개」 검사가 접속 위치 겹을 채운다) → npx wrangler d1 execute sotongcorp --local --command "DELETE FROM fails"
실주소도 같다: 30분 안에 세 번 돌리면 일부러 틀린 비밀번호가 20번(plip 겹)이 돼 뒤쪽 로그인이 429 → 엉뚱한 항목이 401 로 실패한다.
명단에 실제 신청자가 없을 때만 --remote 로 fails 를 비우고, 있으면 30분 기다릴 것. 가짜 신청자는 전부 @example.com 이고 끝에 지운다."""
import atexit
import datetime
import json
import pathlib
import random
import re
import string
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8798").rstrip("/")
LOCAL = "127.0.0.1" in BASE or "localhost" in BASE
SA_PW = "local-test-1234" if LOCAL else \
    (pathlib.Path.home() / ".sotong" / "sotongcorp_admin.txt").read_text().strip()   # 실주소 — 화면에 안 찍는다
tag = "".join(random.choices(string.ascii_lowercase, k=4))
A, B, C = f"ta{tag}", f"tb{tag}", f"tc{tag}"
fails = []
# 공개 화면에 있으면 안 되는 말 — build_corpfp.py 와 같은 모양(engine/corp/build.py INSURANCE + 소속)
INS = re.compile(r"(?<!4대)(?<!4대 )(?<!사회|고용|산재|건강|요양|실업|보상)보험|설계사|소속")
shown = lambda html: re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)   # 화면에 보이는 글(코드 뺀 것)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(NoRedirect)


def req(path, body=None, cookie="", method=None, auth=""):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"),
                               headers={"Content-Type": "application/json", "Cookie": cookie, "Authorization": auth,
                                        "User-Agent": "Mozilla/5.0 (sotongcorp test)"})   # 기본 Python-urllib 은 Cloudflare 가 403
    try:
        res = OPEN.open(r)
    except urllib.error.HTTPError as e:
        res = e
    text = res.read().decode("utf-8", "replace")
    setc = [v.split(";")[0] for k, v in res.headers.items() if k.lower() == "set-cookie"]
    return res.status, text, res.headers, setc


def check(name, ok, extra=""):
    print(("  OK " if ok else "  XX ") + name + ("" if ok else f"  ← {extra}"))
    if not ok:
        fails.append(name)


def person(i, **kw):
    d = {"id": i, "name": "최수진", "region": "제천", "phone": "010-1234-5678", "email": f"{i}@example.com",
         "kakao": "https://open.kakao.com/o/abcDEF12", "tagline": "제천에서 법인의 돈 흐름을 숫자로 정리해 드립니다",
         "intro": "편하게 물어보세요.", "years": "12", "agency": "가나대리점", "agency_reg": "제2020-01234호", "reg": "20201234567890",
         "password": "pass-word-1", "c1": True, "c2": True, "c3": True, "c4": True, "c5": True, "c6": True}
    d.update(kw)
    d.setdefault("sign", d["name"])   # 서명 = 이름 그대로
    return d


print(f"시험 서버 {BASE}  아이디 {A} {B} {C}")
s, t, h, _ = req("/")
check("첫 화면 열림", s == 200 and "대표님은 이름부터 검색합니다" in t, s)
check("첫 화면에 보험·설계사·소속이라는 말 없음", not INS.search(shown(t)), INS.search(shown(t)))
check("첫 화면 보안 머리글", "default-src 'self'" in (h.get("Content-Security-Policy") or ""))
check("첫 화면 canonical 자기 주소", t.count('rel="canonical"') == 1 and '<link rel="canonical" href="https://sotongcorp.com/">' in t)
s, t, *_ = req("/apply")
check("신청 화면 canonical 자기 주소", t.count('rel="canonical"') == 1 and '<link rel="canonical" href="https://sotongcorp.com/apply">' in t, s)
check("신청 화면에 경력 연수 칸·확인필 칸 없음", 'id="years"' in t and 'id="review"' not in t)
s, t, *_ = req("/terms")
check("약관 화면 열림", s == 200 and "홈페이지에 나가지 않고" in t, s)
s, t, *_ = req("/no-such-page.xyz")
check("없는 주소는 404", s == 404, s)
s, *_ = req("/favicon.svg")
check("파비콘 열림", s == 200, s)
KEY_FILE = next(f for f in (pathlib.Path(__file__).parent / "site").glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", f.stem))
s, t, *_ = req(f"/{KEY_FILE.name}")
check("IndexNow 열쇠 파일이 그대로 나감(새 글 알림의 소유 확인)", s == 200 and t.strip() == KEY_FILE.stem, (s, t[:40]))
s, t, *_ = req(f"/api/check-id?id={A}")
check("빈 아이디 확인", json.loads(t)["ok"] is True, t)
s, t, *_ = req("/api/check-id?id=apply")
check("예약어 아이디 막힘", json.loads(t)["ok"] is False, t)
s, t, *_ = req("/api/check-id?id=sotongcorp")
check("사이트 이름도 예약어", json.loads(t)["ok"] is False, t)

s, t, *_ = req("/api/apply", person(A))
check("신청 A", s == 200 and json.loads(t).get("ok"), t)
s, t, *_ = req("/api/apply", person(A))
check("같은 아이디 다시 신청 막힘", s == 409, s)
s, t, *_ = req("/api/apply", person(B, tagline='<script>alert(1)</script>'))
check("꺾쇠 넣은 소개 막힘", s == 400 and "꺾쇠" in t, t)
# 공개 화면에 나가는 글 — 글해줌 글과 같은 규칙으로 거른다(법인판의 첫 규칙: 보험을 말하지 않는다)
for label, bad in [("보험 이야기", "제천에서 법인 보험을 설계해 드립니다"), ("보험 이야기", "제천의 15년차 설계사입니다 편하게 물어보세요"),
                   ("세무대리 오인", "법인 절세 컨설팅을 숫자로 해 드립니다"), ("대행 표현", "법인세 신고를 대행해 드리는 사람입니다"),
                   ("최상급", "제천에서 업계 최고로 꼼꼼하게 정리합니다")]:
    s, t, *_ = req("/api/apply", person(B, tagline=bad))
    check(f"한 줄 소개 거름: {bad[:14]}… → {label}", s == 400 and label in t, t)
s, t, *_ = req("/api/apply", person(B, intro="삼성 보험 20년 경력으로 도와드립니다"))
check("소개 글도 같은 규칙으로 거름", s == 400 and "보험 이야기" in t, t)
s, t, *_ = req("/api/apply", person(C, years="열두해"))
check("경력 연수는 숫자만", s == 400 and "경력 연수" in t, t)
s, t, *_ = req("/api/apply", person(C, c2=False))
check("필수 동의 없으면 막힘", s == 400, s)
s, t, *_ = req("/api/apply", person(C, c4=False))
check("요금 확인 서약 없으면 막힘", s == 400 and "서약" in t, t)
s, t, *_ = req("/api/apply", person(C, sign="다른사람"))
check("서명이 이름과 다르면 막힘", s == 400 and "서명" in t, t)
s, t, *_ = req("/api/apply", person(C, reg=""))
check("고유번호 비면 막힘", s == 400 and "고유번호" in t, t)
s, t, *_ = req("/api/apply", person(C, reg="2020123456789"))
check("고유번호 13자리는 막힘", s == 400 and "14자리" in t, t)
s, t, *_ = req("/api/apply", person(C, reg="202012345678901"))
check("고유번호 15자리는 막힘", s == 400 and "14자리" in t, t)
s, t, *_ = req(f"/api/check-id?id={C}")
check("막힌 신청은 명단에 안 들어감", json.loads(t)["ok"] is True, t)
# B = 경력을 비우고 사진을 올린 사람. 「4대보험」은 사회보험이라 보험 이야기로 안 걸린다(법인 엔진과 같은 예외)
s, t, *_ = req("/api/apply", person(B, name="김민호", phone="01099998888", years="", tagline="4대보험과 퇴직금 규정을 회사 숫자로 정리합니다",
                                    photo="data:image/jpeg;base64,/9j/4AAQ"))
check("신청 B(경력 비움·사진·4대보험은 안 걸림)", s == 200, t)
s, t, h, ck = req("/api/sa/login", {"password": SA_PW})
SA0 = "; ".join(ck)


def cleanup():
    """중간에 죽어도 가짜 신청자(글·코드 회차 포함)와 시험 소식을 치운다."""
    for i in (A, B, C):
        req("/api/sa/act", {"id": i, "act": "delete"}, cookie=SA0)
    for x in json.loads(req("/api/sa/list", cookie=SA0)[1]).get("notices", []):
        if x["body"].startswith("연말 결산 준비 문의가 많습니다."):
            req("/api/sa/notice-del", {"id": x["id"]}, cookie=SA0)


atexit.register(cleanup)

# 승인제 — 신청만으로는 안 열린다
s, t, *_ = req(f"/{A}/")
check("승인 전엔 「준비 중」·내용 안 나감", s == 200 and "준비 중" in t and "최수진" not in t, t[:120])
s, *_ = req(f"/{B}/photo.jpg")
check("승인 전엔 사진도 안 나감", s == 404, s)
s, t, h, ck = req(f"/{A}/api/login", {"password": "pass-word-1"})
C0 = "; ".join(ck)
s, t, *_ = req(f"/{A}/api/me", cookie=C0)
check("승인 전 본인 화면 상태 = 승인 대기", json.loads(t).get("state") == "pending", t[:120])
s, t, h, _ = req(f"/{A}/tools/", cookie=C0)
check("승인 전엔 로그인해도 도구 못 엶", s == 302 and "/admin" in (h.get("Location") or ""), (s, h.get("Location")))
s, t, *_ = req("/api/sa/list", cookie=SA0)
rowA = next((p for p in json.loads(t)["planners"] if p["id"] == A), {})
check("명단에 승인 대기로 보임·소개 글과 경력이 같이 옴", rowA.get("state") == "pending" and rowA.get("intro") == "편하게 물어보세요." and rowA.get("years") == "12", t[:160])
s, t, *_ = req("/sitemap.xml")
check("승인 전엔 사이트맵에 없음", f"/{A}/" not in t)
for i in (A, B):
    s, t, *_ = req("/api/sa/act", {"id": i, "act": "approve"}, cookie=SA0)
check("승인", s == 200, t)
s, t, *_ = req("/sitemap.xml")
check("승인만으로는 사이트맵에 안 들어감(검색 공개는 「확인」에서)", f"/{A}/" not in t and f"/{B}/" not in t, t[:200])

s, t, h, _ = req(f"/{A}")
check("끝 / 없으면 붙여서 넘김", s == 301 and (h.get("Location") or "").endswith(f"/{A}/"), (s, h.get("Location")))
s, t, h, _ = req(f"/{A}/")
check("A 홈페이지 열림·이름·연락처 채움", s == 200 and "최수진" in t and "010-1234-5678" in t and "⟦" not in t, s)
check("경력 연수가 이름 위 한 줄로", "제천에서 12년 · 법인 경영 컨설턴트" in t)
check("★ 고유번호·소속·대리점 등록번호는 홈페이지에 안 나감", "20201234567890" not in t and "가나대리점" not in t and "제2020-01234호" not in t)
check("★ 홈페이지에 보험·설계사·소속이라는 말 없음", not INS.search(shown(t)), INS.search(shown(t)))
check("★ 바닥에 홍보 띠 없음(12/28 유료 — 제작 표시 한 줄만)", "나도 만들기" not in t and 'class="maker"' in t)
check("검색 확인 전엔 noindex", 'content="noindex' in t and "noindex" in (h.get("X-Robots-Tag") or ""))
check("홈페이지 CSP 지문 머리글", "sha256-" in (h.get("Content-Security-Policy") or ""))
check("구조화 데이터가 JSON", all(json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)))
s, t, *_ = req(f"/{B}/")
check("경력을 비우면 지역만", s == 200 and '<span>제천 법인 경영 컨설턴트</span>' in t and "김민호" in t, s)
check("사진 올린 사람은 내 사진으로", "photo.jpg" in t and "assets/hero.svg" not in t)
s, t, h, _ = req(f"/{A}/privacy.html")
check(".html 주소도 /아이디/ 안에서", (s == 200 and "최수진" in t) or (s in (301, 308) and (h.get("Location") or "").startswith(f"/{A}/privacy")),
      (s, h.get("Location")))   # 로컬은 그대로 200, 실주소 Pages 는 308 로 .html 을 뗀다
s, t, *_ = req(f"/{A}/privacy")
check("개인정보처리방침 열림·보험 말 없음", s == 200 and "최수진" in t and "⟦" not in t and not INS.search(shown(t)), s)
s, t, *_ = req(f"/{A}/llms.txt")
check("AI 안내문 채움", s == 200 and "최수진" in t and "⟦" not in t, t[:80])
s, *_ = req("/t/index.html")
check("빈칸 틀 직접 못 엶", s == 404, s)
s, *_ = req("/my")
check("관리 화면 원본 직접 못 엶", s == 404, s)

s, t, h, _ = req(f"/{A}/tools/")
check("로그인 전 도구 → 관리 화면으로", s == 302 and "admin?next=tools" in (h.get("Location") or ""), (s, h.get("Location")))
s, t, h, _ = req(f"/{A}/tools/corp/app.js")
check("로그인 전엔 도구 스크립트도 못 받음", s == 302, s)
# 12/27 보안 검토: 문 검사는 주소 글자를 그대로 보는데 파일 내주는 쪽은 %74 를 t 로 풀고 겹친 / 를 합쳐, 아래 주소로 로그인 없이 도구가 내려왔다
for sneak in (f"/{A}/%74ools/corp/app.js", f"/{A}/tools%2Fcorp/app.js", f"/{A}//tools/corp/app.js", f"/{A}/%74ools/corp/", "/%74/index.html", f"/{A}/post%2Dtpl"):
    s, t, *_ = req(sneak)
    check(f"★ 돌려 적은 주소로 문을 못 비켜 감: {sneak.replace(A, '<id>')}", s == 404 and len(t) < 3000, (s, len(t)))
s, t, *_ = req(f"/{A}/api/login", {"password": "wrong-pass"})
check("틀린 비밀번호 막힘", s == 401, s)
s, t, h, ck = req(f"/{A}/api/login", {"password": "pass-word-1"})
check("A 로그인", s == 200 and ck, t)
CA = "; ".join(ck)
s, t, h, _ = req(f"/{A}/tools/", cookie=CA)
check("A 도구 모음 열림·소식 카드 붙음", s == 200 and "fp-notice.js" in t and "최수진" in t and "⟦" not in t, s)
check("도구 화면은 검색·보관 막음", "noindex" in (h.get("X-Robots-Tag") or "") and h.get("Cache-Control") == "no-store")
s, t, h, _ = req(f"/{A}/tools/corp/", cookie=CA)
check("법인 도구 첫 화면 열림·홈 링크는 내 홈페이지로", s == 200 and '<nav class="back"><a href="../../">' in t and "sha256-" in (h.get("Content-Security-Policy") or ""), s)
s, t, h, _ = req(f"/{A}/tools/corp/app.js", cookie=CA)
check("도구 스크립트 그대로 내려옴", s == 200 and len(t) > 10000 and "javascript" in (h.get("Content-Type") or ""), (s, len(t)))
for sub in ("sim/", "fund/", "articles/", "study/"):
    s, t, *_ = req(f"/{A}/tools/corp/{sub}", cookie=CA)
    check(f"딸림 화면 열림: {sub}", s == 200 and "<html" in t.lower(), s)
s, t, *_ = req("/fp-notice.js")
check("소식 카드 스크립트(아침 소식 띠는 없음 — 도구 안 법령 소식이 맡는다)", s == 200 and "api/notice" in t and "/api/news" not in t, s)
s, t, *_ = req(f"/{B}/tools/", cookie=CA)
check("A 쿠키로 B 도구 못 엶", s == 302, s)
s, t, *_ = req(f"/{A}/tools/api/extract", {"x": 1}, cookie=CA)
check("AI 창구는 없다(404)", s == 404, s)
s, t, *_ = req(f"/{A}/api/me", cookie=CA)
me = json.loads(t)
check("내 정보·상태 open", me.get("state") == "open" and "pw" not in me, t[:120])
s, t, *_ = req(f"/{A}/api/me", {"tagline": "바뀐 한 줄 소개입니다 제천", "years": "13"}, cookie=CA)
s, t, *_ = req(f"/{A}/")
check("고친 한 줄 소개·경력이 바로 반영", "바뀐 한 줄 소개입니다 제천" in t and "제천에서 13년" in t)
s, t, *_ = req(f"/{A}/api/me", {"tagline": 'x" onload="alert(1)'}, cookie=CA)
check("본인 수정도 따옴표 막힘", s == 400, s)
s, t, *_ = req(f"/{A}/api/me", {"intro": "가나대리점 보험 상담도 합니다"}, cookie=CA)
check("본인 수정도 보험 이야기 막힘", s == 400 and "보험 이야기" in t, t)
s, t, *_ = req(f"/{A}/api/me", {"new_password": "new-pass-22"}, cookie=CA)
check("지금 비밀번호 없이 비밀번호 못 바꿈", s == 400 and "지금 비밀번호" in t, t)
s, t, h, ck = req(f"/{A}/api/me", {"new_password": "new-pass-22", "password": "pass-word-1"}, cookie=CA)
check("비밀번호 바꾸면 이 기기엔 새 쿠키", s == 200 and ck, t)
s, *_ = req(f"/{A}/api/me", cookie=CA)
check("바꾸기 전 쿠키(다른 기기)는 무효", s == 401, s)
CA = "; ".join(ck)
s, *_ = req(f"/{A}/api/me", cookie=CA)
check("새 쿠키로 계속 쓰기", s == 200, s)

# 운영자
s, t, *_ = req("/api/sa/list")
check("운영자 로그인 전 막힘", s == 401, s)
s, t, *_ = req("/api/sa/login", {"password": "nope"})
check("운영자 틀린 비밀번호", s == 401, s)
s, t, h, ck = req("/api/sa/login", {"password": SA_PW})
SA = "; ".join(ck)
check("운영자 로그인", s == 200 and SA, t)
s, t, *_ = req("/api/sa/list", cookie=SA)
L = json.loads(t)
check("명단에 A·B", {A, B} <= {p["id"] for p in L["planners"]})
s, t, *_ = req("/api/sa/act", {"id": A, "act": "verify"}, cookie=SA)
s, t, *_ = req("/sitemap.xml")
check("확인하면 사이트맵에 들어감", f"/{A}/<" in t and f"/{B}/" not in t and "/blog" not in t, t[:200])
s, t, h, _ = req(f"/{A}/")
check("확인 뒤 noindex 풀림(실주소)", 'content="noindex' not in t or LOCAL or "pages.dev" in BASE)
# 소속 바꾸기 — 회사를 옮겨도 주소·글은 그대로, 검색 공개만 다시 확인. 소속은 어느 때도 홈페이지에 안 나간다
s, t, *_ = req(f"/{A}/api/me", {"agency": "가나대리점 제천지점"}, cookie=CA)
check("소속 바꾸기 저장·다시 확인 표시", s == 200 and json.loads(t).get("reverify") is True, t[:120])
s, t, *_ = req(f"/{A}/")
check("바꾼 소속도 홈페이지엔 안 나가고·검색은 멈춤", "가나대리점" not in t and 'content="noindex' in t)
s, t, *_ = req("/sitemap.xml")
check("소속을 바꾸면 사이트맵에서 빠짐(확인 대기)", f"/{A}/" not in t, t[:200])
s, t, *_ = req(f"/{A}/api/me", {"agency": "가나대리점 제천지점", "tagline": "바뀐 한 줄 소개입니다 제천"}, cookie=CA)
check("소속이 그대로면 다시 확인 없음", s == 200 and json.loads(t).get("reverify") is False, t[:120])
req("/api/sa/act", {"id": A, "act": "verify"}, cookie=SA)   # 아래 검사를 위해 다시 공개

# 엑셀 일괄
rows = [{"id": C, "name": "박지점", "region": "서울", "phone": "010-2222-3333", "email": f"{C}@example.com",
         "kakao": "https://pf.kakao.com/_abc", "tagline": "서울에서 법인의 정관과 규정을 정리합니다", "years": "7", "agency": "다라대리점",
         "agency_reg": "제2021-1호", "reg": "20210000010001"},
        {"id": "Bad ID", "name": "x"}]
s, t, *_ = req("/api/sa/import", {"rows": rows, "dry": True}, cookie=SA)
R = json.loads(t)["results"]
check("일괄 검사: 1 통과 1 거절", [r["ok"] for r in R] == [True, False], t)
s, t, *_ = req("/api/sa/import", {"rows": rows[:1]}, cookie=SA)
temp = json.loads(t)["results"][0].get("temp")
check("일괄 만들기·임시 비밀번호", bool(temp), t)
s, t, *_ = req(f"/{C}/")
check("동의 전엔 홈페이지 닫힘", "점검" in t, t[:100])
s, t, h, ck = req(f"/{C}/api/login", {"password": temp})
CC = "; ".join(ck)
s, t, *_ = req(f"/{C}/api/me", cookie=CC)
check("첫 로그인 → 동의 대기", json.loads(t).get("state") == "need_consent", t[:100])
s, t, *_ = req(f"/{C}/api/consent", {"c1": True, "c2": True, "c3": False}, cookie=CC)
check("동의 두 가지만으로는 안 됨(서약 다섯 가지)", s == 400, s)
s, t, *_ = req(f"/{C}/api/consent", {"c1": True, "c2": True, "c4": True, "c5": True, "c6": True, "c3": False}, cookie=CC)
s, t, *_ = req(f"/{C}/")
check("본인 동의 뒤 열림", s == 200 and "박지점" in t and "서울에서 7년" in t, t[:100])
for _ in range(5):
    req(f"/{C}/api/me", {"new_password": "guess-pass-1", "password": "wrong-guess"}, cookie=CC)
s, *_ = req(f"/{C}/api/me", {"new_password": "guess-pass-1", "password": temp}, cookie=CC)
check("지금 비밀번호 5번 틀리면 잠김(맞혀도)", s == 429, s)

# 소식
s, t, *_ = req("/api/sa/notice", {"kind": "영업 팁", "body": "연말 결산 준비 문의가 많습니다.", "link": "corp/fund/", "link_label": "정책자금 점검", "target": "지역:제천", "days": 3}, cookie=SA)
check("소식 보내기", s == 200, t)
s, t, *_ = req(f"/{A}/api/notice", cookie=CA)
n = json.loads(t).get("notice")
check("제천 A 에게 소식", n and n["body"].startswith("연말"), t)
s, t, *_ = req(f"/{C}/api/notice", cookie=CC)
nc = json.loads(t).get("notice")
check("서울 C 에게는 안 감", not nc or nc["id"] != n["id"], t)
s, t, *_ = req(f"/{A}/api/notice-read", {"id": n["id"]}, cookie=CA)
s, t, *_ = req("/api/sa/list", cookie=SA)
check("읽음 1", any(x["id"] == n["id"] and x["reads"] == 1 for x in json.loads(t)["notices"]), t[-200:])
# 광고 칸 — 소식과 같은 표, 종류만 「광고」. 소식 자리를 차지하지 않고 따로 내려간다
s, t, *_ = req("/api/sa/notice", {"kind": "광고", "body": "연말 결산 준비 문의가 많습니다. (광고 시험)", "link": "https://geulhaejum.kr/", "link_label": "글해줌 보기", "target": "*", "days": 365}, cookie=SA)
check("광고 올리기", s == 200, t)
d = json.loads(req(f"/{A}/api/notice", cookie=CA)[1])
ad = d.get("ad") or {}
check("광고는 광고 칸으로, 소식은 그대로", ad.get("kind") == "광고" and (d.get("notice") or {}).get("id") == n["id"], d)
check("서울 C 에게도 광고(전체 대상)", (json.loads(req(f"/{C}/api/notice", cookie=CC)[1]).get("ad") or {}).get("id") == ad.get("id"), ad)
row = next((x for x in json.loads(req("/api/sa/list", cookie=SA)[1])["notices"] if x["id"] == ad.get("id")), {})
check("광고 기간 365일(소식은 60일까지)", row.get("ends_at", "")[:10] >= f"{int(row.get('starts_at', '9999')[:4]) + 1}{row.get('starts_at', '')[4:8]}", row)   # 끝 날짜가 이듬해 같은 달 뒤
req("/api/sa/notice-del", {"id": ad.get("id")}, cookie=SA)
check("광고 내리면 칸이 빔", json.loads(req(f"/{A}/api/notice", cookie=CA)[1]).get("ad") is None)

# 글해줌 글 받기 (토큰·저장소 없이, 사람별 연결 코드로)
BODY = "## 가지급금은 왜 쌓이나요\n\n" + "대표가 회사 돈을 쓴 흔적이 정리되지 않으면 가지급금으로 남습니다. 해마다 인정이자가 붙습니다. " * 4 + \
    "\n\n- 인정이자\n- 대손 처리 제한\n\n자세한 것은 [여기](https://example.com/a)와 [나쁜 링크](javascript:alert(1))와 [가]나](javascript:alert(2))를 보세요.\n\n<script>alert(1)</script> $1 $& 표시\n\n#법인 #가지급금"
POST = {"id": A, "title": '가지급금 "한 번에" 살펴보는 순서 $1', "content": BODY, "summary": "", "keywords": ["가지급금", "인정이자"]}
s, t, *_ = req(f"/{A}/api/post-code")
check("연결 코드는 로그인해야 보임", s == 401, s)
s, t, *_ = req(f"/{A}/api/post-code", cookie=CA)
CODE = json.loads(t)["code"]
check("연결 코드 = 아이디.서명", CODE.startswith(A + ".") and len(CODE) == len(A) + 41, CODE[:len(A) + 1])
KEY = "Bearer " + CODE
s, t, *_ = req("/api/posts", POST)
check("코드 없이 글 못 넣음", s == 401, s)
s, t, *_ = req("/api/posts", POST, auth="Bearer " + A + "." + "x" * 40)
check("아이디만 알고 서명을 지어내면 못 넣음", s == 401, s)
s, t, *_ = req("/api/posts", {**POST, "id": B}, auth=KEY)
check("내 코드로 남의 아이디에 글 못 넣음", s == 403, s)
s, t, *_ = req("/api/posts/check", auth=KEY)
check("연결 테스트(글 안 올림)", s == 200 and json.loads(t) == {"ok": True, "id": A, "name": "최수진", "open": True}, t)
s, t, *_ = req("/api/posts/check", auth="Bearer " + B + CODE[len(A):])
check("A 의 서명을 B 아이디에 붙이면 거절", s == 401, s)
s, t, *_ = req("/api/posts", {**POST, "content": "짧은 글"}, auth=KEY)
check("100자 안 되는 글 거절", s == 400, s)
s, t, *_ = req("/api/posts", POST, auth=KEY)
P1 = json.loads(t)
check("글 받기", s == 200 and P1.get("ok") and P1.get("slug", "").endswith("-1"), t)
s, t, *_ = req("/api/posts", POST, auth=KEY)
check("같은 제목 다시 보내면 새로 안 넣음", s == 200 and json.loads(t).get("dup") and json.loads(t)["slug"] == P1["slug"], t)
s, t, *_ = req("/api/posts", {**POST, "title": "임원 퇴직금을 준비하는 길", "content": "퇴직금 재원은 보험으로 준비하는 길이 있습니다. " + BODY}, auth=KEY)
P2 = json.loads(t)
check("★ 보험 이야기가 든 글은 보류(422) — 홈페이지에 안 나감", s == 422 and P2.get("held") and "보험 이야기" in P2.get("error", ""), t)
s, t, *_ = req("/api/posts", {**POST, "title": "둘째 글 제목입니다"}, auth=KEY)
P3 = json.loads(t)
check("둘째 글은 순번 3(보류 글 다음)", s == 200 and P3.get("slug", "").endswith("-3"), t)
s, t, h, _ = req(f"/{A}/posts/{P1['slug']}")
check("글 화면 열림·제목·본문", s == 200 and "가지급금 ”한 번에” 살펴보는 순서 $1" in t and "<h2>가지급금은 왜 쌓이나요</h2>" in t and "<li>인정이자</li>" in t and "⟦" not in t, s)
check("글 속 태그·위험한 링크·해시태그 걸러짐", "<script>alert(1)" not in t and "javascript:alert(1)" not in t and "#법인" not in t and 'href="https://example.com/a"' in t)
check("★ 괄호를 비튼 링크(「[가]나](javascript:…)」)도 링크가 안 됨", 'href="javascript:' not in t and "<a href=\"j" not in t, t[t.find("alert(2)") - 80:t.find("alert(2)") + 12])
check("글 속 $1·$& 가 그대로", "$1 $&amp; 표시" in t or "$1 $& 표시" in t, t[t.find("표시") - 30:t.find("표시") + 5])
check("글 화면 구조화 데이터가 JSON", all(json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)))
check("글 화면에 「함께 읽으면 좋은 글」", f'{P3["slug"]}.html' in t and "둘째 글 제목입니다" in t)
check("글 화면에도 보험·설계사·소속이라는 말 없음", not INS.search(shown(t)), INS.search(shown(t)))
s, t, *_ = req(f"/{A}/posts/{P1['slug']}.html")
check(".html 붙은 글 주소도 열림", s == 200 and "가지급금" in t, s)
s, *_ = req(f"/{A}/posts/{P2['slug']}")
check("보류 글 주소는 없음", s == 404, s)
s, *_ = req(f"/{A}/post-tpl")
check("글 화면 틀 직접 못 엶", s == 404, s)
s, t, *_ = req(f"/{A}/")
check("첫 화면에 글 2편·보류 글 없음", t.count('class="post-row reveal"') == 2 and "임원 퇴직금을 준비하는 길" not in t and "⟦" not in t)
s, t, *_ = req(f"/{B}/")
check("글 없는 사람 첫 화면은 글 줄 없이", s == 200 and "post-row" not in t and "⟦" not in t, s)
s, t, *_ = req("/sitemap.xml")
check("사이트맵에 글 주소(보류 글 제외)", f"/{A}/posts/{P1['slug']}<" in t and f"/{A}/posts/{P2['slug']}<" not in t, t[:300])
s, t, *_ = req(f"/{A}/api/posts", cookie=CA)
mine = {p["slug"]: p["status"] for p in json.loads(t)["posts"]}
check("본인 관리 화면 글 목록(보류 포함 3편)", mine == {P1["slug"]: "published", P2["slug"]: "held", P3["slug"]: "published"}, t[:200])
s, t, *_ = req(f"/{A}/api/post-act", {"slug": P2["slug"], "act": "show"}, cookie=CA)
check("보류 글은 본인이 못 올림", s == 404, s)
s, t, *_ = req(f"/{B}/api/post-act", {"slug": P1["slug"], "act": "hide"}, cookie="")
check("남의 글은 로그인 없이 못 내림", s == 401, s)
s, t, *_ = req(f"/{A}/api/post-act", {"slug": P1["slug"], "act": "hide"}, cookie=CA)
s, *_ = req(f"/{A}/posts/{P1['slug']}")
check("내린 글은 없는 주소", s == 404, s)
s, t, *_ = req(f"/{A}/api/post-act", {"slug": P1["slug"], "act": "show"}, cookie=CA)
s, *_ = req(f"/{A}/posts/{P1['slug']}")
check("다시 올리면 열림", s == 200, s)
s, t, *_ = req(f"/{A}/api/post-code", {}, cookie=CA)
NEW = json.loads(t)["code"]
check("코드 새로 만들기", s == 200 and NEW != CODE and NEW.startswith(A + "."), t[:40])
s, *_ = req("/api/posts/check", auth=KEY)
check("새로 만들면 옛 코드는 못 씀", s == 401, s)
s, t, *_ = req("/api/posts", {**POST, "title": "새 코드로 보내는 셋째 글"}, auth="Bearer " + NEW)
check("새 코드로 글 받기", s == 200 and json.loads(t).get("ok"), t)

# 정지·연장
s, t, h, ck = req(f"/{B}/api/login", {"password": "pass-word-1"})
CB = "; ".join(ck)
s, *_ = req(f"/{B}/photo.jpg")
check("사진 열림", s == 200, s)
s, t, *_ = req("/api/sa/act", {"id": B, "act": "suspend"}, cookie=SA)
s, t, *_ = req(f"/{B}/")
check("정지하면 닫힘", "점검" in t)
s, *_ = req(f"/{B}/photo.jpg")
check("정지하면 사진도 안 나감", s == 404, s)
s, t, *_ = req(f"/{B}/api/me", {"tagline": "정지 중에 고쳐 보는 소개입니다"}, cookie=CB)
check("정지 중엔 본인도 못 고침", s == 403, s)
s, t, *_ = req("/api/sa/act", {"id": B, "act": "restore"}, cookie=SA)
s, t, *_ = req(f"/{B}/")
check("복구하면 열림", "김민호" in t)
before = next(p for p in L["planners"] if p["id"] == A)["expires_at"]
s, t, *_ = req("/api/sa/act", {"id": A, "act": "extend"}, cookie=SA)
s, t, *_ = req("/api/sa/list", cookie=SA)
after = next(p for p in json.loads(t)["planners"] if p["id"] == A)["expires_at"]
when = lambda x: datetime.datetime.fromisoformat(x.replace("Z", "+00:00"))
check("★ 승인하면 첫 달(30일)만 열림 — 12/28 유료", 28 <= (when(before) - datetime.datetime.now(datetime.timezone.utc)).days <= 30, before)
check("★ 요금 확인 「+1달」 = 30일 연장", (when(after) - when(before)).days == 30, (before, after))
for path in ("/", "/apply", "/terms"):   # 12/28 요금: 제작 10만 원 · 첫 달 월 요금 없음 · 월 2만 원 / 월 99,000원
    s, t, *_ = req(path)
    check(f"★ {path} 새 요금이 있고 옛 무료 문구가 없음", "10만 원" in t and "99,000원" in t and not re.search(r"제작비 무료|무료 기간|유료 전환|받지 않는 조건", t), s)
if LOCAL:   # ★ 미납 = 기간이 지나면 닫히고(지우지 않음), 요금을 확인해 「+1달」 하면 다시 열린다 — 로컬 명단에서만 끝 날짜를 과거로 돌려 본다
    import subprocess
    subprocess.run(f"npx wrangler d1 execute sotongcorp --local --command \"UPDATE planners SET expires_at='2020-01-01T00:00:00.000Z' WHERE id='{A}'\"",
                   shell=True, cwd=pathlib.Path(__file__).parent, capture_output=True)
    s, t, *_ = req(f"/{A}/")
    check("★ 기간이 지나면 홈페이지가 닫힘(점검 안내만)", "페이지를 점검하고 있습니다" in t and 'class="maker"' not in t, t[:120])
    s, t, h, _ = req(f"/{A}/tools/", cookie=CA)
    check("★ 기간이 지나면 업무 도구도 닫힘(관리 화면으로)", s == 302 and (h.get("Location") or "").endswith("/admin"), (s, h.get("Location")))
    s, t, *_ = req(f"/{A}/api/me", cookie=CA)
    check("★ 본인 화면 상태 = 기간 끝", json.loads(t).get("state") == "expired", t[:120])
    req("/api/sa/act", {"id": A, "act": "extend"}, cookie=SA)
    s, t, *_ = req(f"/{A}/")
    check("★ 요금 확인 「+1달」 하면 그대로 다시 열림", "페이지를 점검하고 있습니다" not in t and 'class="maker"' in t, t[:120])
if LOCAL:   # 로컬에서만 — 틀린 비밀번호 30개를 한꺼번에(실주소에서 하면 다음 검사가 30분 막힌다). 다음 로컬 검사 전에 fails 를 비울 것
    import threading
    got = []
    ts = [threading.Thread(target=lambda: got.append(req(f"/{B}/api/login", {"password": "wrong-guess-x"})[0])) for _ in range(30)]
    [x.start() for x in ts]
    [x.join() for x in ts]
    check("★ 한꺼번에 보내도 5번까지만 확인받음(먼저 세고 확인)", got.count(401) <= 5 and got.count(401) + got.count(429) == 30, got)
    s, *_ = req(f"/{B}/api/login", {"password": "pass-word-1"})
    check("그 뒤엔 맞는 비밀번호도 잠김", s == 429, s)
    # 넘친 요청 25개가 넓은 겹(접속 위치 20번·아이디 전체 50번)까지 세면, 한 곳에서 퍼붓기만 해도 남의 로그인이 막힌다
    s, *_ = req(f"/{A}/api/login", {"password": "new-pass-22"})
    check("★ 한 아이디에 퍼부어도 같은 곳의 다른 아이디 로그인은 안 막힘(넘친 요청은 넓은 겹에 안 셈)", s == 200, s)
for i in (A, B, C):
    req("/api/sa/act", {"id": i, "act": "delete"}, cookie=SA)
req("/api/sa/notice-del", {"id": n["id"]}, cookie=SA)   # 시험 소식이 실제 제천 신청자에게 가지 않게
s, *_ = req(f"/{A}/")
check("삭제하면 없는 주소", s == 404, s)
# 지운 아이디를 다른 사람이 다시 쓰는 경우 — 옛 사람의 글해줌 연결 코드가 새 사람 홈페이지에 통하면 안 된다(신청 횟수를 안 쓰게 일괄 등록으로 만든다)
s, t, *_ = req("/api/sa/import", {"rows": [{**rows[0], "id": A, "email": f"{A}@example.com"}]}, cookie=SA)
check("같은 아이디로 다시 만들기", s == 200 and json.loads(t)["results"][0].get("ok"), t[:160])
# 처음 코드(CODE)를 꼭 같이 본다 — 지우면 회차가 0 으로 돌아가 다시 통하는 쪽은 「처음 코드」다. 새로 만든 코드(NEW)만 보면 고치기 전 코드도 통과한다(12/27 소통FP 세션이 짚음)
got = [req("/api/posts/check", auth="Bearer " + c)[0] for c in (CODE, NEW)]
check("★ 지운 사람의 연결 코드(처음 것·새로 만든 것)는 새 사람에게 안 통함", got == [401, 401], got)
req("/api/sa/act", {"id": A, "act": "delete"}, cookie=SA)

print(f"\n{'통과' if not fails else '실패 ' + str(len(fails)) + '건: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
