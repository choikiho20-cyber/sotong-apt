# -*- coding: utf-8 -*-
"""sotongfp 자체검사 — 로컬 시험 서버(wrangler pages dev)에 가짜 설계사로 처음부터 끝까지.
  1) cd engine/fp && npx wrangler pages dev --port 8796 --binding SA_PASSWORD=local-test-1234 --binding SIGN_KEY=local-sign-key-only-for-dev
  2) python -X utf8 engine/fp/test_fp.py [http://127.0.0.1:8796]
로컬 D1 에서만 돈다(실서버 명단을 건드리지 않음). 매번 시험용 아이디를 새로 지어 겹치지 않게 한다.
로컬은 돌릴 때마다 먼저 잠금 기록을 비운다(끝의 「한꺼번에 12개」 검사가 접속 위치 겹을 채운다) → npx wrangler d1 execute sotongfp --local --command "DELETE FROM fails"
실서버도 같다: 30분 안에 세 번 돌리면 일부러 틀린 비밀번호가 20번(plip 겹)이 돼 뒤쪽 로그인이 429 → 엉뚱한 항목이 401 로 실패한다(12/23).
명단에 실제 설계사가 없을 때만 --remote 로 fails 를 비우고, 있으면 30분 기다릴 것. """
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

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8796").rstrip("/")
SA_PW = "local-test-1234" if "127.0.0.1" in BASE or "localhost" in BASE else \
    (pathlib.Path.home() / ".sotong" / "sotongfp_admin.txt").read_text().strip()   # 실서버 — 화면에 안 찍는다
tag = "".join(random.choices(string.ascii_lowercase, k=4))
A, B, C = f"ta{tag}", f"tb{tag}", f"tc{tag}"
fails = []


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(NoRedirect)


def req(path, body=None, cookie="", method=None, auth="", key=""):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data else "GET"),
                               headers={"Content-Type": "application/json", "Cookie": cookie, "Authorization": auth, "x-gemini-key": key.encode("utf-8").decode("latin-1"),
                                        "User-Agent": "Mozilla/5.0 (sotongfp test)"})   # 기본 Python-urllib 은 Cloudflare 가 403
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
         "kakao": "https://open.kakao.com/o/abcDEF12", "tagline": "제천에서 보험금 청구부터 보장 정리까지 돕습니다",
         "intro": "편하게 물어보세요.", "agency": "가나보험대리점", "agency_reg": "제2020-01234호", "reg": "20201234567890",
         "review": "", "review_valid": "", "password": "pass-word-1", "c1": True, "c2": True, "c3": True,
         "c4": True, "c5": True, "c6": True}
    d.update(kw)
    d.setdefault("sign", d["name"])   # 서명 = 이름 그대로
    return d


print(f"시험 서버 {BASE}  아이디 {A} {B} {C}")
s, t, h, _ = req("/")
check("첫 화면 열림", s == 200 and "검색되는 설계사" in t, s)
check("첫 화면 보안 머리글", "default-src 'self'" in (h.get("Content-Security-Policy") or ""))
check("첫 화면 canonical 자기 주소", t.count('rel="canonical"') == 1 and '<link rel="canonical" href="https://sotongfp.com/">' in t)
s, t, *_ = req("/apply")
check("신청 화면 canonical 자기 주소", t.count('rel="canonical"') == 1 and '<link rel="canonical" href="https://sotongfp.com/apply">' in t, s)
s, t, *_ = req(f"/api/check-id?id={A}")
check("빈 아이디 확인", json.loads(t)["ok"] is True, t)
s, t, *_ = req("/api/check-id?id=apply")
check("예약어 아이디 막힘", json.loads(t)["ok"] is False, t)
s, t, *_ = req("/api/check-id?id=terms")
check("약관 화면 이름도 예약어", json.loads(t)["ok"] is False, t)

