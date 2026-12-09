# 두 언어의 기록 — Two Languages Log

영어 수업·AI 활용·창업 기록을 담는 정적 블로그입니다. 서버 없이 GitHub Pages에 올릴 수 있고,
글은 마크다운으로 쓴 뒤 `build.py` 한 번으로 HTML이 만들어집니다.

- 배포 주소: `https://iyoonmin1785-svg.github.io/` (2026-12-09 배포 완료)
- 저장소: `iyoonmin1785-svg/iyoonmin1785-svg.github.io` (사용자 사이트 저장소 — 저장소 이름이 곧 주소가 됩니다)

## 폴더 구조

```
blog-site/
├── build.py                  # 정적 사이트 빌더 (외부 라이브러리 없음)
├── content/
│   ├── site.json             # 사이트 이름·소개·배포 주소·카테고리 설정
│   ├── posts/*.md            # 글 (front matter + 본문)
│   └── pages/*.md            # 고정 페이지 (소개·문의·개인정보처리방침)
├── templates/                # 페이지 골격 (layout, index, post, page, category)
├── assets/
│   ├── css/style.css         # 전체 디자인 (라이트/다크 모드 포함)
│   ├── js/main.js            # 테마 전환, 카테고리 필터, 목차 하이라이트
│   └── img/                  # 커버·OG 이미지, 파비콘
├── tools/make_images.py      # 커버·OG 이미지 생성 스크립트 (Pillow 필요)
├── index.html                # ↓ build.py가 만드는 결과물
├── english.html · ai-tech.html · startup-log.html
├── about.html · contact.html · privacy.html · 404.html
├── posts/*.html
├── sitemap.xml · rss.xml · robots.txt
└── .nojekyll                  # GitHub Pages의 Jekyll 처리를 끔
```

`content/`와 `templates/`, `assets/`만 고치고 `build.py`를 다시 실행하면 위 결과물이 갱신됩니다.
결과 HTML도 함께 저장소에 올라가야 GitHub Pages에서 바로 보입니다.

## 글 쓰기

`content/posts/`에 마크다운 파일을 하나 만들고 아래 머리말을 붙입니다.

```markdown
---
title: "글 제목"
description: "검색 결과와 카드에 나오는 1~2문장 요약"
date: 2026-12-15
category: english          # english | ai-tech | startup-log
tags: ["영어회화", "표현"]
cover: "assets/img/cover-english.png"
featured: false            # true면 홈 상단 큰 카드로
---

본문...
```

- `##`(h2)와 `###`(h3)는 자동으로 목차에 들어갑니다.
- 표, 목록, 인용, 코드 블록, 링크, 이미지를 지원합니다.
- 내부 링크는 `/about.html`처럼 루트 기준으로 써도, 페이지 깊이에 맞게 자동 변환됩니다.

글을 추가한 뒤:

```bash
cd blog-site
python3 build.py
```

## 사이트 설정

`content/site.json`

| 항목 | 설명 |
| --- | --- |
| `name` | 블로그 이름 (지금은 "두 언어의 기록") |
| `name_en` | 영문 부제 (헤더 아래 작은 글씨) |
| `tagline` | 홈 히어로 제목과 `<title>` 뒤에 붙는 문구 |
| `base_url` | 실제 배포 주소. canonical·sitemap·OG 주소가 이 값을 씁니다. |
| `contact_email` | 문의 페이지와 개인정보처리방침에 표시할 이메일. 비우면 "준비 중"으로 표시됩니다. |
| `categories` | 카테고리 이름·설명·강조색 |

## 이미지

커버와 OG 이미지는 `tools/make_images.py`가 만듭니다 (Pillow 필요).

```bash
python3 tools/make_images.py
```

색이나 문구를 바꾸려면 스크립트 위쪽 `PALETTE`와 각 `cover_*()` 함수를 고치세요.

## GitHub Pages 배포

결과물이 이미 생성되어 있으므로, 사용자 사이트 저장소(`iyoonmin1785-svg.github.io`) 루트에 그대로 올리면 됩니다.

```bash
cd blog-site
git init -b main
git add .
git commit -m "두 언어의 기록: 사이트 골격"
git remote add origin https://github.com/iyoonmin1785-svg/iyoonmin1785-svg.github.io.git
git push -u origin main
```

그다음 저장소 **Settings → Pages**에서 Source를 `Deploy from a branch`, Branch를 `main / (root)`로 지정합니다.
1~2분 뒤 `https://iyoonmin1785-svg.github.io/` 에서 열립니다.

> 저장소 이름이 `iyoonmin1785-svg.github.io`일 때만 루트 주소로 열립니다.
> 다른 이름(예: `Min`)이면 `https://iyoonmin1785-svg.github.io/Min/` 처럼 하위 경로가 되므로,
> 그때는 `content/site.json`의 `base_url` 끝에 `/저장소이름/`을 붙이고 `python3 build.py`를 다시 실행해야 합니다.
> 화면의 내부 링크는 모두 상대 경로라서 어느 쪽이든 깨지지 않습니다. 절대 주소(sitemap·rss·OG·canonical)만 `base_url`을 따릅니다.

## 애드센스 준비

1. 사이트를 먼저 배포하고, 고정 페이지(소개·문의·개인정보처리방침)와 글이 있는 상태로 신청합니다.
2. 승인되면 `build.py`의 `head_html()` 안에 있는 AdSense 주석 두 줄을 풀고 `ca-pub-…` 값을 넣습니다.
3. 본문 광고 자리는 글 템플릿의 `<!-- 광고 슬롯 ... -->` 주석 위치에 광고 코드를 넣으면 됩니다.
4. `ads.txt`가 필요하면 저장소 루트에 `google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0` 형식으로 추가합니다.
5. `python3 build.py`를 다시 실행해 반영합니다.

## 확인 목록

- [ ] `content/site.json`의 `contact_email` 채우기 (문의 페이지·개인정보처리방침에 반영)
- [ ] `base_url`이 실제 주소인지 확인 (`https://iyoonmin1785-svg.github.io/`)
- [ ] 샘플 글 3개를 실제 글로 교체
- [ ] 승인 후 AdSense 코드 삽입
- [ ] 배포 후 Search Console·네이버 서치어드바이저에 `sitemap.xml` 제출
