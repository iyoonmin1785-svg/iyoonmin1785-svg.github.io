#!/usr/bin/env python3
"""
Yunmin's Lab — 정적 블로그 빌더
=================================

content/posts/*.md   → posts/<slug>.html, index.html, 카테고리 페이지, sitemap, rss
content/pages/*.md   → <slug>.html (about, contact, privacy ...)
templates/*.html     → 페이지 골격
assets/              → 그대로 복사되는 정적 파일 (CSS, JS, 이미지)

사용법:
    python3 build.py

외부 라이브러리가 필요 없습니다. 파이썬 3.8 이상이면 됩니다.
글을 추가하려면 content/posts/ 에 마크다운 파일을 하나 만들고 build.py를 다시 실행하세요.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONTENT = BASE / "content"
TPL_DIR = BASE / "templates"
SITE_JSON = CONTENT / "site.json"

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


# --------------------------------------------------------------------------
# 작은 도구들
# --------------------------------------------------------------------------
def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def fill(template: str, ctx: dict) -> str:
    """{{key}} 를 ctx 값으로 바꾼다. 없는 키는 오류로 알려 준다."""

    def sub(match: re.Match) -> str:
        key = match.group(1)
        if key not in ctx:
            raise KeyError(f"템플릿 변수를 찾을 수 없습니다: {{{{{key}}}}}")
        return str(ctx[key])

    return re.sub(r"\{\{(\w+)\}\}", sub, template)


def parse_front_matter(text: str) -> tuple[dict, str]:
    """--- 로 감싼 머리말을 읽는다. 외부 YAML 라이브러리 없이 쓰는 최소 문법."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not match:
        return {}, text

    data: dict = {}
    for raw in match.group(1).splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if value.startswith("[") and value.endswith("]"):
            data[key] = [
                item.strip().strip('"').strip("'")
                for item in value[1:-1].split(",")
                if item.strip()
            ]
        elif value.lower() in ("true", "false"):
            data[key] = value.lower() == "true"
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            data[key] = value[1:-1]
        else:
            data[key] = value
    return data, text[match.end():]


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\-]+", "-", value)
    return re.sub(r"-{2,}", "-", value).strip("-") or "post"


def date_label(iso: str) -> str:
    """2026-12-07 → 2026.12.07"""
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%Y.%m.%d")
    except ValueError:
        return iso


