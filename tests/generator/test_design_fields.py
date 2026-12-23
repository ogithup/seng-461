import pytest

from backend.generator import SpecError, WebsiteGenerator, normalize_spec, starter_spec


def spec_with(**overrides):
    spec = starter_spec("landing", "Flowly")
    spec.update(overrides)
    return spec


def test_mood_is_optional_and_absent_by_default():
    assert "mood" not in normalize_spec(starter_spec("landing", "Flowly"))["theme"]


@pytest.mark.parametrize("mood", ["modern", "elegant", "bold", "playful"])
def test_each_mood_generates_a_valid_site(mood):
    spec = spec_with(theme={"mood": mood})
    files = WebsiteGenerator().build(spec)
    assert "mood-%s" % mood in files["index.html"]
    assert "--radius" in files["style.css"]


def test_default_site_uses_the_modern_mood():
    assert "mood-modern" in WebsiteGenerator().build(starter_spec("blog", "B"))["index.html"]


def test_unknown_mood_is_rejected():
    with pytest.raises(SpecError, match="mood"):
        normalize_spec(spec_with(theme={"mood": "gothic"}))


def test_item_icon_is_rendered_escaped_and_hidden_from_screen_readers():
    spec = starter_spec("landing", "Flowly")
    spec["pages"][0]["sections"][1]["items"][0]["icon"] = "⚡"
    html = WebsiteGenerator().build(spec)["index.html"]
    assert '<span class="icon" aria-hidden="true">⚡</span>' in html


def test_icon_markup_is_escaped_and_length_limited():
    spec = starter_spec("landing", "Flowly")
    items = spec["pages"][0]["sections"][1]["items"]
    items[0]["icon"] = "<b>"
    html = WebsiteGenerator().build(spec)["index.html"]
    assert "<b>" not in html and "&lt;b&gt;" in html
    items[0]["icon"] = "x" * 9
    with pytest.raises(SpecError, match="icon"):
        normalize_spec(spec)


def test_items_without_an_icon_keep_their_original_shape():
    item = normalize_spec(starter_spec("landing", "Flowly"))["pages"][0]["sections"][1]["items"][0]
    assert set(item) == {"title", "body", "meta", "link"}


def test_css_stays_within_size_limits_for_every_mood():
    for mood in ("modern", "elegant", "bold", "playful"):
        css = WebsiteGenerator().build(spec_with(theme={"mood": mood}))["style.css"]
        assert len(css.encode()) < 20_000 and "url(" not in css and "@import" not in css


def test_motif_adds_svg_pictures_to_the_site():
    from xml.dom import minidom

    spec = spec_with(theme={"motif": "coffee"})
    files = WebsiteGenerator().build(spec)
    assert {"images/hero.svg", "images/art-1.svg", "images/art-2.svg", "images/art-3.svg"} <= set(files)
    assert 'class="hero-art"' in files["index.html"] and 'src="images/hero.svg"' in files["index.html"]
    for path in files:
        if path.endswith(".svg"):
            minidom.parseString(files[path])  # well-formed
            assert "<script" not in files[path] and "http://www.w3.org/2000/svg" in files[path]


def test_card_sections_get_banner_pictures_only_when_there_is_a_motif():
    plain = WebsiteGenerator().build(starter_spec("portfolio", "P"))
    art = WebsiteGenerator().build(starter_spec("portfolio", "P", theme={"motif": "camera"}))
    assert "card-art" not in plain["projects.html"] and "images/hero.svg" not in plain
    assert art["projects.html"].count('class="card-art"') == 3


def test_unknown_motif_is_rejected():
    with pytest.raises(SpecError, match="motif"):
        normalize_spec(spec_with(theme={"motif": "unicorn"}))


@pytest.mark.parametrize("motif", __import__("backend.generator.art", fromlist=["MOTIFS"]).MOTIFS)
def test_every_motif_renders_a_valid_site(motif):
    assert WebsiteGenerator().build(spec_with(theme={"motif": motif}))["images/hero.svg"].startswith("<svg")
