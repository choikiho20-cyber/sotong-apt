# -*- coding: utf-8 -*-
"""/tools 글해줌 구독 문 일꾼(engine/tools_gate.js)에 세대 값을 넣는다 — 법인·보험 단지 공용(12/2).
설정은 tools_gate.js 맨 위 주석(Pages 환경변수 TOOLS_PASSWORD / TOOLS_API_KEY·TOOLS_OWNER_EMAIL / 체험 TOOLS_TRIAL_SECRET / 관리 GH_APP_*)."""
import json
import os
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent


def render(home, admin_repo, tools_home, trial):
    """값은 전부 json.dumps(따옴표 포함) — 값이 어떻든 문자열 밖으로 못 나간다(11/21 보안 검토). 호스트 모양은 부르는 쪽이 좁힌다."""
    src = (ENGINE / "tools_gate.js").read_text(encoding="utf-8")
    for k, v in {"__HOME__": home, "__ADMIN_REPO__": admin_repo, "__TOOLS_HOME__": tools_home,
                 "__TRIAL_WHAT__": trial["what"], "__TRIAL_NOTE__": trial["note"], "__TRIAL_PRIVACY__": trial["privacy"]}.items():
        assert src.count(k) == 1, k
        src = src.replace(k, json.dumps(v, ensure_ascii=False))
    return src


def home_of(site):
    """정식 주소(pages.dev 등 임시 주소가 아닐 때)의 호스트. 옛 임시 주소 → 정식 주소 301 에 쓴다."""
    staging = any(h in site for h in ("pages.dev", "netlify.app", "vercel.app", "github.io", "example.com"))
    home = "" if staging else re.sub(r"^https?://", "", site).split("/")[0]
    if home and not re.fullmatch(r"[A-Za-z0-9.-]+", home):
        sys.exit(f"site_url 호스트 모양이 이상합니다: {home}")
    return home


def admin_repo_of(cfg):
    """관리 화면·일꾼에 들어가는 저장소 이름(owner/name). config 는 고객(관리 화면 열쇠)이 고칠 수 있는 파일이라, Actions 에서는
    GitHub 이 주는 GITHUB_REPOSITORY(고객이 못 바꾸는 값)로 고정하고 config 가 다르면 짓지 않는다 — 남의 저장소 이름을 적어 그 저장소
    열쇠를 받아 가는 길을 막는다(11/21 보안 검토). 이 PC 미리보기만 config 값."""
    repo = (cfg.get("admin_repo") or "").strip()
    if repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        sys.exit(f"config admin_repo 는 owner/name 모양이어야 합니다: {repo}")
    real = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if real and repo and repo != real:
        sys.exit(f"config admin_repo({repo})가 이 저장소({real})와 다릅니다 — 다른 저장소 열쇠는 발급하지 않습니다")
    return real or repo
