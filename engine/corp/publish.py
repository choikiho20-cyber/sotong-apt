# -*- coding: utf-8 -*-
"""글해줌 글 → 법인 세대 홈페이지 글. 본체는 단지 공용 engine/apt_publish.py(12/2) — 여기는 법인 build 를 넣는 연결 파일.
  python -I engine/corp/publish.py --inbox --unit <세대>     inbox 전부 처리 (Actions)
  python engine/corp/publish.py --json 글.json --unit <세대>  한 편만 넣어 보기"""
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path[:0] = [str(ENGINE), str(ENGINE.parent)]   # -I(Actions)는 스크립트 폴더도 넣지 않는다 — 'import build' 가 엔진 것을 잡게
import build  # noqa: E402
import apt_publish  # noqa: E402

apt_publish.use(build)
SAFE_HREF, post_problems, use_unit = apt_publish.SAFE_HREF, apt_publish.post_problems, apt_publish.use_unit   # deploy.check_unit·옛 호출용

if __name__ == "__main__":
    apt_publish.main()
