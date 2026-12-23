"""Templates for blog, portfolio and landing-page sites.

Everything here is a pure function of a *normalized* spec (see `spec.normalize_spec`): no
clock, no randomness, no I/O. All user text goes through `html.escape`.
"""
import copy
import re
from html import escape
from typing import Any, Dict, List, Optional, Sequence, Tuple

from backend.generator.art import (
    CARD_ART_VARIANTS, HERO_ART_PATH, MOTIFS, card_art_path, render_card_art, render_hero_art,
)

# ---------------------------------------------------------------------------------------
# Starter specs: a complete, meaningful site per type that callers can edit or extend.
# ---------------------------------------------------------------------------------------

_STARTERS: Dict[str, Dict[str, Any]] = {
    "blog": {
        "tagline": "Notes, ideas and stories, newest first.",
        "pages": [
            {"slug": "index", "title": "Home", "sections": [
                {"kind": "posts", "heading": "Latest posts", "body": "Fresh writing, newest first.",
                 "items": [
                     {"title": "Why I started writing", "meta": "Post 3",
                      "body": "What pushed me to start this blog and what I hope to learn from it.",
                      "link": "about.html"},
                     {"title": "Five lessons from my first project", "meta": "Post 2",
                      "body": "Small mistakes, quick fixes and the habits that stuck afterwards."},
                     {"title": "Hello, world", "meta": "Post 1",
                      "body": "A first post to say hello and explain what this blog will cover."},
                 ]},
                {"kind": "text", "heading": "Start here",
                 "body": "New to the blog? Read the about page, then pick any post that catches your eye.",
                 "cta": {"label": "About this blog", "href": "about.html"}},
            ]},
            {"slug": "archive", "title": "Archive", "sections": [
                {"kind": "posts", "heading": "All posts", "body": "Every post in one place.",
                 "items": [
                     {"title": "Why I started writing", "meta": "Post 3"},
                     {"title": "Five lessons from my first project", "meta": "Post 2"},
                     {"title": "Hello, world", "meta": "Post 1"},
                 ]},
            ]},
            {"slug": "about", "title": "About", "sections": [
                {"heading": "About this blog",
                 "body": "A short note about who writes here and what to expect.\n\n"
                         "Posts appear when there is something worth sharing, usually every week or two."},
                {"heading": "Get in touch", "body": "Replies and ideas are always welcome.",
                 "cta": {"label": "Contact", "href": "contact.html"}},
            ]},
            {"slug": "contact", "title": "Contact", "sections": [
                {"kind": "cta", "heading": "Write to me",
                 "body": "Questions, corrections and post ideas are all welcome.",
                 "cta": {"label": "Send an email", "href": "mailto:hello@example.com"}},
            ]},
        ],
    },
    "portfolio": {
        "tagline": "Designer and developer building useful things for the web.",
        "pages": [
            {"slug": "index", "title": "Home", "sections": [
                {"kind": "hero", "heading": "Hello, I build things for the web.",
                 "body": "A short introduction and a selection of recent work.",
                 "cta": {"label": "See my projects", "href": "projects.html"}},
                {"kind": "projects", "heading": "Featured work", "items": [
                    {"title": "Project one", "meta": "Web app",
                     "body": "What it was, what I did, and what changed because of it.",
                     "link": "projects.html#selected-projects"},
                    {"title": "Project two", "meta": "Design system",
                     "body": "Reusable components that made a team ship faster."},
                    {"title": "Project three", "meta": "Open source",
                     "body": "A small library used by other developers."},
                ]},
            ]},
            {"slug": "projects", "title": "Projects", "sections": [
                {"kind": "projects", "heading": "Selected projects",
                 "body": "Each case study follows the same structure: problem, approach, result.",
                 "items": [
                     {"title": "Project one", "meta": "Web app", "body": "Problem, approach and result."},
                     {"title": "Project two", "meta": "Design system", "body": "Problem, approach and result."},
                     {"title": "Project three", "meta": "Open source", "body": "Problem, approach and result."},
                 ]},
                {"kind": "text", "heading": "Skills",
                 "body": "HTML, CSS, JavaScript, Python, accessibility and responsive design."},
            ]},
            {"slug": "about", "title": "About", "sections": [
                {"heading": "About me",
                 "body": "A few sentences about my background, what I enjoy working on and how I work."},
                {"heading": "Experience", "items": [
                    {"title": "Current role", "meta": "Now", "body": "What I do today."},
                    {"title": "Previous role", "meta": "Before", "body": "What I learned there."},
                ]},
            ]},
            {"slug": "contact", "title": "Contact", "sections": [
                {"kind": "cta", "heading": "Say hello",
                 "body": "The best way to reach me is by email. I reply within a few days.",
                 "cta": {"label": "Send an email", "href": "mailto:hello@example.com"}},
            ]},
        ],
    },
    "landing": {
        "tagline": "The simplest way to get the job done.",
        "pages": [
            {"slug": "index", "title": "Home", "sections": [
                {"kind": "hero", "heading": "What it does",
                 "body": "One sentence that explains the product to a stranger.",
                 "cta": {"label": "Get started", "href": "#get-started"}},
                {"kind": "features", "heading": "Why it matters", "items": [
                    {"title": "Fast", "body": "Set up in minutes, not days."},
                    {"title": "Simple", "body": "No manual, no training, no surprises."},
                    {"title": "Reliable", "body": "Works the same way every single time."},
                ]},
                {"kind": "cta", "heading": "Get started",
                 "body": "Sign up today and be running in minutes.",
                 "cta": {"label": "Contact us", "href": "mailto:hello@example.com"}},
            ]},
            {"slug": "features", "title": "Features", "sections": [
                {"kind": "features", "heading": "Everything you need", "items": [
                    {"title": "Quick setup", "body": "Start in minutes with sensible defaults."},
                    {"title": "Works everywhere", "body": "On phones, tablets and desktops."},
                    {"title": "Private by default", "body": "Your data stays yours."},
                ]},
            ]},
            {"slug": "pricing", "title": "Pricing", "sections": [
                {"kind": "cards", "heading": "Simple pricing", "body": "Pick the plan that fits.",
                 "items": [
                     {"title": "Starter", "meta": "Free", "body": "For trying things out."},
                     {"title": "Pro", "meta": "Monthly plan", "body": "For individuals who need more."},
                     {"title": "Team", "meta": "Contact us", "body": "For groups working together."},
                 ]},
            ]},
            {"slug": "faq", "title": "FAQ", "sections": [
                {"heading": "Frequently asked questions", "items": [
                    {"title": "How long does setup take?", "body": "A few minutes."},
                    {"title": "Can I cancel any time?", "body": "Yes, there is no lock-in."},
                ]},
            ]},
            {"slug": "contact", "title": "Contact", "sections": [
                {"kind": "cta", "heading": "Talk to us", "body": "We answer every message within a day.",
                 "cta": {"label": "Send an email", "href": "mailto:hello@example.com"}},
            ]},
        ],
    },
}

