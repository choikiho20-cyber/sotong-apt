# -*- coding: utf-8 -*-
"""설계사 홈페이지 한 곳(sotongfp) — 틀 한 번 짓기.   python -X utf8 engine/fp/build_fp.py

설계사마다 짓지 않는다. 보험 단지 build.py 로 「표본 설계사」 한 명을 짓고, 그 사람 값(이름·전화·등록번호…)을
⟦name⟧ 같은 빈칸으로 바꿔 out/t/ 에 둔다. 접속하면 _worker.js 가 명단(D1)의 값으로 빈칸을 채워 보여 준다.
그래서 신청 즉시 열리고, 정보를 고치면 바로 바뀌고, 설계사 수만큼 파일이 늘지 않는다.

  out/            Pages 에 올리는 폴더 (deploy_fp.py)
  ├ _worker.js    worker.js + 보안 머리글 표
  ├ t/            빈칸 틀 (직접 열 수 없음 — 일꾼이 /<아이디>/… 로만 내준다)
  └ index.html · apply.html · super-admin.html · fp.js · fp.css …   site/ 그대로
"""
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
WORK = HERE / "_build"
UNIT = WORK / "unit"
OUT = HERE / "out"
SAMPLE = ENGINE.parent / "units" / "demo-insurance" / "config.json"

# 표본 값 → 빈칸. 표본 값은 틀 어디에도 원래 없는 글자여야 한다(마지막에 남은 게 없는지 검사).
# 순서 중요: 긴 것·하이픈 전화부터.
SENT = {
    "name": "홍표본",
    "region": "표본시",
    "phone": "010-5555-0167",
    "phone_digits": "01055550167",
    "tagline": "표본한줄소개문구",
    "intro": "표본자기소개문단",
    "kakao": "https://open.kakao.com/o/pyobonKK",
    "site": "https://pyobon-site.kr",
    "reg": "표본협회등록번호",
    "agency": "표본보험대리점",
    "agency_reg": "표본대리점등록번호",
    "review": "표본심의필번호",
    "review_valid": "표본심의유효기간",
}
HERO = "assets/hero.svg"   # 사진을 올린 사람은 일꾼이 photo.jpg 로 바꾼다
# 표본 글 한 편 — 글 화면 틀(t/post-tpl.html)과 첫 화면·블로그 목록의 빈칸을 얻으려고 같이 짓는다(글해줌 글은 일꾼이 D1 posts 에서 채운다).
# 순서 중요: slug 가 date 로 시작하므로 slug 먼저.
POST = {"post_slug": "2000-01-01-1", "post_title": "표본글제목", "post_desc": "표본글요약", "post_keywords": "표본글키워드",
        "post_html": "<p>표본글본문</p>", "post_date": "2000-01-01"}


def base_config():
    cfg = json.loads(SAMPLE.read_text(encoding="utf-8"))
    s = SENT
    cfg.update({
        "name": s["name"], "region": s["region"], "region_official": s["region"], "years": "", "eyebrow": "",
        "tagline": s["tagline"], "intro": s["intro"], "phone": s["phone"], "kakao_url": s["kakao"],
        "site_url": s["site"], "registration_no": s["reg"], "agency_name": s["agency"],
        "agency_reg_no": s["agency_reg"], "review_no": s["review"], "review_valid": s["review_valid"],
        "og_title": "", "og_description": "", "og_image": "", "hero_image": HERO, "hero_cutout": "",
        "hero_video": "", "same_as": [], "affiliation": "", "affiliation_short": "",
        # 본인이 말하지 않은 실적·자격·사례·약속은 내보내지 않는다(심의 반려·허위 표시)
        "career": ["보험금 청구 접수부터 지급 확인까지 동행", f"{s['region']} 상담"],
        "chips": [f"{s['region']} 상담"], "badges": [], "stats": [], "credentials_are_samples": False,
        "cases": [], "cases_are_samples": False, "after_promises": [], "landings": {},
        "license_general": False, "license_life": False,
        "track_url": "", "naver_verification": "", "admin_repo": "", "notice": "", "notice_on": False,
        "tools_links": [],
    })
    for sit in cfg.get("situations", []):   # 표본 세대의 글로 가는 링크 — 새 사람에겐 그 글이 없다
        sit.pop("link", None), sit.pop("link_label", None)
    return cfg


def tokenize(dist):
    """표본 값을 ⟦빈칸⟧으로. 글자 파일만."""
    n = 0
    for f in dist.rglob("*"):
        if not f.is_file() or f.suffix not in (".html", ".txt", ".vcf", ".xml", ".json", ".webmanifest"):
            continue
        t = f.read_text(encoding="utf-8")
        t2 = t
        for k, v in SENT.items():
            t2 = t2.replace(v, f"⟦{k}⟧")
        if t2 != t:
            f.write_text(t2, encoding="utf-8")
            n += 1
    return n


