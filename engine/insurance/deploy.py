# -*- coding: utf-8 -*-
"""보험 단지(개인 보험설계사) 짓고 올리기. 본체는 단지 공용 engine/apt_deploy.py(12/2) — 여기는 보험 단지의 다른 점(Kind)만.
  python -X utf8 deploy.py <세대|all>  ·  open <세대> 받은값.json [도메인]  ·  setup  ·  login <세대> <메일>  ·  admin <세대|all>  ·  new <세대> 받은값.json [도메인]
자세한 설명은 apt_deploy.py 맨 위. 견본 세대 demo-insurance = boheom-sample.pages.dev"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import apt_deploy  # noqa: E402


def toml(cfg, dist):
    """상품 설명 도구의 상품 서랍·광고 성적표는 D1(DB 바인딩)을 쓴다 — 세대 config 의 d1_database_* 를 올리기 설정으로.
    값 모양은 apt_deploy.check_unit 이 좁힌다(영문·숫자·하이픈). 없으면 설정 없이 올린다(서랍·성적표 꺼짐)."""
    if not cfg.get("d1_database_id"):
        return ""
    return (f'name = "{cfg["pages_project"]}"\npages_build_output_dir = "{dist.resolve().as_posix()}"\ncompatibility_date = "2026-09-09"\n\n'
            f'[[d1_databases]]\nbinding = "DB"\ndatabase_name = "{cfg.get("d1_database_name") or cfg["pages_project"]}"\ndatabase_id = "{cfg["d1_database_id"]}"\n')


KIND = apt_deploy.Kind(
    name="insurance", label="보험 단지", sample="demo-insurance",
    # 업무 도구 원본(비공개): 보험도구(web/·product/) 전부 + 상품 설명 도구가 빌리는 영상 엔진(법인도구/web 의 motion.js·sfx)
    tools=[("insurance-tool", "보험도구", "insurance_tool_key", "INSURANCE_TOOL_KEY", ""),
           ("corp-tool", "법인도구", "corp_tool_key", "CORP_TOOL_KEY", "web")],
    required=("name", "phone", "region"),
    # 견본의 문구(소개·원칙·FAQ·광고 페이지·예시 사례)는 물려받고, 사람에 붙은 값·의무 표시 값은 비운다. 예시 사례는 「예시」 표시가 붙은 채 남는다(cases_are_samples)
    reset=dict(years="", kakao_url="", same_as=[], og_title="", og_description="", hero_video="", badges=[], stats=[],
               credentials_are_samples=False, naver_verification="", track_url="", registration_no="", agency_name="",
               agency_reg_no="", review_no="", review_valid="", notice="", notice_on=False, admin_repo="", d1_database_id="", d1_database_name=""),
    toml=toml,
)
apt_deploy.use(KIND)
GITIGNORE = apt_deploy.gitignore()
from apt_deploy import *  # noqa: E402,F401,F403

if __name__ == "__main__":
    apt_deploy.cli()