# Pages a starter site has when the caller does not choose (the Sprint 3 starters, unchanged).
DEFAULT_PAGES: Dict[str, Tuple[str, ...]] = {
    "blog": ("index", "archive", "about"),
    "portfolio": ("index", "projects", "contact"),
    "landing": ("index",),
}


def available_pages(site_type: str) -> Tuple[str, ...]:
    """Page slugs a starter site of `site_type` can include, in navigation order."""
    if site_type not in _STARTERS:
        raise ValueError("unknown site type %r" % (site_type,))
    return tuple(p["slug"] for p in _STARTERS[site_type]["pages"])


def _drop_dead_links(pages: List[Dict[str, Any]]) -> None:
    """Remove item links and buttons that point at a page that was not selected."""
    kept = {p["slug"] for p in pages}

    def dead(href: Any) -> bool:
        if not isinstance(href, str) or ".html" not in href:
            return False
        return href.split(".html", 1)[0] not in kept

    for page in pages:
        for section in page["sections"]:
            if section.get("cta") and dead(section["cta"].get("href")):
                del section["cta"]
            for item in section.get("items", ()):
                if dead(item.get("link")):
                    del item["link"]


def starter_spec(
    site_type: str,
    title: str,
    pages: Optional[Sequence[str]] = None,
    theme: Optional[Dict[str, Any]] = None,
    tagline: Optional[str] = None,
) -> Dict[str, Any]:
    """A complete, valid spec for `site_type` (a fresh copy every call).

    `pages` selects starter pages by slug (see `available_pages`); `index` is always
    included and the navigation keeps the catalogue order, so the same selection always
    gives the same site. Links to pages left out are removed. `theme` and `tagline` are
    passed through unchanged and checked by `normalize_spec` like any other spec field.
    Raises ValueError for an unknown site type or page.
    """
    if site_type not in _STARTERS:
        raise ValueError("unknown site type %r" % (site_type,))
    catalogue = available_pages(site_type)
    if pages is None:
        wanted = set(DEFAULT_PAGES[site_type])
    else:
        if isinstance(pages, str) or not all(isinstance(p, str) for p in pages):
            raise ValueError("pages must be a list of page slugs")
        unknown = sorted(set(pages) - set(catalogue))
        if unknown:
            raise ValueError(
                "unknown %s page(s): %s (available: %s)"
                % (site_type, ", ".join(unknown), ", ".join(catalogue))
            )
        wanted = set(pages) | {"index"}

    starter = copy.deepcopy(_STARTERS[site_type])
    spec: Dict[str, Any] = {
        "site_type": site_type,
        "title": title,
        "tagline": starter["tagline"] if tagline is None else tagline,
        "pages": [p for p in starter["pages"] if p["slug"] in wanted],
    }
    _drop_dead_links(spec["pages"])
    if theme is not None:
        spec["theme"] = copy.deepcopy(theme)
    return spec


