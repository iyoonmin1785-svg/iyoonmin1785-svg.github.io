#!/usr/bin/env python3
"""
커버 이미지 · OG 이미지 · 아이콘 생성
    python3 tools/make_images.py

assets/img/ 아래에 다음 파일을 만듭니다.
    cover-english.png, cover-ai.png, cover-startup.png
    og-default.png
    apple-touch-icon.png
    favicon.svg

색을 바꾸려면 아래 PALETTE 값을 고치고 다시 실행하세요.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "assets" / "img"

SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"

PAPER = "#F5F0E6"
INK = "#1B1D1C"
MUTED = "#8A8478"
LINE = "#E9E2D3"

PALETTE = {
    "english": "#B85C38",
    "ai": "#1E6B58",
    "startup": "#3A5A8C",
}


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def tracked(draw: ImageDraw.ImageDraw, xy, text: str, f, fill: str, tracking: float = 0):
    """자간을 넣어 글자를 그린다 (PIL에는 letter-spacing이 없다)."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + tracking


def paper(width: int, height: int, grid: bool = True, accent: str = ""):
    img = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(img)

    if grid:
        for x in range(0, width, 60):
            draw.line([(x, 0), (x, height)], fill=LINE, width=1)
        for y in range(0, height, 60):
            draw.line([(0, y), (width, y)], fill=LINE, width=1)

    if accent:
        # 오른쪽 위에 은은한 원형 빛
        glow = Image.new("RGB", (width, height), PAPER)
        gd = ImageDraw.Draw(glow)
        gd.ellipse([width - 420, -260, width + 160, 320], fill=accent)
        glow = glow.filter(ImageFilter.GaussianBlur(120))
        img = Image.blend(img, glow, 0.12)
        draw = ImageDraw.Draw(img)

    return img, draw


def cover_english() -> Image.Image:
    img, draw = paper(1200, 630, accent=PALETTE["english"])
    accent = PALETTE["english"]

    # 큰 Aa — 베이스라인 정렬, 아래에 가는 괴선
    serif = font(SERIF, 300)
    draw.text((700, 468), "Aa", font=serif, fill=accent, anchor="ls")
    draw.line([(700, 496), (1092, 496)], fill=accent, width=2)

    # 인용 부호
    draw.text((700, 240), "\u201c", font=font(SERIF, 180), fill=INK, anchor="ls")

    label = font(SANS, 22)
    tracked(draw, (72, 64), "ENGLISH", label, INK, tracking=5)
    tracked(draw, (72, 96), "SAY IT IN ORDER", font(SANS, 18), MUTED, tracking=3)
    tracked(draw, (1082, 64), "01", font(SANS, 18), MUTED, tracking=2)

    draw.line([(72, 520), (1128, 520)], fill="#DCD3C0", width=1)
    tracked(draw, (72, 548), "TWO LANGUAGES LOG", font(SANS, 17), MUTED, tracking=4)
    return img


def cover_ai() -> Image.Image:
    img, draw = paper(1200, 630, accent=PALETTE["ai"])
    accent = PALETTE["ai"]

    nodes = [
        (640, 200),
        (790, 150),
        (935, 215),
        (700, 330),
        (860, 300),
        (1000, 350),
        (760, 460),
        (905, 470),
        (1050, 470),
        (1090, 250),
    ]
    edges = [
        (0, 1), (1, 2), (0, 3), (1, 4), (2, 5), (3, 4), (4, 5),
        (3, 6), (4, 7), (5, 8), (6, 7), (7, 8), (2, 9), (5, 9),
    ]
    for a, b in edges:
        draw.line([nodes[a], nodes[b]], fill="#D8CEBC", width=2)

    for index, (x, y) in enumerate(nodes):
        if index in (4, 7):
            draw.ellipse([x - 11, y - 11, x + 11, y + 11], fill=accent)
        else:
            draw.ellipse([x - 6, y - 6, x + 6, y + 6], fill=INK)

    # 왼쪽에 큰 숫자 모양의 사각 프레임
    draw.rounded_rectangle([610, 120, 1112, 510], radius=22, outline="#D3C9B6", width=2)

    label = font(SANS, 22)
    tracked(draw, (72, 64), "AI & TECH", label, INK, tracking=5)
    tracked(draw, (72, 96), "LESS NOISE, MORE DECISIONS", font(SANS, 18), MUTED, tracking=3)
    tracked(draw, (1082, 64), "02", font(SANS, 18), MUTED, tracking=2)

    draw.line([(72, 520), (1128, 520)], fill="#DCD3C0", width=1)
    tracked(draw, (72, 548), "TWO LANGUAGES LOG", font(SANS, 17), MUTED, tracking=4)
    return img


