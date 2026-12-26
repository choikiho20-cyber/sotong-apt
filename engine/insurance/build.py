# -*- coding: utf-8 -*-
"""보험설계사 개인 홈페이지 빌드. (12/2 단독주택 「보험설계사 홈페이지」에서 sotong-apt 보험 단지로 이사)

config.json + content/*.md + templates/ -> dist/
부수 산출물: sitemap.xml, robots.txt, 심의체크리스트.txt
사용법: 세대 폴더에서 python -X utf8 build.py (연결 파일이 이 엔진을 부른다)
      짓고 올리기까지: python -X utf8 sotong-apt/engine/insurance/deploy.py <세대|all>
엔진(여기)=화면 틀·공용 그림·심의 규칙, 세대(units/<세대>)=config.json·content/·assets/(본인 사진·카톡 카드), 도구 원본=sotong-sites/보험도구(비공개)
"""
import hashlib
import json
import re
import secrets
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
TOOLS = ENGINE.parents[2] / "보험도구"               # 업무 도구 원본(비공개 저장소 insurance-tool): web/<도구>, product/(상품 설명 도구)
CORP_WEB = ENGINE.parents[2] / "법인도구" / "web"     # 상품 설명 도구가 빌리는 영상 엔진(motion.js·sfx) — 원본은 한 곳
ROOT = None      # 지금 짓는 세대 폴더 (use_unit 이 정한다)
DIST = None
sys.path.insert(0, str(ENGINE.parent))   # 단지 공용 부품(sec_headers·tool_gate·tool_protect·tool_pages), 12/2
# 무료 체험 문 문구(공용 tools_gate.js 의 자리) — 체험 세대(config tools_trial)에만 보인다
TRIAL_TEXT = {"what": "증권·영수증·가입설계서 PDF를 <b>2건까지</b> 직접 넣어 보실 수 있습니다. 넣은 서류는 이 기기 안에서만 처리되고 서버로 가지 않습니다.",
              "note": "저장한 정리표·제안서에는 「체험판」 표시가 들어가 실제 고객 상담에는 쓸 수 없습니다.", "privacy": "https://sotongmk.com/insurance"}


def use_unit(path):
    global ROOT, DIST
    ROOT = Path(path).resolve()
    DIST = ROOT / "dist"

# 한글 Windows 콘솔(cp949)에서 체크리스트 출력이 깨지거나 죽지 않도록
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# ---------- 미니 마크다운 변환 (의존성 없음) ----------
def inline(text):
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    return text


def md_to_html(md):
    html, para, ul, quote = [], [], [], []

    def flush():
        if para:
            html.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if ul:
            html.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in ul) + "</ul>")
            ul.clear()
        if quote:
            html.append("<blockquote><p>" + inline(" ".join(quote)) + "</p></blockquote>")
            quote.clear()

    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("### "):
            flush(); html.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("## "):
            flush(); html.append(f"<h2>{inline(s[3:])}</h2>")
        elif s == "---":
            flush(); html.append("<hr>")
        elif s.startswith("> "):
            if para or ul:
                flush()
            quote.append(s[2:])
        elif s.startswith("- "):
            if para or quote:
                flush()
            ul.append(s[2:])
        else:
            if ul or quote:
                flush()
            para.append(s)
    flush()
    return "\n".join(html)