def rfc822(iso: str) -> str:
    try:
        dt = datetime.strptime(iso, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        dt = datetime.now(timezone.utc)
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")


# --------------------------------------------------------------------------
# 마크다운 → HTML (이 블로그에 필요한 문법만)
# --------------------------------------------------------------------------
class Markdown:
    def __init__(self, rel: str = "") -> None:
        self.rel = rel
        self.toc: list[dict] = []

    def url(self, target: str) -> str:
        """'/about.html' 처럼 사이트 뿌리 기준 경로를 페이지 깊이에 맞춰 바꾼다."""
        if target.startswith("/"):
            return self.rel + target.lstrip("/")
        return target

    def inline(self, text: str) -> str:
        text = html.escape(text, quote=False)
        text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

        def image(match: re.Match) -> str:
            return f'<img src="{self.url(match.group(2))}" alt="{match.group(1)}" loading="lazy">'

        def link(match: re.Match) -> str:
            href = match.group(2)
            external = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
            return f'<a href="{self.url(href)}"{external}>{match.group(1)}</a>'

        text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", image, text)
        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![*\w])\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", text)
        return text

    def render(self, text: str) -> str:
        lines = text.replace("\r\n", "\n").split("\n")
        out: list[str] = []
        i, total = 0, len(lines)

        while i < total:
            raw = lines[i]
            line = raw.strip()

            if not line:
                i += 1
                continue

            # 코드 블록
            if line.startswith("```"):
                lang = line[3:].strip()
                i += 1
                buf: list[str] = []
                while i < total and not lines[i].strip().startswith("```"):
                    buf.append(lines[i])
                    i += 1
                i += 1
                cls = f' class="language-{esc(lang)}"' if lang else ""
                out.append(f"<pre><code{cls}>{html.escape(chr(10).join(buf))}</code></pre>")
                continue

            # 제목
            heading = re.match(r"^(#{1,6})\s+(.*)$", line)
            if heading:
                level = len(heading.group(1))
                label = heading.group(2).strip()
                if level in (2, 3):
                    anchor = f"sec-{len(self.toc) + 1}"
                    self.toc.append(
                        {"level": level, "text": re.sub(r"[*`_]", "", label), "id": anchor}
                    )
                    out.append(f'<h{level} id="{anchor}">{self.inline(label)}</h{level}>')
                else:
                    out.append(f"<h{level}>{self.inline(label)}</h{level}>")
                i += 1
                continue

            # 구분선
            if re.match(r"^(-{3,}|\*{3,}|_{3,})$", line):
                out.append("<hr>")
                i += 1
                continue

            # 인용
            if line.startswith(">"):
                buf = []
                while i < total and lines[i].strip().startswith(">"):
                    buf.append(lines[i].strip()[1:].strip())
                    i += 1
                body = "<br>".join(self.inline(item) for item in buf if item)
                out.append(f"<blockquote><p>{body}</p></blockquote>")
                continue

            # 표
            if (
                "|" in line
                and i + 1 < total
                and re.match(r"^\|?\s*:?-{2,}[\s:|-]*$", lines[i + 1].strip())
            ):
                header = [cell.strip() for cell in line.strip().strip("|").split("|")]
                i += 2
                rows: list[list[str]] = []
                while i < total and "|" in lines[i] and lines[i].strip():
                    rows.append(
                        [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
                    )
                    i += 1
                thead = "".join(f"<th>{self.inline(cell)}</th>" for cell in header)
                tbody = "".join(
                    "<tr>" + "".join(f"<td>{self.inline(cell)}</td>" for cell in row) + "</tr>"
                    for row in rows
                )
                out.append(
                    '<div class="table-wrap"><table><thead><tr>'
                    f"{thead}</tr></thead><tbody>{tbody}</tbody></table></div>"
                )
                continue

            # 목록
            if re.match(r"^([-*+]|\d+\.)\s+", line):
                ordered = bool(re.match(r"^\d+\.\s+", line))
                items: list[str] = []
                while i < total:
                    current = lines[i]
                    stripped = current.strip()
                    bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
                    number = re.match(r"^\d+\.\s+(.*)$", stripped)
                    if bullet and not ordered:
                        items.append(bullet.group(1))
                    elif number and ordered:
                        items.append(number.group(1))
                    elif stripped and items and current.startswith(("  ", "\t")):
                        items[-1] = items[-1] + " " + stripped
                    else:
                        break
                    i += 1
                tag = "ol" if ordered else "ul"
                body = "".join(f"<li>{self.inline(item)}</li>" for item in items)
                out.append(f"<{tag}>{body}</{tag}>")
                continue

            # 문단
            buf = []
            while i < total:
                current = lines[i]
                stripped = current.strip()
                if not stripped:
                    break
                if (
                    stripped.startswith("#")
                    or stripped.startswith("```")
                    or stripped.startswith(">")
                    or re.match(r"^([-*+]|\d+\.)\s+", stripped)
                    or re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped)
                ):
                    break
                buf.append(stripped)
                i += 1
            out.append(f"<p>{self.inline(' '.join(buf))}</p>")

        return "\n".join(out)


# --------------------------------------------------------------------------
# 사이트 읽기
# --------------------------------------------------------------------------
def load_site() -> dict:
    return json.loads(read(SITE_JSON))


def load_posts(site: dict) -> list[dict]:
    posts: list[dict] = []
    for path in sorted((CONTENT / "posts").glob("*.md")):
        meta, body = parse_front_matter(read(path))
        if meta.get("draft") is True:
            continue
        slug = meta.get("slug") or path.stem
        md = Markdown(rel="../")
        content_html = md.render(body)
        text_only = re.sub(r"<[^>]+>", "", content_html)
        minutes = max(1, round(len(text_only) / 450))
        category = meta.get("category", "")
        posts.append(
            {
                "slug": slug,
                "title": meta.get("title", slug),
                "description": meta.get("description", ""),
                "date": meta.get("date", ""),
                "category": category,
                "tags": meta.get("tags", []),
                "cover": meta.get("cover", ""),
                "featured": meta.get("featured") is True,
                "html": content_html,
                "toc": md.toc,
                "minutes": minutes,
                "chars": len(text_only),
            }
        )
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    return posts


