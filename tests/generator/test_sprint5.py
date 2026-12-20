"""Sprint 5 generator work (Rana): the café fixture runs directly through the generator.

The LLM interpreter (Bejan) only produces a WebsiteSpec; these tests check that what it
supplies (headings, body copy, facts, tagline, theme) reaches the rendered page unchanged
and that nothing is invented or dropped on the way. No API, model or network is used.
"""
import copy
import re
from html import unescape

import pytest

from backend.generator import WebsiteGenerator, normalize_spec
from backend.generator.spec import slugify
from tests.generator.specs import CAFE_SPEC


@pytest.fixture
def generator():
    return WebsiteGenerator()


def cafe(**changes):
    spec = copy.deepcopy(CAFE_SPEC)
    spec.update(changes)
    return spec


def text_of(html):
    """Visible text with tags removed and entities decoded, for content checks."""
    return unescape(re.sub(r"<[^>]+>", " ", html))


# --- the shared fixture ----------------------------------------------------------------

def test_fixture_matches_the_agent_fixture():
    agent_tests = pytest.importorskip("backend.agent.test_llm_interpreter")
    assert agent_tests.CAFE_SPEC == CAFE_SPEC


def test_cafe_fixture_builds_a_valid_one_page_site(generator):
    files = generator.build(copy.deepcopy(CAFE_SPEC))
    assert sorted(files) == ["index.html", "script.js", "style.css"]
    assert generator.validate(files, CAFE_SPEC) == []


def test_cafe_headings_and_body_copy_reach_the_page(generator):
    page = generator.build(copy.deepcopy(CAFE_SPEC))["index.html"]
    assert "<h1>Mavi Café</h1>" in page
    assert "<title>Mavi Café</title>" in page
    # The opening hero keeps its heading as the lead line under the single <h1>.
    assert '<p class="lead">Welcome to Mavi Café</p>' in page
    assert "<p>Come in for a coffee.</p>" in page
    assert "<h2>Opening hours</h2>" in page
    assert "<p>Weekdays, 9:00 to 18:00.</p>" in page
    assert page.count("<h1>") == 1


def test_supplied_copy_appears_in_spec_order(generator):
    text = text_of(generator.build(copy.deepcopy(CAFE_SPEC))["index.html"])
    order = ["Welcome to Mavi Café", "Come in for a coffee.", "Opening hours", "Weekdays, 9:00 to 18:00."]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


def test_no_starter_placeholder_copy_is_added(generator):
    """Missing details stay missing: nothing from the landing starter leaks in."""
    files = generator.build(copy.deepcopy(CAFE_SPEC))
    text = text_of(files["index.html"])
    for placeholder in ("What it does", "Get started", "Why it matters", "hello@example.com",
                        "The simplest way to get the job done."):
        assert placeholder not in text
    assert "mailto:" not in files["index.html"] and "tel:" not in files["index.html"]


def test_cafe_anchors_are_readable_ascii(generator):
    page = generator.build(copy.deepcopy(CAFE_SPEC))["index.html"]
    assert 'id="welcome-to-mavi-cafe"' in page
    assert 'id="opening-hours"' in page


# --- supported fields that used to be dropped or flattened -----------------------------

def test_tagline_reaches_a_page_that_opens_with_a_hero(generator):
    """Before Sprint 5 the hero replaced the page intro and the tagline was lost."""
    page = generator.build(cafe(tagline="Specialty coffee by the sea"))["index.html"]
    assert '<p class="tagline">Specialty coffee by the sea</p>' in page
    assert 'content="Specialty coffee by the sea"' in page  # meta description too
    assert page.count("Specialty coffee by the sea") == 2


def test_tagline_is_not_repeated_on_other_pages(generator):
    spec = cafe(tagline="Specialty coffee by the sea")
    spec["pages"].append({"slug": "menu", "title": "Menu", "sections": [
        {"kind": "hero", "heading": "Our menu", "body": "Coffee and cake."}]})
    files = generator.build(spec)
    assert 'class="tagline"' in files["index.html"]
    assert 'class="tagline"' not in files["menu.html"]