# ---------------------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------------------

def _paragraphs(text: str, css_class: str = "") -> str:
    """Blank lines separate paragraphs; a single line break is kept as <br>.

    Supplied facts often come one per line ("Weekdays, 9:00 to 18:00." / "Saturday, 10:00 to
    16:00."); without the <br> the browser would run them together into one line.
    """
    attr = ' class="%s"' % css_class if css_class else ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = []
    for chunk in re.split(r"\n[ \t]*\n", text):
        lines = [escape(line.strip()) for line in chunk.split("\n") if line.strip()]
        if lines:
            paragraphs.append("<p%s>%s</p>" % (attr, "<br>\n".join(lines)))
    return "".join(paragraphs)


def _attr(value: str) -> str:
    return escape(value, quote=True)


def _button(cta: Dict[str, str], extra: str = "") -> str:
    if not cta:
        return ""
    return '<p class="actions"><a class="button%s" href="%s">%s</a></p>' % (
        extra, _attr(cta["href"]), escape(cta["label"])
    )


def _item(item: Dict[str, Any], tag: str, art: int = 0) -> str:
    title = escape(item["title"])
    if item["link"]:
        title = '<a href="%s">%s</a>' % (_attr(item["link"]), title)
    meta = '<p class="meta">%s</p>' % escape(item["meta"]) if item["meta"] else ""
    icon = '<span class="icon" aria-hidden="true">%s</span>' % escape(item["icon"]) if item.get("icon") else ""
    picture = (
        '<img class="card-art" src="%s" alt="" width="480" height="180" loading="lazy">' % card_art_path(art)
        if art else ""
    )
    return '<%s class="card">%s%s<h3>%s</h3>%s%s</%s>' % (
        tag, picture, icon, title, meta, _paragraphs(item["body"]), tag
    )


def _items_html(kind: str, items: List[Dict[str, Any]], pictures: bool = False) -> str:
    if not items:
        return ""
    # Cards of these kinds get a banner picture when the site has art (cycling through the variants).
    banner = pictures and kind in ("posts", "projects", "cards")

    def art(index: int) -> int:
        return index % CARD_ART_VARIANTS + 1 if banner else 0

    if kind == "posts":
        return '<div class="post-list">%s</div>' % "".join(
            _item(i, "article", art(n)) for n, i in enumerate(items))
    if kind == "text":
        return '<ul class="item-list">%s</ul>' % "".join(_item(i, "li") for i in items)
    grid = "cards" if kind in ("hero", "cta") else kind
    return '<div class="grid grid-%s">%s</div>' % (
        grid, "".join(_item(i, "article", art(n)) for n, i in enumerate(items)))


