# -*- coding: utf-8 -*-
"""sotongfp 올리기 — 틀 짓기 → (처음이면) Pages 프로젝트·비밀값 → 명단 표 → 배포.
  python -X utf8 engine/fp/deploy_fp.py
비밀값은 ~/.sotong/ 에만 둔다(화면에 찍지 않음). SIGN_KEY 는 비밀번호 후추라 절대 바꾸면 안 된다 — 바꾸면 모든 설계사 비밀번호가 안 맞는다."""
import pathlib
import secrets
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
KEYS = pathlib.Path.home() / ".sotong"
PROJECT = "sotongfp"
NPX = "npx.cmd" if sys.platform == "win32" else "npx"


def wr(*args, input_bytes=None, check=True):
    r = subprocess.run([NPX, "--yes", "wrangler", *args], cwd=HERE, input=input_bytes, capture_output=True)
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    if check and r.returncode:
        sys.exit(f"wrangler {' '.join(args[:3])} 실패:\n{out[-1500:]}")
    return out


def key(name, make):
    f = KEYS / name
    if not f.exists():
        f.write_bytes(make().encode())
        print(f"  새 비밀값 만듦 → {f}")
    return f.read_bytes().strip()


subprocess.run([sys.executable, "-X", "utf8", str(HERE / "build_fp.py")], check=True)

if PROJECT not in wr("pages", "project", "list"):
    wr("pages", "project", "create", PROJECT, "--production-branch=main", "--force")   # 4.158 부터 처음 만들 때 --force
    print("  Pages 프로젝트 만듦")
    # 비밀값은 배포 전에 넣어야 첫 배포부터 쓰인다. 줄바꿈 없이 바이트로(파이프 CRLF 사고 12/2)
    for name, f, make in [("SA_PASSWORD", "sotongfp_admin.txt", lambda: secrets.token_urlsafe(12)),
                          ("SIGN_KEY", "sotongfp_sign.txt", lambda: secrets.token_urlsafe(48))]:
        wr("pages", "secret", "put", name, "--project-name", PROJECT, input_bytes=key(f, make))
    print("  비밀값 2개 넣음 (운영자 비밀번호: ~/.sotong/sotongfp_admin.txt)")

# 글해줌이 글을 보낼 때 쓰는 열쇠(12/25) — 처음 한 번 만들어 Pages 비밀값으로. 글해줌 서버에는 이 파일 값을 FP_POSTS_KEY 로 넣는다.
if not (KEYS / "sotongfp_posts.txt").exists():
    wr("pages", "secret", "put", "POSTS_KEY", "--project-name", PROJECT, input_bytes=key("sotongfp_posts.txt", lambda: secrets.token_urlsafe(48)))
    print("  글 열쇠 넣음 (~/.sotong/sotongfp_posts.txt)")

wr("d1", "execute", PROJECT, "--remote", "--file", "schema.sql")
out = wr("pages", "deploy", "--project-name", PROJECT, "--branch", "main", "--commit-dirty=true")
print("\n".join(l for l in out.splitlines() if "pages.dev" in l or "Uploaded" in l or "Success" in l))
