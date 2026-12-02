# -*- coding: utf-8 -*-
"""도구 페이지(비공개 원본의 복사본)에 canonical·JSON-LD·설명을 붙인다 — 법인·보험 단지 공용(12/2, 법인 build.py 에서 옮김).
원본은 손대지 않고 복사할 때마다 자동. 이미 있는 쪽은 건너뛴다(audit FAIL 0 조건)."""
import html
import json
import re


def seo(root, base, site):
    for p in root.rglob("*.html"):
        h = p.read_text(encoding="utf-8")
        rel = p.relative_to(root).as_posix()
        # Cloudflare Pages 는 .html 을 떼고 index 는 폴더 주소로 넘긴다 — 최종 주소를 canonical 로.
        url = base + re.sub(r"(?<![^/])index$", "", rel[:-5])
        title = html.unescape(re.search(r"<title>(.*?)</title>", h, re.S).group(1).strip())
        add = ""
        m = re.search(r'<meta name="description" content="([^"]*)"', h)
        desc = html.unescape(m.group(1)) if m else ""
        if len(desc) < 20:   # 설명이 없는 쪽은 첫 안내 문단에서 딴다
            lead = (re.search(r'<p class="(?:lead|sc-lead)">(.*?)</p>', h, re.S) or re.search(r"<main.*?<p[^>]*>(.*?)</p>", h, re.S))
            desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(lead.group(1)))).strip()[:150] if lead else title
            add += f'<meta name="description" content="{html.escape(desc)}">'
        if 'rel="canonical"' not in h:
            add += f'<link rel="canonical" href="{url}">'
        if "application/ld+json" not in h:
            add += '<script type="application/ld+json">' + json.dumps({
                "@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
                "url": url, "inLanguage": "ko", "isPartOf": {"@type": "WebSite", "url": f"{site}/"},
            }, ensure_ascii=False) + "</script>"
        if add:
            p.write_text(h.replace("</title>", "</title>" + add, 1), encoding="utf-8")