def _section(section: Dict[str, Any], page_h1: str, first: bool = True, tagline: str = "",
             motif: str = "") -> str:
    kind = section["kind"]
    anchor = ' id="%s"' % section["id"] if section["id"] else ""
    items = _items_html(kind, section["items"], bool(motif))
    if kind == "hero":
        if first:
            # The opening hero carries the page's single <h1>; the heading becomes its lead.
            # It replaces the page intro, so it also carries the site tagline (index only).
            tag = '<p class="tagline">%s</p>\n' % escape(tagline) if tagline else ""
            copy = '<h1>%s</h1>\n%s<p class="lead">%s</p>\n%s%s%s' % (
                page_h1, tag, escape(section["heading"]), _paragraphs(section["body"]),
                items, _button(section["cta"]))
            if motif:
                return (
                    '<section class="hero has-art"%s>\n<div class="hero-copy">\n%s\n</div>\n'
                    '<img class="hero-art" src="%s" alt="%s" width="480" height="360">\n</section>'
                    % (anchor, copy, HERO_ART_PATH, _attr(MOTIFS[motif]))
                )
            return '<section class="hero"%s>\n%s\n</section>' % (anchor, copy)
        # A later hero keeps its look but uses <h2>, so the page still has exactly one <h1>.
        return (
            '<section class="hero hero-secondary"%s>\n<h2>%s</h2>\n%s%s%s\n</section>'
            % (anchor, escape(section["heading"]), _paragraphs(section["body"]), items,
               _button(section["cta"]))
        )
    if kind == "cta":
        return (
            '<section class="cta-band"%s>\n<h2>%s</h2>\n%s%s%s\n</section>'
            % (anchor, escape(section["heading"]), _paragraphs(section["body"]), items,
               _button(section["cta"], " button-light"))
        )
    return '<section class="block block-%s"%s>\n<h2>%s</h2>\n%s%s%s\n</section>' % (
        kind, anchor, escape(section["heading"]), _paragraphs(section["body"]), items,
        _button(section["cta"]),
    )


def render_page(spec: Dict[str, Any], page: Dict[str, Any]) -> str:
    site_title = escape(spec["title"])
    is_index = page["slug"] == "index"
    page_h1 = site_title if is_index else escape(page["title"])

    links = "\n".join(
        '      <li><a href="%s.html"%s>%s</a></li>'
        % (p["slug"], ' aria-current="page"' if p["slug"] == page["slug"] else "", escape(p["title"]))
        for p in spec["pages"]
    )
    sections = page["sections"]
    motif = spec["theme"].get("motif", "")
    if sections and sections[0]["kind"] == "hero":
        intro = ""
    else:
        tagline = (
            '\n<p class="lead">%s</p>' % escape(spec["tagline"]) if is_index and spec["tagline"] else ""
        )
        intro = '<div class="page-intro">\n<h1>%s</h1>%s\n</div>\n' % (page_h1, tagline)
    hero_tagline = spec["tagline"] if is_index else ""
    body = "\n".join(
        _section(s, page_h1, i == 0, hero_tagline if i == 0 else "", motif)
        for i, s in enumerate(sections)
    )
    script = '\n  <script src="script.js" defer></script>' if spec["options"]["include_script"] else ""
    toggle = (
        '\n    <button class="nav-toggle" type="button" aria-expanded="false" '
        'aria-controls="site-nav" hidden>Menu</button>'
        if spec["options"]["include_script"] else ""
    )
    footer = escape(spec["footer"]) if spec["footer"] else "&copy; %s" % site_title
    description = escape(spec["tagline"] or spec["title"], quote=True)
    page_title = site_title if is_index else "%s | %s" % (escape(page["title"]), site_title)

    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="%(description)s">
  <title>%(page_title)s</title>
  <link rel="stylesheet" href="style.css">%(script)s
</head>
<body class="site-%(kind)s page-%(slug)s mood-%(mood)s">
  <a class="skip-link" href="#content">Skip to content</a>
  <header class="site-header">
    <a class="brand" href="index.html">%(site_title)s</a>%(toggle)s
    <nav id="site-nav" class="site-nav" aria-label="Main">
      <ul>
%(links)s
      </ul>
    </nav>
  </header>
  <main id="content">
%(intro)s%(body)s
  </main>
  <footer class="site-footer">
    <p>%(footer)s</p>
  </footer>
