# -*- coding: utf-8 -*-
"""글해줌 글 → 보험 세대 홈페이지 글. 본체는 단지 공용 engine/apt_publish.py(12/2) — 여기는 보험 build·보험사 목록을 넣는 연결 파일.
  python -I engine/insurance/publish.py --inbox --unit <세대>     inbox 전부 처리 (Actions)
  python engine/insurance/publish.py --json 글.json --unit <세대>  한 편만 넣어 보기"""
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path[:0] = [str(ENGINE), str(ENGINE.parent)]
import build  # noqa: E402
import apt_publish  # noqa: E402

apt_publish.use(build, json.loads((ENGINE / "insurers.json").read_text(encoding="utf-8")))   # 심의 규칙 「보험사명 미포함」에 이름 목록이 필요
SAFE_HREF, post_problems, use_unit = apt_publish.SAFE_HREF, apt_publish.post_problems, apt_publish.use_unit

if __name__ == "__main__":
    apt_publish.main()
