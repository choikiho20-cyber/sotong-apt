# -*- coding: utf-8 -*-
"""카톡·인스타 링크 미리보기 사진(assets/og-image.jpg, 1200×630)을 config.json 에서 그린다 (11/23).

왜: 10/27 손으로 만든 미리보기 사진에 「광주·전남」이 박혀 있어, 지역을 서울로 바꾼 뒤에도 카톡 카드엔 광주가 떴다.
이제 이름·지역 문구(eyebrow)·배지(badges)·소개 문장(tagline)·누끼 사진(hero_cutout)·주소를 설정에서 읽어 매번 새로 그린다.
지어낸 자격·숫자는 넣지 않는다 — 설정에 있는 값만. 파일 이름은 build.py 가 내용 해시를 붙여 카카오 옛 그림을 피한다.
실행: python -X utf8 make_og_image.py  (deploy.bat 이 build 전에 부른다)
"""
import json
import textwrap
import sys
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()   # 세대 폴더 (python make_og_card.py <세대 폴더>)
W, H = 1200, 630
NAVY_A, NAVY_B = (13, 21, 43), (24, 37, 66)
GOLD, GOLD_HI, GOLD_LO = (214, 176, 96), (241, 214, 150), (176, 136, 64)
WHITE, SOFT = (247, 246, 242), (196, 201, 212)
BOLD, REG = r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        nx = (cur + " " + w).strip()
        if draw.textlength(nx, font=f) <= max_w:
            cur = nx
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    name, region = cfg["name"], cfg.get("region", "")
    eyebrow = cfg.get("eyebrow") or f"{region} 전역 방문상담"
    tagline = cfg.get("tagline") or f"{region} 어디서든, 당신의 보험금과 보장을 살핍니다"
    badges = [b for b in (cfg.get("badges") or []) if b][:2]
    host = urlparse(cfg.get("site_url", "")).netloc

    # 바탕: 짙은 남색 사선 그라데이션 + 오른쪽에 가는 금색 격자
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        for x in range(W):
            t = (x / W) * 0.6 + (y / H) * 0.4
            px[x, y] = tuple(int(NAVY_A[i] + (NAVY_B[i] - NAVY_A[i]) * t) for i in range(3))
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for k in range(-H, W, 46):
        gd.line([(k + 560, 0), (k + 560 + H, H)], fill=(214, 176, 96, 30), width=1)
        gd.line([(k + 560 + H, 0), (k + 560, H)], fill=(214, 176, 96, 22), width=1)
    mask = Image.linear_gradient("L").rotate(90).resize((W, H))   # 왼쪽은 격자가 사라지게
    grid.putalpha(Image.eval(grid.getchannel("A"), lambda a: a).point(lambda a: a))
    im.paste(grid, (0, 0), Image.composite(grid.getchannel("A"), Image.new("L", (W, H), 0), mask))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-260, -260, 420, 380], fill=(214, 176, 96, 46))
    im.paste(glow.filter(ImageFilter.GaussianBlur(120)), (0, 0), glow.filter(ImageFilter.GaussianBlur(120)))

    # 누끼 사진(오른쪽 아래 붙임)
    cut = ROOT / (cfg.get("hero_cutout") or "")
    if cut.is_file():
        p = Image.open(cut).convert("RGBA")
        ph = 600
        p = p.resize((int(p.width * ph / p.height), ph), Image.LANCZOS)
        im.paste(p, (W - p.width + 115, H - ph + 30), p)   # 배지가 머리에 안 겹치게 오른쪽으로

    d = ImageDraw.Draw(im)
    x0 = 64
    f_eye, f_name, f_badge, f_tag, f_btn, f_host = font(BOLD, 25), font(BOLD, 112), font(BOLD, 24), font(BOLD, 38), font(BOLD, 27), font(REG, 19)
    d.text((W - 36, 26), host, font=f_host, fill=SOFT, anchor="ra")
    d.text((x0, 72), eyebrow.replace(" · ", "  |  "), font=f_eye, fill=GOLD_HI)
    d.text((x0 - 4, 112), name, font=f_name, fill=WHITE)
    # 배지(설정에 있는 것만)
    bx, by = x0 + int(d.textlength(name, font=f_name)) + 28, 150
    for b in badges:
        tw = int(d.textlength("★ " + b, font=f_badge))
        d.rounded_rectangle([bx, by, bx + tw + 40, by + 50], radius=25, fill=GOLD, outline=GOLD_HI, width=2)
        d.text((bx + 20, by + 25), "★ " + b, font=f_badge, fill=(40, 30, 10), anchor="lm")
        bx += tw + 54
    # 소개 문장(두 줄까지)
    lines = wrap(d, tagline, f_tag, 640)[:2]
    for i, ln in enumerate(lines):
        d.text((x0, 278 + i * 54), ln, font=f_tag, fill=WHITE)
    # 단추 모양
    by2 = 278 + len(lines) * 54 + 48
    label = "상담 문의 · 전화하기  ›"
    tw = int(d.textlength(label, font=f_btn))
    d.rounded_rectangle([x0, by2, x0 + tw + 64, by2 + 64], radius=32, fill=GOLD_LO, outline=GOLD_HI, width=2)
    d.text((x0 + 32, by2 + 32), label, font=f_btn, fill=(30, 22, 8), anchor="lm")

    out = ROOT / "assets" / "og-image.jpg"
    im.save(out, quality=90, optimize=True)
    print("미리보기 사진:", out.name, im.size, "| 지역 문구:", eyebrow, "| 배지:", badges)


if __name__ == "__main__":
    main()
