"""설계사 아침 소식 — 매일 아침 법제처에서 보험 법령·감독규정·판례·해석례의 새것을 찾아 '제목 + 한두 줄 + 원문 링크'로 만든다.

실행(글해줌 서버 cron 07:10):  python -X utf8 fpwatch.py --out /var/www/lawwatch
  --dry     아무것도 저장하지 않고 화면에만(텔레그램도 안 보냄)
  --no-ai   AI 없이(법제처가 준 제목·요지 그대로)
입력  config.json {"OC": 법제처 공동활용 키} — 저장소에 넣지 않는다. 자리: FPWATCH_CONFIG (기본 ../corp-lawwatch/config.json, 법인 감시기와 같은 키)
      .env        ANTHROPIC_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (글해줌 서버 .env 를 읽기만)
출력  OUT/fpwatch.json  소통FP 업무 도구 첫 화면이 읽는다(worker.js /api/news). 공개 정보만.
      state.json        이미 본 개정본·사건 번호, 지난 소식
원칙  - '새것인지'는 기계가 번호·날짜로 확정한다. AI(Haiku)는 제목과 한두 줄만 쓴다. 자세한 내용은 원문 링크로 보낸다.
      - 하루 AI 호출 AI_CAP 건까지. 넘치면 다음 날로 미룬다(본 것으로 표시하지 않음).
      - 법인 감시기(법인도구/lawwatch/lawwatch.py)와 같은 법제처 창구를 쓴다. 그쪽 파일·상태는 건드리지 않는다.
"""
import html, json, os, re, sys, time
from datetime import datetime, timedelta

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[1:]
DRY, NO_AI = "--dry" in ARGS, "--no-ai" in ARGS
OUT = ARGS[ARGS.index("--out") + 1] if "--out" in ARGS else os.path.join(HERE, "out")
CONFIG = os.environ.get("FPWATCH_CONFIG", os.path.join(HERE, "..", "corp-lawwatch", "config.json"))
ENV_FILE = os.environ.get("FPWATCH_ENV", "/home/ubuntu/blog-auto/.env")
STATE_FILE = os.path.join(HERE, "state.json")
NOW = datetime.now()
TODAY = NOW.strftime("%Y%m%d")
MODEL = "claude-haiku-5-5"
AI_CAP = 15            # 하루 AI 요약 최대 건수
LAW_WINDOW = 60        # 공포·발령 뒤 이 날수 안의 개정만 소식으로(시행 예정은 날짜 무관)
CASE_WINDOW = 120      # 판례·해석례: 처음 보는 것 중 이 날수 안
KEEP = 40              # 화면에 남기는 지난 소식 수

LAWS = ["보험업법", "보험업법 시행령", "보험업법 시행규칙", "금융소비자 보호에 관한 법률", "금융소비자 보호에 관한 법률 시행령",
        "보험사기방지 특별법", "상법"]
NOISY_LAWS = {"상법"}                       # 보험과 무관한 개정이 많다 → AI 가 관련 있다고 할 때만
RULES = ["보험업감독규정", "보험업감독업무시행세칙"]     # 행정규칙: 법제처가 개정이유 글을 주지 않는다(첨부 PDF) → 정해진 문장으로만
KEYWORDS = {"prec": ["보험금", "고지의무", "보험계약", "보험사기", "설명의무", "보험설계사", "보험모집"],
            "expc": ["보험업법", "금융소비자"]}
KIND = {"prec": "판례", "expc": "해석례"}
DETAIL_LINK = {"prec": "precInfoP.do?precSeq=", "expc": "expcInfoP.do?expcSeq="}   # 검색 화면이 아니라 상세 화면으로(법인 감시기 11/23 실측)
BANNED = re.compile(r"무조건|확실히|추천|100%|바랍니다")   # 단정·권유, 그리고 AI 가 덧붙이는 당부 문장. '최고'는 납입최고(催告)가 있어 넣지 않는다