s, t, *_ = req("/api/apply", person(A))
check("신청 A", s == 200 and json.loads(t).get("ok"), t)
s, t, *_ = req("/api/apply", person(A))
check("같은 아이디 다시 신청 막힘", s == 409, s)
s, t, *_ = req("/api/apply", person(B, tagline='<script>alert(1)</script>'))
check("꺾쇠 넣은 소개 막힘", s == 400 and "꺾쇠" in t, t)
s, t, *_ = req("/api/apply", person(B, c2=False))
check("필수 동의 없으면 막힘", s == 400, s)
s, t, *_ = req("/api/apply", person(B, c4=False))
check("광고 게재 서약 없으면 막힘", s == 400 and "서약" in t, t)
s, t, *_ = req("/api/apply", person(B, sign="다른사람"))
check("서명이 이름과 다르면 막힘", s == 400 and "서명" in t, t)
s, t, *_ = req("/api/apply", person(B, reg=""))
check("고유번호 비면 막힘", s == 400 and "고유번호" in t, t)
s, t, *_ = req("/api/apply", person(B, reg="제2020-가나"))
check("고유번호는 숫자만", s == 400 and "고유번호" in t, t)
s, t, *_ = req("/api/apply", person(B, reg="2020123456789"))
check("고유번호 13자리는 막힘", s == 400 and "14자리" in t, t)
s, t, *_ = req("/api/apply", person(B, reg="202012345678901"))
check("고유번호 15자리는 막힘", s == 400 and "14자리" in t, t)
s, t, *_ = req("/api/apply", person(B, name="김민호", phone="01099998888", photo="data:image/jpeg;base64,/9j/4AAQ"))
check("신청 B", s == 200, t)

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
s, t, h, ck = req("/api/sa/login", {"password": SA_PW})
SA0 = "; ".join(ck)


def cleanup():
    """중간에 죽어도 가짜 설계사(글·코드 회차 포함)와 시험 소식을 치운다 — 12/25 실서버에 가짜 3명과 소식 1건이 남았었다."""
    for i in (A, B, C):
        req("/api/sa/act", {"id": i, "act": "delete"}, cookie=SA0)
    for x in json.loads(req("/api/sa/list", cookie=SA0)[1]).get("notices", []):
        if x["body"].startswith("연말 청구 문의가 많습니다."):
            req("/api/sa/notice-del", {"id": x["id"]}, cookie=SA0)


atexit.register(cleanup)
s, t, *_ = req("/api/sa/list", cookie=SA0)
check("명단에 승인 대기로 보임", {p["id"]: p["state"] for p in json.loads(t)["planners"]}.get(A) == "pending", t[:120])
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
check("A 홈페이지 열림·이름 채움", s == 200 and "최수진" in t and "⟦" not in t, s)
check("A 연락처·등록번호 채움", "010-1234-5678" in t and "20201234567890" in t and "가나보험대리점" in t)
check("바닥에 소통FP 안내 띠(제작 무료 조건)", "<b>소통FP</b>" in t and "나도 만들기" in t)
check("10명 안 되면 사용자 수는 안 보임", "명 사용 중" not in t or "pages.dev" not in BASE and "127.0.0.1" not in BASE)
check("검색 확인 전엔 noindex", 'content="noindex' in t and "noindex" in (h.get("X-Robots-Tag") or ""))
check("홈페이지 CSP 지문 머리글", "sha256-" in (h.get("Content-Security-Policy") or ""))
s, t, h, _ = req(f"/{A}/blog.html")
check(".html 주소도 /아이디/ 안에서", (s == 200 and "최수진" in t) or (s in (301, 308) and (h.get("Location") or "").startswith(f"/{A}/blog")),
      (s, h.get("Location")))   # 로컬은 그대로 200, 실서버 Pages 는 308 로 .html 을 뗀다