def cover_startup() -> Image.Image:
    img, draw = paper(1200, 630, accent=PALETTE["startup"])
    accent = PALETTE["startup"]

    base_y = 480
    widths = 74
    heights = [70, 130, 205, 300]
    shades = ["#C9D3E2", "#A9BBD4", "#7B96BA", accent]
    tops = []
    for index, (height, shade) in enumerate(zip(heights, shades)):
        x = 700 + index * (widths + 34)
        draw.rounded_rectangle(
            [x, base_y - height, x + widths, base_y], radius=10, fill=shade
        )
        tops.append((x + widths / 2, base_y - height))

    # 성장 추세선: 막대 꼭대기를 잇는다
    draw.line(tops, fill=INK, width=2, joint="curve")
    draw.ellipse(
        [tops[-1][0] - 7, tops[-1][1] - 7, tops[-1][0] + 7, tops[-1][1] + 7],
        fill=INK,
    )

    label = font(SANS, 22)
    tracked(draw, (72, 64), "STARTUP LOG", label, INK, tracking=5)
    tracked(draw, (72, 96), "BUILD, MEASURE, WRITE", font(SANS, 18), MUTED, tracking=3)
    tracked(draw, (1082, 64), "03", font(SANS, 18), MUTED, tracking=2)

    draw.line([(72, 520), (1128, 520)], fill="#DCD3C0", width=1)
    tracked(draw, (72, 548), "TWO LANGUAGES LOG", font(SANS, 17), MUTED, tracking=4)
    return img


def og_default() -> Image.Image:
    img, draw = paper(1200, 630, accent=PALETTE["ai"])

    tracked(draw, (76, 92), "TWO LANGUAGES LOG", font(SANS, 22), PALETTE["ai"], tracking=6)

    name = font(SANS, 92)
    draw.text((72, 150), "두 언어의 기록", font=name, fill=INK, stroke_width=1, stroke_fill=INK)

    draw.text(
        (76, 290), "영어와 AI, 그리고 창업의 기록", font=font(SANS, 40), fill="#55584F"
    )

    draw.line([(76, 396), (1124, 396)], fill="#DCD3C0", width=1)

    item_font = font(SANS, 24)
    items = [("English", PALETTE["english"]), ("AI & Tech", PALETTE["ai"]), ("Startup Log", PALETTE["startup"])]
    x = 76
    for label, color in items:
        draw.ellipse([x, 470, x + 12, 482], fill=color)
        draw.text((x + 22, 458), label, font=item_font, fill=INK)
        x += 40 + item_font.getlength(label) + 46

    tracked(draw, (76, 556), "LEEYUNMIN17.GITHUB.IO", font(SANS, 16), MUTED, tracking=4)
    return img


def mark(size: int) -> Image.Image:
    """둥근 사각형 위에 겹친 두 원 — '두 언어'를 상징하는 아이콘."""
    img = Image.new("RGB", (size, size), INK)
    draw = ImageDraw.Draw(img)
    pad = size * 0.06
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad], radius=size * 0.21, outline="#3A3F3B", width=max(1, size // 90)
    )
    r = size * 0.205
    cy = size / 2
    draw.ellipse([size * 0.5 - r * 1.32 - r, cy - r, size * 0.5 - r * 0.32 + r, cy + r],
                 outline="#F5F0E6", width=max(2, size // 22))
    draw.ellipse([size * 0.5 + r * 0.32 - r, cy - r, size * 0.5 + r * 1.32 + r, cy + r],
                 outline="#7AD6B6", width=max(2, size // 22))
    return img


def apple_icon() -> Image.Image:
    return mark(180)


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="두 언어의 기록">
  <rect width="64" height="64" rx="16" fill="#16181A"/>
  <circle cx="26" cy="32" r="12" fill="none" stroke="#F5F0E6" stroke-width="2.4"/>
  <circle cx="38" cy="32" r="12" fill="none" stroke="#7AD6B6" stroke-width="2.4"/>
</svg>
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    images = {
        "cover-english.png": cover_english(),
        "cover-ai.png": cover_ai(),
        "cover-startup.png": cover_startup(),
        "og-default.png": og_default(),
        "apple-touch-icon.png": apple_icon(),
    }
    for name, image in images.items():
        path = OUT / name
        image.save(path, "PNG", optimize=True)
        print(f"  {path.relative_to(BASE)}  ({path.stat().st_size // 1024} KB)")

    (OUT / "favicon.svg").write_text(FAVICON, encoding="utf-8")
    print("  assets/img/favicon.svg")

    ico = mark(64)
    ico.save(BASE / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("  favicon.ico")


if __name__ == "__main__":
    main()
