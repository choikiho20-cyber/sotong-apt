# -*- coding: utf-8 -*-
"""도구 코드 보호 1단계 (11/8 대표님 "복제품 금방 나오면 재미없다") — 법인·보험 단지 공용(12/2, 법인 build.py 에서 옮김).
dist 에 들어가는 도구 JS 를 esbuild 로 압축·변수명 뒤섞기. 원본(법인도구/web·보험도구/web)은 그대로.
압축본 맨 앞 한 줄이 저작권 배너(= 워터마크, 화면엔 안 보임) + 빌드 서명(원본 해시 12자) + 세대 추적 번호(leak_trace).
2단계(서버로 산식 이전)는 유료 고객 뒤."""
import hashlib
import os
import shutil
import subprocess
import tempfile
from datetime import date


def _npx(args):
    """esbuild 를 세대 폴더 밖(임시 폴더)에서, 프로젝트 npm 설정을 무시하고 돌린다 — 세대 저장소(고객·글해줌 앱이 쓸 수 있음)에 심은
    .npmrc·package.json·node_modules/.bin 이 끼어들지 못하게(12/2 보안 검토). 레지스트리는 공식 것으로 고정."""
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("npx 가 없어 도구 코드를 다룰 수 없다(node 설치 필요). 보호 없이 배포하지 않는다.")
    cwd = tempfile.mkdtemp(prefix="apt_esbuild_", dir=os.environ.get("RUNNER_TEMP"))
    empty = os.path.join(cwd, "empty.npmrc"); open(empty, "w").close()   # 사용자 .npmrc 대신 빈 파일(npm 은 같은 경로를 두 번 못 읽어 nul 은 안 됨)
    env = {**os.environ, "npm_config_userconfig": empty, "npm_config_registry": "https://registry.npmjs.org/"}
    try:
        return subprocess.run([npx, "--yes", "esbuild@0.28.2", *args], cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(cwd, ignore_errors=True)

BANNER = "/*! (c) 2026 소통마케팅센터 · 글해줌 geulhaejum.kr · {label} · 무단 복제·배포·역설계 금지 · build {date} {sig} · TR-{tid} */"


def minify(root, tid, label):
    """root 아래 .js/.mjs 를 제자리에서 압축한다. esbuild 가 없으면 빌드를 멈춘다(보호가 조용히 꺼지면 안 되니까). 반환: (파일 수, 서명)."""
    files = sorted(p for p in root.rglob("*") if p.suffix in (".js", ".mjs"))
    sig = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:12]
    banner = BANNER.format(label=label, date=date.today().isoformat(), sig=sig, tid=tid)
    r = _npx(["--minify", "--target=es2022", "--charset=utf8", "--legal-comments=none", f"--banner:js={banner}",
              f"--outdir={root}", f"--outbase={root}", "--allow-overwrite", "--log-level=warning", *map(str, files)])
    if r.returncode:
        raise SystemExit("도구 코드 압축 실패:\n" + (r.stderr or r.stdout))
    return len(files), sig


def bundle(entry, out):
    """일꾼 조각(입구 + import 한 파일들)을 한 파일로 묶는다(압축은 안 함 — 자체검사가 값을 글자로 읽는다). Pages 는 dist/_worker.js 하나를 받는다."""
    r = _npx([str(entry), "--bundle", "--format=esm", "--target=es2022", "--charset=utf8", "--legal-comments=none", f"--outfile={out}", "--log-level=warning"])
    if r.returncode:
        raise SystemExit("일꾼 묶기 실패:\n" + (r.stderr or r.stdout))
