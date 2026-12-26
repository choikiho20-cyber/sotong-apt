# -*- coding: utf-8 -*-
"""법인영업 홈페이지 한 곳(sotongcorp) — 틀 한 번 짓기.   python -X utf8 engine/corpfp/build_corpfp.py

소통FP(engine/fp)를 복사해 법인판으로 바꾼 것이다(12/27 대표님: 「소통FP의 모집 과정·방식·운영 방식을 법인에도 똑같이」).
사람마다 짓지 않는다. 법인 단지 build.py 로 「표본 컨설턴트」 한 명을 짓고, 그 사람 값(이름·전화…)을
⟦name⟧ 같은 빈칸으로 바꿔 out/t/ 에 둔다. 접속하면 _worker.js 가 명단(D1)의 값으로 빈칸을 채워 보여 준다.

  out/            Pages 에 올리는 폴더 (deploy_corpfp.py)
  ├ _worker.js    worker.js + 보안 머리글 표
  ├ t/            빈칸 틀 (직접 열 수 없음 — 일꾼이 /<아이디>/… 로만 내준다)
  └ index.html · apply.html · super-admin.html · fp.css …   site/ 그대로(파일 이름은 소통FP 것 그대로 둔다)

소통FP 와 다른 곳(고칠 때 같이 볼 것): 원본이 engine/corp + units/demo-corp, 블로그 목록 화면이 없음(첫 화면에 글 목록),
AI 창구 없음(법인 도구는 브라우저 안에서만 돈다), 공개 화면에 소속·등록번호를 싣지 않음.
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
SAMPLE = ENGINE.parent / "units" / "demo-corp" / "config.json"

# 표본 값 → 빈칸. 표본 값은 틀 어디에도 원래 없는 글자여야 한다(마지막에 남은 게 없는지 검사).
# 순서 중요: 긴 것부터 — site(https://…) 다음에 site_id(주소에서 https:// 뗀 것).
SENT = {
    "name": "홍표본",
    "region": "표본시",
    "phone": "010-5555-0167",
    "phone_digits": "01055550167",
    "eyebrow": "표본윗줄문구",
    "tagline": "표본한줄소개문구",
    "intro": "표본자기소개문단",
    "kakao": "https://open.kakao.com/o/pyobonKK",
    "site": "https://pyobon-site.kr",
    "site_id": "pyobon-site.kr",
}
HERO = "assets/hero.svg"   # 사진을 올린 사람은 일꾼이 photo.jpg 로 바꾼다
# 표본 글 한 편 — 글 화면 틀(t/post-tpl.html)과 첫 화면 글 목록의 빈칸을 얻으려고 같이 짓는다(글해줌 글은 일꾼이 D1 posts 에서 채운다).
# 순서 중요: slug 가 date 로 시작하므로 slug 먼저.
POST = {"post_slug": "2000-01-01-1", "post_title": "표본글제목", "post_desc": "표본글요약", "post_keywords": "표본글키워드",
        "post_html": "<p>표본글본문</p>", "post_date": "2000-01-01"}


def base_config():
    cfg = json.loads(SAMPLE.read_text(encoding="utf-8"))
    s = SENT
    cfg.update({
        "name": s["name"], "region": s["region"], "region_official": s["region"], "years": "", "eyebrow": s["eyebrow"],
        "tagline": s["tagline"], "intro": s["intro"], "phone": s["phone"], "kakao_url": s["kakao"], "site_url": s["site"],
        "og_title": "", "og_description": "", "og_image": "", "hero_image": HERO, "hero_cutout": "", "hero_caption": "",
        "hero_video": "", "channels": [], "affiliation": "", "affiliation_short": "",
        # 본인이 말하지 않은 자격·실적·사례는 내보내지 않는다(확인 못 한 이력이 고객에게 보이면 안 된다)
        "badges": [], "stats": [], "credentials_are_samples": False, "cases": [], "cases_are_samples": False,
        "track_url": "", "naver_verification": "", "google_verification": "", "bing_verification": "", "notice": "", "notice_on": False,
    })
    cfg.pop("pages_project", None)
    # 견본 세대의 지역 말(서울·수도권)을 걷는다 — 모두에게 같은 기본값이어야 한다
    cfg["career"] = [c for c in cfg["career"] if "수도권" not in c] + [f"{s['region']} 방문 · 전국 원격 상담"]
    for f in cfg.get("faq", []):
        if "수도권" in f["a"]:
            f["a"] = "됩니다. 전화나 화상으로 진행하면 지역과 관계없이 가능합니다. 직접 찾아뵙는 일정은 상의해서 정합니다."
    for sit in cfg.get("situations", []):   # 견본 세대의 글로 가는 링크 — 새 사람에겐 그 글이 없다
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
    """표본 글 → 빈칸. 첫 화면의 글 목록 줄은 통째로 빈칸 하나로 바꾼다(일꾼이 글 수만큼 만들어 넣는다)."""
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
        if f.name == "llms.txt":   # AI 안내문의 글 목록 줄 — 글 목록은 사이트맵·첫 화면으로 충분하다
            t = "\n".join(l for l in t.splitlines() if POST["post_title"] not in l and POST["post_slug"] not in l) + "\n"
        for k, v in POST.items():
            t = t.replace(v, f"⟦{k}⟧")
        t, n_rows = re.subn(r'<a class="post-row[^"]*" href="posts/⟦post_slug⟧\.html">.*?</a>', "⟦post_rows⟧", t, flags=re.S)
        if f.name == "post-tpl.html":
            assert t.count("<ul></ul>") == 1, "글 화면의 「함께 읽으면 좋은 글」 빈 목록을 못 찾음"
            t = t.replace("<ul></ul>", "<ul>⟦post_related⟧</ul>")
        elif f.name == "index.html":
            assert n_rows == 1, "index.html: 글 목록 줄을 못 찾음"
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
    """인라인 스크립트·on…= 은 지을 때 뜬 지문(CSP 해시)으로만 돈다. 빈칸(⟦…⟧)이 그 안에 있으면 사람마다 지문이 달라져 막힌다.
    (일꾼은 빈칸 채우기 말고는 글자를 바꾸지 않는다 — 소통FP 와 달리 맨앞 주소를 옮겨 쓰지 않는다)"""
    bad = []
    for f in t_dir.rglob("*.html"):
        h = f.read_text(encoding="utf-8")
        for m in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", h, re.S):
            if re.search(r'type="application/(ld\+)?json"', m.group(1)):
                continue
            if "⟦" in m.group(2):
                bad.append(f"{f.relative_to(t_dir)}: 스크립트 안 빈칸")
        if re.search(r'\son[a-z]+="[^"]*⟦', h):
            bad.append(f"{f.relative_to(t_dir)}: on…=")
    return bad


def main():
    # 유출 추적 표식의 세대 번호(법인도구 leak_trace)는 짓는 폴더에 남는다 — 폴더를 비워도 같은 번호를 쓰게 들고 있다가 되돌린다
    keep = {f.name: f.read_bytes() for f in UNIT.glob("*.txt") if f.name == "trace_id.txt" or re.fullmatch(r"[0-9a-f]{32}\.txt", f.name)} if UNIT.exists() else {}
    if UNIT.exists():
        shutil.rmtree(UNIT)
    (UNIT / "content").mkdir(parents=True)
    for name, data in keep.items():
        (UNIT / name).write_bytes(data)
    (UNIT / "config.json").write_text(json.dumps(base_config(), ensure_ascii=False, indent=1), encoding="utf-8")
    (UNIT / "content" / f"{POST['post_slug']}.md").write_text(
        f"---\ntitle: {POST['post_title']}\ndescription: {POST['post_desc']}\ndate: {POST['post_date']}\nkeywords: {POST['post_keywords']}\n---\n\n표본글본문\n",
        encoding="utf-8")
    # 법인 build.py 는 세대 폴더를 인자로 받지 않는다(use_unit) — 따로 띄워 부른다(그쪽이 전역 상태·출력 설정을 바꾼다)
    code = "import sys; sys.path.insert(0, sys.argv[1]); import build; build.use_unit(sys.argv[2]); build.main()"
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(ENGINE / "corp"), str(UNIT)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("법인 build.py 실패:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    dist = UNIT / "dist"
    rules = parse_headers((dist / "_headers").read_text(encoding="utf-8"))
    print(f"빈칸 넣은 파일 {tokenize(dist)}개")
    tokenize_posts(dist)

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(dist, OUT / "t", ignore=shutil.ignore_patterns(
        "_worker.js", "_headers", "admin.html", "admin-data.json", "admin-demo.json", "robots.txt", "sitemap.xml", "[0-9a-f]" * 32 + ".txt"))
    shutil.copy2(dist / "favicon.svg", OUT / "favicon.svg")   # 틀이 /favicon.svg 로 부른다(틀 폴더 /t/ 는 직접 못 연다)
    # 도구 첫 화면의 「← 홈페이지」는 사이트 맨 앞(/)을 가리킨다 — 여기선 본인 홈페이지(/<아이디>/)여야 한다. 상대 주소라 지을 때 한 번만 바꾸면 된다.
    # 바로 뒤 인라인 스크립트(주소가 /tools/ 로 시작할 때만 이 줄을 보이게 함)는 건드리지 않는다 — 지문이 그대로여야 한다. 그래서 hidden 도 여기서 뗀다.
    tool_home = OUT / "t" / "tools" / "corp" / "index.html"
    nav = '<nav class="back" hidden><a href="/">'
    th = tool_home.read_text(encoding="utf-8")
    assert th.count(nav) == 1, "도구 첫 화면의 「← 홈페이지」 줄 모양이 바뀌었다(법인도구/web/index.html)"
    tool_home.write_text(th.replace(nav, '<nav class="back"><a href="../../">'), encoding="utf-8", newline="")
    # 화면이 부르는 자기 스타일·스크립트 주소(/fp.css, /apply.js …)에 내용 지문을 붙인다 — 손님 브라우저가 옛 스크립트를 붙잡지 않게(소통FP 12/27)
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
    assert not loose, f"site/ 화면 이름 {loose} 이 worker.js RESERVED 에 없음 — 그 아이디로 신청하면 화면을 가로챈다"
    assert "/*HEADERS*/[]" in worker and "/*INDEXNOW*/''" in worker
    # IndexNow 열쇠: site/<32자리>.txt (내용 = 파일 이름). 공개 파일이라 저장소에 둔다 — 두 PC 가 같은 열쇠로 짓는다.
    keys = [f.stem for f in (HERE / "site").glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", f.stem) and f.read_text().strip() == f.stem]
    assert len(keys) == 1, f"site/ 에 IndexNow 열쇠 파일이 하나여야 한다: {keys}"
    (OUT / "_worker.js").write_text(worker.replace("/*HEADERS*/[]", json.dumps(rules, ensure_ascii=False)).replace("/*INDEXNOW*/''", json.dumps(keys[0])),
                                    encoding="utf-8")

    texts = [f for f in (OUT / "t").rglob("*") if f.is_file() and f.suffix in (".html", ".txt", ".vcf", ".xml", ".json")]
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    home_only = [POST["post_date"], sample["name"], "수도권", "bizsample"]   # 견본 세대 값 — 도구 밖에서만 본다(도구 안 법령 글에는 「수도권」·옛 날짜가 나온다)
    left = [f"{rel}: {v}" for f in texts for rel in [f.relative_to(OUT)]
            for v in [*SENT.values(), "표본글"] + ([] if "tools" in rel.parts else home_only) if v in f.read_text(encoding="utf-8")]
    tp = (OUT / "t" / "post-tpl.html").read_text(encoding="utf-8")
    for k in ("post_title", "post_desc", "post_date", "post_slug", "post_html", "post_related"):
        assert f"⟦{k}⟧" in tp, f"글 화면 틀에 ⟦{k}⟧ 가 없다"
    home = (OUT / "t" / "index.html").read_text(encoding="utf-8")
    for k in ("name", "region", "phone", "eyebrow", "tagline", "intro", "post_rows"):
        assert f"⟦{k}⟧" in home, f"첫 화면에 ⟦{k}⟧ 가 없다"
    assert "</footer>" in home and "</head>" in home, "첫 화면에 일꾼이 띠·검색 막기를 끼울 자리가 없다"
    bad = check_scripts(OUT / "t")
    assert not left, "표본·견본 값이 남았다: " + ", ".join(left[:5])
    assert not bad, "일꾼이 바꾸는 글자가 인라인 코드 안에 있다(CSP 지문 깨짐): " + ", ".join(bad[:5])
    # 법인판 규칙: 공개 화면(도구·관리 화면 밖)에 보험·설계사·소속이라는 말이 없어야 한다 — 쓰는 순간 의무 표시·심의가 붙는다
    ins = re.compile(r"(?<!4대)(?<!4대 )(?<!사회|고용|산재|건강|요양|실업|보상)보험|설계사|소속")   # engine/corp/build.py INSURANCE + 소속
    public = [f for f in texts if "tools" not in f.relative_to(OUT / "t").parts] + [OUT / "index.html"]   # 틀 + 사이트 첫 화면(바닥 띠가 여기로 온다)
    said = [f"{f.relative_to(OUT)}: {m[0]}" for f in public
            for m in [ins.search(re.sub(r"<script.*?</script>|<style.*?</style>", "", f.read_text(encoding="utf-8"), flags=re.S))] if m]
    assert not said, "공개 화면에 보험·설계사·소속이라는 말이 있다: " + ", ".join(said[:5])
    # 틀은 전부 상대 주소여야 /<아이디>/ 아래에서 그대로 돈다(일꾼이 주소를 옮겨 쓰지 않는다). 맨앞 주소는 /favicon.svg 하나뿐.
    absolute = sorted({f"{f.relative_to(OUT)}: {u}" for f in (OUT / "t").rglob("*.html") if f.name != "404.html"
                       for u in re.findall(r'(?:href|src|action)="(/[^"]*)"', f.read_text(encoding="utf-8")) if u != "/favicon.svg"})
    assert not absolute, "틀에 맨앞 주소가 있다(/<아이디>/ 아래에서 깨진다): " + ", ".join(absolute[:5])
    print(f"틀 완료: {OUT}  (파일 {sum(1 for _ in OUT.rglob('*') if _.is_file())}개, 보안 머리글 규칙 {len(rules)}개)")


if __name__ == "__main__":
    main()
