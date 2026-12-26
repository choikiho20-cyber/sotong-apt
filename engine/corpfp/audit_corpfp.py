# -*- coding: utf-8 -*-
"""실제로 나가는 화면을 받아 놓고 homepage-seo 점검(audit.py)을 돌린다.
일꾼이 그때그때 내주는 것(사람별 화면·robots·sitemap·보안 머리글)은 out/ 폴더만 봐서는 「없음」으로 읽힌다 — 그래서 받아서 본다.
  로컬 시험 서버가 떠 있을 때(test_corpfp.py 머리말 1번):  python -X utf8 engine/corpfp/audit_corpfp.py [http://127.0.0.1:8798]
가짜 신청자 한 명(@example.com)을 만들어 승인·확인하고 글 한 편을 넣은 뒤, 그 사람 홈페이지를 폴더로 받아 점검하고 지운다.
로컬에서 돌리면 「검색 공개된 사람」 기준(엄격)으로, pages.dev 임시 주소에 돌리면 noindex 기준(느슨)으로 잰다."""
import json
import pathlib
import random
import shutil
import string
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8798").rstrip("/")
LOCAL = "127.0.0.1" in BASE or "localhost" in BASE
SA_PW = "local-test-1234" if LOCAL else (pathlib.Path.home() / ".sotong" / "sotongcorp_admin.txt").read_text().strip()
HERE = pathlib.Path(__file__).resolve().parent
AUDIT = pathlib.Path.home() / ".claude" / "skills" / "homepage-seo" / "audit.py"
ID = "au" + "".join(random.choices(string.ascii_lowercase, k=5))
SEC = ("content-security-policy", "strict-transport-security", "x-content-type-options", "referrer-policy", "permissions-policy",
       "x-frame-options", "cross-origin-opener-policy")


def req(path, body=None, cookie="", auth=""):
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET",
                               headers={"Content-Type": "application/json", "Cookie": cookie, "Authorization": auth, "User-Agent": "Mozilla/5.0 (sotongcorp audit)"})
    try:
        res = urllib.request.urlopen(r)
    except urllib.error.HTTPError as e:
        res = e
    return res.status, res.read(), res.headers, "; ".join(v.split(";")[0] for k, v in res.headers.items() if k.lower() == "set-cookie")


s, *_ = req("/api/apply", {"id": ID, "name": "이정훈", "region": "광주", "phone": "010-1234-5678", "email": f"{ID}@example.com",
                           "kakao": "https://open.kakao.com/o/abcDEF12", "tagline": "가지급금·퇴직금·정관·승계, 회사의 돈 흐름을 숫자로 정리합니다",
                           "intro": "회사의 실제 숫자로 어디서 돈이 새는지부터 정리해 드립니다.", "years": "12", "agency": "가나대리점", "agency_reg": "제2020-01234호",
                           "reg": "20201234567890", "password": "pass-word-1", "sign": "이정훈", "c1": True, "c2": True, "c3": False, "c4": True, "c5": True, "c6": True})
assert s == 200, f"가짜 신청 실패 {s}"
sa = req("/api/sa/login", {"password": SA_PW})[3]
try:
    for act in ("approve", "verify"):
        assert req("/api/sa/act", {"id": ID, "act": act}, sa)[0] == 200, act
    me = req(f"/{ID}/api/login", {"password": "pass-word-1"})[3]
    code = json.loads(req(f"/{ID}/api/post-code", cookie=me)[1])["code"]
    body = "## 가지급금은 왜 쌓이나요\n\n" + "대표가 회사 돈을 쓴 흔적이 정리되지 않으면 가지급금으로 남습니다. 해마다 인정이자가 붙습니다. " * 6 + "\n\n- 인정이자\n- 대손 처리 제한"
    slug = json.loads(req("/api/posts", {"id": ID, "title": "가지급금, 어떤 순서로 살펴봐야 할까", "content": body, "keywords": ["가지급금"]}, auth="Bearer " + code)[1])["slug"]

    d = pathlib.Path(tempfile.mkdtemp(prefix="corpfp_audit_"))
    (d / "posts").mkdir()
    key = next(f.name for f in (HERE / "site").glob("*.txt") if len(f.stem) == 32)
    for src, dst in [(f"/{ID}/", "index.html"), (f"/{ID}/privacy", "privacy.html"), (f"/{ID}/posts/{slug}", f"posts/{slug}.html"), (f"/{ID}/llms.txt", "llms.txt"),
                     ("/robots.txt", "robots.txt"), ("/sitemap.xml", "sitemap.xml"), (f"/{ID}/no-such-page", "404.html"), ("/" + key, key)]:
        st, data, h, _ = req(src)
        assert st == (404 if dst == "404.html" else 200), f"{src} → {st}"
        (d / dst).write_bytes(data)
        if dst == "index.html":   # 실제로 나간 보안 머리글을 점검 스크립트가 읽는 모양(_headers)으로 적어 준다
            (d / "_headers").write_text("/*\n" + "".join(f"  {k}: {v}\n" for k, v in h.items() if k.lower() in SEC), encoding="utf-8")
finally:
    print("가짜 신청자 지움:", req("/api/sa/act", {"id": ID, "act": "delete"}, sa)[0])

r = subprocess.run([sys.executable, "-X", "utf8", str(AUDIT), str(d)] + ([] if LOCAL else [BASE]))
shutil.rmtree(d, ignore_errors=True)
sys.exit(r.returncode)