def load_pages() -> list[dict]:
    pages: list[dict] = []
    for path in sorted((CONTENT / "pages").glob("*.md")):
        meta, body = parse_front_matter(read(path))
        pages.append(
            {
                "slug": meta.get("slug") or path.stem,
                "title": meta.get("title", path.stem),
                "description": meta.get("description", ""),
                "body": body,
            }
        )
    return pages


# --------------------------------------------------------------------------
# 공통 조각
# --------------------------------------------------------------------------
def category_map(site: dict) -> dict:
    return {cat["key"]: cat for cat in site["categories"]}


def post_count_by_category(posts: list[dict]) -> dict:
    counts = {}
    for post in posts:
        counts[post["category"]] = counts.get(post["category"], 0) + 1
    return counts


def header_html(site: dict, rel: str, active: str) -> str:
    links = [
        ("posts", "글", "index.html"),
        ("english", "English", "english.html"),
        ("ai-tech", "AI &amp; Tech", "ai-tech.html"),
        ("startup-log", "Startup Log", "startup-log.html"),
        ("about", "About", "about.html"),
        ("contact", "Contact", "contact.html"),
    ]
    items = []
    for key, label, href in links:
        current = ' aria-current="page"' if key == active else ""
        items.append(f'<li><a href="{rel}{href}"{current}>{label}</a></li>')
    nav = "\n        ".join(items)

    return f"""<header class="site-header" id="site-header">
  <div class="header-inner">
    <a class="brand" href="{rel}index.html" aria-label="{esc(site['name'])} 홈">
      <span class="brand-mark" aria-hidden="true">두</span>
      <span class="brand-text">
        <span class="brand-name">{esc(site['name'])}</span>
        <span class="brand-sub">{esc(site.get('name_en', site['tagline']))}</span>
      </span>
    </a>
    <nav class="nav" id="site-nav" aria-label="주요 메뉴">
      <ul>
        {nav}
      </ul>
    </nav>
    <div class="header-actions">
      <button class="icon-btn theme-toggle" type="button" data-theme-toggle aria-label="다크 모드로 바꾸기" aria-pressed="false">
        <svg class="icon icon-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>
        <svg class="icon icon-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2v2.4M12 19.6V22M2 12h2.4M19.6 12H22M4.9 4.9l1.7 1.7M17.4 17.4l1.7 1.7M19.1 4.9l-1.7 1.7M6.6 17.4l-1.7 1.7"/></svg>
      </button>
      <button class="icon-btn nav-toggle" type="button" data-nav-toggle aria-label="메뉴 열기" aria-expanded="false" aria-controls="site-nav">
        <span class="bar"></span><span class="bar"></span>
      </button>
    </div>
  </div>
</header>"""


def footer_html(site: dict, rel: str) -> str:
    cats = category_map(site)
    cat_items = "\n        ".join(
        f'<li><a href="{rel}{cat["slug"]}.html">{esc(cat["label"])}</a></li>'
        for cat in site["categories"]
    )
    year = date.today().year
    return f"""<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-brand">
      <a class="brand" href="{rel}index.html">
        <span class="brand-mark" aria-hidden="true">두</span>
        <span class="brand-name">{esc(site['name'])}</span>
      </a>
      <p>{esc(site['author']['bio'])}</p>
    </div>
    <nav class="footer-col" aria-label="카테고리">
      <h3>카테고리</h3>
      <ul>
        {cat_items}
      </ul>
    </nav>
    <nav class="footer-col" aria-label="페이지">
      <h3>페이지</h3>
      <ul>
        <li><a href="{rel}about.html">소개</a></li>
        <li><a href="{rel}contact.html">문의</a></li>
        <li><a href="{rel}privacy.html">개인정보처리방침</a></li>
        <li><a href="{rel}rss.xml">RSS</a></li>
      </ul>
    </nav>
  </div>
  <div class="footer-bottom">
    <p>© {year} {esc(site['author']['name'])}. All rights reserved.</p>
    <p>{esc(site['name'])} · 전주에서 쓰고 있습니다</p>
  </div>
</footer>"""


