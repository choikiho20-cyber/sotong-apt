# -*- coding: utf-8 -*-
"""법인 단지 짓고 올리기. 본체는 단지 공용 engine/apt_deploy.py(12/2) — 여기는 법인 단지의 다른 점(Kind)만.
  python -X utf8 deploy.py <세대|all>  ·  open <세대> 받은값.json [도메인]  ·  setup  ·  login <세대> <메일>  ·  admin <세대|all>  ·  new <세대> 받은값.json [도메인]
자세한 설명은 apt_deploy.py 맨 위."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]   # python -I(Actions)는 스크립트 폴더도 넣지 않는다
import apt_deploy  # noqa: E402

KIND = apt_deploy.Kind(
    name="corp", label="법인 단지", sample="demo-corp",
    tools=[("corp-tool", "법인도구", "corp_tool_key", "CORP_TOOL_KEY", "web")],   # 업무 도구 원본(비공개): 지을 때 web 만 받는다
    required=("name", "phone", "region", "region_official"),
    # 견본의 문구는 물려받고, 사람에 붙은 값은 비운다. 검색엔진 소유 확인값은 사이트마다 다르다(11/18)
    reset=dict(years="", kakao_url="", channels=[], og_title="", og_description="", hero_caption="", hero_video="",
               badges=[], credentials_are_samples=False, naver_verification="", track_url="",
               google_verification="", bing_verification="", daum_verification=""),
    sample_words=("수도권",),
)
apt_deploy.use(KIND)
GITIGNORE = apt_deploy.gitignore()   # test_publish.py 가 쓴다
from apt_deploy import *  # noqa: E402,F401,F403  (run·sh·check_unit·corp_units… 옛 이름 그대로)

if __name__ == "__main__":
    apt_deploy.cli()