def test_line_breaks_in_supplied_facts_are_kept(generator):
    spec = cafe()
    spec["pages"][0]["sections"][1]["body"] = "Weekdays, 9:00 to 18:00.\nSaturday, 10:00 to 16:00."
    page = generator.build(spec)["index.html"]
    assert "<p>Weekdays, 9:00 to 18:00.<br>\nSaturday, 10:00 to 16:00.</p>" in page


def test_blank_lines_still_separate_paragraphs(generator):
    spec = cafe()
    spec["pages"][0]["sections"][0]["body"] = "Come in for a coffee.\r\n\r\nStay for the view."
    page = generator.build(spec)["index.html"]
    assert "<p>Come in for a coffee.</p><p>Stay for the view.</p>" in page


def test_supplied_text_is_escaped(generator):
    spec = cafe(title="Mavi Café & Bakery")
    spec["pages"][0]["sections"][1]["body"] = "Open <b>daily</b>"
    page = generator.build(spec)["index.html"]
    assert "<h1>Mavi Café &amp; Bakery</h1>" in page
    assert "Open &lt;b&gt;daily&lt;/b&gt;" in page and "<b>" not in page


@pytest.mark.parametrize("heading, anchor", [
    ("Çalışma saatleri", "calisma-saatleri"),
    ("Hoş geldiniz", "hos-geldiniz"),
    ("Iğdır şubesi", "igdir-subesi"),
    ("Straße", "strasse"),
    ("Café", "cafe"),
    ("Opening hours", "opening-hours"),
])
def test_anchor_from_non_english_heading(heading, anchor):
    assert slugify(heading) == anchor


def test_turkish_cafe_copy_reaches_the_page(generator):
    """The interpreter writes copy in the user's language."""
    spec = {"site_type": "landing", "title": "Mavi Kafe", "pages": [{"slug": "index", "title": "Ana sayfa",
            "sections": [{"heading": "Mavi Kafe'ye hoş geldiniz", "body": "Bir kahve için uğrayın."},
                         {"heading": "Çalışma saatleri", "body": "Hafta içi 9:00 - 18:00."}]}]}
    page = generator.build(spec)["index.html"]
    assert "Mavi Kafe&#x27;ye hoş geldiniz" in page
    assert "<h2>Çalışma saatleri</h2>" in page
    assert "<p>Hafta içi 9:00 - 18:00.</p>" in page
    assert 'id="calisma-saatleri"' in page


# --- theme ------------------------------------------------------------------------------

def test_theme_values_reach_the_stylesheet(generator):
    files = generator.build(cafe(theme={"primary": "#0E7490", "accent": "#F59E0B", "font": "serif"}))
    css = files["style.css"]
    assert "--primary: #0e7490;" in css
    assert "--accent: #f59e0b;" in css
    assert "--font: Georgia" in css
    assert 'href="style.css"' in files["index.html"]


def test_partial_theme_keeps_landing_defaults(generator):
    """The interpreter prompt may send only an accent colour."""
    css = generator.build(cafe(theme={"accent": "#2563eb"}))["style.css"]
    assert "--accent: #2563eb;" in css
    assert "--primary: #6b46c1;" in css  # landing default
    assert "--font: system-ui" in css


def test_without_theme_the_landing_default_is_used(generator):
    css = generator.build(copy.deepcopy(CAFE_SPEC))["style.css"]
    assert normalize_spec(CAFE_SPEC)["theme"] == {"primary": "#6b46c1", "accent": "#ed8936", "font": "sans"}
    assert "--primary: #6b46c1;" in css


def test_cafe_generation_is_deterministic(generator):
    assert generator.build(copy.deepcopy(CAFE_SPEC)) == generator.build(copy.deepcopy(CAFE_SPEC))