def post_card(post: dict, cat: dict, rel: str, extra_class: str = "") -> str:
    cover = rel + post["cover"] if post["cover"] else ""
    media = (
        f'<div class="card-media"><img src="{esc(cover)}" alt="" width="1200" height="630" loading="lazy"></div>'
        if cover
        else '<div class="card-media card-media--plain" aria-hidden="true"></div>'
    )
    return f"""<article class="card {extra_class}" data-category="{esc(post['category'])}">
  <a class="card-link" href="{rel}posts/{esc(post['slug'])}.html">
    {media}
    <div class="card-body">
      <span class="card-cat" style="--cat:{cat['color']}">{esc(cat['label'])}</span>
      <h3 class="card-title">{esc(post['title'])}</h3>
      <p class="card-excerpt">{esc(post['description'])}</p>
      <div class="card-meta">
        <time datetime="{esc(post['date'])}">{date_label(post['date'])}</time>
        <span aria-hidden="true">·</span>
        <span>{post['minutes']}분 읽기</span>
      </div>
    </div>
  </a>
</article>"""


def head_html(
    *,
    site: dict,
    title: str,
    description: str,
    canonical: str,
    rel: str,
    og_type: str = "website",
    image: str = "",
    jsonld: list | None = None,
) -> str:
    base = site["base_url"].rstrip("/") + "/"
    og_image = image or (base + "assets/img/og-default.png")
    ld = ""
    if jsonld:
        payload = json.dumps(jsonld if len(jsonld) > 1 else jsonld[0], ensure_ascii=False, indent=2)
        ld = f'<script type="application/ld+json">\n{payload}\n</script>'
    keywords = ", ".join(site.get("keywords", []))
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="keywords" content="{esc(keywords)}">
<meta name="author" content="{esc(site['author']['name'])}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="robots" content="index, follow, max-image-preview:large">

<meta property="og:type" content="{esc(og_type)}">
<meta property="og:site_name" content="{esc(site['name'])}">
<meta property="og:locale" content="{esc(site['locale'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_image)}">

<meta name="theme-color" content="#F7F4ED" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0F1211" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{rel}assets/img/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{rel}favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="{rel}assets/img/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="{esc(site['name'])} RSS" href="{rel}rss.xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{rel}assets/css/style.css">
<script>(function(){{try{{var s=localStorage.getItem('theme');var d=window.matchMedia('(prefers-color-scheme: dark)').matches;document.documentElement.dataset.theme=s||(d?'dark':'light');}}catch(e){{}}}})();</script>

<!-- Google AdSense: 애드센스 승인 후 아래 두 줄의 주석을 해제하고 ca-pub-XXXXXXXXXXXXXXXX 을 실제 값으로 바꾸세요.
<meta name="google-adsense-account" content="ca-pub-XXXXXXXXXXXXXXXX">
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-XXXXXXXXXXXXXXXX" crossorigin="anonymous"></script>
-->
{ld}"""


def layout(tpl_name: str, ctx: dict) -> str:
    layout_tpl = read(TPL_DIR / "layout.html")
    body_tpl = read(TPL_DIR / tpl_name)
    ctx = dict(ctx)
    ctx["content"] = fill(body_tpl, ctx)
    return fill(layout_tpl, ctx)


def base_ctx(site: dict, rel: str, active: str, page_title: str, description: str, canonical: str,
             og_type: str = "website", image: str = "", jsonld: list | None = None) -> dict:
    return {
        "lang": site.get("lang", "ko"),
        "rel": rel,
        "head": head_html(
            site=site,
            title=page_title,
            description=description,
            canonical=canonical,
            rel=rel,
            og_type=og_type,
            image=image,
            jsonld=jsonld,
        ),
        "header": header_html(site, rel, active),
        "footer": footer_html(site, rel),
        "progress": '<div class="progress" aria-hidden="true"><span id="progress-bar"></span></div>',
        "site_name": esc(site["name"]),
        "year": date.today().year,
    }


# --------------------------------------------------------------------------
# 페이지 생성
# --------------------------------------------------------------------------
def build_home(site: dict, posts: list[dict]) -> None:
    cats = category_map(site)
    counts = post_count_by_category(posts)
    rel = ""

    featured = next((p for p in posts if p["featured"]), posts[0] if posts else None)
    rest = [p for p in posts if not featured or p["slug"] != featured["slug"]]

    panel_items = "\n        ".join(
        f'<li><a href="{cat["slug"]}.html">'
        f'<span class="dot" style="--cat:{cat["color"]}"></span>'
        f'<span class="panel-name">{esc(cat["label"])}</span>'
        f'<span class="panel-count">{counts.get(cat["key"], 0)}</span></a></li>'
        for cat in site["categories"]
    )

    chips = [f'<a class="chip is-active" href="#posts" data-filter="all">전체 <span>{len(posts)}</span></a>']
    for cat in site["categories"]:
        chips.append(
            f'<a class="chip" href="{cat["slug"]}.html" data-filter="{cat["key"]}">'
            f'{esc(cat["label"])} <span>{counts.get(cat["key"], 0)}</span></a>'
        )

    featured_html = ""
    if featured:
        cat = cats[featured["category"]]
        featured_html = f"""<article class="featured-card" data-category="{esc(featured['category'])}">
  <a class="featured-link" href="posts/{esc(featured['slug'])}.html">
    <div class="featured-media">
      <img src="{esc(featured['cover'])}" alt="" width="1200" height="630">
    </div>
    <div class="featured-body">
      <span class="card-cat" style="--cat:{cat['color']}">{esc(cat['label'])}</span>
      <h2>{esc(featured['title'])}</h2>
      <p>{esc(featured['description'])}</p>
      <div class="card-meta">
        <time datetime="{esc(featured['date'])}">{date_label(featured['date'])}</time>
        <span aria-hidden="true">·</span>
        <span>{featured['minutes']}분 읽기</span>
      </div>
      <span class="text-link">읽어 보기 →</span>
    </div>
  </a>
