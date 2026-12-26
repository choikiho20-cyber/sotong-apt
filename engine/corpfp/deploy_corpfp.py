# -*- coding: utf-8 -*-
"""sotongcorp 올리기 — 틀 짓기 → (처음이면) 명단 DB·Pages 프로젝트·비밀값 → 명단 표 → 배포.
  python -X utf8 engine/corpfp/deploy_corpfp.py
비밀값은 ~/.sotong/ 에만 둔다(화면에 찍지 않음). SIGN_KEY 는 비밀번호 후추라 절대 바꾸면 안 된다 — 바꾸면 모든 사람의 비밀번호가 안 맞는다.
소통FP(sotongfp)와 프로젝트·명단 DB·비밀값 파일을 전부 따로 쓴다(서명 열쇠를 같이 쓰면 한쪽 쿠키·연결 코드가 다른 쪽에서도 통한다)."""
import json
import pathlib
import re
import secrets
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
KEYS = pathlib.Path.home() / ".sotong"
PROJECT = "sotongcorp"
TOML = HERE / "wrangler.toml"
EMPTY_ID = "00000000-0000-0000-0000-000000000000"   # wrangler.toml 의 빈자리 — 처음 올릴 때 진짜 번호로 바뀐다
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
        KEYS.mkdir(exist_ok=True)
        f.write_bytes(make().encode())
        print(f"  새 비밀값 만듦 → {f}")
    return f.read_bytes().strip()


def ensure_db():
    """명단 DB(D1 sotongcorp)가 없으면 만들고 그 번호를 wrangler.toml 에 적는다. 소통FP 의 DB 번호가 들어 있으면 멈춘다."""
    toml = TOML.read_text(encoding="utf-8")
    assert 'database_name = "sotongcorp"' in toml, "wrangler.toml 의 DB 이름이 sotongcorp 가 아니다 — 소통FP 명단에 닿으면 안 된다"
    if EMPTY_ID not in toml:
        return
    listed = wr("d1", "list", "--json")
    dbs = json.loads(listed[listed.index("["):listed.rindex("]") + 1])
    uuid = next((d["uuid"] for d in dbs if d["name"] == PROJECT), None)
    if not uuid:
        m = re.search(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", wr("d1", "create", PROJECT))
        if not m:
            sys.exit("D1 을 만들었는데 번호를 못 읽었다 — npx wrangler d1 list 로 확인")
        uuid = m[0]
        print("  명단 DB(D1) 만듦")
    TOML.write_text(toml.replace(EMPTY_ID, uuid), encoding="utf-8", newline="")


subprocess.run([sys.executable, "-X", "utf8", str(HERE / "build_corpfp.py")], check=True)
ensure_db()

if not re.search(rf"\b{PROJECT}\b", wr("pages", "project", "list")):
    wr("pages", "project", "create", PROJECT, "--production-branch=main", "--force")   # 4.158 부터 처음 만들 때 --force
    print("  Pages 프로젝트 만듦")
    # 비밀값은 배포 전에 넣어야 첫 배포부터 쓰인다. 줄바꿈 없이 바이트로(파이프 CRLF 사고 12/2)
    for name, f, make in [("SA_PASSWORD", "sotongcorp_admin.txt", lambda: secrets.token_urlsafe(12)),
                          ("SIGN_KEY", "sotongcorp_sign.txt", lambda: secrets.token_urlsafe(48))]:
        wr("pages", "secret", "put", name, "--project-name", PROJECT, input_bytes=key(f, make))
    print("  비밀값 2개 넣음 (운영자 비밀번호: ~/.sotong/sotongcorp_admin.txt)")

wr("d1", "execute", PROJECT, "--remote", "--file", "schema.sql")
out = wr("pages", "deploy", "--project-name", PROJECT, "--branch", "main", "--commit-dirty=true")
print("\n".join(l for l in out.splitlines() if "pages.dev" in l or "Uploaded" in l or "Success" in l))
