"""실무 링크·보험사 청구 링크가 지금도 제대로 열리는지 (12/5 대표님 "둘 다 해줘" — 매주 자동 확인).
12/5 한 번 열어 보니 e클린 옛 주소는 빈 페이지, 미래에셋은 오류 화면, 라이나·NH손보는 점검 화면이었다 → 그런 것만 잡는다.
    python -X utf8 engine/insurance/check_links.py          → 곳마다 정상 / 문제(이유)
    python -X utf8 engine/insurance/check_links.py --alert  → 문제가 있으면 GitHub 이슈 「실무 링크 확인 필요」(대표님 메일)
국내 PC 작업 스케줄러 「소통_청구서양식확인」(매주 월 9:30)이 청구서 양식 확인 다음에 돌린다(보험사가 해외 접속을 막음).
주소는 자동으로 바꾸지 않는다 — 새 주소는 사람이 사이트를 열어 확인하고 links.json·insurers.json 을 고친다."""
import json
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

HERE = Path(__file__).parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
ACCEPT = "text/html,application/xhtml+xml,*/*;q=0.8"


def targets():
    out = [(l["label"].split(" — ")[0], l["url"]) for l in json.loads((HERE / "links.json").read_text(encoding="utf-8"))]
    ins = json.loads((HERE / "insurers.json").read_text(encoding="utf-8"))
    return out + [(i["name"], i["url"]) for i in ins["life"] + ins["general"]]


def get(url):
    """(최종 주소, 본문 바이트). 오래된 보안 연결만 받는 서버는 curl 로 다시(인증서 확인은 그대로) — check_forms.py 와 같은 방식."""
    try:
        # Accept: 브라우저처럼 — 안 보내면 오류 화면으로 넘기는 곳(12/9 NH농협손보 새 홈페이지)
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": ACCEPT}), timeout=25)
        return r.geturl(), r.read()
    except Exception:
        # -b "": 쿠키를 받아 들고 넘어가야 하는 곳(12/5 보험다모아 302)
        r = subprocess.run(["curl", "-sL", "-b", "", "--max-time", "25", "-A", UA, "-H", "Accept: " + ACCEPT, "-w", "\n%{url_effective} %{http_code}", url], capture_output=True)
        body, _, tail = r.stdout.rpartition(b"\n")
        final, _, code = tail.decode(errors="replace").rpartition(" ")
        if r.returncode or not code.startswith(("2", "3")):
            raise RuntimeError(f"HTTP {code or '응답 없음'}")
        return final, body


def judge(body, final):
    """문제 이유, 정상이면 None. 순수 함수라 아래 _self_check 로 시험한다."""
    if body.startswith(b"%PDF"):
        return None
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:   # 옛 보험사 화면은 euc-kr
        text = body.decode("euc-kr", "replace")
    if "/error" in final.lower():
        return f"오류 화면으로 넘어감 ({final})"
    # 점검 화면은 제목에 「점검」이 있다(12/5 라이나 「서비스 점검」, NH손보 「시스템 점검 안내」). 본문 아무 데나 보면
    # 정상 화면의 공지 목록(「시스템 점검 안내」)까지 잡힌다(12/5 NH농협생명 오탐)
    title = re.search(r"<title[^>]*>([^<]*)", text, re.I)
    if title and "점검" in title.group(1):
        return "점검 화면(다음 주에도 그러면 주소 확인)"
    # 짧아도 스크립트·meta 로 다음 화면에 넘겨 주는 첫 주소는 정상(심평원·법령·정부24·손보 공시실)
    if len(body) < 300 and not re.search(r"location\.|http-equiv=[\"']?refresh", text, re.I) \
            and len(re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", text))) < 30:
        return "빈 페이지"
    return None


def check(t):
    name, url = t
    try:
        final, body = get(url)
        return name, url, judge(body, final)
    except Exception as e:
        return name, url, f"열리지 않음: {str(e)[:60]}"


def alert(bad):
    from datetime import date
    body = f"실무 링크 확인 {date.today()} (국내 PC 자동 점검, {len(targets())}곳 중 {len(bad)}곳)\n\n" + \
        "\n".join(f"- **{n}**: {why}\n  {u}" for n, u, why in bad) + \
        "\n\n사이트를 직접 열어 보고, 주소가 바뀌었으면 `engine/insurance/links.json`·`insurers.json` 을 고쳐 배포하세요. " \
        "점검 화면은 일시적일 수 있습니다. 끝나면 이 이슈를 닫으세요."
    cwd = HERE.parent.parent
    n = subprocess.run(["gh", "issue", "list", "--state", "open", "--search", "실무 링크 확인 필요 in:title", "--json", "number", "-q", ".[0].number"],
                       capture_output=True, text=True, cwd=cwd).stdout.strip()
    cmd = ["gh", "issue", "comment", n, "--body", body] if n else ["gh", "issue", "create", "--title", "실무 링크 확인 필요", "--body", body]
    subprocess.run(cmd, cwd=cwd, check=True)


def _self_check():
    assert judge(b"<!DOCTYPE html>\n<html lang=\"ko\">\n</html>", "https://eclean.knia.or.kr/") == "빈 페이지"   # 12/5 e클린 옛 주소 그대로
    assert judge(b"<html>" + b"x" * 500 + b"</html>", "https://life.miraeasset.com/error.html#MO").startswith("오류 화면")
    assert judge("<title>서비스 점검</title> 서비스 일시 중단 기간".encode(), "https://www.lina.co.kr/x").startswith("점검")
    assert judge("<title>시스템 점검 안내 | NH</title><h1>시스템 점검으로 서비스가 잠시 중단</h1>".encode("euc-kr"), "https://x/").startswith("점검")
    assert judge(("<title>사고보험금 청구안내</title><li>시스템 점검 안내</li>" + "본문" * 100).encode(), "https://www.nhlife.co.kr/") is None   # 공지 목록 오탐
    assert judge(b"<script>location.href='/main.do'</script>", "https://www.hira.or.kr/") is None   # 넘겨 주는 첫 주소
    assert judge(b"%PDF-1.7 ...", "https://www.axa.co.kr/a.pdf") is None
    assert judge("<title>보험금 청구</title><p>청구 서류 안내 …</p>".encode() * 10, "https://www.samsungfire.com/") is None


if __name__ == "__main__":
    _self_check()
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(check, targets()))
    for n, u, why in rows:
        print(f"{'문제' if why else '정상'}\t{n}\t{why or ''}")
    bad = [r for r in rows if r[2]]
    print(f"\n정상 {len(rows) - len(bad)} · 문제 {len(bad)} / {len(rows)}곳")
    if bad and "--alert" in sys.argv:
        alert(bad)