</article>"""

    cards = "\n".join(post_card(p, cats[p["category"]], rel) for p in rest)

    newsletter = site["newsletter"]
    cta = f"""<div class="cta-card">
  <div class="cta-copy">
    <p class="eyebrow">NEXT MEETUP</p>
    <h2>{esc(newsletter['title'])}</h2>
    <p>{esc(newsletter['body'])}</p>
  </div>
  <div class="cta-actions">
    <a class="btn btn-primary" href="contact.html">{esc(newsletter['button'])}</a>
    <a class="btn btn-quiet" href="about.html">모임 안내 보기</a>
  </div>
</div>"""

    body_vars = {
        "hero_title": "영어와 AI,<br>그리고 창업의 기록",
        "hero_lede": esc(
            "성인 영어회화를 가르치고, 전주에서 언어교환 커뮤니티를 준비합니다. "
            "영어를 원리로 이해하는 법, AI로 일을 줄이는 법, 검증의 과정을 기록합니다."
        ),
        "panel_items": panel_items,
        "panel_foot": "주 2회, 길게 쓰지 않습니다.",
        "featured": featured_html,
        "filters": "\n        ".join(chips),
        "cards": cards,
        "cta": cta,
    }

    canonical = site["base_url"].rstrip("/") + "/"
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": site["name"],
            "alternateName": site.get("name_en", ""),
            "url": canonical,
            "description": site["description"],
            "inLanguage": site["lang"],
            "publisher": {"@type": "Person", "name": site["author"]["name"]},
        },
        {
            "@context": "https://schema.org",
            "@type": "Person",
            "name": site["author"]["name"],
            "alternateName": site["author"]["handle"],
            "description": site["author"]["bio"],
            "jobTitle": site["author"]["job"],
            "url": canonical,
        },
    ]

    ctx = base_ctx(
        site,
        rel,
        "posts",
        f"{site['name']} — {site['tagline']}",
        site["description"],
        canonical,
        image=canonical + "assets/img/og-default.png",
        jsonld=jsonld,
    )
    ctx["body_class"] = "page-home"
    write(BASE / "index.html", layout("index.html", {**ctx, **body_vars}))
    write(BASE / "404.html", build_404(site))


def build_404(site: dict) -> str:
    rel = ""
    body = f"""<section class="page-head">
  <p class="eyebrow">404</p>
  <h1>페이지를 찾을 수 없습니다</h1>
  <p class="lede">주소가 바뀌었거나, 글이 아직 없을 수 있습니다. 아래에서 다시 찾아보세요.</p>
  <div class="hero-actions">
    <a class="btn btn-primary" href="{rel}index.html">홈으로</a>
    <a class="btn btn-ghost" href="{rel}index.html#posts">전체 글 보기</a>
  </div>