</body>
</html>
""" % {
        "description": description,
        "page_title": page_title,
        "script": script,
        "kind": spec["site_type"],
        "mood": spec["theme"].get("mood", "modern"),
        "slug": page["slug"],
        "site_title": site_title,
        "toggle": toggle,
        "links": links,
        "intro": intro,
        "body": body,
        "footer": footer,
    }


# ---------------------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------------------

_FONTS = {
    "sans": 'system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
    "serif": 'Georgia, "Times New Roman", Times, serif',
    "mono": 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
}


def _on_color(hex_color: str) -> str:
    """Readable text colour (white or near-black) on top of `hex_color` (WCAG luminance)."""
    channels = []
    for i in (1, 3, 5):
        c = int(hex_color[i:i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    luminance = 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]
    return "#ffffff" if luminance < 0.4 else "#1a202c"


def _mix(a: str, b: str, t: float) -> str:
    """Blend hex colour `a` towards `b` by fraction `t` (0 keeps `a`, 1 gives `b`)."""
    out = "#"
    for i in (1, 3, 5):
        x, y = int(a[i:i + 2], 16), int(b[i:i + 2], 16)
        out += "%02x" % round(x + (y - x) * t)
    return out


_BASE_CSS = """*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
body { margin: 0; font-family: var(--font); color: var(--text); background: var(--bg); line-height: 1.65;
  font-size: 1.0625rem; -webkit-font-smoothing: antialiased; }
img { max-width: 100%; height: auto; }
a { color: var(--primary); }
a:focus-visible, button:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
.skip-link { position: absolute; left: -9999px; top: 0; padding: 8px 12px; background: var(--bg); }
.skip-link:focus { left: 8px; z-index: 20; }

.site-header { position: sticky; top: 0; z-index: 10; display: flex; flex-wrap: wrap; align-items: center;
  justify-content: space-between; gap: 8px 24px; padding: 14px clamp(16px, 4vw, 48px);
  background: linear-gradient(120deg, var(--primary), var(--hero-end)); color: var(--on-primary);
  box-shadow: 0 2px 18px rgba(15, 23, 42, 0.18); }
.site-header a { color: var(--on-primary); text-decoration: none; }
.brand { font-family: var(--heading-font); font-weight: 800; font-size: 1.3rem; letter-spacing: -0.01em; }
.site-nav ul { display: flex; flex-wrap: wrap; gap: 4px 6px; margin: 0; padding: 0; list-style: none; }
.site-nav a { display: inline-block; padding: 7px 14px; border-radius: 999px; font-size: 0.95rem; font-weight: 500;
  transition: background 0.2s ease; }
.site-nav a:hover { background: rgba(255, 255, 255, 0.16); }
.site-nav a[aria-current="page"] { background: var(--accent); color: var(--on-accent); font-weight: 700; }
.nav-toggle { font: inherit; padding: 6px 12px; color: var(--on-primary); background: transparent;
  border: 1px solid currentColor; border-radius: 8px; cursor: pointer; }
.nav-toggle[hidden] { display: none; }

main { max-width: var(--width); margin: 0 auto; padding: 40px clamp(16px, 4vw, 48px) 72px; }
.page-intro { margin: 8px 0 40px; padding-bottom: 28px; border-bottom: 1px solid var(--border); }
h1, h2, h3 { font-family: var(--heading-font); font-weight: var(--heading-weight); letter-spacing: -0.015em; }
h1 { font-size: clamp(2.2rem, 5.5vw, 3.4rem); line-height: 1.1; margin: 0 0 14px; }
h2 { font-size: clamp(1.6rem, 3.4vw, 2.2rem); line-height: 1.2; margin: 0 0 14px; }
h3 { font-size: 1.2rem; line-height: 1.3; margin: 0 0 8px; }
p { margin: 0 0 14px; }
.lead { font-size: 1.2rem; color: var(--muted-text); margin: 0 0 14px; }
.meta { font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--primary); margin: 0 0 8px; }

.block { margin: 0 0 72px; }
.block > h2 { position: relative; padding-bottom: 14px; }
.block > h2::after { content: ""; position: absolute; left: 0; bottom: 0; width: 56px; height: 4px;
  border-radius: 4px; background: var(--accent); }
.block > p:not(.actions) { max-width: 64ch; color: var(--muted-text); }
.hero { position: relative; overflow: hidden; margin: 0 0 72px; border-radius: calc(var(--radius) + 8px);
  padding: clamp(48px, 9vw, 112px) clamp(24px, 6vw, 72px); color: var(--on-primary);
  background: radial-gradient(circle at 88% 12%, var(--accent-glow) 0, transparent 42%),
    radial-gradient(circle at 6% 100%, var(--accent-glow) 0, transparent 38%),
    linear-gradient(135deg, var(--primary) 0%, var(--hero-end) 100%);
  box-shadow: var(--shadow-lg); }