def parse_post(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    meta = {}
    body = raw
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
        body = m.group(2)
    meta["slug"] = path.stem
    meta["label"] = path.name
    meta["html"] = body if meta.get("format") == "html" else md_to_html(body)   # 관리 화면에서 쓴 글은 HTML
    meta["text"] = body
    return meta


# ---------- 심의 체크리스트 (지시서 8-3) ----------
def compliance_check(posts, insurers, affiliation=""):
    names = [i["name"] for i in insurers["life"] + insurers["general"]]
    rules = [
        # 목록이 비면 "|".join이 빈 문자열이 되어 모든 줄에 걸린다. (?!)는 절대 매칭되지 않는 패턴.
        ("보험사명 미포함", "|".join(map(re.escape, names)) or r"(?!)"),
        ("수익률·환급률 표현 없음", r"수익률|환급률"),
        ("보장 결과 단정 표현 없음", r"받으실 수 있습니다|보장해 드립|보장됩니다|확실히 받|무조건 받"),
        ("타사 비교 표현 없음", r"타사|다른 보험사보다"),
        ("최상급 표현 없음", r"1위|최고|최상급|유일한|업계 최|상위 ?\d+ ?%"),
        # 금감원이 '보험 리모델링' 광고를 부당 승환계약 유도로 지목해 왔다. 원칙("무조건 해지를 권하지 않습니다")과도 부딪힌다.
        ("승환 유도 표현 없음", r"리모델링|갈아타"),
        # 만족도·성공률 같은 비율은 실제 고객이어도 근거 자료 없이는 심의에서 반려된다.
        ("근거 없는 만족도·비율 표현 없음", r"만족도|성공률|승인률|지급률"),
    ]
    manual = [
        "상품명 미포함",
        "인용 자료 출처 표기됨",
        "사례: 고객 동의를 받았고 이름·병원·날짜 등 식별정보가 없음",
        "사례: 지급 금액을 단정하거나 같은 결과를 약속하는 표현이 없음",
    ]

    lines = [f"심의 제출용 자동 점검 결과  ({date.today().isoformat()} 빌드)", "=" * 40, ""]
    ok = True
    for label, pattern in rules:
        hits = []
        for p in posts:
            for i, line in enumerate(p["text"].splitlines(), 1):
                if re.search(pattern, line):
                    hits.append(f"    {p['label']} {i}행: {line.strip()[:60]}")
            head = " ".join(p.get(k, "") for k in ("title", "description"))   # 제목·요약은 첫 화면 목록에도 찍힌다(법인과 같게, 12/2)
            if head and re.search(pattern, head):
                hits.append(f"    {p['label']} 제목/요약: {head[:60]}")
        if hits:
            ok = False
            lines.append(f"[X] {label} — 위반 {len(hits)}건")
            lines.extend(hits)
        else:
            lines.append(f"[O] {label}")
    if affiliation:
        lines.append("")
        lines.append(f"[!] 소속사명 표기 (의도적) — {affiliation}")
        lines.append("    노출 위치: 히어로 상단 뱃지, '이 사람은 누구인가' 소속란")
        lines.append("    소속 표기 자체는 금지 사항이 아닙니다. 오히려 금소법은 '소비자가 광고에서")
        lines.append("    보험회사를 올바르게 인지하는 것을 방해하는 행위'를 금지행위로 두고 있습니다.")
        lines.append("    다만 이 페이지는 업무광고이므로 소속사 준법감시인 확인(심의필)을 받아")
        lines.append("    번호를 config.json의 review_no에 기재하십시오. 회사 내부 브랜드 사용 규정은 별도 확인.")
        lines.append("    (회사가 표기 불가로 회신하면 affiliation을 비우고 재빌드 — 뱃지·소속란에서 함께 사라집니다)")

    lines.append("")
    lines.append("-- 자동 판정 불가, 발행 전 직접 확인 --")
    for label in manual:
        lines.append(f"[ ] {label}")
    lines.append("")
    lines.append("※ 본 점검은 심의 통과를 보장하지 않으며, 심의에 걸리기 쉬운 표현을 걸러주는 보조 도구입니다.")
    return "\n".join(lines), ok


# ---------- 고객에게 요청할 준비물 (대표가 대신 못 하는 것만) ----------
def client_todo(cfg, root):
    """설계사 본인만 줄 수 있는 항목을 추려 카톡에 붙여넣을 안내문을 만든다.

    한 번에 다 물어봐야 왕복이 한 번으로 끝난다. 지시서 4-1 '1건당 30분'은
    작업 시간이 아니라 대기 시간 때문에 깨진다.
    """
    hero = any((root / "assets" / f"hero{e}").exists() for e in (".webp", ".jpg", ".jpeg", ".png"))
    need = []
    if "xxxxxx" in cfg.get("kakao_url", ""):
        need.append((
            "카카오톡 오픈채팅 링크",
            "카톡 > 채팅 탭 > 오른쪽 위 [+] > 오픈채팅 > '1:1 채팅방' 선택\n"
            "     > 이름은 '보험 상담 문의' 정도로 > 완료 > 만들어진 방에서 링크 복사\n"
            "     ※ 본인 프로필 사진과 친구목록은 상대에게 보이지 않습니다\n"
            "     ※ 평소 쓰시는 카톡에서 그대로 알림 받고 답장하시면 됩니다",
        ))
    if not str(cfg.get("years", "")).strip():
        need.append(("보험 일 시작하신 연도", "예) 2011년 — 홈페이지에 '지역에서 O년'으로 들어갑니다"))
    if "(" in cfg.get("registration_no", ""):
        need.append((
            "설계사 등록번호",
            "보험증권이나 상품설명서의 '설계사 정보'란에 적혀 있습니다\n"
            "     ※ 고객이 협회 사이트에서 직접 조회해 볼 수 있게 하는 용도입니다",
        ))
    if not cfg.get("same_as"):
        need.append(("운영 중인 블로그·인스타·유튜브 주소", "있는 것만 주소 그대로 보내 주세요(없으면 '없음')\n"
                     "     ※ 검색엔진과 AI가 홈페이지와 같은 사람으로 묶어서 이름 검색에 함께 나옵니다"))
    if not hero:
        need.append(("사진 1장", "세로로 찍은 상반신 사진. 밝은 곳에서 찍은 것이면 좋습니다"))
    if cfg.get("credentials_are_samples") and (cfg.get("badges") or cfg.get("stats")):
        need.append((
            "자격·숫자 (있는 것만)",
            "MDRT·우수인증설계사 등 보유한 자격, 누적 상담 건수·청구 도와드린 건수 같은 숫자\n"
            "     ※ 근거를 댈 수 있는 것만 올라갑니다. 없으면 빼고 만듭니다\n"
            "     ※ 지금은 예시 숫자가 들어가 있고 화면에 '예시' 표시가 붙어 있습니다",
        ))
    if "(" in cfg.get("agency_name", "(") or "(" in cfg.get("agency_reg_no", "("):
        need.append((
            "소속 대리점 이름과 대리점 등록번호",
            "위촉계약서나 회사 전산의 '소속 정보'에 있습니다\n"
            "     ※ 홈페이지 맨 아래 의무 표시란에 들어갑니다. 회사 준법감시 표준 문구가 있으면 같이 주세요",
        ))
    if "(" in cfg.get("review_no", "") or not cfg.get("review_no"):
        need.append((
            "준법감시 확인필 번호와 유효기간",
            "홈페이지를 회사 준법감시에 심의 요청하면 받는 번호입니다\n"
            "     ※ 심의 제출용 점검표는 저희가 만들어 드립니다",
        ))
    if not any(l.get("url") for l in cfg.get("tools_links", []) if l.get("group") == "전산"):
        need.append(("소속 회사 전산 주소 (있으면)", "업무 도구 화면에 바로가기로 넣어 드립니다. 주소만 주세요\n"
                     "     ※ 아이디·비밀번호는 받지 않습니다. 로그인은 그 사이트에서 직접 하시면 됩니다"))
    if cfg.get("cases_are_samples"):
        need.append((
            "청구 도와주신 사례 2~3건",
            "어떤 상황이었고 어떻게 처리하셨는지만 편하게 말씀해 주시면 정리해서 씁니다\n     ※ 고객 이름·병원명·날짜는 빼고, 게시해도 되는지 그분 동의만 받아 주세요\n     ※ 지금은 예시 3건이 올라가 있고 화면에 '예시' 표시가 붙어 있습니다",
        ))

    name = cfg.get("name", "고객")
    lines = [f"[{name} 님께 보낼 안내 — 카톡에 그대로 붙여넣으세요]", ""]
    lines += [f"{name} 님, 홈페이지는 이미 만들어 두었습니다.",
              "보시고 아래 것만 채우면 바로 공개됩니다.", ""]

    if need:
        lines += [f"■ {name} 님이 직접 해주셔야 하는 것 ({len(need)}가지)",
                  "   — 저희가 대신 할 수 없는 것들입니다", ""]
        for i, (title, how) in enumerate(need, 1):
            lines += [f"{i}. {title}", f"     {how}", ""]
    else:
        lines += ["■ 직접 해주실 것: 없습니다. 모두 받았습니다.", ""]

    lines += [
        "■ 권한만 주시면 저희가 해드리는 것",
        "   · 카카오톡 채널 개설·운영 → 채널 관리자로 초대만 해주시면 됩니다",
        "   · 구글 검색 등록 → 사용자 추가만 해주시면 됩니다",
        "   · 도메인 구입·연결·보안인증서 → 저희가 처리합니다",
        "   ※ 비밀번호는 알려주지 않으셔도 됩니다. 권한 초대만으로 다 됩니다.",
        "",
        "■ 저희가 알아서 하는 것 (신경 쓰지 않으셔도 됩니다)",
        "   · 홈페이지 제작·배포·보안인증서",
        "   · 글 작성, 검색엔진 등록 파일, 카톡 공유 명함 이미지",
        "   · 홈페이지 문의는 설계사님 폰에 문자로 바로 도착 (PC에서 남긴 문의도 QR로 문자 연결)",
        *(["   · 문의 추적과 매달 결과 리포트 발송"] if cfg.get("track_url") else []),
        "   · 심의 제출용 점검표 자동 작성",
        "",
    ]

    lines += ["-" * 46, "[대표님 확인용 — 고객 발송 시 이 아래는 지울 것]", ""]
    lines.append(f"  고객이 직접 해야 할 것: {len(need)}건")
    lines.append(f"  도메인: {'미정 — site_url 수정 필요' if 'example.com' in cfg.get('site_url','') else '설정됨'}")
    lines.append(f"  문의 추적: {'꺼짐 — track_url 설정 필요' if not cfg.get('track_url') else '켜짐'}")
    lines.append(f"  소속사명 표기: {cfg.get('affiliation') or '(비표기)'} — 심의 승인 확인 필요")
    lines += [
        "",
        "  [계정 취급 원칙 — 지시서 5-1 / 12장]",
        "   절대 받지 말 것: 보험사 전산 계정, 금융 계정, 카톡 개인 비밀번호",
        "     → 사고 시 전적 책임. 자동 로그인은 구현 금지 항목.",
        "   권한 초대로 대체할 것: 카카오톡 채널, 구글 서치콘솔",
        "   비밀번호가 꼭 필요하면: 고객 PC에서 고객이 직접 로그인 (대행 보관 금지)",
    ]
    return "\n".join(lines), len(need)


def _kakao_buttons(url, sample=False):
    """카톡 주소가 준비됐을 때만 버튼 HTML을 만든다 (자리표시자면 빈 문자열).
    견본(sample)은 SNS 아이콘과 같은 규칙: 카카오 채널 홈으로 걸어 버튼 자리를 보여 주고, 계약 때 본인 주소로 바뀐다."""
    ready = bool(url) and "xxxxxx" not in url
    note = ""
    if not ready and sample:
        url, ready = "https://pf.kakao.com", True
        note = ' title="예시 · 실제 페이지에는 설계사 본인 카카오톡 채널 주소가 들어갑니다"'
    def btn(cls, label):
        if not ready:
            return ""
        return (f'<a class="btn {cls}" href="{url}" target="_blank" rel="noopener"{note} '
                f'data-ev="kakao">{label}</a>')
    return {
        "kakao_btn_contact": btn("btn-kakao", "카카오톡 상담"),
        # 하단 플로팅 바는 노란 칸이 비면 균형이 깨지므로, 카톡이 없을 땐 문의 폼으로 보낸다.
        "kakao_btn_float": btn("btn-kakao", "카톡으로 바로 묻기") or
                           '<a class="btn btn-kakao" href="#contact">문의 남기기</a>',
        "kakao_btn_article": btn("btn-kakao", "카톡으로 물어보기"),
        # 첫 화면 세 번째 버튼(11/21 대표님): 증권 사진만 보내도 상담이 된다는 걸 버튼 글자로 말한다(A7).
        # 파일 업로드 칸을 두지 않는 이유: 증권은 민감정보라 서버에 남기지 않고 설계사 카톡으로만 받는다.
        "kakao_btn_hero": btn("btn-kakao", "카톡으로 증권 사진 보내기") or
                          '<a class="btn btn-kakao" href="#contact">증권 사진으로 상담 문의</a>',
    }


# 11/21 대표님: "옆쪽에 네이버·블로그·인스타·유튜브 아이콘 — 있으면 두고 없으면 지우고".
# config same_as 의 주소를 보고 어느 서비스인지 알아내 아이콘을 만든다. 모르는 주소는 링크 아이콘.
# 견본(credentials_are_samples)이고 same_as 가 비어 있으면 서비스 첫 화면으로 가는 예시 아이콘을 보여 준다 — JSON-LD sameAs 에는 넣지 않는다(지어낸 주소 금지).
SNS = [  # (이름, class 열쇠, 주소 패턴, 아이콘 SVG path · 24x24) — 색은 style.css .sns-<열쇠> (11/21 대표님: 네이버는 녹색, 인스타·유튜브는 그 회사 색)
    ("네이버 블로그", "naver", r"blog\.naver\.com", '<path d="M3 3h18v18H3z" fill="none"/><path d="M13.6 12.4 10.3 7.5H7v9h3.4v-4.9l3.3 4.9H17v-9h-3.4z"/>'),
    ("인스타그램", "instagram", r"instagram\.com", '<rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.3" cy="6.7" r="1.2"/>'),
    ("유튜브", "youtube", r"youtube\.com|youtu\.be", '<path d="M22 8.2a2.6 2.6 0 0 0-1.8-1.8C18.6 6 12 6 12 6s-6.6 0-8.2.4A2.6 2.6 0 0 0 2 8.2 27 27 0 0 0 1.6 12 27 27 0 0 0 2 15.8a2.6 2.6 0 0 0 1.8 1.8c1.6.4 8.2.4 8.2.4s6.6 0 8.2-.4a2.6 2.6 0 0 0 1.8-1.8c.3-1.3.4-2.5.4-3.8s-.1-2.5-.4-3.8zM9.9 14.9V9.1l5.4 2.9z"/>'),
    ("스레드", "threads", r"threads\.(net|com)", '<path d="M12.2 2C6.6 2 3.6 5.6 3.6 12c0 6.3 3 10 8.6 10 4.1 0 7-2.2 7.7-5.6l-2.3-.5c-.5 2.3-2.4 3.8-5.4 3.8-4 0-6.2-2.7-6.2-7.7S8.2 4.3 12.2 4.3c3.3 0 5.5 1.8 6.1 4.9l-2.4-.2c-.4-1.3-1.6-2.1-3.3-2.1-2.2 0-3.6 1.3-3.7 3.4h2.4c.1-.9.6-1.3 1.3-1.3 1 0 1.5.6 1.6 1.7-1-.1-1.9-.1-2.7.1-2.1.4-3.3 1.7-3.2 3.4.1 1.9 1.6 3.1 3.7 3.1 2.5 0 4.1-1.6 4.5-4.5l.1-.9c.9.6 1.4 1.5 1.4 2.6h2.4c0-2.3-1.3-4-3.5-4.8V9c0-4.3-2.6-7-6.7-7zm.5 12.3c-.4 1.3-1.2 2-2.3 2-1 0-1.5-.5-1.5-1.1 0-.7.6-1.2 1.6-1.4.7-.1 1.5-.1 2.3 0z"/>'),
    ("페이스북", "facebook", r"facebook\.com|fb\.com", '<path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.5-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4v2.2H7.8v3h2.6V21z"/>'),
    ("카카오톡 채널", "kakao", r"pf\.kakao\.com|open\.kakao\.com", '<path d="M12 3C6.5 3 2 6.4 2 10.6c0 2.7 1.8 5 4.5 6.4L5.4 21l4.6-3c.6.1 1.3.2 2 .2 5.5 0 10-3.4 10-7.6S17.5 3 12 3z"/>'),
    ("티스토리", "tistory", r"tistory\.com", '<circle cx="12" cy="5.5" r="2.5"/><circle cx="5.5" cy="5.5" r="2.5"/><circle cx="18.5" cy="5.5" r="2.5"/><circle cx="12" cy="12" r="2.5"/><circle cx="12" cy="18.5" r="2.5"/>'),
]
SNS_SAMPLE = ["https://blog.naver.com", "https://www.instagram.com",
              "https://www.youtube.com/channel/UCnfs9nIHXNTG4rj3F09YXuQ"]   # 11/23 대표님: 견본 유튜브 아이콘은 우리 채널로


def _sns_icons(cfg):
    urls = [u for u in cfg.get("same_as", []) if u]
    sample = not urls and cfg.get("credentials_are_samples")
    if sample:
        urls = SNS_SAMPLE
    out = []
    for u in urls:
        name, key, path = "바깥 링크", "link", '<path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1" fill="none" stroke="currentColor" stroke-width="2"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1" fill="none" stroke="currentColor" stroke-width="2"/>'
        for n, k, pat, p in SNS:
            if re.search(pat, u):
                name, key, path = n, k, p
                break
        label = f"{cfg['name']} {name}" + (" (예시 · 실제 페이지에는 본인 주소가 들어갑니다)" if sample else "")
        out.append(f'<a class="sns sns-{key}" href="{u}" target="_blank" rel="noopener" aria-label="{label}" title="{label}">'
                   f'<svg viewBox="0 0 24 24" aria-hidden="true">{path}</svg></a>')
    return "".join(out)


# 11/23 대표님: "어떤 업무 단추인지 알 수 있게 색과 모션 그래픽" — 업무 도구 칸마다 색·움직이는 그림·한 줄 설명
_TOOL_SEC = {
    "상품 설명": ("teal", "자료를 넣으면 고객 설명용 PPT와 영상이 나옵니다",
              '<rect x="3" y="5" width="18" height="13" rx="2"/><path class="i-play" d="M10 9v5l4.5-2.5z"/><path d="M8 21h8"/>'),
    "실손 계산": ("blue", "영수증을 넣으면 세대별 예상 보험금과 계산 근거가 나옵니다",
              '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><g class="i-bar b1"><path d="M8.5 12h1M8.5 15.5h1"/></g><g class="i-bar b2"><path d="M11.5 12h1M11.5 15.5h1"/></g><path class="i-pulse-plus" d="M15.5 11v5M13 13.5h5"/>'),
    "상품 비교": ("indigo", "가입설계서 1개는 한 장 요약, 여러 개는 나란히 비교, 카톡 글까지",
              '<rect x="3" y="5" width="8" height="14" rx="1.5"/><rect x="13" y="5" width="8" height="14" rx="1.5"/><g class="i-bar b1"><path d="M5.5 12h3"/></g><g class="i-bar b2"><path d="M15.5 10h3M15.5 13h3"/></g>'),
    "질병·치료비 상담": ("pink", "병명을 검색하면 치료 흐름·비용 예시·산정특례가 한 장에",
                  '<path d="M12 3a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V7a4 4 0 0 1 4-4z"/><path d="M12 13v8M8 17h8"/><path class="i-pulse-plus" d="M4 9h3M17 9h3"/>'),
    "알릴의무 정리": ("orange", "심평원 진료기록 PDF를 넣으면 청약서 질문별 검토 후보가 나옵니다",
                '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 8h8M8 11.5h8"/><g class="i-bar b1"><path d="M8 15h3"/></g><path class="i-scan" d="M13 15.5l1.5 1.5 3-3"/>'),
    "보험금 청구": ("teal", "고객 정보를 한 번 넣으면 보험사 청구서가 전부 채워집니다",
               '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 15.5h4"/><g class="i-pen"><path d="M13.5 19.5l4.5-4.5 1.6 1.6-4.5 4.5H13.5z"/></g>'),
    "보장 정리": ("green", "증권 PDF를 넣으면 갈래별 한 장 정리표가 나옵니다",
              '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 10h16M10 10v10"/><path class="i-page" d="M13 14h4M13 17h3"/>'),
    "홈페이지 관리": ("indigo", "글·사진·첫 화면·연락처를 직접 고칩니다",
                '<rect x="3" y="4" width="18" height="15" rx="2"/><path d="M3 8h18"/><g class="i-pen"><path d="M13.5 17.5l5-5 1.8 1.8-5 5H13.5z"/></g>'),
    "광고 성적표": ("orange", "광고별 방문·문의 수를 봅니다",
               '<path d="M4 20h16"/><rect class="i-bar b1" x="6" y="12" width="3" height="8" rx="1"/><rect class="i-bar b2" x="10.5" y="8" width="3" height="12" rx="1"/><rect class="i-bar b3" x="15" y="5" width="3" height="15" rx="1"/>'),
    "광고용 페이지": ("pink", "광고에 붙일 한 장짜리 페이지 주소입니다",
                '<path d="M4 10v4h3l6 4V6L7 10z"/><path class="i-wave w1" d="M16 9.5a3.5 3.5 0 0 1 0 5"/><path class="i-wave w2" d="M18.5 7a7 7 0 0 1 0 10"/>'),
    "전산": ("slate", "소속 회사 전산 바로가기",
           '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M9 20h6M12 16v4"/><path class="i-scan" d="M6 8h12"/>'),
    "고객·청구 관리": ("teal", "고객·계약·상담 기록과 청구 진행을 이 기기 안에 — 만기·생일 알림, 백업",
                 '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path class="i-page" d="M15 5h5M15 9h5M15 13h3"/><path class="i-scan" d="m17 17 1.5 1.5 3-3"/>'),
    "계산기": ("orange", "후유장해 보험금(지급률 합산)과 면책·감액·시효 날짜를 바로",
             '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8"/><g class="i-bar b1"><path d="M8.5 12h1M8.5 15.5h1"/></g><g class="i-bar b2"><path d="M11.5 12h1M11.5 15.5h1"/></g><path class="i-pulse-plus" d="M15.5 11v5M13 13.5h5"/>'),
    "문구": ("pink", "안부·생일·만기·청구 안내 문구를 이름만 넣어 복사 — 광고는 법 틀 자동",
           '<path d="M4 5h16v11H9l-5 4z"/><path class="i-page" d="M8 9h8M8 12h5"/>'),
    "상담 도우미": ("indigo", "고객 상황을 적으면 상담 흐름·질문·보장 우선순위·예상 반론을 정리",
               '<circle cx="12" cy="12" r="8"/><path class="i-pulse-plus" d="M12 8v4l3 2"/>'),
    "녹취 정리": ("green", "상담 녹음을 이 기기 안에서 글자로 바꿔 요약·할 일·코칭으로",
              '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v4M9 21h6"/><path class="i-wave w1" d="M19 8a4 4 0 0 1 0 6"/>'),
    "실무 링크": ("slate", "조회·공시·법령 사이트 바로가기",
              '<path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>'),
    "자료": ("green", "협회 공시실·금감원 자료실입니다",
           '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5"/><path class="i-page" d="M9 7h7M9 10h5"/>'),
    "숨은 보험금": ("green", "고객 상황을 고르면 안 찾아간 보험금·환급금 중 확인할 것과 하는 법이 나옵니다",
               '<circle cx="11" cy="11" r="6"/><path d="M15.5 15.5L21 21"/><path class="i-pulse-plus" d="M11 8v6M8 11h6"/>'),
}
# 12/11 메뉴마다 자료 흐름 배지(인스랩은 「고객 파일은 내 브라우저 안에서만」을 앞세움) — AI 서버로 가는 메뉴와 기기 안에서 끝나는 메뉴를 한눈에
_FLOW_AI = {"상품 설명", "상품 비교", "보장 정리", "상담 도우미", "녹취 정리"}   # /tools/api/* 로 글을 보낸다(보장·비교는 이름을 가린 뒤)
_FLOW_DEVICE = {"실손 계산", "알릴의무 정리", "보험금 청구", "질병·치료비 상담", "고객·청구 관리", "계산기", "문구", "숨은 보험금"}


def _tool_sections(html):
    """「<h2>제목</h2>…」 덩어리를 색·그림이 붙은 칸으로 감싼다."""
    out = []
    for i, part in enumerate(html.split("<h2>")[1:]):
        title, rest = part.split("</h2>", 1)
        color, desc, svg = _TOOL_SEC.get(title, ("slate", "", '<circle cx="12" cy="12" r="8"/>'))
        flow = ('<span class="flow f-ai" title="넣은 글·문서가 AI 서버로 갑니다. 고객 이름·연락처는 넣기 전에 지우세요">AI 서버로 보냄</span>' if title in _FLOW_AI
                else '<span class="flow f-dev" title="넣은 파일·기록이 이 기기 밖으로 나가지 않습니다">기기 안에서만</span>' if title in _FLOW_DEVICE else "")
        out.append(f'<section class="tsec t-{color}" id="{title.replace(" ", "-")}" style="--d:{i * 70}ms"><div class="tsec-hd">'
                   f'<span class="tico" aria-hidden="true"><svg viewBox="0 0 24 24">{svg}</svg></span>'
                   f'<div><h2>{title}{flow}</h2>{f"<p>{desc}</p>" if desc else ""}</div></div>{rest}</section>')
    return "".join(out)


def _topnav(cfg, root=""):
    """위쪽 고정 메뉴(11/21 대표님: "블로그를 쉽게 찾아야지"). 첫 페이지 칸으로 바로 가는 링크 4개 + SNS 아이콘.
    글·블로그 페이지에서는 root="../"/"" 로 첫 페이지의 칸을 가리킨다. 광고용 한 장 페이지에서는 landing()이 떼어 낸다."""
    # 11/23 대표님: 블로그에서 「청구 도움·자주 묻는 질문·상담 문의」가 먹통 — "#claim" 이 블로그 페이지 안을 찾았다. 첫 페이지("./")의 칸으로 보낸다
    items = [("청구 도움", f"{root}./#claim"), ("블로그", f"{root}blog.html"), ("자주 묻는 질문", f"{root}./#faq"), ("상담 문의", f"{root}./#contact")]
    links = "".join(f'<a href="{h}">{t}</a>' for t, h in items)
    return (f'<nav class="topnav" aria-label="메뉴"><a class="topnav-home" href="{root}./"><span class="topnav-role">보험설계사 </span><b>{cfg["name"]}</b></a>'
            f'<div class="topnav-links">{links}</div></nav>')


def _sns_dock(cfg):
    """SNS 아이콘을 화면 오른쪽에 세로로 띄운다(11/21 대표님: "중간에서 둥둥 떠다니게, 화면 움직이면 한 박자 늦게 따라오게").
    assets/sns-dock.js 가 스크롤 때 살짝 끌려갔다 제자리로 돌아오는 움직임을 준다. 주소가 없으면 독 자체가 안 나온다."""
    icons = _sns_icons(cfg)
    return f'<div class="sns-dock" aria-label="블로그·SNS 바로가기"><div class="sns-dock-in">{icons}</div></div>' if icons else ""


def _disclosure(cfg):
    """모든 페이지 맨 아래 의무 표시란. 업무광고에서 심의 담당이 먼저 찾는 항목을 한곳에 모은다."""
    notice = cfg.get("agent_notice") or (
        "보험설계사는 보험계약 체결 권한이 없으며, 보험계약의 체결 여부는 보험회사가 결정합니다. "
        "보험 계약 체결 전 상품설명서와 약관을 반드시 확인하시기 바랍니다.")
    # 샘플 값은 설명문 대신 자리 모양(○○)으로 보여 준다. 괄호 안에 괄호가 겹치면 심의 담당 눈에 엉성해 보인다.
    def v(key, shape):
        val = cfg.get(key) or ""
        return f"{shape} (샘플)" if not val or "샘플" in val else val
    rows = [
        f'소속 보험대리점: {v("agency_name", "○○보험대리점")} · 대리점 등록번호 {v("agency_reg_no", "제○○○○○○○○호")}',
        f'보험설계사 {cfg["name"]} · 협회 등록번호 {v("registration_no", "○○○○○○○○○○")}',
        notice,
        "기존 보험계약을 해지하고 새로운 보험계약을 체결하는 과정에서 질병 이력, 연령 증가 등으로 가입이 거절되거나 "
        "보험료가 인상될 수 있으며, 보장 제한 등 불이익이 발생할 수 있습니다.",
        f'준법감시인 확인필 {v("review_no", "제○○○○-○○○호")} · 유효기간 {v("review_valid", "○○○○.○○.○○ ~ ○○○○.○○.○○")}',
    ]
    return ('<div class="disclosure">' + "".join(f"<p>{r}</p>" for r in rows) +
            '<p><a href="{{root}}privacy.html">개인정보처리방침</a></p></div>')


def img_wh(src):
    """이미지 실제 크기를 width/height 속성으로 — 사진이 늦게 떠도 화면이 밀리지 않게(CLS). SVG·없는 파일은 생략."""
    try:
        from PIL import Image
        p = ROOT / src
        w, h = Image.open(p if p.exists() else ENGINE / src).size   # 세대 사진이 없으면 엔진 기본 그림(hero.svg)
        return f' width="{w}" height="{h}"'
    except Exception:
        return ""


# ---------- 렌더 ----------
# 12/26 스타일 파일 주소에 내용 지문을 붙인다. sotongfp.com 은 스타일을 손님 브라우저에 4시간 붙잡아 두어서,
# 화면(HTML)만 새것이고 스타일은 옛것인 채로 깨져 보였다. 스타일을 고치면 주소가 바뀌어 곧바로 새것을 받는다.
CSS_VER = hashlib.md5((ENGINE / "assets" / "style.css").read_bytes()).hexdigest()[:8]


def render(template, mapping):
    for k, v in mapping.items():
        template = template.replace("{{" + k + "}}", str(v))
    template = template.replace('assets/style.css"', f'assets/style.css?v={CSS_VER}"')
    leftover = re.findall(r"{{\w+}}", template)
    if leftover:
        sys.exit(f"치환 안 된 자리표시자: {leftover}")
    return template


# 광고용 한 장 페이지 (11/18 대표님: "이 페이지만 따로 빼서 그 주소로 광고를 돌릴 수 있게").
# 첫 페이지를 다 지은 뒤 그 HTML에서 필요한 칸만 남긴다 → 첫 페이지 템플릿 한 곳만 고치면 랜딩도 같이 바뀐다.
# 주소 /claim · /orphan. 문의 문자 머리에 페이지 이름과 광고 꼬리표(?a=…)가 붙는다(track.js).
LANDINGS = {}   # 내용은 config.json 「landings」 — 새 광고 페이지 = 거기에 한 덩어리 더하기(코드 수정 없음, 심의 점검도 같이 받음)


def landing(index, slug, lp, cfg, site, faq_jsonld):
    h = index
    def swap(a, b):
        nonlocal h
        assert h.count(a) == 1, (slug, a[:60])
        h = h.replace(a, b)
    secs = {m.group(1): m.group(0) for m in re.finditer(r'<section class="sec[^"]*" id="(\w+)">.*?</section>', h, re.S)}
    title = f'{lp["h1"]} — {cfg["region"]} 보험설계사 {cfg["name"]}'
    swap(re.search(r"<title>.*?</title>", h).group(0), f"<title>{title}</title>")
    swap(re.search(r'<meta name="description" content="[^"]*">', h).group(0), f'<meta name="description" content="{lp["desc"]}">')
    swap(re.search(r'<meta property="og:description" content="[^"]*">', h).group(0), f'<meta property="og:description" content="{lp["desc"]}">')   # 11/23 카톡 미리보기 설명도 광고 페이지 것으로
    swap(f'<link rel="canonical" href="{site}/">', f'<link rel="canonical" href="{site}/{slug}">')
    swap(f'<meta property="og:url" content="{site}/">', f'<meta property="og:url" content="{site}/{slug}">')
    h = h.replace(f'content="{cfg.get("og_title") or ""}"', f'content="{title}"') if cfg.get("og_title") else h
    swap(f'<script type="application/ld+json">{faq_jsonld}</script>', "")   # 이 페이지엔 질문 목록이 없다
    swap("<body data-track=", f'<body data-page="{lp["label"]}" data-track=')
    # 광고 페이지는 칸을 골라 남기므로 메뉴가 가리키는 칸이 없을 수 있다 → 메뉴를 뗀다(광고는 한 길로만 가는 게 맞다)
    swap(re.search(r'<nav class="topnav".*?</nav>', h, re.S).group(0), "")
    # 제목 한 개 규칙: 이름은 글자로 내리고, 광고 문장을 첫 화면 제목(h1)으로
    name_h1 = re.search(r'<h1 class="name"[^>]*>.*?</h1>', h).group(0)
    swap(name_h1, name_h1.replace("<h1", "<p", 1).replace("</h1>", "</p>"))
    swap(re.search(r'<p class="tagline">.*?</p>', h).group(0), f'<h1 class="tagline">{lp["h1"]}</h1><p class="lp-desc">{lp["desc"]}</p>')
    main = re.search(r"<main>.*?</main>", h, re.S).group(0)
    swap(main, "<main>\n" + "\n".join(secs[k] for k in lp["keep"]) + "\n</main>")
    swap('placeholder="예) 실손 청구 서류가 궁금합니다"', f'placeholder="{lp["ask"]}"')
    if lp["orphan"]:
        swap('id="orphan">', 'id="orphan" checked>')
    swap('  <p class="legal"><a href="tools/">업무 도구</a></p>',
         f'  <p class="legal"><a href="./">{cfg["name"]} 홈페이지 전체 보기</a></p>\n  <p class="legal"><a href="tools/">업무 도구</a></p>')
    return h


# ---------- 설계사 셀프 관리 화면 (11/19 대표님 "셀프관리화면 넣어줘", 공통 지시서 11/8) ----------
# 관리 화면은 config.json·content/*.md 의 값만 고치고(GitHub 저장소에 바로 저장), 화면은 Actions 의 build 가 다시 만든다.
# config admin_repo 가 비어 있으면 견본 모드: 비밀번호 없이 열리고 저장은 막힌다 → 영업 때 설계사에게 시연.
ADMIN_KEYS = ["name", "region", "phone", "kakao_url", "same_as", "eyebrow", "tagline", "intro", "hero_image", "hero_cutout",
              "notice", "notice_on", "faq", "landings"]


def write_worker(cfg, site):
    """dist/_worker.js — 도구 문(공용 engine/tools_gate.js) + 상품 설명 도구 AI 창구(보험도구/product/functions/api) 를 esbuild 로 한 파일에.
    Pages 는 _worker.js 가 있으면 functions/ 를 안 보므로 창구를 일꾼 안에서 부른다(worker_index.js). 문 설정은 tools_gate.js 맨 위 주석."""
    import tool_gate
    import tool_protect
    src = Path(tempfile.mkdtemp(prefix="boheom_worker_"))
    (src / "tools_gate.js").write_text(tool_gate.render(tool_gate.home_of(site), tool_gate.admin_repo_of(cfg), "/tools/", TRIAL_TEXT), encoding="utf-8")
    shutil.copytree(TOOLS / "product" / "functions" / "api", src / "api")
    shutil.copy2(ENGINE / "worker_index.js", src / "index.js")
    tool_protect.bundle(src / "index.js", DIST / "_worker.js")
    shutil.rmtree(src, ignore_errors=True)


def write_pwa(cfg, site):
    """업무 도구를 폰 홈 화면에 앱처럼(12/2 6단계, 코비는 PC 프로그램 — 우리는 폰). /tools/ 범위의 manifest + 빈 service worker(설치 조건만, 캐시 없음 — 문 뒤 화면을 남기지 않는다)
    + 아이콘(이름 첫 글자). 도구 모든 쪽 머리에 manifest·theme-color·apple-touch-icon·등록 스크립트(assets/pwa.js)를 붙인다."""
    from PIL import Image, ImageDraw, ImageFont
    ch = cfg["name"][:1]
    for size in (192, 512):
        im = Image.new("RGBA", (size, size), (15, 23, 42, 255))
        d = ImageDraw.Draw(im)
        # 12/5 Actions(우분투)는 DejaVu 라 한글 이름 첫 글자가 □ 였다 → 저장소 빌드가 까는 나눔고딕(apt_deploy.workflow fonts-nanum)
        try: f = ImageFont.truetype(r"C:\Windows\Fonts\malgunbd.ttf" if sys.platform == "win32" else "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf", int(size * .5))
        except Exception: f = ImageFont.load_default()
        d.rounded_rectangle([size * .08, size * .08, size * .92, size * .92], radius=int(size * .2), fill=(37, 99, 235, 255))
        d.text((size / 2, size / 2), ch, font=f, fill=(255, 255, 255, 255), anchor="mm")
        im.save(DIST / "assets" / f"app-{size}.png")
    (DIST / "tools" / "manifest.webmanifest").write_text(json.dumps({
        "name": f"{cfg['name']} 업무 도구", "short_name": "업무 도구", "start_url": "/tools/", "scope": "/tools/", "display": "standalone",
        "background_color": "#f8fafc", "theme_color": "#0f172a", "lang": "ko",
        "icons": [{"src": "/assets/app-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/assets/app-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }, ensure_ascii=False), encoding="utf-8")
    # 빈 일꾼: 설치 조건(fetch 처리기)만 갖추고 아무것도 캐시하지 않는다 — 도구는 문(구독) 뒤라 기기에 남기지 않는다
    (DIST / "tools" / "sw.js").write_text("// 홈 화면 추가용 service worker — 캐시 없음(도구는 구독 문 뒤). 12/2\nself.addEventListener('install', () => self.skipWaiting());\nself.addEventListener('fetch', () => {});\n", encoding="utf-8")
    (DIST / "assets" / "pwa.js").write_text("// 업무 도구 홈 화면 추가(PWA) 등록 — 범위 /tools/. 실패해도 조용히(설치 안 되는 브라우저)\nif ('serviceWorker' in navigator) navigator.serviceWorker.register('/tools/sw.js', { scope: '/tools/' }).catch(function () {});\n", encoding="utf-8")
    head = '<link rel="manifest" href="/tools/manifest.webmanifest" crossorigin="use-credentials"><meta name="theme-color" content="#0f172a"><link rel="apple-touch-icon" href="/assets/app-192.png"><meta name="apple-mobile-web-app-capable" content="yes"><script src="/assets/pwa.js" defer></script>'
    # 12/5 대표님: 메뉴마다 「사용법 영상」 단추 — 도구 화면 전부에 howto.js(화면 주소로 그 메뉴 편을 먼저 띄움). 목록·상품 설명은 이미 붙어 있어 건너뜀
    howto = '<script src="/assets/howto.js" defer></script>'
    n = 0
    for p in (DIST / "tools").rglob("index.html"):
        h = p.read_text(encoding="utf-8")
        if 'rel="manifest"' not in h:
            h = h.replace("</head>", head + ("" if "howto.js" in h else howto) + "</head>", 1)
            p.write_text(h, encoding="utf-8"); n += 1
    return n


def write_admin(cfg, site, posts):
    """들어가기는 _worker.js 의 /admin/login(글해줌 로그인, 12/2 법인과 통일) — 비밀번호 파일(admin-key.json)은 없다.
    저장소 이름은 Actions 에서 GITHUB_REPOSITORY 로 고정(tool_gate.admin_repo_of). 코드 안 값은 json.dumps(따옴표 포함), 글자 자리는 html.escape."""
    import html as _html
    import tool_gate
    repo = tool_gate.admin_repo_of(cfg)
    branch = cfg.get("admin_branch") or "main"
    if not re.fullmatch(r"[\w./-]+", branch):
        sys.exit(f"config admin_branch 모양이 이상합니다: {branch}")
    page = (ENGINE / "templates" / "admin.html").read_text(encoding="utf-8")
    for k, v in {"__REPO__": json.dumps(repo), "__BRANCH__": json.dumps(branch), "__SITE__": json.dumps(site), "__NAME__": _html.escape(cfg["name"])}.items():
        page = page.replace(k, v)
    (DIST / "admin.html").write_text(page, encoding="utf-8")
    if not repo:   # 견본 시연용 자료 — 공개된 글과 공개 설정 값만(비밀값 없음)
        data = {"config": {k: cfg[k] for k in ADMIN_KEYS if k in cfg},
                "posts": [{k: p.get(k, "") for k in ("slug", "title", "description", "date", "keywords", "html")} for p in posts]}
        (DIST / "admin-data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    LANDINGS.update({k: v for k, v in cfg.get("landings", {}).items() if not k.startswith("_")})
    # 광고 페이지 주소는 파일 이름·주소·속성에 그대로 들어간다 — 관리 화면(checkConfig)과 같은 규칙을 여기서도(12/2 보안 검토: config 는 고객이 고칠 수 있다)
    reserved = {"index", "privacy", "admin", "tools", "posts", "assets", "404", "sitemap", "robots", "llms", "blog", "contact"}
    for k in LANDINGS:
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", k) or k in reserved:
            sys.exit(f"광고 페이지 주소는 영문 소문자·숫자·하이픈만 됩니다(예: parents): {k}")
    insurers = json.loads((ENGINE / "insurers.json").read_text(encoding="utf-8"))
    posts = sorted(
        (p for p in (parse_post(f) for f in (ROOT / "content").glob("*.md")) if p.get("status") != "hidden"),   # 내린 글 제외
        key=lambda p: p.get("date", ""), reverse=True,
    )

    if DIST.exists():
        # dist 폴더 자체는 두고 속만 비운다 — 미리보기 서버가 폴더를 잡고 있으면 rmtree 가 WinError 32 로 죽는다(법인 10/31)
        for child in DIST.iterdir():
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    (DIST / "posts").mkdir(parents=True)
    (DIST / "tools").mkdir()
    shutil.copytree(ENGINE / "assets", DIST / "assets")
    if (ROOT / "assets").exists():   # 12/5 사진 전 세대는 빈 폴더라 git 저장소에 없다 → Actions 빌드가 여기서 멈췄음
        shutil.copytree(ROOT / "assets", DIST / "assets", dirs_exist_ok=True)   # 세대 것(사진·카톡 카드)이 엔진 것을 덮는다

    tpl = lambda n: (ENGINE / "templates" / n).read_text(encoding="utf-8")
    phone_digits = re.sub(r"\D", "", cfg["phone"])
    site = cfg["site_url"].rstrip("/")

    # 카톡 명함 카드는 파일명에 내용 해시를 붙인다.
    # 이름이 그대로면 카카오·페이스북이 예전 이미지를 계속 보여줘서, 사진을 바꿔도 반영되지 않는다.
    og_src = ROOT / (cfg.get("og_image") or "assets/og-card.jpg")
    if og_src.exists():
        og_tag = hashlib.md5(og_src.read_bytes()).hexdigest()[:8]
        og_name = f"{og_src.stem}-{og_tag}.jpg"
        shutil.copy2(og_src, DIST / "assets" / og_name)
        og_image = f"{site}/assets/{og_name}"
    else:
        og_image = f"{site}/assets/og-card.jpg"

    common = {
        "name": cfg["name"],
        "region": cfg["region"],
        "region_official": cfg.get("region_official", cfg["region"]),
        "eyebrow": cfg.get("eyebrow") or f"{cfg['region']} · 곁에 두고 물어보는 사람",   # 바로 아래 이름 위에 「보험설계사」가 또 나와서 겹쳤다(12/26)
        "years": cfg["years"],
        "tagline": cfg["tagline"],
        "phone": cfg["phone"],
        "phone_link": f"tel:{phone_digits}",
        "sms_link": f"sms:{phone_digits}",
        "kakao_url": cfg["kakao_url"],
        # 카톡 주소가 아직 자리표시자면 버튼을 아예 내보내지 않는다. 죽은 링크를 보여주는 것보다 없는 편이 낫다.
        **_kakao_buttons(cfg.get("kakao_url", ""), cfg.get("credentials_are_samples")),
        "site_url": site,
        "og_image": og_image,
        "track_url": cfg["track_url"],
        "hero_image": cfg.get("hero_image", "assets/hero.svg"),
        "hero_cutout": cfg.get("hero_cutout") or cfg.get("hero_image", "assets/hero.svg"),
        "hero_video": (
            f'<video class="hero-video" src="{cfg["hero_video"]}" autoplay loop muted playsinline aria-hidden="true"></video>'
            if cfg.get("hero_video") else ""
        ),
        "year": date.today().year,
        # 공지 한 줄(관리 화면에서 켜고 끔). 꺾쇠는 관리 화면이 미리 빼지만 여기서도 한 번 더 막는다.
        "notice_bar": (f'<p class="notice-bar">{cfg["notice"].replace("<", "").replace(">", "")}</p>'
                       if cfg.get("notice_on") and cfg.get("notice") else ""),
        "modified": date.today().isoformat(),
        "maker_credit": '<p class="legal">홈페이지 제작 <a href="https://sotongmk.com" rel="noopener">소통마케팅센터</a></p>'
                        if cfg.get("maker_credit", True) else "",
        "hero_image_wh": img_wh(cfg.get("hero_image", "assets/hero.svg")),
        "hero_cutout_wh": img_wh(cfg.get("hero_cutout") or cfg.get("hero_image", "assets/hero.svg")),
        "review_no": cfg.get("review_no") or "확인필 제____호 (유효기간 ____.__.__~____.__.__)",
        "registration_no": cfg.get("registration_no", ""),
        "disclosure": _disclosure(cfg),
        "reg_display": ("○○○○○○○○○○ (샘플)" if "샘플" in cfg.get("registration_no", "샘플")
                        else cfg["registration_no"]),
        "naver_verification_meta": (
            f'<meta name="naver-site-verification" content="{cfg["naver_verification"]}">'
            if cfg.get("naver_verification") else ""
        ),
        "robots_meta": (
            '<meta name="robots" content="noindex, nofollow">'
            if any(h in site for h in ("pages.dev", "netlify.app", "vercel.app", "github.io", "example.com"))
            else ""
        ),
    }

    # 섹션 조립
    career_items = "".join(f"<li>{c}</li>" for c in cfg["career"])
    affiliation = f"<li>소속: {cfg['affiliation']}</li>" if cfg.get("affiliation") else ""
    # 상황 카드 → 해당 글로 연결. 오타로 죽은 링크가 조용히 배포되지 않게 slug를 검증한다.
    slugs = {p["slug"] for p in posts}
    def situation_card(s):
        body = f'<h3>{s["title"]}</h3><p>{s["desc"]}</p>'
        link = s.get("link")
        if not link:
            return f'<div class="card reveal">{body}</div>'
        if link not in slugs:
            sys.exit(f"상황 카드 '{s['title']}'의 link '{link}'에 해당하는 글이 content/에 없습니다. "
                     f"사용 가능: {sorted(slugs)}")
        label = s.get("link_label", "자세히 보기")
        return (f'<a class="card card-link reveal" href="posts/{link}.html">{body}'
                f'<span class="card-more">{label}</span></a>')
    situation_cards = "".join(situation_card(s) for s in cfg["situations"])

    # 청구 사례 카드. cases_are_samples가 켜져 있으면 화면에 "예시" 뱃지를 붙인다.
    # 예시를 실제 사례처럼 내보내는 게 이 섹션의 유일한 사고 경로라서, 끄는 걸 잊으면 티가 나게 둔다.
    # 카톡 화면은 방문자(고객) 휴대폰 시점: 고객 = 오른쪽 노란 말풍선, 설계사 = 왼쪽 흰 말풍선 + 사진·이름.
    # 설계사 얼굴이 대화 안에 보여야 '이 사람이 이렇게 답해 준다'가 전해진다. config의 who: me = 설계사.
    def kakao_msgs(chat):
        out, prev = [], None
        for m in chat:
            if m["who"] == "me":
                head = (f'<img class="km-avatar" src="{common["hero_image"]}" alt="" loading="lazy"{common["hero_image_wh"]}>'
                        f'<span class="km-name">{cfg["name"]}</span>') if prev != "me" else ""
                out.append(f'<div class="km agent{" cont" if prev == "me" else ""}">{head}'
                           f'<div class="km-row"><p>{m["text"]}</p><time>{m["time"]}</time></div></div>')
            else:
                out.append(f'<div class="km cust"><div class="km-row"><time>{m["time"]}</time>'
                           f'<p>{m["text"]}</p></div></div>')
            prev = m["who"]
        return "".join(out)

    def case_card(c):
        sample = ('<span class="case-tag case-sample">예시</span>'
                  if cfg.get("cases_are_samples") else "")
        chat = c.get("chat", [])
        chat_box = (
            '<div class="kakao" aria-label="카카오톡 상담 화면 재구성">'
            f'<div class="kakao-bar"><span aria-hidden="true">‹</span><b>{cfg["name"]}</b><span aria-hidden="true">≡</span></div>'
            f'<div class="kakao-body">{kakao_msgs(chat)}</div></div>'
        ) if chat else ""
        note = ("위 대화는 실제 상담 내용을 바탕으로 다시 구성한 화면이며, "
                "고객 동의를 받고 개인정보는 지웠습니다.") if chat else ""
        return (
            '<article class="case">'
            f'<div class="case-head"><span class="case-tag">{c["tag"]}</span>{sample}'
            f'<h3>{c["title"]}</h3></div>'
            f'{chat_box}'
            '<dl>'
            f'<dt>어떤 상황이었나</dt><dd>{c["situation"]}</dd>'
            f'<dt>어떻게 했나</dt><dd>{c["result"]}</dd>'
            '</dl>'
            f'<p class="case-note">{note}</p>'
            '</article>'
        )
    cases = cfg.get("cases", [])
    # 세로로 길게 쌓지 않고 좌우로 넘긴다. 라이브러리 없이 CSS scroll-snap — 손가락 스와이프는 브라우저가 처리.
    case_cards = (
        '<div class="slider reveal">'
        '<div class="cases" tabindex="0">' + "".join(case_card(c) for c in cases) + "</div>"
        '<div class="slider-nav"><button class="slider-btn" data-dir="-1" aria-label="이전 사례">←</button>'
        '<div class="dots">' + "".join(
            f'<button class="dot" aria-label="{i}번째 사례"></button>' for i in range(1, len(cases) + 1)
        ) + '</div><button class="slider-btn" data-dir="1" aria-label="다음 사례">→</button></div>'
        "</div>"
        if cases else ""
    )
    # 보험사 앱 아이콘. 실제 로고는 상표 문제로 쓰지 않고, 회사명 앞 두 글자를 아이콘처럼 보여 준다.
    def ins_mark(name):
        base = re.sub(r"(생명|화재|손해보험|손보|라이프|해상|보험|캐피탈)+$", "", name) or name
        return base if len(base) <= 3 else base[:2]
    # 12/5: 옛 증권엔 옛 이름(동부화재·LIG·알리안츠…) — data-old 로 찾게 하고, 찾으면 「옛 ○○」를 밑에 보여 준다
    link_group = lambda items: "".join(
        f'<a class="ins" href="{i["url"]}" target="_blank" rel="noopener nofollow"'
        + (f' data-old="{" ".join(i["old"])}"' if i.get("old") else "") + '>'
        f'<span class="ins-icon" aria-hidden="true">{ins_mark(i["name"])}</span>'
        f'<span class="ins-name">{i["name"]}</span>'
        + ('<span class="ins-old" hidden></span>' if i.get("old") else "") + '</a>'
        for i in items
    )
    def post_rows(items):
        return "".join(
            f'<a class="post-row reveal" href="posts/{p["slug"]}.html">'
            f'<span class="post-date">{p.get("date", "")}</span>'
            f'<span class="post-title">{p["title"]}</span>'
            f'<span class="post-desc">{p.get("description", "")}</span></a>'
            for p in items
        )
    # 첫 페이지엔 최신 6편만 — 글해줌이 매달 쌓으면 첫 페이지가 한없이 길어진다. 전체는 /blog (11/21)
    HOME_POSTS = 6
    posts_list = post_rows(posts[:HOME_POSTS]) + (
        f'<a class="btn btn-line posts-all reveal" href="blog.html">글 전체 보기 — {len(posts)}편</a>' if len(posts) > HOME_POSTS else "")
    # 소속 뱃지는 affiliation이 승인돼 채워져 있을 때만 붙인다.
    # 따로 하드코딩하면 심의 반려 시 affiliation만 비워도 뱃지에 회사명이 남아 롤백이 새어나간다.
    chip_list = list(cfg.get("chips", []))
    if cfg.get("affiliation", "").strip() and cfg.get("affiliation_short", "").strip():
        chip_list.insert(0, cfg["affiliation_short"].strip())
    chips = "".join(f"<span class='chip'>{c}</span>" for c in chip_list)
    # 원칙 아이콘: 선으로 그려지는 SVG(화면에 들어오면 CSS가 획을 그린다). 로티 파일 없이 같은 효과.
    icons = [
        '<rect x="6" y="4" width="20" height="25" rx="3"/><path d="M12 4V2h8v2"/><path d="m11 16 3.5 3.5L21 13"/>',
        '<path d="M16 2 4 7v8c0 7.5 5 12.5 12 15 7-2.5 12-7.5 12-15V7z"/><path d="m10.5 16 4 4 7.5-8"/>',
        '<path d="M4 6h24v15H14l-6 5v-5H4z"/><path d="M10 12h12M10 16h7"/>',
    ]
    def principle_cards(items):
        return "".join(
            f'<div class="principle reveal"><svg class="p-icon" viewBox="0 0 32 32" aria-hidden="true">{icons[i % len(icons)]}</svg>'
            f'<h3>{p["title"]}</h3><p>{p["desc"]}</p></div>'
            for i, p in enumerate(items)
        )
    principle_items = principle_cards(cfg.get("principles", []))
    # 가입 후 약속(A4, 11/21): 결과를 단정하지 않는 '서비스 진술'만 — 심의 안전. config after_promises 가 비면 칸 자체가 안 나온다.
    after = cfg.get("after_promises", [])
    after_block = (
        '<h3 class="sec-sub reveal">가입하신 뒤에는 이렇게 합니다</h3>'
        f'<div class="principles">{principle_cards(after)}</div>'
    ) if after else ""
    badges = "".join(
        f'<span class="badge"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 1.5 12.6 7l6 .6-4.5 4 1.3 5.9L10 14.5l-5.4 3 1.3-5.9-4.5-4 6-.6z"/></svg>{b}</span>'
        for b in cfg.get("badges", [])
    )
    sample_flag = '<span class="sample-flag">예시 · 실적은 설계사마다 다릅니다</span>' if cfg.get("credentials_are_samples") else ""
    if badges:
        badges += sample_flag  # 맨 뒤에 둬야 .badge:nth-child 애니메이션 순서가 안 밀린다
    # 숫자 카드: 화면에는 최종값을 그대로 찍어 두고(검색·JS 꺼짐 대비) 스크립트가 0부터 다시 센다.
    stats = "".join(
        f'<div class="stat reveal"><b data-to="{s["value"]}" data-suffix="{s.get("suffix", "")}">'
        f'{s["value"]:,}<small>{s.get("suffix", "")}</small></b><span>{s["label"]}</span></div>'
        for s in cfg.get("stats", [])
    )
    stats_block = (
        sample_flag + f'<div class="stats">{stats}</div>'
        + ('<p class="stats-note">※ 샘플 페이지의 예시 자격·수치입니다. 실제 페이지에는 본인 기록만 들어갑니다.</p>'
           if cfg.get("credentials_are_samples") else "")
    ) if stats else ""
    process_steps = "".join(
        f'<div class="step reveal"><span class="step-no">{i}</span>'
        f'<div><h3>{s["title"]}</h3><p>{s["desc"]}</p></div></div>'
        for i, s in enumerate(cfg.get("process", []), 1)
    )
    verify_badges = ""
    if cfg.get("license_general"):
        verify_badges += (
            '<a class="verify-link" href="https://eclean.knia.or.kr/eclean/recr010m" target="_blank" rel="noopener">'
            "<span>손해보험협회 e클린보험서비스에서 조회</span></a>"  # 화살표는 CSS가 붙임
        )
    if cfg.get("license_life"):
        verify_badges += (
            '<a class="verify-link" href="https://www.klia.or.kr" target="_blank" rel="noopener">'
            "<span>생명보험협회에 문의해 확인</span></a>"
        )

    faq_items = "".join(
        f'<details class="faq reveal"><summary>{f["q"]}</summary><p>{f["a"]}</p></details>'
        for f in cfg.get("faq", [])
    )
    jsonld = json.dumps({
        "@context": "https://schema.org",
        "@type": "InsuranceAgency",
        "name": f"보험설계사 {cfg['name']}",
        "description": cfg["tagline"],
        "areaServed": [cfg["region"], cfg.get("region_official", cfg["region"])],
        "telephone": cfg["phone"],
        "url": site,
        "image": f"{site}/{common['hero_cutout']}",
        # 같은 사람의 다른 주소(네이버 블로그·인스타·유튜브·카카오 채널). 지어내지 말고 받은 것만 — 비면 audit이 FAIL로 알려 준다.
        "sameAs": [u for u in cfg.get("same_as", []) + [cfg.get("kakao_url", "")] if u and "xxxx" not in u],
    }, ensure_ascii=False)
    faq_jsonld = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f["q"],
             "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
            for f in cfg.get("faq", [])
        ],
    }, ensure_ascii=False)

    # 12/26 첫 화면 아래 띠: 원칙 제목 세 줄(신조) + 보험사 이름이 흐르는 줄. 이름을 두 번 넣어야 끊김 없이 돈다.
    ins_all = insurers["life"] + insurers["general"]
    ins_names = "".join(f"<span>{i['name']}</span>" for i in ins_all)
    creed = "".join(f"<li>{p['title']}</li>" for p in cfg.get("principles", [])[:3])
    pledge_band = (
        '<div class="pledge">' + (f'<ul class="creed">{creed}</ul>' if creed else "")
        + f'<a class="co-band" href="#claim"><span class="co-label">보험사 {len(ins_all)}곳 청구 페이지 바로가기</span>'
        f'<span class="co-view" aria-hidden="true"><span class="co-track">{ins_names}{ins_names}</span></span></a></div>')

    index = render(tpl("index.html"), {
        **common,
        "disclosure": common["disclosure"].replace("{{root}}", ""),
        "og_title": cfg.get("og_title") or f'{cfg["region"]} 보험설계사 {cfg["name"]}',
        "og_description": cfg.get("og_description") or cfg["tagline"],
        "intro": cfg["intro"],
        "career_items": career_items + affiliation,
        "situation_cards": situation_cards,
        "case_cards": case_cards,
        "insurer_links_life": link_group(insurers["life"]),
        "insurer_links_general": link_group(insurers["general"]),
        "count_life": f'{len(insurers["life"])}곳',
        "count_general": f'{len(insurers["general"])}곳',
        "posts_list": posts_list,
        "chips": chips,
        "badges": badges,
        "stats_block": stats_block,
        "verify_badges": verify_badges,
        "principle_items": principle_items,
        "after_block": after_block,
        "pledge_band": pledge_band,
        "process_steps": process_steps,
        "faq_items": faq_items,
        "jsonld": jsonld,
        "faq_jsonld": faq_jsonld,
        "topnav": _topnav(cfg), "sns_dock": _sns_dock(cfg),
        "sns_footer": (f'<div class="foot-sns">{_sns_icons(cfg)}</div>' if _sns_icons(cfg) else ""),
    })
    (DIST / "index.html").write_text(index, encoding="utf-8")
    # 블로그 목록 페이지 /blog (11/21): 첫 페이지의 글 칸을 다 모은 것. 검색엔진에는 글 묶음 주소 하나가 생긴다.
    (DIST / "blog.html").write_text(render(tpl("blog.html"), {
        **common, "disclosure": common["disclosure"].replace("{{root}}", ""),
        # 이 페이지엔 스크롤 등장 스크립트가 없다 → reveal 을 떼야 글이 보인다
        "topnav": _topnav(cfg), "sns_dock": _sns_dock(cfg), "posts_all": post_rows(posts).replace(" reveal", ""), "post_count": len(posts),
        "blog_jsonld": json.dumps({
            "@context": "https://schema.org", "@type": "Blog", "name": f"보험설계사 {cfg['name']}의 글",
            "url": f"{site}/blog", "inLanguage": "ko",
            "author": {"@type": "Person", "name": cfg["name"], "jobTitle": "보험설계사", "url": f"{site}/"},
            "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "datePublished": p.get("date", ""),
                          "url": f"{site}/posts/{p['slug']}"} for p in posts],
        }, ensure_ascii=False),
    }), encoding="utf-8")
    for slug, lp in LANDINGS.items():
        (DIST / f"{slug}.html").write_text(landing(index, slug, lp, cfg, site, faq_jsonld), encoding="utf-8")
    (DIST / "privacy.html").write_text(render(tpl("privacy.html"), {
        **common, "disclosure": common["disclosure"].replace("{{root}}", ""),
        "collector": cfg["name"],
        "processor": "문의 접수 서버 운영 — 소통마케팅센터 (홈페이지 제작·관리 위탁)" if cfg.get("track_url") else "없음",
    }), encoding="utf-8")

    for p in posts:
        # 같은 고민으로 들어온 손님이 한 글만 읽고 나가지 않게, 최신 글 3편을 이어 붙인다.
        related = "".join(
            f'<li><a href="{o["slug"]}.html">{o["title"]}</a></li>'
            for o in [o for o in posts if o["slug"] != p["slug"]][:3])
        article_jsonld = json.dumps([{
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": p["title"],
            "description": p.get("description", ""),
            "datePublished": p.get("date", ""),
            "dateModified": p.get("date", ""),
            "inLanguage": "ko",
            "keywords": p.get("keywords", ""),
            "mainEntityOfPage": f"{site}/posts/{p['slug']}",
            "image": og_image,
            "author": {"@type": "Person", "name": cfg["name"], "jobTitle": "보험설계사",
                       "areaServed": cfg["region"], "url": f"{site}/"},
            "publisher": {"@type": "Person", "name": cfg["name"], "url": f"{site}/"},
        }, {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": f"보험설계사 {cfg['name']}", "item": f"{site}/"},
                {"@type": "ListItem", "position": 2, "name": p["title"], "item": f"{site}/posts/{p['slug']}"},
            ],
        }], ensure_ascii=False)
        page = render(tpl("post.html"), {
            **common,
            "disclosure": common["disclosure"].replace("{{root}}", "../"),
            "title": p["title"],
            "description": p.get("description", ""),
            "date": p.get("date", ""),
            "slug": p["slug"],
            "content": p["html"],
            "related": related,
            "article_jsonld": article_jsonld,
            "topnav": _topnav(cfg, "../"), "sns_dock": _sns_dock(cfg),
        })
        (DIST / "posts" / f"{p['slug']}.html").write_text(page, encoding="utf-8")

    # 상품 설명자료 도구(sotong-sites/상품설명도구)를 설계사 전용 /tools/product/ 에 넣는다 (2026-11-13, 법인영업 /tools/corp/ 방식).
    # 영상 엔진(motion.js·효과음)은 법인도구 원본을 그때그때 복사 — 원본은 한 곳. AI 읽기 창구는 Pages 함수라 functions/ 를 이 폴더 루트로.
    tools_links = ""
    prod_src = TOOLS / "product"
    if prod_src.exists():
        dst = DIST / "tools" / "product"
        shutil.copytree(prod_src / "web", dst, ignore=shutil.ignore_patterns("sian.html", "stress.json"))   # 시안 화면은 내부용   # sample.json(가상 상품)도 같이 — ?demo 로 영업 시연
        corp_web = CORP_WEB
        shutil.copy2(corp_web / "motion.js", dst / "motion.js")
        shutil.copytree(corp_web / "sfx", dst / "sfx")
        page, url = dst / "index.html", f"{site}/tools/product/"
        desc = "보험 상품 자료를 넣으면 설계사가 숫자를 하나하나 확인한 뒤 고객 설명용 PPT와 설명 영상을 만드는 설계사 전용 도구입니다."
        page.write_text(page.read_text(encoding="utf-8").replace("</title>", "</title>"
            f'<meta name="description" content="{desc}"><link rel="canonical" href="{url}">'
            '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": "상품 설명자료 만들기",
                "description": desc, "url": url, "inLanguage": "ko", "isPartOf": {"@type": "WebSite", "url": f"{site}/"}}, ensure_ascii=False) + "</script>", 1)
            .replace("</body>", '<script src="../../assets/howto.js" defer></script>\n</body>', 1),   # 11/23 따라 하기 영상 단추
            encoding="utf-8")
        # AI 창구(product/functions/api)는 세대 폴더에 복사하지 않는다 — 12/2 이사 2단계에서 도구 문과 함께 dist/_worker.js 로 묶는다
        tools_links += ("<h2>상품 설명</h2><div class='tool-links'>"
                        # 11/24 대표님: "시연할 때만이라도 고객이 실컷 보게" → 견본(admin_repo 없음)은 가상 상품이 채워진 ?demo 로 바로 연다(AI 요금 0)
                        + ("<a href='product/?demo'>상품 설명자료 만들기 — 견본 상품으로 PPT·설명 영상까지 체험</a></div>" if not cfg.get("admin_repo")
                           else "<a href='product/'>상품 설명자료 만들기 — 자료 넣으면 PPT·설명 영상</a></div>"))
    # 12/1 대표님: 실손 보험금 계산기(직접 입력·영수증 읽기). 서버 없이 기기 안에서만 — 원본 tools_src/silson, 자체점검 test_silson.js
    shutil.copytree(TOOLS / "web" / "silson", DIST / "tools" / "silson", ignore=shutil.ignore_patterns("test_*"))
    sil = DIST / "tools" / "silson" / "index.html"   # 고객용 한 장 카드의 설계사 이름(12/2)
    sil.write_text(sil.read_text(encoding="utf-8").replace("{{planner}}", f"보험설계사 {cfg['name']}").replace("{{phone}}", cfg["phone"]), encoding="utf-8")
    # 12/1 대표님 "모두 만들어서 즉시 쓸 수 있게": 대리청구 청구서(tools_src/claim — 보험사 원본 PDF + 칸 지도) · 보장 정리표(tools_src/coverage)
    claim_dst = DIST / "tools" / "claim"
    shutil.copytree(TOOLS / "web" / "claim", claim_dst, ignore=shutil.ignore_patterns("test_*", "*.py", "*.md", "_preview", "__pycache__"))
    maps = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((claim_dst / "maps").glob("*.json"))]
    maps = [m for m in maps if (claim_dst / "forms" / f"{m['id']}.pdf").exists()]   # 원본 PDF가 있는 보험사만 켠다
    (claim_dst / "maps").mkdir(exist_ok=True)
    (claim_dst / "maps" / "index.json").write_text(json.dumps([{"id": m["id"], "name": m["name"], "group": m["group"], "fetched": m["fetched"]} for m in maps], ensure_ascii=False), encoding="utf-8")
    claim_page = claim_dst / "index.html"
    claim_page.write_text(claim_page.read_text(encoding="utf-8").replace("{{planner_name}}", cfg["name"]).replace("{{phone}}", cfg["phone"]), encoding="utf-8")
    shutil.copytree(TOOLS / "web" / "coverage", DIST / "tools" / "coverage", ignore=shutil.ignore_patterns("test_*", "*.py", "_test"))
    cov_page = DIST / "tools" / "coverage" / "index.html"
    cov_page.write_text(cov_page.read_text(encoding="utf-8").replace("{{planner}}", f"보험설계사 {cfg['name']}").replace("{{phone}}", cfg["phone"]), encoding="utf-8")
    # 12/2 알릴의무 정리(tools_src/disclosure) — 심평원 PDF 3종 → 기간별 표 → 질문별 검토 후보
    shutil.copytree(TOOLS / "web" / "disclosure", DIST / "tools" / "disclosure", ignore=shutil.ignore_patterns("test_*", "*.py", "_test"))
    dis_page = DIST / "tools" / "disclosure" / "index.html"
    dis_page.write_text(dis_page.read_text(encoding="utf-8").replace("{{planner}}", f"보험설계사 {cfg['name']}").replace("{{phone}}", cfg["phone"]), encoding="utf-8")
    tools_links += ("<h2>알릴의무 정리</h2><div class='tool-links'><a href='disclosure/'>진료기록 → 알릴의무 정리 — 심평원 PDF 넣으면 입원·수술·투약 기간별 표와 질문별 검토 후보</a></div>")
    # 12/2 상품 비교 제안서(tools_src/compare) · 질병·치료비 상담(tools_src/disease, data/*.json 자료 창고)
    # 12/2 4단계(코비 대비 빈칸): crm 고객·청구 관리 · calc 후유장해·면책 계산기 · messages 문구 · assistant 상담 도우미 · recording 녹취 정리 · common 공용 조각
    for name in ("compare", "disease", "common", "crm", "calc", "messages", "assistant", "recording", "hidden"):   # hidden = 12/11 숨은 보험금 점검표(AI 없음)
        shutil.copytree(TOOLS / "web" / name, DIST / "tools" / name, ignore=shutil.ignore_patterns("test_*", "*.py", "*.md", "_test", "_watch*.json"))   # 감시 목록·기억은 내부용(확인일 _checked.json 만 화면에)
        pg = DIST / "tools" / name / "index.html"
        if pg.exists():
            pg.write_text(pg.read_text(encoding="utf-8").replace("{{planner}}", cfg["name"] if name == "messages" else f"보험설계사 {cfg['name']}").replace("{{phone}}", cfg["phone"]), encoding="utf-8")
    (DIST / "tools" / "crm" / "insurers.json").write_text(json.dumps([i["name"] for i in insurers["general"] + insurers["life"]], ensure_ascii=False), encoding="utf-8")   # 청구 진행의 보험사 고르기
    dz = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((DIST / "tools" / "disease" / "data").glob("*.json")) if not p.name.startswith("_")] if (DIST / "tools" / "disease" / "data").exists() else []
    (DIST / "tools" / "disease" / "data").mkdir(parents=True, exist_ok=True)
    (DIST / "tools" / "disease" / "data" / "index.json").write_text(json.dumps([{"id": d["id"], "name": d["name"], "group": d.get("group", ""), "kcd": d.get("kcd", []), "aliases": d.get("aliases", [])} for d in dz], ensure_ascii=False), encoding="utf-8")
    tools_links += ("<h2>상품 비교</h2><div class='tool-links'><a href='compare/'>상품 비교 제안서 — 가입설계서 1개는 한 장 요약, 2~3개는 담보 비교·상황별 받는 돈, 지금 계약(증권)을 넣으면 바꿀 때 달라지는 것까지. 카톡으로 보낼 글도 만듭니다</a></div>")
    tools_links += (f"<h2>질병·치료비 상담</h2><div class='tool-links'><a href='disease/'>질병·치료비 상담 — 병명 검색 한 번에 치료 흐름·비용 예시·산정특례·관련 보장 ({len(dz)}개 질병 + 제도)</a></div>")
    tools_links += ("<h2>실손 계산</h2><div class='tool-links'><a href='silson/'>실손 보험금 계산기 — 영수증 금액·사진으로 세대별 예상 보험금과 계산 근거</a></div>")
    tools_links += (f"<h2>보험금 청구</h2><div class='tool-links'><a href='claim/'>청구서 한 번에 작성 — 보험사·공제 {len(maps)}곳 양식 자동 채움·서명·카톡 보내기</a></div>")
    tools_links += ("<h2>보장 정리</h2><div class='tool-links'><a href='coverage/'>보장 정리표 만들기 — 증권·설계서 PDF를 넣으면 갈래별 한 장 정리</a></div>")
    # 12/11 대표님 「저기(인스랩 보장분석 Master) 기능에 뒤지지 않게」: 숨은 보험금 점검표 — 상황 고르면 확인할 항목·하는 법·근거·링크. 예상 금액은 안 씀
    tools_links += ("<h2>숨은 보험금</h2><div class='tool-links'><a href='hidden/'>숨은 보험금 점검표 — 고객 상황을 고르면 안 찾아간 보험금·환급금 11가지 중 확인할 것과 하는 법·근거, 고객 안내 문구</a></div>")
    demo_q = "?demo" if not cfg.get("admin_repo") else ""   # 견본은 가상 자료가 채워진 화면으로(12/2)
    tools_links += (f"<h2>고객·청구 관리</h2><div class='tool-links'><a href='crm/{demo_q}'>고객·청구 관리 — 고객·계약·상담 기록, 청구 진행함(서류 체크·상태), 만기·생일 달력 알림, 백업</a></div>")
    tools_links += (f"<h2>상담 도우미</h2><div class='tool-links'><a href='assistant/{demo_q}'>상담 도우미 — 고객 상황을 적으면 상담 흐름·질문·보장 우선순위·예상 반론·조심할 말</a></div>")
    tools_links += (f"<h2>녹취 정리</h2><div class='tool-links'><a href='recording/{demo_q}'>상담 녹취 정리 — 녹음을 기기 안에서 글자로, 요약·고객 니즈·할 일·코칭</a></div>")
    tools_links += (f"<h2>계산기</h2><div class='tool-links'><a href='calc/{demo_q}'>후유장해·면책 기간 계산기 — 장해분류표대로 합산(관절·손가락마다, 60%·100% 한도, 관여도), 면책·감액·자살면책·알릴의무 해지·청구 시효 날짜</a></div>")
    tools_links += (f"<h2>문구</h2><div class='tool-links'><a href='messages/{demo_q}'>카톡·문자 문구 만들기 — 안부·생일·만기·청구 안내, 광고는 (광고)·수신거부 자동</a></div>")
    links = json.loads((ENGINE / "links.json").read_text(encoding="utf-8"))
    tools_links += "<h2>실무 링크</h2><div class='tool-links'>" + "".join(f'<a href="{l["url"]}" target="_blank" rel="noopener">{l["label"]}</a>' for l in links) + "</div>"
    tools_links += ("<h2>홈페이지 관리</h2><div class='tool-links'><a href='../admin'>관리 화면 — 글·사진·첫 화면·공지·연락처·광고 페이지 직접 고치기"
                    + (" (견본: 저장 안 됨)" if not cfg.get("admin_repo") else "") + "</a></div>")
    # 광고 성적표 — 꼬리표·페이지별 방문·버튼 숫자(홈페이지 track.js → POST /api/track, 보기 stats.js → /tools/api/track)
    # 11/23 대표님: "어떻게 쓰는 거야, 부연 설명이 있어야" → 칸 아래 쓰는 법.
    # 12/5 성적표는 도구 문 안(/tools/api/track)에서만 열린다 → 비밀번호·구글 키 칸 없앰(문 밖 창구는 아무 키로나 열렸음)
    tools_links += ("<h2>광고 성적표</h2><p class='note' style='margin-bottom:8px'>내 광고를 보고 몇 명이 들어와서, 그중 몇 명이 전화·문자·카톡·문의를 눌렀는지 광고별로 보여 줍니다. "
                    "이름·연락처는 세지 않고 숫자만 셉니다. 이 도구에 들어온 사람만 볼 수 있습니다.</p>"
                    "<form id='st-form' class='st-form'>"
                    "<select id='st-days' aria-label='기간'><option value='7'>최근 7일</option><option value='30' selected>최근 30일</option><option value='90'>최근 90일</option></select>"
                    "<button>성적 보기</button></form>"
                    # 12/5 결과는 단추 바로 아래 — 쓰는 법 아래에 두면 폰에서 눌러도 화면이 안 바뀐 것처럼 보였다
                    "<div id='st-out' aria-live='polite'></div>"
                    "<div class='st-guide'><b>쓰는 법</b><ol>"
                    "<li>광고를 걸 때 연결 주소 끝에 <code>?a=이름</code>을 붙입니다. 아래 「광고용 페이지」의 복사 단추를 쓰면 저절로 붙습니다. 직접 쓸 땐 영문으로(예: <code>?a=daangn1</code> → 「당근1」, <code>insta</code> → 인스타, <code>kakao</code> → 카톡). 한글을 넣으면 카톡 미리보기가 안 뜰 수 있습니다.</li>"
                    "<li>기간(7·30·90일)을 고르고 「성적 보기」를 누릅니다.</li>"
                    "<li>표 읽는 법 — <b>광고 꼬리표</b>: 붙인 이름(「꼬리표 없음」은 검색·직접 들어온 손님) · <b>방문</b>: 그 페이지에 들어온 수(같은 사람이 같은 창에서 다시 열면 한 번) · "
                    "<b>계산 뒤 상담</b>: 첫 화면 청구 기한 계산기에서 날짜를 넣고 「이 건, 서류 같이 챙겨 주세요」를 누른 수 · "
                    "<b>전화·문자·카톡</b>: 그 단추를 누른 수 · <b>문의</b>: 상담 신청 칸을 채워 「문의 남기기」를 누른 수(그 뒤 손님 폰에 문자 앱이 열립니다 — 실제로 보냈는지는 설계사님 문자함에서) · <b>연락 비율</b>: (전화+문자+카톡+문의) ÷ 방문.</li>"
                    "<li>판단 — 방문이 수십 명인데 문의가 0이면 광고 문구나 사진을 바꾸거나 끄세요. 같은 돈을 쓴 두 광고 중 연락 비율이 높은 쪽을 남기면 됩니다.</li>"
                    "</ol></div><script src='../assets/stats.js' defer></script>")
    # 광고용 한 장 페이지 주소 — 설계사가 복사해서 당근·메타 광고에 넣는다
    tools_links += ("<h2>광고용 페이지</h2><p class='note'>주소를 복사해 당근·인스타 광고의 연결 주소로 넣으세요. "
                    "광고마다 끝에 <b>?a=이름</b>을 붙이면(예: <b>?a=daangn1</b> → 「당근1」) 문의 문자에 어느 광고에서 왔는지 같이 적혀 옵니다. "
                    "아래는 지금 켜져 있는 페이지입니다.</p>"
                    "<div class='tool-links' style='margin-bottom:10px'><a href='../admin#landing'>＋ 새 광고 페이지 만들기 — 주제 8개 중 고르기(청구 도움·부모님 보험·5세대 실손 등)</a></div>"
                    + "".join(f'<div class="lp-row"><a href="{site}/{s}" target="_blank" rel="noopener">{lp["label"]} — {site}/{s}</a>'
                              f'<span class="cp-row"><button type="button" class="cp" data-u="{site}/{s}">주소 복사</button>'
                              f'<button type="button" class="cp" data-u="{site}/{s}?a=daangn">당근 광고용 복사</button>'
                              f'<button type="button" class="cp" data-u="{site}/{s}?a=insta">인스타 광고용 복사</button>'
                              f'<button type="button" class="cp" data-u="{site}/{s}?a=kakao">카톡용 복사</button></span></div>'
                              for s, lp in LANDINGS.items()))
    # 12/11 대표님: 설계사 단체방(오픈채팅) — 주소가 있을 때만 도구 문 안에 칸이 나온다(손님 홈페이지엔 없음). 오픈채팅 주소 모양만 받는다.
    community = cfg.get("community_url") or json.loads((ENGINE / "community.json").read_text(encoding="utf-8")).get("url", "")   # 엔진 한 곳 = 모든 세대
    community_banner = ""
    if re.fullmatch(r"https://open\.kakao\.com/[A-Za-z0-9/_-]+", community):
        # 12/11 대표님 「누가 이걸 카톡 단체방인 줄 알아, 카톡인 건 팍팍 티 나게」 → 맨 위 카카오 노란 띠(칸 목록 맨 아래에 묻히지 않게)
        community_banner = (
            f"<a class='kakao-room' href='{community}' target='_blank' rel='noopener'>"
            "<span class='kr-ico' aria-hidden='true'><svg viewBox='0 0 24 24' width='32' height='32'><path fill='#3C1E1E' d='M12 3C6.5 3 2 6.6 2 11c0 2.8 1.8 5.3 4.6 6.7l-1 3.6c-.1.3.3.6.6.4L10 19.1c.6.1 1.3.1 2 .1 5.5 0 10-3.6 10-8.1S17.5 3 12 3z'/></svg></span>"
            "<span class='kr-txt'><b>카카오톡 설계사 단체방</b><small>막히면 여기서 바로 물어보세요 · 새 기능 소식도 이 방으로 알립니다</small></span>"
            "<span class='kr-go'>단체방 입장하기 ›</span></a>")
    # 도구 페이지 SEO(canonical·설명·JSON-LD, audit FAIL 0)·세대별 유출 추적 표식(법인도구/leak_trace.py, 비공개)·코드 압축 — 법인 단지와 같은 보호(12/2)
    import tool_pages
    import tool_protect
    tool_pages.seo(DIST / "tools", f"{site}/tools/", site)
    sys.path.insert(0, str(CORP_WEB.parent))
    import leak_trace
    tid = leak_trace.unit_id(ROOT)
    n_tr, n_zw = leak_trace.stamp(DIST / "tools", tid)
    n_js, sig = tool_protect.minify(DIST / "tools", tid, "보험설계사 업무 도구")
    print(f"도구 코드 압축 {n_js}개 (서명 {sig}) · 추적 표식 코드 {n_tr}곳·화면 {n_zw}쪽")
    for g in dict.fromkeys(l["group"] for l in cfg["tools_links"]):
        # 12/5: 주소가 빈 칸(견본의 「회사 전산」)은 링크 대신 안내 글로 — example.com 같은 가짜 주소를 누르게 하지 않는다
        rows = "".join(
            f'<a href="{l["url"]}" target="_blank" rel="noopener">{l["label"]}</a>' if l.get("url")
            else f"<p class='note'>{l['label']}</p>"
            for l in cfg["tools_links"] if l["group"] == g
        )
        tools_links += f"<h2>{g}</h2><div class='tool-links'>{rows}</div>"
    tools_links = _tool_sections(tools_links)
    # 12/11 「오늘은 어떤 상담을 하시나요?」 — 메뉴 13칸 나열 대신 목적을 고르면 쓸 메뉴 순서와 준비물(인스랩 입구 설계에 대응). 단추 하나에 한 목적
    purposes = [
        ("가입 상담 (청약 전)", "알릴의무 정리 → 상품 비교 → 보장 정리표", "고객이 심평원에서 받은 PDF 3개 · 가입설계서 2~3개 · 기존 증권",
         [("disclosure/", "알릴의무 정리"), ("compare/", "상품 비교 제안서"), ("coverage/", "보장 정리표")]),
        # 12/23 가입설계서 1개 한 장 요약·지금 계약과 비교는 「상품 비교」 안에 있어 메뉴판에 이름이 없다 → 여기서 찾게
        ("제안서 설명 · 계약 변경 상담", "가입설계서를 한 장으로 요약 → (바꾸는 상담이면) 지금 계약과 비교 → 카톡으로 보낼 글 복사", "가입설계서 PDF · 계약을 바꾸는 상담이면 지금 계약 증권 PDF",
         [("compare/", "제안서 한 장 요약"), ("compare/?switch", "지금 계약과 새 제안 비교")]),
        ("보험금 청구", "청구서 한 번에 → 실손 계산기 → 고객·청구 관리(진행함)", "진료비 영수증·세부내역서 · 진단서 · 고객 신분증·통장 사본",
         [("claim/", "청구서 한 번에 작성"), ("silson/", "실손 보험금 계산기"), (f"crm/{demo_q}", "고객·청구 관리")]),
        ("기존 고객 보장 점검", "보장 정리표 → 숨은 보험금 점검 → 질병·치료비 상담", "증권 PDF · 최근 갱신 안내문 · 고객이 걱정하는 병명",
         [("coverage/", "보장 정리표"), ("hidden/", "숨은 보험금 점검표"), ("disease/", "질병·치료비 상담")]),
        ("고객 연락·관리", "문구 만들기 → 고객·청구 관리(생일·만기) → 상담 도우미", "고객 이름 · 보낼 일(안부·생일·만기·청구) · 상담 전이면 고객 상황 메모",
         [(f"messages/{demo_q}", "카톡·문자 문구"), (f"crm/{demo_q}", "고객·청구 관리"), (f"assistant/{demo_q}", "상담 도우미")]),
        ("광고·홈페이지", "광고용 페이지 → 광고 성적표 → 홈페이지 관리", "광고 문구와 사진 · 광고별 이름(?a=) · 바꿀 글·연락처",
         [("#광고용-페이지", "광고용 페이지"), ("#광고-성적표", "광고 성적표"), ("../admin", "홈페이지 관리")]),
    ]
    today = ("<div class='today'><p class='today-q'>오늘은 어떤 상담을 하시나요?</p><div class='today-b'>"
             + "".join(f"<button type='button' data-p='{i}'>{p[0]}</button>" for i, p in enumerate(purposes)) + "</div>"
             + "".join(f"<div class='today-p' data-p='{i}' hidden><p><b>순서</b> {p[1]}</p><p><b>준비물</b> {p[2]}</p><div class='tool-links'>"
                       + "".join(f"<a href='{h}'>{t}</a>" for h, t in p[3]) + "</div></div>" for i, p in enumerate(purposes))
             + "</div><script>document.querySelector('.today-b').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const on=!b.classList.contains('on');"
               "document.querySelectorAll('.today-b button').forEach(x=>x.classList.toggle('on',on&&x===b));document.querySelectorAll('.today-p').forEach(x=>x.hidden=!(on&&x.dataset.p===b.dataset.p));});</script>")
    (DIST / "tools" / "index.html").write_text(
        render(tpl("tools.html"), {**common, "disclosure": "", "tools_links": tools_links, "community_banner": community_banner, "today": today}), encoding="utf-8")

    (DIST / "404.html").write_text(render(tpl("404.html"), common), encoding="utf-8")

    # llms.txt: AI 크롤러가 이 사람을 한 장으로 읽게 — 화면·JSON-LD와 같은 config 값에서 나간다(NAP 통일).
    llms = [f"# 보험설계사 {cfg['name']} ({cfg['region']})", "", f"> {cfg['tagline']}", "",
            f"- 활동 지역: {cfg.get('region_official', cfg['region'])}", f"- 전화: {cfg['phone']}", f"- 홈페이지: {site}/"]
    llms += [f"- {c}" for c in cfg.get("career", [])]
    llms += ["- 이 홈페이지의 글은 보험 제도·절차에 대한 일반 정보이며 특정 상품의 가입 권유가 아닙니다."]
    llms += ["", f"## 글 (전체 목록: {site}/blog)"] + [f"- [{p['title']}]({site}/posts/{p['slug']}): {p.get('description', '')}" for p in posts]
    llms += ["", "## 자주 묻는 질문"] + [f"- {f['q']} — {f['a']}" for f in cfg.get("faq", [])]
    (DIST / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")

    # IndexNow 키: 글해줌 발행기가 사이트 루트의 <32자리>.txt를 찾아 글마다 빙·네이버에 통보한다.
    # 설계사 폴더마다 하나 — 없으면 처음 빌드 때 만들어 폴더에 남기고 dist로 복사.
    keys = sorted(k for k in ROOT.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}\.txt", k.name))
    if not keys:
        k = secrets.token_hex(16)
        (ROOT / f"{k}.txt").write_text(k, encoding="utf-8")
        keys = [ROOT / f"{k}.txt"]
    shutil.copy2(keys[0], DIST / keys[0].name)

    write_admin(cfg, site, posts)
    write_worker(cfg, site)   # /tools 글해줌 구독 문 + AI 창구(12/2)
    print(f"홈 화면 앱(PWA): 도구 {write_pwa(cfg, site)}쪽")
    # SEO: sitemap + robots (발행 시마다 자동 갱신)
    # Cloudflare Pages는 .html 주소를 확장자 없는 주소로 308 넘긴다. 검색엔진에는 최종 주소를 알려야 한다.
    urls = [f"{site}/", f"{site}/blog"] + [f"{site}/{s}" for s in LANDINGS] + [f"{site}/posts/{p['slug']}" for p in posts]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sitemap += "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n"
    (DIST / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    # 임시 배포 주소는 색인을 막는다. 버릴 주소에 검색을 쌓으면 도메인 이전 때 그만큼 손해.
    staging = any(h in site for h in ("pages.dev", "netlify.app", "vercel.app", "github.io", "example.com"))
    if staging:
        # 링크 미리보기 봇(카톡 등)까지 막으면 공유 카드가 갱신되지 않는다. 검색 색인은 noindex 메타가 따로 막는다.
        (DIST / "robots.txt").write_text(
            "User-agent: kakaotalk-scrap\nAllow: /\n\n"
            "User-agent: facebookexternalhit\nAllow: /\n\n"
            "User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        (DIST / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\nDisallow: /tools/\nDisallow: /admin\nSitemap: {site}/sitemap.xml\n", encoding="utf-8")

    # config.json도 화면에 그대로 노출되므로 글과 같은 기준으로 검사한다.
    # affiliation은 의도적 표기라 일반 스캔에서 빼고 아래 [!] 항목으로 따로 고지 —
    # 그래야 본문에 실수로 들어간 보험사명이 이 한 건에 묻히지 않는다.
    scanned_cfg = {k: v for k, v in cfg.items()
                   if k not in ("affiliation", "affiliation_note", "affiliation_short")}
    cfg_doc = {"label": "config.json", "text": json.dumps(scanned_cfg, ensure_ascii=False, indent=1)}
    checklist, ok = compliance_check(posts + [cfg_doc], insurers, cfg.get("affiliation", "").strip())
    # dist/에 두면 사이트와 함께 공개된다(누구나 /심의체크리스트.txt로 열람). 작업 폴더에만 둔다.
    (ROOT / "심의체크리스트.txt").write_text(checklist, encoding="utf-8")
    print(checklist)
    print()
    # 고객에게 요청할 준비물 안내 (배포물이 아니므로 dist/가 아닌 작업 폴더에 둔다)
    todo, todo_n = client_todo(cfg, ROOT)
    (ROOT / "고객에게_보낼_안내.txt").write_text(todo, encoding="utf-8")

    # 보안 머리글 A+ (homepage-seo 7절, 11/18) — 단지 공용 부품을 그대로 쓴다. dist 를 다 지은 뒤라야 페이지 안 코드 지문이 맞는다.
    # 바깥 주소: 글꼴(구글·jsdelivr pretendard), 상품설명 도구의 pdf.js·QR(cdnjs)·pptxgenjs·mediabunny(jsdelivr)·음성(Google TTS).
    sys.path.insert(0, str(ENGINE.parent))
    import sec_headers
    track = re.match(r"https?://[^/]+", cfg.get("track_url") or "")
    sec_headers.write(
        DIST, worker=True, wasm=True, media="blob: data:",   # wasm: 실손 계산기 영수증 글자 인식(tesseract, 12/1)
        admin=("admin.html",), frame="https://www.youtube-nocookie.com",   # 관리 화면 경로별 예외 · 따라 하기 영상 창(assets/howto.js) — 12/2 수리(주석에 묻혀 있었음)
        script="https://cdn.jsdelivr.net/npm/ https://cdnjs.cloudflare.com/ajax/libs/pdf.js/4.10.38/ "
               "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/ https://static.cloudflareinsights.com/",   # Pages 방문 통계 beacon(법인 11/20)
        style="https://fonts.googleapis.com https://cdn.jsdelivr.net",
        font="data: https://fonts.gstatic.com https://cdn.jsdelivr.net",
        connect="blob: data: https://texttospeech.googleapis.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
                # 녹취 정리(tools/recording): transformers.js(jsdelivr) + Whisper 모델 파일(huggingface.co → cdn-lfs·xet 저장소로 넘김, 12/2)
                "https://huggingface.co https://*.huggingface.co https://*.hf.co https://cloudflareinsights.com"   # 방문 통계 보내는 주소(12/27: 스크립트만 열려 있고 이게 없어 통계가 안 갔다)
                + (" " + track.group(0) if track else ""))

    # 「연락처에 저장」 vCard (11/21) — 서버 없이 파일 하나. 카톡 주소는 진짜일 때만 넣는다.
    kakao = cfg.get("kakao_url", "")
    vcard = ["BEGIN:VCARD", "VERSION:3.0", f"N:{cfg['name']};;;;", f"FN:보험설계사 {cfg['name']}", "TITLE:보험설계사",
             "TEL;TYPE=CELL:" + re.sub(r"\D", "", cfg["phone"]), f"URL:{cfg['site_url']}",
             f"NOTE:{cfg['region']} 보험설계사" + (f" · 카카오톡 상담 {kakao}" if kakao and "xxxxxx" not in kakao else ""), "END:VCARD"]
    (DIST / "contact.vcf").write_text("\r\n".join(vcard) + "\r\n", encoding="utf-8")
    with (DIST / "_headers").open("a", encoding="utf-8") as f:   # 폰이 '연락처에 추가'로 열게 — 파일 종류를 명시
        f.write("\n/contact.vcf\n  Content-Type: text/vcard; charset=utf-8\n")
        # 녹취 정리의 「이 화면에서 녹음」만 마이크를 연다(12/4 실측: 사이트 전체 microphone=() 때문에 "마이크를 쓸 수 없습니다").
        # 사이트 규칙을 떼고(!) 마이크만 이 사이트(self)에 허용한 값으로 다시 붙인다 — 다른 권한은 그대로 막음
        pp = "  ! Permissions-Policy\n  Permissions-Policy: camera=(), microphone=(self), geolocation=(), payment=(), usb=(), browsing-topics=()\n"
        f.write(f"\n/tools/recording\n{pp}\n/tools/recording/*\n{pp}")

    if not cfg["track_url"]:
        print("[경고] track_url이 비어 있어 문의 추적이 꺼진 상태로 빌드됨 (지시서 6장: 추적 없으면 3개월 안에 이탈)")
    if todo_n:
        print(f"[대기] 고객에게 받을 것 {todo_n}건 → 고객에게_보낼_안내.txt (카톡 붙여넣기용)")
    print(f"빌드 완료: dist/  (글 {len(posts)}편, 심의 자동점검 {'통과' if ok else '위반 있음 — 위 목록 확인'})")


if __name__ == "__main__":
    use_unit(sys.argv[1] if len(sys.argv) > 1 else Path.cwd())
    main()