s, t, *_ = req(f"/{A}/blog")
check("블로그 열림", s == 200 and "최수진" in t, s)
s, t, *_ = req(f"/{A}/contact.vcf")
check("연락처 파일 채움", "FN:보험설계사 최수진" in t, t[:80])
s, *_ = req("/t/index.html")
check("빈칸 틀 직접 못 엶", s == 404, s)
s, *_ = req("/my")
check("관리 화면 원본 직접 못 엶", s == 404, s)

s, t, h, _ = req(f"/{A}/tools/")
check("로그인 전 도구 → 관리 화면으로", s == 302 and "admin?next=tools" in (h.get("Location") or ""), (s, h.get("Location")))
# 12/27 보안 검토: 문 검사는 주소 글자를 그대로 보는데 파일 내주는 쪽은 %74 를 t 로 풀고 겹친 / 를 합쳐, 아래 주소로 로그인 없이 도구 화면이 내려왔다(실서버 재현)
for sneak in (f"/{A}/%74ools/", f"/{A}/%74ools/index.html", f"/{A}/tools%2Findex.html", f"/{A}//tools/", "/%74/index.html", f"/{A}/post%2Dtpl"):
    s, t, *_ = req(sneak)
    check(f"★ 돌려 적은 주소로 문을 못 비켜 감: {sneak.replace(A, '<id>')}", s == 404 and len(t) < 3000, (s, len(t)))
s, t, *_ = req(f"/{A}/api/login", {"password": "wrong-pass"})
check("틀린 비밀번호 막힘", s == 401, s)
s, t, h, ck = req(f"/{A}/api/login", {"password": "pass-word-1"})
check("A 로그인", s == 200 and ck, t)
CA = "; ".join(ck)
s, t, *_ = req(f"/{A}/tools/", cookie=CA)
check("A 도구 열림·소식 카드 붙음", s == 200 and "fp-notice.js" in t and "⟦" not in t, s)
s, t, *_ = req("/api/news")   # 아침 소식 — 감시기 파일을 못 받아도 빈 목록으로 200(도구 화면이 깨지지 않게)
news = json.loads(t).get("notices") if s == 200 else None
check("아침 소식 창구", isinstance(news, list) and all(str(n.get("link", "")).startswith("https://www.law.go.kr/") and n.get("title") for n in news), (s, t[:120]))
s, t, *_ = req("/fp-notice.js")
check("소식 띠 스크립트", s == 200 and "/api/news" in t and "법제처에서 원문 보기" in t, s)
s, t, *_ = req(f"/{A}/tools/common/store.js", cookie=CA)
check("도구 저장소 이름에 아이디", f'"boheom-tools-{A}"' in t and '"boheom-tools"' not in t)
s, t, *_ = req(f"/{A}/tools/claim/", cookie=CA)
check("도구 속 맨앞 주소가 /아이디/ 아래로", s == 200 and '"/assets/' not in t and f'"/{A}/assets/pwa.js' in t, s)
s, t, *_ = req(f"/{B}/tools/", cookie=CA)
check("A 쿠키로 B 도구 못 엶", s == 302, s)
s, t, *_ = req(f"/{A}/tools/api/extract", {"x": 1}, cookie=CA)
check("AI 창구: 내 구글 키 없으면 401 안내", s == 401 and "구글 AI 키" in t, (s, t[:80]))
s, t, *_ = req(f"/{A}/tools/api/extract", {"x": 1})
check("AI 창구: 로그인 없이는 못 씀", s == 302, s)
s, t, *_ = req(f"/{A}/tools/api/keycheck", cookie=CA, key="이건키가아님")
check("AI 창구: 키 모양이 아니면 거절(창구 코드까지 닿음)", s == 400 and "키 모양" in t, (s, t[:80]))
s, t, *_ = req(f"/{A}/tools/api/drawer", cookie=CA, key="AIza" + "x" * 35)
check("AI 창구: 상품 서랍은 준비 중", s == 501, s)
s, t, *_ = req(f"/{A}/tools/api/constructor", cookie=CA, key="AIza" + "x" * 35)
check("AI 창구: 없는 이름은 501", s == 501, s)
s, t, *_ = req(f"/{A}/api/me", cookie=CA)
me = json.loads(t)
check("내 정보·상태 open", me.get("state") == "open" and "pw" not in me, t[:120])
s, t, *_ = req(f"/{A}/api/me", {"tagline": "바뀐 한 줄 소개입니다 제천"}, cookie=CA)
s, t, *_ = req(f"/{A}/")
check("고친 한 줄 소개가 바로 반영", "바뀐 한 줄 소개입니다 제천" in t)
s, t, *_ = req(f"/{A}/api/me", {"tagline": 'x" onload="alert(1)'}, cookie=CA)
check("본인 수정도 따옴표 막힘", s == 400, s)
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
check("확인하면 사이트맵에 들어감", f"/{A}/" in t and f"/{B}/" not in t, t[:200])
s, t, h, _ = req(f"/{A}/")
check("확인 뒤 noindex 풀림(실주소)", 'content="noindex' not in t or "pages.dev" in BASE)
# 12/26 소속 바꾸기 — 회사를 옮겨도 주소·글은 그대로, 검색 공개만 다시 확인
s, t, *_ = req(f"/{A}/api/me", {"agency": "가나보험대리점 제천지점"}, cookie=CA)
check("소속 바꾸기 저장·다시 확인 표시", s == 200 and json.loads(t).get("reverify") is True, t[:120])
s, t, *_ = req(f"/{A}/")
check("바꾼 소속이 홈페이지에 바로·검색은 멈춤", "가나보험대리점 제천지점" in t and 'content="noindex' in t)
s, t, *_ = req("/sitemap.xml")
check("소속을 바꾸면 사이트맵에서 빠짐(확인 대기)", f"/{A}/" not in t, t[:200])
s, t, *_ = req(f"/{A}/api/me", {"agency": "가나보험대리점 제천지점", "tagline": "바뀐 한 줄 소개입니다 제천"}, cookie=CA)
check("소속이 그대로면 다시 확인 없음", s == 200 and json.loads(t).get("reverify") is False, t[:120])
req("/api/sa/act", {"id": A, "act": "verify"}, cookie=SA)   # 아래 검사를 위해 다시 공개