.hero h1, .hero h2 { color: var(--on-primary); max-width: 18ch; }
.hero .lead { font-size: clamp(1.35rem, 3vw, 1.95rem); color: var(--on-primary); font-weight: 600;
  max-width: 30ch; line-height: 1.3; opacity: 0.98; }
.hero p { max-width: 56ch; }
.hero .tagline { display: inline-block; margin: 0 0 18px; padding: 6px 16px; border-radius: 999px;
  font-size: 0.9rem; font-weight: 600; background: rgba(255, 255, 255, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.28); }
.hero a:not(.button) { color: var(--on-primary); }
.hero .card { color: var(--text); }
.cta-band { position: relative; overflow: hidden; margin: 0 0 72px; padding: clamp(40px, 6vw, 72px) clamp(20px, 5vw, 56px);
  border-radius: calc(var(--radius) + 8px); text-align: center; color: var(--on-primary);
  background: radial-gradient(circle at 12% 0%, var(--accent-glow) 0, transparent 45%),
    linear-gradient(135deg, var(--hero-end), var(--primary)); box-shadow: var(--shadow-lg); }
.cta-band h2 { color: var(--on-primary); }
.cta-band p { max-width: 52ch; margin-left: auto; margin-right: auto; }
.cta-band a:not(.button) { color: var(--on-primary); }
.cta-band .card { color: var(--text); text-align: left; }
.cta-band .card a { color: var(--primary); }

.grid { display: grid; gap: 22px; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); margin-top: 28px; }
.card { position: relative; overflow: hidden; padding: 28px; border-radius: var(--radius); background: var(--card-bg);
  border: var(--card-border); box-shadow: var(--shadow);
  transition: transform 0.2s ease, box-shadow 0.2s ease; }
.card:hover { transform: translateY(-4px); box-shadow: var(--shadow-lg); }
.card p:last-child { margin-bottom: 0; }
.card h3 a { text-decoration: none; }
.card h3 a:hover { text-decoration: underline; }
.card-art { display: block; width: calc(100% + 56px); max-width: none; height: auto; aspect-ratio: 8 / 3;
  object-fit: cover; margin: -28px -28px 20px; }
.hero.has-art { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.75fr); align-items: center;
  gap: clamp(16px, 4vw, 48px); }
.hero-art { width: 100%; max-width: 420px; justify-self: center; filter: drop-shadow(0 14px 28px rgba(0, 0, 0, 0.28));
  animation: float 6s ease-in-out infinite; }
@keyframes float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-10px); } }
.icon { display: inline-flex; align-items: center; justify-content: center; width: 54px; height: 54px;
  margin-bottom: 16px; border-radius: calc(var(--radius) * 0.8); font-size: 1.7rem; line-height: 1;
  background: var(--primary-soft); }
.post-list { display: flex; flex-direction: column; gap: 22px; margin-top: 28px; }
.item-list { list-style: none; padding: 0; display: grid; gap: 16px; margin-top: 24px; }

.actions { margin: 28px 0 0; }
.button { display: inline-block; padding: 14px 30px; border-radius: var(--button-radius); font-weight: 700;
  text-decoration: none; background: var(--accent); color: var(--on-accent);
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.22); transition: transform 0.15s ease, filter 0.15s ease; }
.button:hover { transform: translateY(-2px); filter: brightness(1.07); }
.button-light { background: var(--on-primary); color: var(--primary); }

