# -*- coding: utf-8 -*-
"""이사 검증: 두 dist 를 파일 단위로 비교한다. python _diff_dist.py <baseline> <new>"""
import hashlib
import sys
from pathlib import Path

a, b = Path(sys.argv[1]), Path(sys.argv[2])
fa = {p.relative_to(a).as_posix(): p for p in a.rglob("*") if p.is_file()}
fb = {p.relative_to(b).as_posix(): p for p in b.rglob("*") if p.is_file()}
h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
only_a, only_b = sorted(fa.keys() - fb.keys()), sorted(fb.keys() - fa.keys())
diff = sorted(k for k in fa.keys() & fb.keys() if h(fa[k]) != h(fb[k]))
print(f"baseline {len(fa)} / new {len(fb)} 파일")
print("baseline 에만:", only_a or "없음")
print("new 에만:", only_b or "없음")
print("내용 다른 파일:", diff or "없음")
for k in diff[:6]:
    ta, tb = fa[k].read_text(encoding="utf-8", errors="replace").splitlines(), fb[k].read_text(encoding="utf-8", errors="replace").splitlines()
    for i, (x, y) in enumerate(zip(ta, tb)):
        if x != y:
            print(f"  {k}:{i+1}\n    - {x[:160]}\n    + {y[:160]}")
            break
    else:
        print(f"  {k}: 줄 수 {len(ta)} vs {len(tb)}")
sys.exit(1 if (only_a or only_b or diff) else 0)