</section>"""
    ctx = base_ctx(site, rel, "", f"페이지를 찾을 수 없습니다 — {site['name']}",
                   "요청한 페이지를 찾을 수 없습니다.", site["base_url"], og_type="website")
    ctx["body_class"] = "page-404"
    return layout("page.html", {**ctx, "content": body, "post_extra": ""})


def build_category(site: dict, posts: list[dict], cat: dict) -> None:
    cats = category_map(site)
    selected = [p for p in posts if p["category"] == cat["key"]]
    cards = "\n".join(post_card(p, cats[p["category"]], "") for p in selected)
    body = f"""<section class="page-head page-head--cat" style="--cat:{cat['color']}">
  <p class="eyebrow">{esc(cat['label'])}</p>
  <h1>{esc(cat['label'])} <span class="head-sub">{esc(cat['label_ko'])}</span></h1>
  <p class="lede">{esc(cat['desc'])}</p>
  <p class="count">{len(selected)}개의 글</p>
</section>
<section class="posts">
  <div class="post-grid">
    {cards}
  </div>
  <p class="back-link"><a href="index.html#posts">← 모든 글 보기</a></p>
</section>"""

    canonical = site["base_url"].rstrip("/") + f"/{cat['slug']}.html"
    jsonld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"{cat['label']} — {site['name']}",
        "description": cat["desc"],
        "url": canonical,
        "inLanguage": site["lang"],
    }
    ctx = base_ctx(site, "", cat["key"], f"{cat['label']} — {site['name']}", cat["desc"], canonical, jsonld=[jsonld])
    ctx["body_class"] = f"page-category cat-{cat['key']}"
    write(BASE / f"{cat['slug']}.html", layout("category.html", {**ctx, "content": body}))


def build_post(site: dict, posts: list[dict], post: dict) -> None:
    cats = category_map(site)
    cat = cats[post["category"]]
    idx = posts.index(post)
    prev_post = posts[idx + 1] if idx + 1 < len(posts) else None  # 더 오래된 글
    next_post = posts[idx - 1] if idx > 0 else None  # 더 새로운 글

    toc_items = "".join(
        f'<li class="toc-l{item["level"]}"><a href="#{item["id"]}">{esc(item["text"])}</a></li>'
        for item in post["toc"]
        if item["level"] == 2
    )
    toc = ""
    if toc_items:
        toc = f"""<aside class="toc" aria-label="목차">
  <details open>
    <summary>목차</summary>
    <ol>{toc_items}</ol>
  </details>
</aside>"""

    tags = ""
    if post["tags"]:
        tags = (
            '<ul class="tags" aria-label="태그">'
            + "".join(f"<li>#{esc(tag)}</li>" for tag in post["tags"])
            + "</ul>"
        )

    related = [
        p for p in posts if p["slug"] != post["slug"] and p["category"] == post["category"]
    ][:2]
    if len(related) < 2:
        extra = [p for p in posts if p["slug"] != post["slug"] and p not in related]
        related += extra[: 2 - len(related)]
    related_html = (
        '<section class="related">\n  <h2>함께 읽으면 좋은 글</h2>\n  <div class="post-grid post-grid--2">\n'
        + "\n".join(post_card(p, cats[p["category"]], "../", "card-sm") for p in related)
        + "\n  </div>\n</section>"
        if related
        else ""
    )

    def nav_card(target: dict | None, direction: str) -> str:
        if not target:
            return ""
        label = "다음 글" if direction == "next" else "이전 글"
        return f"""<a class="postnav-item" href="{esc(target['slug'])}.html">
    <span class="postnav-label">{label}</span>
    <span class="postnav-title">{esc(target['title'])}</span>
  </a>"""

    postnav = ""
    if prev_post or next_post:
        postnav = f"""<nav class="postnav" aria-label="글 이동">
    {nav_card(prev_post, 'prev')}
    {nav_card(next_post, 'next')}
  </nav>"""

    author = site["author"]
    body = f"""<article class="post">
  <nav class="breadcrumb" aria-label="현재 위치">
    <a href="../index.html">홈</a>
    <span aria-hidden="true">/</span>
    <a href="../{esc(cat['slug'])}.html">{esc(cat['label'])}</a>
  </nav>

  <header class="post-head">
    <span class="card-cat" style="--cat:{cat['color']}">{esc(cat['label'])}</span>
    <h1>{esc(post['title'])}</h1>
    <p class="post-lede">{esc(post['description'])}</p>
    <div class="post-meta">
      <time datetime="{esc(post['date'])}">{date_label(post['date'])}</time>
      <span aria-hidden="true">·</span>
      <span>{post['minutes']}분 읽기</span>
      <span aria-hidden="true">·</span>
      <span>{esc(author['name'])}</span>
    </div>
  </header>

  {f'<figure class="post-cover"><img src="../' + esc(post["cover"]) + '" alt="" width="1200" height="630"></figure>' if post['cover'] else ''}

  <div class="post-layout">
    {toc}
    <div class="post-body">
      <!-- 광고 슬롯: 승인 후 애드센스 코드를 이 주석 자리에 넣으세요 (본문 상단) -->
      <div class="ad-slot" data-ad="in-article-top" aria-hidden="true"></div>
      {post['html']}
      <!-- 광고 슬롯: 승인 후 애드센스 코드를 이 주석 자리에 넣으세요 (본문 하단) -->
      <div class="ad-slot" data-ad="in-article-bottom" aria-hidden="true"></div>
      {tags}
      <div class="author-box">
        <div class="author-avatar" aria-hidden="true">윤</div>
        <div>
          <p class="author-name">{esc(author['name'])}</p>
          <p class="author-job">{esc(author['job'])}</p>
          <p class="author-bio">{esc(author['bio'])}</p>
          <p class="author-links"><a href="../about.html">소개 보기</a> · <a href="../contact.html">문의하기</a></p>
        </div>
      </div>
    </div>
  </div>

  {related_html}
  {postnav}
