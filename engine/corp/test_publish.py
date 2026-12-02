# -*- coding: utf-8 -*-
"""글해줌 연결 자체검사 — 단지 공용 engine/test_publish.py 를 법인 단지로 돌린다(12/2). 실행: python -X utf8 test_publish.py"""
import runpy
import sys
from pathlib import Path

sys.argv = [sys.argv[0], "corp"]
runpy.run_path(str(Path(__file__).resolve().parents[1] / "test_publish.py"), run_name="__main__")