.site-footer { padding: 40px 16px; text-align: center; background: var(--footer-bg); color: #cbd5e1; }
.site-footer p { margin: 0; }

@media (prefers-reduced-motion: no-preference) {
  @keyframes rise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
  .hero, .block, .cta-band, .page-intro { animation: rise 0.6s ease both; }
  .block:nth-of-type(2) { animation-delay: 0.08s; }
  .block:nth-of-type(3) { animation-delay: 0.16s; }
}
@media (max-width: 640px) {
  body { font-size: 1rem; }
  .site-header { align-items: flex-start; }
  .js .site-nav { flex-basis: 100%; display: none; }
  .js .site-nav.open { display: block; }
  .site-nav ul { flex-direction: column; gap: 4px; }
  .grid { grid-template-columns: 1fr; }
  .hero, .cta-band { border-radius: var(--radius); }
  .hero.has-art { grid-template-columns: 1fr; }
  .hero-art { max-width: 260px; order: -1; }
}
@media (prefers-reduced-motion: reduce) { * { scroll-behavior: auto !important; transition: none !important; animation: none !important; } }
"""

_TYPE_CSS = {
    "blog": """
/* blog */
.site-blog .post-list .card { padding: 26px 28px; }
.site-blog .post-list h3 { font-size: 1.45rem; }
.site-blog .post-list .meta { color: var(--muted-text); }
""",
    "portfolio": """
/* portfolio */
.site-portfolio .grid-projects .card { border-top: 4px solid var(--accent); }
.site-portfolio .grid-projects h3 { font-size: 1.3rem; }
.site-portfolio .meta { color: var(--accent-ink); }
""",
    "landing": """
/* landing */
.site-landing .hero { text-align: center; }
.site-landing .hero.has-art { text-align: left; }
.site-landing .hero.has-art h1, .site-landing .hero.has-art h2, .site-landing .hero.has-art .lead,
.site-landing .hero.has-art p { margin-left: 0; margin-right: 0; }
.site-landing .hero h1, .site-landing .hero h2, .site-landing .hero .lead, .site-landing .hero p { margin-left: auto; margin-right: auto; }
.site-landing .grid-features { text-align: center; }
.site-landing .grid-features .card { padding: 32px 26px; }
.site-landing .grid-features .icon { margin-left: auto; margin-right: auto; }
.site-landing .block-features > h2, .site-landing .block-cards > h2 { text-align: center; }
.site-landing .block-features > h2::after, .site-landing .block-cards > h2::after { left: 50%; transform: translateX(-50%); }
.site-landing .block-features > p, .site-landing .block-cards > p { margin-left: auto; margin-right: auto; text-align: center; }
""",
}

# Optional visual style chosen by the interpreter (spec.theme.mood). Each only overrides tokens
# and a few finishing touches, so every mood keeps the same structure and accessibility.
_MOOD_CSS = {
    "modern": "",
    "elegant": """
/* mood: elegant */
body { letter-spacing: 0.005em; }
.hero h1, .hero h2 { font-weight: 600; }
.meta { letter-spacing: 0.14em; }
.button { box-shadow: none; }
.card:hover { transform: none; }
""",
    "bold": """
/* mood: bold */
h1, h2 { text-transform: none; letter-spacing: -0.03em; }
.card { box-shadow: 6px 6px 0 var(--text); border: 2px solid var(--text); }
.card:hover { transform: translate(-2px, -2px); box-shadow: 9px 9px 0 var(--text); }
.hero { border: 3px solid var(--text); box-shadow: 10px 10px 0 var(--text); }
.cta-band { border: 3px solid var(--text); box-shadow: 10px 10px 0 var(--text); }
.button { border: 2px solid var(--text); box-shadow: 4px 4px 0 var(--text); }
.site-header { box-shadow: none; border-bottom: 3px solid var(--text); }
""",
    "playful": """
/* mood: playful */
.card:nth-child(odd):hover { transform: translateY(-5px) rotate(-1deg); }
.card:nth-child(even):hover { transform: translateY(-5px) rotate(1deg); }
.icon { border-radius: 50%; }
.block > h2::after { width: 72px; height: 8px; }
.hero .tagline { transform: rotate(-1.5deg); }
""",
}

_WIDTHS = {"blog": "820px", "portfolio": "1120px", "landing": "1120px"}

# Per-mood design tokens: corner radius, button shape, heading font/weight, card chrome.
_MOOD_TOKENS = {
    "modern": {"radius": "18px", "button": "999px", "heading": "var(--font)", "weight": "800",
               "card_border": "1px solid var(--border)"},
    "elegant": {"radius": "6px", "button": "4px", "heading": _FONTS["serif"], "weight": "700",
                "card_border": "1px solid var(--border)"},
    "bold": {"radius": "6px", "button": "6px", "heading": "var(--font)", "weight": "900",
             "card_border": "2px solid var(--text)"},
    "playful": {"radius": "30px", "button": "999px", "heading": "var(--font)", "weight": "800",
                "card_border": "1px solid var(--border)"},
}


def render_css(spec: Dict[str, Any]) -> str:
    theme = spec["theme"]
    mood = theme.get("mood", "modern")
    tok = _MOOD_TOKENS[mood]
    primary, accent = theme["primary"], theme["accent"]
    on_primary = _on_color(primary)
    # The hero/cta gradient ends darker than the primary, or lighter when the primary is pale.
    hero_end = _mix(primary, "#000000", 0.32) if on_primary == "#ffffff" else _mix(primary, "#ffffff", 0.3)
    bg = "#ffffff" if mood != "playful" else _mix(primary, "#ffffff", 0.95)
    tokens = """:root {
  --primary: %(primary)s;
  --primary-soft: %(primary_soft)s;
  --on-primary: %(on_primary)s;
  --hero-end: %(hero_end)s;
  --accent: %(accent)s;
  --accent-glow: %(accent_glow)s;
  --accent-ink: %(accent_ink)s;
  --on-accent: %(on_accent)s;
  --text: #1a202c;
  --muted-text: #4a5568;
  --bg: %(bg)s;
  --surface: %(surface)s;
  --card-bg: #ffffff;
  --card-border: %(card_border)s;
  --border: %(border)s;
  --footer-bg: %(footer_bg)s;
  --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 8px 24px rgba(15, 23, 42, 0.06);
  --shadow-lg: 0 16px 48px rgba(15, 23, 42, 0.18);
  --radius: %(radius)s;
  --button-radius: %(button)s;
  --font: %(font)s;
  --heading-font: %(heading)s;
  --heading-weight: %(weight)s;
  --width: %(width)s;
}
""" % {
        "primary": primary,
        "primary_soft": _mix(primary, "#ffffff", 0.88),
        "on_primary": on_primary,
        "hero_end": hero_end,
        "accent": accent,
        "accent_glow": _mix(accent, primary, 0.15) + "99",
        "accent_ink": _mix(accent, "#000000", 0.35),
        "on_accent": _on_color(accent),
        "bg": bg,
        "surface": _mix(primary, "#ffffff", 0.95),
        "card_border": tok["card_border"],
        "border": _mix(primary, "#e2e8f0", 0.85),
        "footer_bg": _mix(primary, "#0b1220", 0.82),
        "radius": tok["radius"],
        "button": tok["button"],
        "font": _FONTS[theme["font"]],
        "heading": tok["heading"],
        "weight": tok["weight"],
        "width": _WIDTHS[spec["site_type"]],
    }
    return tokens + _BASE_CSS + _TYPE_CSS[spec["site_type"]] + _MOOD_CSS[mood]


# ---------------------------------------------------------------------------------------
# JavaScript (optional): progressive enhancement only, every page works without it.
# ---------------------------------------------------------------------------------------

SCRIPT = """(function () {
  'use strict';
  var root = document.documentElement;
  root.classList.add('js');

  var toggle = document.querySelector('.nav-toggle');
  var nav = document.getElementById('site-nav');
  if (toggle && nav) {
    toggle.hidden = false;
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    var wide = window.matchMedia('(min-width: 641px)');
    var sync = function () { toggle.hidden = wide.matches; };
    sync();
    if (wide.addEventListener) { wide.addEventListener('change', sync); }
  }
})();
"""


def page_filename(page: Dict[str, Any]) -> str:
    return "%s.html" % page["slug"]


def expected_files(spec: Dict[str, Any]) -> List[str]:
    files = [page_filename(p) for p in spec["pages"]] + ["style.css"]
    if spec["options"]["include_script"]:
        files.append("script.js")
    if spec["theme"].get("motif"):
        files.extend(image_files(spec))
    return files


def image_files(spec: Dict[str, Any]) -> List[str]:
    """Paths of the SVG pictures a spec with a `motif` gets."""
    return [HERO_ART_PATH] + [card_art_path(n) for n in range(1, CARD_ART_VARIANTS + 1)]


def render_images(spec: Dict[str, Any]) -> Dict[str, str]:
    """The SVG files of a spec with a `motif`; empty when the spec has none."""
    theme = spec["theme"]
    motif = theme.get("motif")
    if not motif:
        return {}
    primary, accent = theme["primary"], theme["accent"]
    deep = _mix(primary, "#000000", 0.32) if _on_color(primary) == "#ffffff" else _mix(primary, "#ffffff", 0.3)
    files = {HERO_ART_PATH: render_hero_art(motif, accent)}
    for n in range(1, CARD_ART_VARIANTS + 1):
        files[card_art_path(n)] = render_card_art(n, primary, accent, deep)
    return files