</article>"""

    canonical = site["base_url"].rstrip("/") + f"/posts/{post['slug']}.html"
    image = site["base_url"].rstrip("/") + "/" + post["cover"] if post["cover"] else ""
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": post["title"],
            "description": post["description"],
            "datePublished": post["date"],
            "dateModified": post["date"],
            "inLanguage": site["lang"],
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "image": image or (site["base_url"].rstrip("/") + "/assets/img/og-default.png"),
            "author": {
                "@type": "Person",
                "name": author["name"],
                "url": site["base_url"].rstrip("/") + "/about.html",
            },
            "publisher": {"@type": "Person", "name": author["name"]},
            "keywords": ", ".join(post["tags"]),
            "articleSection": cat["label"],
            "wordCount": post["chars"],
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": site["base_url"].rstrip("/") + "/"},
                {"@type": "ListItem", "position": 2, "name": cat["label"], "item": site["base_url"].rstrip("/") + f"/{cat['slug']}.html"},
                {"@type": "ListItem", "position": 3, "name": post["title"], "item": canonical},
            ],
        },
    ]

    ctx = base_ctx(
        site, "../", cat["key"], f"{post['title']} — {site['name']}", post["description"],
        canonical, og_type="article", image=image, jsonld=jsonld,
    )
    ctx["body_class"] = "page-post"
    write(BASE / "posts" / f"{post['slug']}.html", layout("post.html", {**ctx, "content": body}))


def contact_block(site: dict) -> str:
    email = site.get("contact_email", "").strip()
    if email:
        return f"""<div class="contact-card">
  <p class="contact-card-label">EMAIL</p>
  <a class="contact-mail" href="mailto:{esc(email)}?subject=%5B%EB%B8%94%EB%A1%9C%EA%B7%B8%20%EB%AC%B8%EC%9D%98%5D">{esc(email)}</a>
  <p class="contact-card-sub">위 주소를 눌러 메일을 보내 주세요. 제목에 문의 유형을 적어 주시면 빠릅니다.</p>
</div>"""
    return """<div class="contact-card contact-card--pending">
  <p class="contact-card-label">EMAIL</p>
  <p class="contact-card-main">공개용 이메일 주소를 준비하고 있습니다.</p>
  <p class="contact-card-sub">주소가 열리면 이 자리에서 바로 메일을 보낼 수 있습니다. 그동안 수업·모임 안내는 <a href="about.html">소개 페이지</a>에서 확인해 주세요.</p>
</div>"""


def build_page(site: dict, page: dict) -> None:
    md = Markdown(rel="")
    body_html = md.render(page["body"])
    if page["slug"] == "contact":
        body_html = body_html.replace("[[CONTACT-BLOCK]]", contact_block(site))
    email = site.get("contact_email", "").strip()
    body_html = body_html.replace("[[CONTACT-EMAIL]]", email if email else "문의 페이지")

    body = f"""<article class="page">
  <header class="page-head">
    <p class="eyebrow">{esc(site['name'])}</p>
    <h1>{esc(page['title'])}</h1>
  </header>
  <div class="page-body prose">
    {body_html}
  </div>