# 엑셀 일괄
rows = [{"id": C, "name": "박지점", "region": "서울", "phone": "010-2222-3333", "email": f"{C}@example.com",
         "kakao": "https://pf.kakao.com/_abc", "tagline": "서울 보험 상담을 돕는 설계사", "agency": "다라대리점",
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
check("옛 동의 두 가지만으로는 안 됨(서약 다섯 가지)", s == 400, s)
s, t, *_ = req(f"/{C}/api/consent", {"c1": True, "c2": True, "c4": True, "c5": True, "c6": True, "c3": False}, cookie=CC)
s, t, *_ = req(f"/{C}/")
check("본인 동의 뒤 열림", s == 200 and "박지점" in t, t[:100])
for _ in range(5):
    req(f"/{C}/api/me", {"new_password": "guess-pass-1", "password": "wrong-guess"}, cookie=CC)
s, *_ = req(f"/{C}/api/me", {"new_password": "guess-pass-1", "password": temp}, cookie=CC)
check("지금 비밀번호 5번 틀리면 잠김(맞혀도)", s == 429, s)

# 소식
s, t, *_ = req("/api/sa/notice", {"kind": "영업 팁", "body": "연말 청구 문의가 많습니다.", "link": "hidden/", "link_label": "숨은 보험금", "target": "지역:제천", "days": 3}, cookie=SA)
check("소식 보내기", s == 200, t)
s, t, *_ = req(f"/{A}/api/notice", cookie=CA)
n = json.loads(t).get("notice")
check("제천 설계사 A 에게 소식", n and n["body"].startswith("연말"), t)
s, t, *_ = req(f"/{C}/api/notice", cookie=CC)
nc = json.loads(t).get("notice")
check("서울 설계사 C 에게는 안 감", not nc or nc["id"] != n["id"], t)
s, t, *_ = req(f"/{A}/api/notice-read", {"id": n["id"]}, cookie=CA)
s, t, *_ = req("/api/sa/list", cookie=SA)
check("읽음 1", any(x["id"] == n["id"] and x["reads"] == 1 for x in json.loads(t)["notices"]), t[-200:])
# 광고 칸 — 소식과 같은 표, 종류만 「광고」. 소식 자리를 차지하지 않고 따로 내려간다
s, t, *_ = req("/api/sa/notice", {"kind": "광고", "body": "연말 청구 문의가 많습니다. (광고 시험)", "link": "https://geulhaejum.kr/", "link_label": "글해줌 보기", "target": "*", "days": 365}, cookie=SA)
check("광고 올리기", s == 200, t)
d = json.loads(req(f"/{A}/api/notice", cookie=CA)[1])
ad = d.get("ad") or {}
check("광고는 광고 칸으로, 소식은 그대로", ad.get("kind") == "광고" and (d.get("notice") or {}).get("id") == n["id"], d)
check("서울 설계사 C 에게도 광고(전체 대상)", (json.loads(req(f"/{C}/api/notice", cookie=CC)[1]).get("ad") or {}).get("id") == ad.get("id"), ad)
row = next((x for x in json.loads(req("/api/sa/list", cookie=SA)[1])["notices"] if x["id"] == ad.get("id")), {})
check("광고 기간 365일(소식은 60일까지)", row.get("ends_at", "")[:10] >= f"{int(row.get('starts_at', '9999')[:4]) + 1}{row.get('starts_at', '')[4:8]}", row)   # 끝 날짜가 이듬해 같은 달 뒤
req("/api/sa/notice-del", {"id": ad.get("id")}, cookie=SA)
check("광고 내리면 칸이 빔", json.loads(req(f"/{A}/api/notice", cookie=CA)[1]).get("ad") is None)

# 글해줌 글 받기 (토큰·저장소 없이, 설계사별 연결 코드로)
BODY = "## 청구 서류는 무엇이 필요한가요\n\n" + "보험금 청구에 필요한 서류를 차례대로 정리했습니다. 진단서와 영수증을 먼저 챙기시면 됩니다. " * 4 + \
    "\n\n- 진단서\n- 진료비 영수증\n\n자세한 것은 [여기](https://example.com/a)와 [나쁜 링크](javascript:alert(1))와 [가]나](javascript:alert(2))를 보세요.\n\n<script>alert(1)</script> $1 $& 표시\n\n#보험 #청구"
POST = {"id": A, "title": '청구 서류 "한 번에" 챙기는 법 $1', "content": BODY, "summary": "", "keywords": ["보험금 청구", "서류"]}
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
s, t, *_ = req("/api/posts", {**POST, "title": "실손 전환 전에 볼 것", "content": "이 상품이 업계 최고입니다. " + BODY}, auth=KEY)
P2 = json.loads(t)
check("심의 금지 표현은 보류(422)", s == 422 and P2.get("held") and "최상급" in P2.get("error", ""), t)
s, t, *_ = req("/api/posts", {**POST, "title": "둘째 글 제목입니다"}, auth=KEY)
P3 = json.loads(t)
check("둘째 글은 순번 3(보류 글 다음)", s == 200 and P3.get("slug", "").endswith("-3"), t)
s, t, h, _ = req(f"/{A}/posts/{P1['slug']}")
check("글 화면 열림·제목·본문", s == 200 and "청구 서류 ”한 번에” 챙기는 법 $1" in t and "<h2>청구 서류는 무엇이 필요한가요</h2>" in t and "<li>진단서</li>" in t and "⟦" not in t, s)
check("글 속 태그·위험한 링크·해시태그 걸러짐", "<script>alert(1)" not in t and "javascript:alert(1)" not in t and "#보험" not in t and 'href="https://example.com/a"' in t)
check("★ 괄호를 비튼 링크(「[가]나](javascript:…)」)도 링크가 안 됨", 'href="javascript:' not in t and "<a href=\"j" not in t, t[t.find("alert(2)") - 80:t.find("alert(2)") + 12])
check("글 속 $1·$& 가 그대로", "$1 $&amp; 표시" in t or "$1 $& 표시" in t, t[t.find("표시") - 30:t.find("표시") + 5])
check("글 화면 구조화 데이터가 JSON", all(json.loads(x) for x in __import__("re").findall(r'<script type="application/ld\+json">(.*?)</script>', t, __import__("re").S)))
check("글 화면에 「함께 읽으면 좋은 글」", f'{P3["slug"]}.html' in t and "둘째 글 제목입니다" in t)
s, t, *_ = req(f"/{A}/posts/{P1['slug']}.html")
check(".html 붙은 글 주소도 열림", s == 200 and "청구 서류" in t, s)
s, *_ = req(f"/{A}/posts/{P2['slug']}")
check("보류 글 주소는 없음", s == 404, s)
s, *_ = req(f"/{A}/post-tpl")
check("글 화면 틀 직접 못 엶", s == 404, s)
s, t, *_ = req(f"/{A}/blog")
check("블로그 목록에 2편·보류 글 없음", s == 200 and "전체 2편" in t and t.count('class="post-row"') == 2 and "실손 전환 전에" not in t and "⟦" not in t, s)
check("블로그 구조화 데이터가 JSON", all(json.loads(x) for x in __import__("re").findall(r'<script type="application/ld\+json">(.*?)</script>', t, __import__("re").S)))
s, t, *_ = req(f"/{A}/")
check("첫 화면에 글 2편", t.count('class="post-row reveal"') == 2 and "⟦" not in t)
s, t, *_ = req(f"/{B}/blog")
check("글 없는 설계사 블로그는 0편", s == 200 and "전체 0편" in t and "post-row" not in t and "⟦" not in t, s)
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
check("★ 승인하면 30일만 열림 — 1/2 사용료", 28 <= (when(before) - datetime.datetime.now(datetime.timezone.utc)).days <= 30, before)
check("★ 사용료 확인 「+1달」 = 30일 연장", (when(after) - when(before)).days == 30, (before, after))
req("/api/sa/act", {"id": A, "act": "extend_year"}, cookie=SA)
s, t, *_ = req("/api/sa/plan", {"id": A, "plan": "y49", "memo": "1/2 연 결제 확인 · 제천지점"}, cookie=SA)
check("요금제·메모 적기", s == 200, t)
s, t, *_ = req("/api/sa/plan", {"id": A, "plan": "gold", "memo": ""}, cookie=SA)
check("없는 요금제는 막힘", s == 400, s)
s, t, *_ = req("/api/sa/plan", {"id": A, "plan": "m10", "memo": "<b>"}, cookie=SA)
check("메모에 꺾쇠는 막힘", s == 400, s)
s, t, *_ = req("/api/sa/plan", {"id": A, "plan": "m10", "memo": ""})
check("★ 요금제 적기는 운영자만", s == 401, s)
s, t, *_ = req("/api/sa/list", cookie=SA)
row = next(p for p in json.loads(t)["planners"] if p["id"] == A)
check("★ 연 결제 「+1년」 = 365일 연장", (when(row["expires_at"]) - when(after)).days == 365, row["expires_at"])
check("관리대장에 요금제·메모가 보임", row.get("plan") == "y49" and "제천지점" in row.get("memo", ""), row)
for path in ("/", "/apply", "/terms"):   # 1/2 요금: 제작 무료 · 사용료 월 1만 원 / 글해줌 포함 월 49,000원
    s, t, *_ = req(path)
    check(f"★ {path} 새 요금이 있고 옛 1년 무료 문구가 없음", "1만 원" in t.replace("10,000원", "1만 원") and "49,000원" in t and re.search(r"부가(가치)?세", t) and "첫 달" in t and not re.search(r"무료 기간|유료 전환|미접속|무료 이용", t), s)
if "127.0.0.1" in BASE or "localhost" in BASE:   # ★ 미납 = 기간이 지나면 닫히고(지우지 않음), 다시 늘리면 열린다 — 로컬 명단에서만 끝 날짜를 과거로 돌려 본다
    import subprocess
    subprocess.run(f"npx wrangler d1 execute sotongfp --local --command \"UPDATE planners SET expires_at='2020-01-01T00:00:00.000Z' WHERE id='{A}'\"",
                   shell=True, cwd=pathlib.Path(__file__).parent, capture_output=True)
    s, t, *_ = req(f"/{A}/")
    check("★ 기간이 지나면 홈페이지가 닫힘(점검 안내만)", "페이지를 점검하고 있습니다" in t, t[:120])
    req("/api/sa/act", {"id": A, "act": "extend"}, cookie=SA)
    s, t, *_ = req(f"/{A}/")
    check("★ 사용료 확인 「+1달」 하면 그대로 다시 열림", "페이지를 점검하고 있습니다" not in t and "최수진" in t, t[:120])
if "127.0.0.1" in BASE or "localhost" in BASE:   # 로컬에서만 — 틀린 비밀번호 12개를 한꺼번에(실서버에서 하면 접속 위치 겹이 차서 다음 검사가 30분 막힌다). 다음 로컬 검사 전에 fails 를 비울 것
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
s, t, *_ = req("/api/apply", person(f"td{tag}", email=f"{A}@Example.com"))   # 1/2 이메일 하나에 홈페이지 하나 — 대문자로 바꿔 적어도 같은 이메일
check("★ 이미 신청된 이메일로 다른 아이디 신청은 막힘", s == 409 and "이메일" in t, (s, t[:80]))
s, t, *_ = req("/api/sa/import", {"dry": True, "rows": [{**rows[0], "id": f"te{tag}", "email": f"{A}@example.com"}]}, cookie=SA)
if "127.0.0.1" in BASE or "localhost" in BASE:   # 로컬에서만 — 실주소에서 하면 이 PC 의 신청이 한 시간 막힌다
    got = [req("/api/apply", person(f"td{tag}", email=f"{A}@example.com"))[0] for _ in range(4)]
    check("★ 이메일이 있는지 묻기도 한 시간 5번까지(그 뒤엔 429)", 429 in got and got[-1] == 429, got)
check("★ 엑셀 일괄도 이미 있는 이메일은 막힘", not json.loads(t)["results"][0].get("ok"), t[:160])
for i in (A, B, C):
    req("/api/sa/act", {"id": i, "act": "delete"}, cookie=SA)
req("/api/sa/notice-del", {"id": n["id"]}, cookie=SA)   # 시험 소식이 실제 제천 설계사에게 가지 않게
s, *_ = req(f"/{A}/")
check("삭제하면 없는 주소", s == 404, s)
# 지운 아이디를 다른 사람이 다시 쓰는 경우 — 옛 사람의 글해줌 연결 코드(처음 것·새로 만든 것 둘 다)가 새 사람 홈페이지에 통하면 안 된다(신청 횟수를 안 쓰게 일괄 등록으로 만든다)
s, t, *_ = req("/api/sa/import", {"rows": [{**rows[0], "id": A, "email": f"{A}@example.com"}]}, cookie=SA)
check("같은 아이디로 다시 만들기", s == 200 and json.loads(t)["results"][0].get("ok"), t[:160])
got = [req("/api/posts/check", auth="Bearer " + c)[0] for c in (CODE, NEW)]
check("★ 지운 사람의 연결 코드는 새 사람에게 안 통함", got == [401, 401], got)
req("/api/sa/act", {"id": A, "act": "delete"}, cookie=SA)

print(f"\n{'통과' if not fails else '실패 ' + str(len(fails)) + '건: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