def tokenize_posts(dist):
    """표본 글 → 빈칸. 목록 줄·글 수·구조화 데이터는 통째로 빈칸 하나로 바꾼다(일꾼이 글 수만큼 만들어 넣는다)."""
    src = dist / "posts" / f"{POST['post_slug']}.html"
    assert src.exists(), "표본 글 화면이 안 지어졌다"
    src.rename(dist / "post-tpl.html")
    (dist / "posts").rmdir()
    for f in dist.rglob("*"):
        if not f.is_file() or f.suffix not in (".html", ".txt", ".xml", ".json"):
            continue
        t = f.read_text(encoding="utf-8")
        if POST["post_title"] not in t and POST["post_slug"] not in t:
            continue
        if f.name == "llms.txt":   # AI 안내문의 글 목록 줄 — 글 목록은 사이트맵·블로그로 충분하다
            t = "\n".join(l for l in t.splitlines() if POST["post_title"] not in l and POST["post_slug"] not in l) + "\n"
        for k, v in POST.items():
            t = t.replace(v, f"⟦{k}⟧")
        t, n_rows = re.subn(r'<a class="post-row[^"]*" href="posts/⟦post_slug⟧\.html">.*?</a>', "⟦post_rows⟧", t, flags=re.S)
        t = re.sub(r'"blogPost": \[.*?\]', '"blogPost": ⟦posts_ld⟧', t, flags=re.S)
        t = re.sub(r"(?<!\d)1편", "⟦post_count⟧편", t)
        if f.name == "post-tpl.html":
            assert t.count("<ul></ul>") == 1, "글 화면의 「함께 읽으면 좋은 글」 빈 목록을 못 찾음"
            t = t.replace("<ul></ul>", "<ul>⟦post_related⟧</ul>")
        elif f.name in ("index.html", "blog.html"):
            assert n_rows == 1, f"{f.name}: 글 목록 줄을 못 찾음"
        f.write_text(t, encoding="utf-8")


def parse_headers(text):
    """_headers → [[경로, [[머리, 값 또는 None(떼기)]…]]…] — 일꾼이 /<아이디>/ 를 뗀 경로로 맞춘다."""
    rules, cur = [], None
    for line in text.splitlines():
        if not line.strip():
            continue
        if not line.startswith(" "):
            cur = [line.strip(), []]
            rules.append(cur)
        elif line.strip().startswith("!"):
            cur[1].append([line.strip()[1:].strip(), None])
        else:
            k, v = line.strip().split(":", 1)
            cur[1].append([k.strip(), v.strip()])
    return rules


def check_scripts(t_dir):
    """빈칸이 인라인 스크립트·on…= 안에 있으면 사람마다 지문(CSP 해시)이 달라져 막힌다."""
    bad = []
    for f in t_dir.rglob("*.html"):
        h = f.read_text(encoding="utf-8")
        for m in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", h, re.S):
            if "⟦" in m.group(2) and not re.search(r'type="application/(ld\+)?json"', m.group(1)):
                bad.append(f"{f.relative_to(t_dir)}: 스크립트")
        if re.search(r'\son[a-z]+="[^"]*⟦', h):
            bad.append(f"{f.relative_to(t_dir)}: on…=")
    return bad


