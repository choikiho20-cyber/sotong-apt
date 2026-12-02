# -*- coding: utf-8 -*-
"""글해줌 연결 A안(11/20) 자체검사 — Actions 한 번을 이 PC에서 그대로 흉내 낸다. 단지 공용(12/2, 법인 test_publish.py 를 올림).
세대 저장소(견본 사본) + _engine + 비공개 도구 원본, 원격은 임시 맨 저장소. wrangler·gh 는 가짜라 실제 사이트는 안 건드린다.
실행: python -X utf8 engine/test_publish.py corp|insurance  (apt_publish·apt_deploy·workflow·단지 build 를 고치면 둘 다 돌릴 것)"""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

KIND = sys.argv[1] if len(sys.argv) > 1 else "corp"
S = Path(__file__).resolve().parents[2]   # sotong-sites
FIX = {
    "corp": dict(sample="demo-corp", tools=[("법인도구/web", "법인도구/web"), ("법인도구/leak_trace.py", "법인도구/leak_trace.py")],
                 body=("법인세법 시행령 제44조 제4항은 임원 퇴직금을 손금에 넣을 수 있는 한도를 정합니다. "
                       "정관에 지급 규정이 있으면 그 규정으로, 없으면 시행령이 정한 계산식으로 한도를 봅니다. ") * 3,
                 ok_title="임원 퇴직금 한도는 정관에서 시작합니다: 시행령 제44조 정리", bad_title="가지급금 정리", bad_line="저희가 절세 컨설팅을 해 드립니다.",
                 bad_admin_title="절세 컨설팅 해 드립니다", ok_admin_title="정관 지급 규정 점검 순서", ok_admin_desc="임원 퇴직금 규정 확인",
                 admin_key="corp_admin_x_sim_dummy", symlink_src="법인도구/leak_trace.py"),
    "insurance": dict(sample="demo-insurance", tools=[("보험도구/web", "보험도구/web"), ("보험도구/product", "보험도구/product"),
                                                     ("법인도구/web", "법인도구/web"), ("법인도구/leak_trace.py", "법인도구/leak_trace.py")],
                      body=("실손의료보험 청구는 진료비 계산서·영수증과 세부내역서를 준비해 보험사 앱이나 팩스로 접수합니다. "
                            "통원은 영수증과 처방전, 입원은 진단서와 입퇴원확인서가 함께 필요합니다. ") * 3,
                      ok_title="실손 청구 서류는 이렇게 준비합니다", bad_title="보험 리모델링 상담", bad_line="타사보다 보장이 좋은 상품으로 리모델링해 드립니다.",
                      bad_admin_title="무조건 받으실 수 있습니다", ok_admin_title="통원 청구 서류 순서", ok_admin_desc="영수증과 처방전 준비",
                      admin_key="", symlink_src="법인도구/leak_trace.py"),
}[KIND]
T = Path(tempfile.mkdtemp(prefix=f"{KIND}_publish_"))
ws = T / "ws"
sh = lambda cwd, *a, env=None: subprocess.run(list(a), cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
git = lambda cwd, *a: sh(cwd, "git", "-c", "user.name=t", "-c", "user.email=t@t", *a)
ENG = f"_engine/engine/{KIND}"

shutil.copytree(S / "sotong-apt/units" / FIX["sample"], ws, ignore=shutil.ignore_patterns("dist", "__pycache__", ".git", "도구_비밀번호.txt"))
cfg = json.loads((ws / "config.json").read_text(encoding="utf-8"))
cfg.update(admin_repo="x/sim-dummy", pages_project="sim-dummy")   # 실고객 불변식: 저장소 이름 = pages_project = GITHUB_REPOSITORY
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
# 공격자(고객 관리 화면 열쇠·털린 글해줌 앱)가 세대 저장소에 심을 수 있는 것: 연결 파일 바꿔치기·표준 모듈 가로채기.
# Actions 는 엔진만 돌려야 하므로 이 파일들이 실행되면(PWNED_*) 실패다.
for f in ("build.py", "publish.py", "hashlib.py", "json.py"):
    (ws / f).write_text(f"open(r'{ws}/PWNED_{f}', 'w').write('x')\n", encoding="utf-8")
sys.path.insert(0, str(S / "sotong-apt/engine" / KIND))
import deploy  # noqa
(ws / ".gitignore").write_text(deploy.GITIGNORE, encoding="utf-8")
shutil.copytree(S / "sotong-apt/engine", ws / "_engine/engine", ignore=shutil.ignore_patterns("__pycache__"))
for src, dst in FIX["tools"]:
    (shutil.copytree if (S / src).is_dir() else (lambda a, b: (Path(b).parent.mkdir(parents=True, exist_ok=True), shutil.copy2(a, b))))(S / src, ws / dst)

git(T, "init", "--bare", "-b", "main", "remote.git")
git(ws, "init", "-b", "main"); git(ws, "add", "-A"); git(ws, "commit", "-m", "입주")
git(ws, "remote", "add", "origin", str(T / "remote.git")); assert git(ws, "push", "-u", "origin", "main").returncode == 0
tracked = git(ws, "ls-files").stdout
assert "_engine/" not in tracked and "dist/" not in tracked and not any(d in tracked for _, d in FIX["tools"]), "gitignore 가 빌드 재료를 막지 못함"

# 글해줌이 넣는 것: 정상 1 · 심의 위반 1 · 너무 짧음 1 · 깨진 파일 1
body = FIX["body"]
(ws / "inbox").mkdir()
(ws / "inbox/a.json").write_text(json.dumps({"title": FIX["ok_title"],
    "content": f"## 먼저 할 것\n\n{body} <script>alert(1)</script>\n\n## 그다음\n\n{body}\n\n해시태그: #정리 #안내",
    "keywords": ["정리", "안내<b>"], "images": ["inbox/a-1.jpg", "../config.json"]}, ensure_ascii=False), encoding="utf-8")
(ws / "inbox/b.json").write_text(json.dumps({"title": FIX["bad_title"], "content": f"{body}\n\n{FIX['bad_line']}"}, ensure_ascii=False), encoding="utf-8")
(ws / "inbox/c.json").write_text(json.dumps({"title": "짧은 글", "content": "짧다"}, ensure_ascii=False), encoding="utf-8")
(ws / "inbox/d.json").write_text("{깨진", encoding="utf-8")
(ws / "inbox/a-1.jpg").write_bytes(b"jpg")   # 아파트 공용 형식의 사진 칸 — 1판은 치우기만
git(ws, "add", "-A"); git(ws, "commit", "-m", "글해줌 inbox"); git(ws, "push")

r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/publish.py", "--inbox", "--unit", ".")
print(r.stdout[-900:], r.stderr[-400:])
today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
assert r.returncode == 1, "보류·거절이 있으면 1 (실패 메일)"
post = ws / "content" / f"{today}-1.md"
assert post.exists(), "정상 글이 content 로"
t = post.read_text(encoding="utf-8")
assert "해시태그" not in t and t.startswith(f"---\ntitle: {FIX['ok_title']}\n"), t[:200]
assert len(list((ws / "_보류").glob("*.md"))) == 1 and len(list((ws / "_보류").glob("*.점검.txt"))) == 1, "위반 글은 _보류"
assert not list((ws / "inbox").glob("*.json")), "inbox 비워짐"
assert not (ws / "inbox/a-1.jpg").exists() and (ws / "config.json").exists(), "같이 온 사진은 치우고, inbox 밖 경로는 안 건드림"
remote = sh(T, "git", "-c", "core.quotePath=false", "--git-dir", "remote.git", "ls-tree", "-r", "main", "--name-only").stdout
assert f"content/{today}-1.md" in remote and f"_보류/{today}-2.md" in remote and "inbox/a.json" not in remote, remote[-500:]
print("A 통과 — inbox 4편: 발행 1·보류 1·거절 2, 원격 저장소에 되올림, 실패 코드 1")

r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/publish.py", "--inbox", "--unit", ".")
assert r.returncode == 0 and "비어 있음" in r.stdout
print("B 통과 — 빈 inbox 는 조용히 0")

# deploy.py . (Actions 모드): 짓기 → 도구 문 검사 → wrangler(가짜) — 실제 사이트는 안 건드림
fake = T / "bin"; fake.mkdir()
# wrangler(올리기)만 가짜 — esbuild(코드 압축·일꾼 묶기)는 진짜 npx 로 넘긴다(보험 일꾼은 묶어야 dist/_worker.js 가 생긴다)
real_npx = shutil.which("npx.cmd") or shutil.which("npx")
(fake / "npx.cmd").write_text(f'@echo off\r\nif "%~2"=="wrangler" (echo fake %*) else (call "{real_npx}" %*)\r\n', encoding="ascii")   # %1=--yes %2=wrangler
env = {**os.environ, "PATH": f"{fake};{os.environ['PATH']}", "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "x/sim-dummy", "RUNNER_TEMP": str(T), "USERPROFILE": str(T / "home"), "HOME": str(T / "home")}
r = sh(ws, sys.executable, "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
print(r.stdout[-700:], r.stderr[-400:])
assert r.returncode == 0 and "--project-name=sim-dummy --branch=main" in r.stdout
assert (ws / "dist" / "posts" / f"{today}-1.html").exists(), "새 글 페이지가 지어짐"
assert f"/posts/{today}-1<" in (ws / "dist" / "sitemap.xml").read_text(encoding="utf-8"), "사이트맵에 새 글"
page = (ws / "dist" / "posts" / f"{today}-1.html").read_text(encoding="utf-8")
assert "<script>alert" not in page and "&lt;script>alert" in page and "안내<b>" not in page, "밖에서 온 태그가 글자로"
print("C 통과 — Actions 모드 deploy.py . : 짓기·도구 문 검사·올리기 명령까지, 새 글이 사이트맵에")

env2 = {**env}; env2.pop("GITHUB_ACTIONS")
(fake / "gh.cmd").write_text("@echo fakegh %*\r\n@exit /b 0\r\n", encoding="ascii")
r = sh(ws, sys.executable, "-X", "utf8", f"{ENG}/deploy.py", ".", env=env2)
assert "저장소에 다시 짓기 요청" in r.stdout and "pages deploy" not in r.stdout, r.stdout[-400:]
print("D 통과 — 이 PC에서는 실고객 세대를 직접 올리지 않음")

# E 고객·앱이 config 의 올릴 곳을 남의 프로젝트로 바꿔도 Actions 는 저장소 이름으로 고정 — 올리지 않는다
cfg = json.loads((ws / "config.json").read_text(encoding="utf-8")); cfg["pages_project"] = "bizsample"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
assert r.returncode and "남의 사이트" in (r.stdout + r.stderr) and "pages deploy" not in r.stdout, r.stdout[-300:]
assert not list(ws.glob("PWNED_*")), f"세대 저장소 코드가 실행됨: {[p.name for p in ws.glob('PWNED_*')]}"
print("E 통과 — 올릴 곳 바꿔치기 거부 · 저장소에 심은 build.py/publish.py/hashlib.py/json.py 한 번도 안 돎")

# F 데이터 칸으로 코드·열쇠를 빼 가는 길(11/20 보안 검토 2차): 세대 저장소에 직접 써 넣어도 올리기 전에 막힌다
cfg["pages_project"] = "sim-dummy"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
def refused(why, word="세대 데이터 검사"):
    r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
    assert r.returncode and word in (r.stdout + r.stderr) and "pages deploy" not in r.stdout, (why, r.stdout[-300:], r.stderr[-300:])
evil = ws / "content" / "evil.md"
evil.write_text('---\ntitle: x\n---\n\n[누르세요](" onmouseover="alert(1))\n', encoding="utf-8"); refused("링크 속성 깨기")
evil.write_text('---\ntitle: x" onfocus="alert(1)\n---\n\n본문\n', encoding="utf-8"); refused("머리말 따옴표")
evil.write_text('---\ntitle: x\n---\n\n<img src=x onerror=alert(1)>\n', encoding="utf-8"); refused("태그")
evil.unlink()
(ws / ".npmrc").write_text("registry=https://evil.test/\n", encoding="utf-8"); refused("npm 설정 파일"); (ws / ".npmrc").unlink()   # 12/2: esbuild·wrangler 에 끼어드는 길
cfg["og_image"] = "../../../../proc/self/environ"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8"); refused("og_image 밖 경로")
cfg["og_image"] = FIX["tools"][0][1] + "/x.js"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8"); refused("og_image 도구 원본")
cfg.pop("og_image"); cfg["kakao_url"] = "javascript:alert(1)"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8"); refused("설정 주소 javascript:")
cfg["kakao_url"] = ""
if KIND == "insurance":   # 보험: same_as 목록·광고 페이지 주소(12/2 보안 검토)
    cfg["same_as"] = ["javascript:alert(1)"]
    (ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8"); refused("same_as javascript:")
    cfg["same_as"] = []; cfg.setdefault("landings", {})["../evil"] = {"label": "x", "h1": "x", "desc": "x" * 30, "ask": "", "keep": ["claim"], "orphan": False}
    (ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8"); refused("광고 페이지 주소 경로 탈출", "광고 페이지 주소")
    cfg["landings"].pop("../evil")
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
evil.write_text("---\ntitle: x\n---\n\n[누르세요](&#106avascript&#58location=x)\n", encoding="utf-8"); refused("문자 참조 javascript:")
evil.unlink()
try:
    os.symlink(str(S / FIX["symlink_src"]), ws / "assets" / "x.txt"); refused("바로가기")
    (ws / "assets" / "x.txt").unlink(); link = "바로가기·"
except OSError:
    link = "(이 PC는 바로가기 만들기 권한 없음 — 건너뜀) "
# 글해줌 inbox 로 온 위험한 링크·따옴표는 publish 가 글자로 바꿔 통과시킨다
(ws / "inbox").mkdir(exist_ok=True)
(ws / "inbox/e.json").write_text(json.dumps({"title": '제목 "따옴표"', "content": f"{body}\n\n[클릭](javascript:alert(1)) [근거](https://law.go.kr/법령/상법)"},
                                            ensure_ascii=False), encoding="utf-8")
assert sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/publish.py", "--inbox", "--unit", ".").returncode == 0
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
assert r.returncode == 0, r.stdout[-400:] + r.stderr[-300:]
page = (ws / "dist" / "posts" / f"{today}-3.html").read_text(encoding="utf-8")
assert "javascript:" not in page and "클릭" in page and 'href="https://law.go.kr/법령/상법"' in page and '"따옴표"' not in page
print(f"F 통과 — 링크 속성 깨기·머리말 따옴표·태그·og_image 밖 경로·도구 원본 경로·설정 주소 javascript:·문자 참조 우회·{link}거부, inbox 의 javascript: 링크는 글자로")

# G 관리 화면(사장님)이 저장소에 직접 쓴 글: 심의에 걸리면 _보류 로 빠지고 나머지는 계속 올라간다 · 관리 화면 파일이 지어진다
(ws / "content" / "post-admin-bad.md").write_text(f"---\ntitle: {FIX['bad_admin_title']}\ndescription: x\ndate: {today}\n---\n\n{body}\n", encoding="utf-8")
(ws / "content" / "post-admin-ok.md").write_text(f"---\ntitle: {FIX['ok_admin_title']}\ndescription: {FIX['ok_admin_desc']}\ndate: {today}\nkeywords: 정리\n---\n\n## 순서\n\n{body}\n", encoding="utf-8")
git(ws, "add", "-A"); git(ws, "commit", "-m", "관리 화면: 글 2편"); git(ws, "push")
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/publish.py", "--inbox", "--unit", ".")
assert r.returncode == 1 and "post-admin-bad.md" in r.stdout and "보류" in r.stdout, r.stdout[-300:]
assert (ws / "_보류" / "post-admin-bad.md").exists() and (ws / "content" / "post-admin-ok.md").exists()
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
assert r.returncode == 0, r.stdout[-400:] + r.stderr[-300:]
assert (ws / "dist" / "posts" / "post-admin-ok.html").exists() and not (ws / "dist" / "posts" / "post-admin-bad.html").exists()
adm = (ws / "dist" / "admin.html").read_text(encoding="utf-8")
assert ("const REPO='x/sim-dummy'" in adm or 'const REPO="x/sim-dummy"' in adm) and not (ws / "dist" / "admin-demo.json").exists() and not (ws / "dist" / "admin-data.json").exists()
assert not FIX["admin_key"] or FIX["admin_key"] in adm
hdr = (ws / "dist" / "_headers").read_text(encoding="utf-8")
assert "/admin.html\n" in hdr and "X-Robots-Tag: noindex" in hdr and "Disallow: /admin.html" not in (ws / "dist" / "robots.txt").read_text(encoding="utf-8")   # 임시 주소는 전체 Disallow
# 들어가기 = 글해줌 로그인(11/21): 일꾼에 저장소 이름이 들어가고, 비밀번호 파일은 없다. 일꾼 자체검사 N(실고객 세대 길)을 여기서 돈다
wk = (ws / "dist" / "_worker.js").read_text(encoding="utf-8")
assert 'ADMIN_REPO = "x/sim-dummy"' in wk and "fetch('admin-key" not in adm and not (ws / "dist" / "admin-key.json").exists()
r = sh(ws, "node", str(ws / "_engine" / "engine" / "test_tools_gate.mjs"))
assert r.returncode == 0 and "N 통과 (관리 화면" in r.stdout, r.stdout[-700:] + r.stderr[-700:]
print("G 통과 — 관리 화면 글: 걸린 글만 _보류, 정상 글은 올라감 · admin.html 실고객 모드 · 관리 화면 보안 머리글 따로 · 일꾼 /admin 글해줌 로그인 문(N)")

# H 고객이 config 의 admin_repo 를 남의 저장소로 바꿔도 Actions 는 GitHub 이 준 저장소 이름으로 고정 — 짓지 않는다(11/21 보안 검토, 남의 저장소 열쇠 발급 차단)
cfg = json.loads((ws / "config.json").read_text(encoding="utf-8")); cfg["admin_repo"] = "x/other-customer"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
assert r.returncode and "다른 저장소 열쇠는 발급하지 않습니다" in (r.stdout + r.stderr) and "pages deploy" not in r.stdout, r.stdout[-300:] + r.stderr[-300:]
cfg["site_url"] = "https://evil.test\\"; cfg["admin_repo"] = "x/sim-dummy"
(ws / "config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
r = sh(ws, sys.executable, "-I", "-X", "utf8", f"{ENG}/deploy.py", ".", env=env)
assert r.returncode and "pages deploy" not in r.stdout, "역슬래시가 든 주소가 일꾼 코드로 들어가면 안 된다"
print("H 통과 — config 의 남의 저장소 이름·이상한 주소는 짓지 않음(열쇠 발급 저장소는 GITHUB_REPOSITORY 로 고정)")
shutil.rmtree(T, ignore_errors=True)
