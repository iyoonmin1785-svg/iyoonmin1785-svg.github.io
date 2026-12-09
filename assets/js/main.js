/* 두 언어의 기록 — 공통 스크립트 (테마, 메뉴, 필터, 목차, 진행률) */
(function () {
  "use strict";

  var root = document.documentElement;

  /* ---------- 테마 ---------- */
  var themeToggle = document.querySelector("[data-theme-toggle]");

  function syncToggle() {
    if (!themeToggle) return;
    var dark = root.dataset.theme === "dark";
    themeToggle.setAttribute("aria-pressed", dark ? "true" : "false");
    themeToggle.setAttribute("aria-label", dark ? "라이트 모드로 바꾸기" : "다크 모드로 바꾸기");
  }

  function setTheme(theme, remember) {
    root.dataset.theme = theme;
    if (remember) {
      try {
        localStorage.setItem("theme", theme);
      } catch (e) {
        /* 저장할 수 없는 환경이면 무시 */
      }
    }
    syncToggle();
  }

  syncToggle();

  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      setTheme(root.dataset.theme === "dark" ? "light" : "dark", true);
    });
  }

  var media = window.matchMedia("(prefers-color-scheme: dark)");
  if (media.addEventListener) {
    media.addEventListener("change", function (event) {
      var saved = null;
      try {
        saved = localStorage.getItem("theme");
      } catch (e) {
        saved = null;
      }
      if (!saved) setTheme(event.matches ? "dark" : "light", false);
    });
  }

  /* ---------- 모바일 메뉴 ---------- */
  var header = document.getElementById("site-header");
  var navToggle = document.querySelector("[data-nav-toggle]");

  if (navToggle && header) {
    navToggle.addEventListener("click", function () {
      var open = header.classList.toggle("nav-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
      navToggle.setAttribute("aria-label", open ? "메뉴 닫기" : "메뉴 열기");
    });

    document.addEventListener("click", function (event) {
      if (!header.classList.contains("nav-open")) return;
      if (header.contains(event.target)) return;
      header.classList.remove("nav-open");
      navToggle.setAttribute("aria-expanded", "false");
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && header.classList.contains("nav-open")) {
        header.classList.remove("nav-open");
        navToggle.setAttribute("aria-expanded", "false");
        navToggle.focus();
      }
    });
  }

  /* 스크롤 시 헤더 경계선 */
  if (header) {
    var onHeaderScroll = function () {
      header.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    onHeaderScroll();
    window.addEventListener("scroll", onHeaderScroll, { passive: true });
  }

  /* ---------- 카테고리 필터 ---------- */
  var grid = document.getElementById("post-grid");
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var emptyNote = document.getElementById("empty-note");
  var validKeys = chips.map(function (chip) {
    return chip.getAttribute("data-filter");
  });

  function applyFilter(key, updateHash) {
    if (!grid) return;
    var shown = 0;
    grid.querySelectorAll(".card").forEach(function (card) {
      var match = key === "all" || card.getAttribute("data-category") === key;
      card.hidden = !match;
      if (match) shown += 1;
    });
    chips.forEach(function (chip) {
      var active = chip.getAttribute("data-filter") === key;
      chip.classList.toggle("is-active", active);
      if (active) {
        chip.setAttribute("aria-current", "true");
      } else {
        chip.removeAttribute("aria-current");
      }
    });
    if (emptyNote) emptyNote.hidden = shown !== 0;
    if (updateHash && window.history && window.history.replaceState) {
      var hash = key === "all" ? "#posts" : "#" + key;
      window.history.replaceState(null, "", hash);
    }
  }

  if (grid) {
    chips.forEach(function (chip) {
      chip.addEventListener("click", function (event) {
        event.preventDefault();
        applyFilter(chip.getAttribute("data-filter"), true);
      });
    });

    var initial = window.location.hash.replace("#", "");
    if (initial && validKeys.indexOf(initial) !== -1 && initial !== "all") {
      applyFilter(initial, false);
    }
  }

  /* ---------- 읽기 진행률 ---------- */
  var bar = document.getElementById("progress-bar");
  if (bar) {
    var updateProgress = function () {
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      var ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
      bar.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
    };
    updateProgress();
    window.addEventListener("scroll", updateProgress, { passive: true });
    window.addEventListener("resize", updateProgress);
  }

  /* ---------- 목차 하이라이트 ---------- */
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".toc a"));
  if (tocLinks.length) {
    var headings = tocLinks
      .map(function (link) {
        var id = link.getAttribute("href").slice(1);
        var el = document.getElementById(id);
        return el ? { el: el, link: link } : null;
      })
      .filter(Boolean);

    var setActive = function () {
      var offset = 120;
      var current = headings[0];
      headings.forEach(function (item) {
        if (item.el.getBoundingClientRect().top - offset <= 0) current = item;
      });
      tocLinks.forEach(function (link) {
        link.classList.toggle("is-active", current && link === current.link);
      });
    };

    setActive();
    window.addEventListener("scroll", setActive, { passive: true });
    window.addEventListener("resize", setActive);
  }
})();