def main():
    if UNIT.exists():
        shutil.rmtree(UNIT)
    (UNIT / "content").mkdir(parents=True)
    (UNIT / "config.json").write_text(json.dumps(base_config(), ensure_ascii=False, indent=1), encoding="utf-8")
    (UNIT / "content" / f"{POST['post_slug']}.md").write_text(
        f"---\ntitle: {POST['post_title']}\ndescription: {POST['post_desc']}\ndate: {POST['post_date']}\nkeywords: {POST['post_keywords']}\n---\n\n표본글본문\n",
        encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE / "insurance" / "build.py"), str(UNIT)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("보험 build.py 실패:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    dist = UNIT / "dist"
    rules = parse_headers((dist / "_headers").read_text(encoding="utf-8"))
    print(f"빈칸 넣은 파일 {tokenize(dist)}개")
    tokenize_posts(dist)

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(dist, OUT / "t", ignore=shutil.ignore_patterns(
        "_worker.js", "_headers", "admin.html", "admin-data.json", "robots.txt", "sitemap.xml", "[0-9a-f]" * 32 + ".txt"))
    # 12/27 화면이 부르는 자기 스타일·스크립트 주소(/fp.css, /apply.js …)에 내용 지문을 붙인다. sotongfp.com 은 이 파일들을
    # 손님 브라우저에 4시간 붙잡아 두어, 화면만 새것이고 스크립트는 옛것이라 새 단추가 먹지 않는 일이 생긴다.
    # ponytail: worker.js 가 직접 적는 /fp.css · /fp-notice.js 두 곳은 그대로(일꾼 한 파일) — 그쪽 화면이 깨지면 같은 식으로.
    ver = {f.name: zlib.crc32(f.read_bytes()) for f in (HERE / "site").iterdir() if f.suffix in (".js", ".css")}
    for f in (HERE / "site").iterdir():
        if f.suffix == ".html":
            (OUT / f.name).write_text(re.sub(r'(src|href)="/([\w.-]+\.(?:js|css))"', lambda m: f'{m[1]}="/{m[2]}?v={ver[m[2]]:08x}"',
                                             f.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        else:
            shutil.copy2(f, OUT / f.name)
    worker = (HERE / "worker.js").read_text(encoding="utf-8")
    reserved = worker.split("const RESERVED", 1)[1].split("]);", 1)[0]
    loose = [f.stem for f in (HERE / "site").glob("*.html") if f"'{f.stem}'" not in reserved]
    assert not loose, f"site/ 화면 이름 {loose} 이 worker.js RESERVED 에 없음 — 설계사가 그 아이디로 신청하면 화면을 가로챈다"
    ins = json.loads((ENGINE / "insurance" / "insurers.json").read_text(encoding="utf-8"))   # 심의 규칙 「보험사명 미포함」
    names = sorted({i["name"] for i in ins["life"] + ins["general"]}, key=len, reverse=True)
    assert "/*INSURERS*/[]" in worker and names, "보험사 이름을 넣을 자리 또는 목록이 없다"
    # AI 창구: 보험 세대 일꾼(짓고 난 dist/_worker.js)을 함수 하나로 감싸 넣는다. 끝의 export 만 떼고 창구 표와 부르는 함수를 꺼낸다.
    unit = (dist / "_worker.js").read_text(encoding="utf-8")
    tail = "export {\n  index_default as default\n};"
    assert unit.count(tail) == 1 and "var TOOL_API = {" in unit and "var call = (" in unit and "import " not in unit.split("\n", 1)[0], \
        "보험 세대 일꾼의 모양이 바뀌었다 — AI 창구를 꺼내는 방식을 다시 볼 것"
    unit_api = "(() => {\n" + unit.replace(tail, "return { TOOL_API, call };") + "\n})()"
    assert "/*UNIT_API*/null" in worker
    (OUT / "_worker.js").write_text(worker.replace("/*HEADERS*/[]", json.dumps(rules, ensure_ascii=False))
                                    .replace("/*INSURERS*/[]", json.dumps(names, ensure_ascii=False))
                                    .replace("/*UNIT_API*/null", unit_api), encoding="utf-8")

    left = [f"{f.relative_to(OUT)}: {v}" for f in (OUT / "t").rglob("*") if f.is_file() and f.suffix in (".html", ".txt", ".vcf", ".xml", ".json")
            for v in [*SENT.values(), "표본글", POST["post_date"]] if v in f.read_text(encoding="utf-8")]
    tp = (OUT / "t" / "post-tpl.html").read_text(encoding="utf-8")
    for k in ("post_title", "post_desc", "post_date", "post_slug", "post_html", "post_related"):
        assert f"⟦{k}⟧" in tp, f"글 화면 틀에 ⟦{k}⟧ 가 없다"
    for name, keys in (("index.html", ["post_rows"]), ("blog.html", ["post_rows", "post_count", "posts_ld"])):
        page = (OUT / "t" / name).read_text(encoding="utf-8")
        for k in keys:
            assert f"⟦{k}⟧" in page, f"{name} 에 ⟦{k}⟧ 가 없다"
    bad = check_scripts(OUT / "t")
    assert "⟦name⟧" in (OUT / "t" / "index.html").read_text(encoding="utf-8"), "첫 화면에 이름 빈칸이 없다"
    assert not left, "표본 값이 남았다: " + ", ".join(left[:5])
    assert not bad, "빈칸이 인라인 코드 안에 있다(CSP 지문 깨짐): " + ", ".join(bad[:5])
    print(f"틀 완료: {OUT}  (파일 {sum(1 for _ in OUT.rglob('*') if _.is_file())}개, 보안 머리글 규칙 {len(rules)}개)")


if __name__ == "__main__":
    main()