</article>"""

    canonical = site["base_url"].rstrip("/") + f"/{page['slug']}.html"
    jsonld = {
        "@context": "https://schema.org",
        "@type": "AboutPage" if page["slug"] == "about" else "WebPage",
        "name": page["title"],
        "description": page["description"],
        "url": canonical,
        "inLanguage": site["lang"],
    }
    ctx = base_ctx(site, "", page["slug"], f"{page['title']} — {site['name']}", page["description"], canonical, jsonld=[jsonld])
    ctx["body_class"] = f"page-static page-{page['slug']}"
    write(BASE / f"{page['slug']}.html", layout("page.html", {**ctx, "content": body}))


def build_sitemap(site: dict, posts: list[dict], pages: list[dict]) -> None:
    base = site["base_url"].rstrip("/")
    today = date.today().isoformat()
    urls = [(base + "/", today, "1.0")]
    for cat in site["categories"]:
        urls.append((f"{base}/{cat['slug']}.html", today, "0.8"))
    for page in pages:
        urls.append((f"{base}/{page['slug']}.html", today, "0.5"))
    for post in posts:
        urls.append((f"{base}/posts/{post['slug']}.html", post["date"] or today, "0.7"))

    items = "\n".join(
        f"  <url>\n    <loc>{html.escape(loc)}</loc>\n    <lastmod>{mod}</lastmod>\n"
        f"    <changefreq>{'daily' if pri == '1.0' else 'monthly'}</changefreq>\n"
        f"    <priority>{pri}</priority>\n  </url>"
        for loc, mod, pri in urls
    )
    write(
        BASE / "sitemap.xml",
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{items}\n</urlset>',
    )

    write(
        BASE / "robots.txt",
        f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
    )


def build_rss(site: dict, posts: list[dict]) -> None:
    base = site["base_url"].rstrip("/")
    items = []
    for post in posts[:20]:
        link = f"{base}/posts/{post['slug']}.html"
        items.append(
            "    <item>\n"
            f"      <title>{html.escape(post['title'])}</title>\n"
            f"      <link>{html.escape(link)}</link>\n"
            f'      <guid isPermaLink="true">{html.escape(link)}</guid>\n'
            f"      <pubDate>{rfc822(post['date'])}</pubDate>\n"
            f"      <description>{html.escape(post['description'])}</description>\n"
            f"      <category>{html.escape(post['category'])}</category>\n"
            "    </item>"
        )
    built = rfc822(date.today().isoformat())
    write(
        BASE / "rss.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{html.escape(site['name'])}</title>\n"
        f"    <link>{html.escape(base)}/</link>\n"
        f"    <description>{html.escape(site['description'])}</description>\n"
        f"    <language>{site['lang']}</language>\n"
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        f'    <atom:link href="{html.escape(base)}/rss.xml" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(items)
        + "\n  </channel>\n</rss>",
    )


# --------------------------------------------------------------------------
def main() -> None:
    site = load_site()
    posts = load_posts(site)
    pages = load_pages()

    build_home(site, posts)
    for cat in site["categories"]:
        build_category(site, posts, cat)
    for post in posts:
        build_post(site, posts, post)
    for page in pages:
        build_page(site, page)
    build_sitemap(site, posts, pages)
    build_rss(site, posts)

    # 배포 전 확인이 필요한 값들
    warnings = []
    if "example" in site["base_url"]:
        warnings.append(
            f"base_url({site['base_url']})이 실제 배포 주소인지 확인하세요. "
            "sitemap·canonical·OG 주소가 이 값을 씁니다."
        )
    if not site.get("contact_email"):
        warnings.append("contact_email이 비어 있어 문의 페이지가 '준비 중'으로 표시됩니다.")

    print(f"사이트: {site['name']} ({site['base_url']})")
    print(f"글 {len(posts)}개 · 고정 페이지 {len(pages)}개 · 카테고리 {len(site['categories'])}개")
    for post in posts:
        print(f"  - posts/{post['slug']}.html  ({post['category']}, {post['minutes']}분)")
    if warnings:
        print("\n확인 필요:")
        for warning in warnings:
            print(f"  ! {warning}")


if __name__ == "__main__":
    main()