arr = lambda x: [] if x is None else (x if isinstance(x, list) else [x])
nz = lambda s: re.sub(r"\s", "", s or "")
digits = lambda s: re.sub(r"\D", "", str(s or ""))
quote = requests.utils.quote


def ymd(s):
    s = digits(s)
    return f"{s[:4]}.{int(s[4:6])}.{int(s[6:8])}" if len(s) >= 8 else ""


def short(s, n):
    s = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def load_env(path):
    env = {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            m = re.match(r"\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m: env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env


ENV = load_env(ENV_FILE)
OC = json.load(open(CONFIG, encoding="utf-8"))["OC"] if os.path.exists(CONFIG) else ""
redact = lambda m: re.sub(r"OC=[^&\s'\"]+", "OC=***", str(m).replace(OC, "***") if OC else str(m))   # 오류 문구에 요청 주소(키)가 섞일 수 있다
def log(*a): print(" ".join(str(x) for x in a), flush=True)


def api(path, **params):
    """법제처 DRF. 응답이 JSON 이 아니면 예외(키·IP 문제 등)."""
    for attempt in range(3):
        try:
            r = requests.get("https://www.law.go.kr/DRF/" + path, params={"OC": OC, "type": "JSON", **params},
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
            time.sleep(0.15)
            return r.json()
        except ValueError:
            raise RuntimeError(redact(f"법제처 응답이 JSON 이 아님({path} {params.get('target')}): {r.text[:120]}"))
        except requests.RequestException as e:
            if attempt == 2: raise RuntimeError(redact(f"법제처 연결 실패({path}): {e}"))
            time.sleep(3)


def rows(j):
    """검색 응답에서 목록만. 한 건이면 dict 로 온다."""
    root = next(iter(j.values())) if j else {}
    if not isinstance(root, dict): return []
    lst = next((v for v in root.values() if isinstance(v, list)), None)
    return lst if lst is not None else arr(next((v for v in root.values() if isinstance(v, dict)), None))


# ---------------- 무엇이 새로 나왔나(기계가 확정) ----------------
def find_laws(seen):
    """현행본·시행예정본 중 처음 보는 것. 시행 예정이거나 공포 LAW_WINDOW 일 안이면 후보."""
    floor = (NOW - timedelta(days=LAW_WINDOW)).strftime("%Y%m%d")
    out = []
    for law in LAWS:
        named = lambda target, **kw: [x for x in rows(api("lawSearch.do", target=target, query=law, display=100, **kw)) if nz(x.get("법령명한글")) == nz(law)]
        cur = next((x for x in named("law") if x.get("현행연혁코드") == "현행"), None)
        if not cur: raise RuntimeError(f"현행 법령을 찾지 못함: {law}")
        fut = {}
        for x in named("eflaw", nw="2"):
            d = digits(x.get("시행일자"))
            if d > TODAY and (d not in fut or digits(x.get("공포일자")) > digits(fut[d].get("공포일자"))): fut[d] = x
        for x in [cur] + [fut[d] for d in sorted(fut)]:
            key = f"ver|{law}|{x['법령일련번호']}|{digits(x.get('시행일자'))}"
            if key in seen: continue
            soon = digits(x.get("시행일자")) > TODAY
            if soon or digits(x.get("공포일자")) >= floor: out.append({"key": key, "law": law, "x": x, "soon": soon})
            else: seen.add(key)                     # 오래된 현행본은 본 것으로만
    return out


def find_rules(seen):
    floor = (NOW - timedelta(days=LAW_WINDOW)).strftime("%Y%m%d")
    out = []
    for name in RULES:
        x = next((r for r in rows(api("lawSearch.do", target="admrul", query=name, display=20))
                  if nz(r.get("행정규칙명")) == nz(name) and r.get("현행연혁구분") == "현행"), None)
        if not x: raise RuntimeError(f"현행 행정규칙을 찾지 못함: {name}")
        key = f"rule|{name}|{x['행정규칙일련번호']}"
        if key in seen: continue
        seen.add(key)
        if digits(x.get("발령일자")) >= floor or digits(x.get("시행일자")) > TODAY: out.append({"key": key, "name": name, "x": x})
    return out


def find_cases(seen):
    floor = (NOW - timedelta(days=CASE_WINDOW)).strftime("%Y%m%d")
    found = {}
    for target, kws in KEYWORDS.items():
        for kw in kws:
            for x in rows(api("lawSearch.do", target=target, query=kw, display=20, sort="ddes")):
                if target == "prec": cid, no, day, name, court = x.get("판례일련번호"), x.get("사건번호"), x.get("선고일자"), x.get("사건명"), x.get("법원명") or x.get("데이터출처명")
                else: cid, no, day, name, court = x.get("법령해석례일련번호"), x.get("안건번호"), x.get("회신일자"), x.get("안건명"), x.get("회신기관명")
                key = f"case|{target}|{cid}"
                if not cid or key in seen or key in found: continue
                found[key] = {"key": key, "target": target, "id": str(cid), "no": no, "day": digits(day), "name": name or "", "court": court or ""}
    newly = []
    for key, c in found.items():
        if floor <= c["day"] <= TODAY: newly.append(c)
        else: seen.add(key)                         # 오래된 것(과 날짜가 미래로 잘못 든 것)은 본 것으로만
    return sorted(newly, key=lambda c: c["day"], reverse=True)


def case_detail(target, cid):
    try: d = api("lawService.do", target=target, ID=cid)
    except RuntimeError: return ""
    top = next(iter(d.values())) if len(d) == 1 and isinstance(next(iter(d.values())), dict) else d
    keys = {"prec": ["판시사항", "판결요지"], "expc": ["질의요지", "회답"]}[target]
    return short("\n".join(f"[{k}] {top.get(k)}" for k in keys if isinstance(top, dict) and top.get(k)), 2500)


# ---------------- AI: 제목과 한두 줄만 ----------------
SYSTEM = """당신은 보험설계사가 아침에 훑어보는 '아침 소식'의 편집자입니다.
받은 원문(개정이유, 판결·해석 요지)만 근거로 씁니다. 원문에 없는 사실·숫자·결론을 지어내지 않습니다.
- title: 30자 안쪽. 무슨 일인지 한눈에 보이게.
- summary: 존댓말로 한두 문장, 120자 안쪽. 쉬운 말로, 전문용어는 풀어서. 자세한 설명은 하지 않습니다(원문 링크가 따로 붙습니다).
  원문이 말한 사실만 씁니다. '참고하시기 바랍니다', '확인하시기 바랍니다' 같은 당부·조언 문장과 원문에 없는 추측을 덧붙이지 않습니다.
- 권유·단정 금지: '무조건', '확실히', '추천', '최고' 같은 낱말을 쓰지 않습니다. 상품 권유를 하지 않습니다.
- relevant: 보험설계사의 모집·영업, 계약 체결, 알릴(고지)의무, 설명의무, 보험금 청구 안내에 실제로 관련 있으면 true.
  국민건강보험·고용보험·산재보험 같은 사회보험 행정, 세금 사건, 회사 지배구조처럼 설계사 일과 먼 것은 false.
반드시 JSON 하나만 출력합니다: {"relevant": true/false, "title": "...", "summary": "..."}"""
_client = None


def ai(payload):
    """{"relevant","title","summary"} 또는 None(AI 없음·실패 — 소식은 원문 요지로 계속 나간다)."""
    global _client
    if NO_AI or not ENV.get("ANTHROPIC_API_KEY"): return None
    try:
        import anthropic
        if _client is None: _client = anthropic.Anthropic(api_key=ENV["ANTHROPIC_API_KEY"], timeout=60, max_retries=2)
        msg = _client.messages.create(model=MODEL, max_tokens=600, system=SYSTEM, thinking={"type": "disabled"},
                                      output_config={"effort": "low"}, messages=[{"role": "user", "content": payload}])
        m = re.search(r"\{.*\}", "".join(b.text for b in msg.content if b.type == "text"), re.S)
        out = json.loads(m.group(0))
        for k in ("title", "summary"):              # 프롬프트는 샌다 — 금지어 든 문장은 코드로 한 번 더 뺀다
            v = str(out.get(k) or "")
            if BANNED.search(v): v = " ".join(s for s in re.split(r"(?<=[.다요])\s+", v) if not BANNED.search(s))
            out[k] = v.strip()
        return out
    except Exception as e:
        log("  (AI 요약 실패 — 원문 요지로 대신)", type(e).__name__, redact(str(e)[:120]))
        return None


# ---------------- 소식 한 건 만들기 ----------------
def notice(key, kind, title, summary, ref, when, link, by_ai):
    return {"id": key, "date": NOW.strftime("%Y-%m-%d"), "kind": kind, "title": short(title, 60), "summary": short(summary, 220),
            "ref": ref, "when": when, "link": link, "ai": by_ai}


def from_law(c):
    law, x = c["law"], c["x"]
    try: body = api("lawService.do", target="eflaw", MST=x["법령일련번호"], efYd=digits(x.get("시행일자"))).get("법령")
    except RuntimeError: body = None
    why = short(re.sub(r'[\[\]"\\]', " ", json.dumps((body or {}).get("제개정이유") or "", ensure_ascii=False)), 3500)
    head = f"{law} {x.get('제개정구분명') or '개정'} (공포 {ymd(x.get('공포일자'))}, 시행 {ymd(x.get('시행일자'))})"
    if law in NOISY_LAWS and "보험" not in why: return None   # 넓은 법은 개정이유에 '보험'이 있을 때만(AI 판단에 맡기지 않는다 — 12/26 자기주식 개정이 섞였다)
    a = ai(f"[{'시행 예정' if c['soon'] else '개정'} 법령] {head}\n[개정이유·주요내용]\n{why}") if len(nz(why)) >= 30 else None
    if a is not None and not a.get("relevant"): return None
    if a is None and (law in NOISY_LAWS or x.get("제개정구분명") == "타법개정"): return None   # 관련성을 못 보면 넓은 법·남의 법 따라 고친 것은 내보내지 않는다
    return notice(c["key"], "시행 예정" if c["soon"] else "법 개정", (a or {}).get("title") or f"{law} {x.get('제개정구분명') or '개정'}",
                  (a or {}).get("summary") or f"{ymd(x.get('시행일자'))}{'부터 시행됩니다' if c['soon'] else ' 시행분으로 바뀌었습니다'}. 바뀐 내용은 원문에서 확인하세요.",
                  head, ymd(x.get("시행일자")), "https://www.law.go.kr/법령/" + quote(nz(law)), a is not None)


def from_rule(c):
    # ponytail: 개정 내용은 풀지 않는다(법제처가 이유 글을 안 줌). 풀려면 금융위·금감원 보도자료 수집을 붙일 것.
    name, x = c["name"], c["x"]
    who = x.get("소관부처명") or ""
    start = f" {ymd(x.get('시행일자'))}부터 시행됩니다." if x.get("시행일자") else ""
    return notice(c["key"], "감독규정", f"{name} {x.get('제개정구분명') or '개정'}",
                  f"{who}에서 {ymd(x.get('발령일자'))}에 {name}을 고쳤습니다.{start} 바뀐 조문은 원문의 개정문에서 확인하세요.",
                  f"{name} ({x.get('행정규칙종류') or ''}, 발령 {ymd(x.get('발령일자'))})", ymd(x.get("시행일자") or x.get("발령일자")),
                  "https://www.law.go.kr/행정규칙/" + quote(nz(name)), False)


def from_case(c):
    detail = case_detail(c["target"], c["id"])
    a = ai(f"[{KIND[c['target']]}] {c['no']} ({c['court']}, {ymd(c['day'])})\n[사건명·요지]\n{c['name']}\n{detail}")
    if a is not None and not a.get("relevant"): return None
    if a is None and "보험" not in c["name"]: return None      # AI 가 관련성을 못 보면 이름에 '보험'이 든 것만
    return notice(c["key"], KIND[c["target"]], (a or {}).get("title") or c["name"], (a or {}).get("summary") or (detail or c["name"]),
                  f"{c['no']} ({c['court']})".replace(" ()", ""), ymd(c["day"]),
                  "https://www.law.go.kr/LSW/" + DETAIL_LINK[c["target"]] + quote(c["id"]), a is not None)


def telegram(text):
    tok, chat = ENV.get("TELEGRAM_BOT_TOKEN"), ENV.get("TELEGRAM_CHAT_ID")
    if DRY or not tok or not chat: return
    try: requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", json={"chat_id": chat, "text": text, "parse_mode": "HTML"}, timeout=15)
    except requests.RequestException as e: log("  텔레그램 실패", type(e).__name__)   # 예외 문구엔 봇 토큰이 든 주소가 섞일 수 있다


def main():
    state = json.load(open(STATE_FILE, encoding="utf-8")) if os.path.exists(STATE_FILE) else {}
    seen, errors, new, budget = set(state.get("seen", [])), [], [], AI_CAP
    log(f"아침 소식 {NOW:%Y-%m-%d %H:%M} — 법령 {len(LAWS)}·감독규정 {len(RULES)}·주제어 {sum(len(v) for v in KEYWORDS.values())}")
    for label, find, make, uses_ai in (("법령", find_laws, from_law, True), ("감독규정", find_rules, from_rule, False), ("판례·해석례", find_cases, from_case, True)):
        try:
            cands = find(seen)
            log(f"  {label}: 새로 본 것 {len(cands)}건")
            for c in cands:
                if uses_ai and not NO_AI:
                    if budget <= 0: continue        # 남은 것은 다음 날(본 것으로 표시하지 않음)
                    budget -= 1
                n = make(c); seen.add(c["key"])
                if n: new.append(n)
        except Exception as e:
            log(f"  [오류] {label}:", redact(e)); errors.append(f"{label} 수집 실패")
    for n in new: log(f"  + [{n['kind']}] {n['title']} ({n['ref']}) {'AI' if n['ai'] else '원문'}")
    history = (new + [n for n in state.get("notices", []) if n["id"] not in {x["id"] for x in new}])[:KEEP]
    out = {"checkedAt": NOW.strftime("%Y-%m-%dT%H:%M:%S+09:00"), "ok": not errors, "notices": history, "errors": errors}
    if DRY:
        print(json.dumps(new, ensure_ascii=False, indent=1)); return
    os.makedirs(OUT, exist_ok=True)
    for path, data in ((os.path.join(OUT, "fpwatch.json"), out), (STATE_FILE, {"seen": sorted(seen), "notices": history, "lastRun": out["checkedAt"]})):
        json.dump(data, open(path + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(path + ".tmp", path)
    if errors: telegram("⚠️ <b>설계사 아침 소식</b> 수집 오류: " + html.escape(", ".join(errors)) + "\n서버 로그 fp-lawwatch/fpwatch.log 확인")
    log("끝")


def selftest():
    assert ymd("20270101") == "2027.1.1" and ymd("") == ""
    assert short("<b>가</b>  나\n다", 10) == "가 나 다" and short("가나다라마", 4) == "가나다…"
    assert rows({"S": {"totalCnt": "1", "law": {"a": 1}}}) == [{"a": 1}] and rows({"S": {"law": [1, 2]}}) == [1, 2] and rows({}) == []
    assert BANNED.search("무조건 됩니다") and BANNED.search("확인하시기 바랍니다.") and not BANNED.search("보장 내용이 바뀝니다. 납입 최고 뒤 해지")
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "--selftest" in ARGS else main()
