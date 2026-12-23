"""Illustrations for generated sites: plain SVG files drawn from the site's own palette.

A model cannot hand over photographs, and a site must not depend on third-party image hosts,
so the generator draws its pictures itself: one hero illustration chosen from `MOTIFS` and
three card banners. Everything is a pure function of the colours and the motif, contains no
script, no external reference and no user text except the (escaped) label.
"""
from html import escape
from typing import Dict

# motif -> human label (used as the image's alt text)
MOTIFS: Dict[str, str] = {
    "coffee": "A steaming cup of coffee",
    "laptop": "A laptop showing code",
    "camera": "A camera",
    "book": "An open book",
    "leaf": "A green leaf",
    "rocket": "A rocket taking off",
    "chart": "A growing bar chart",
    "heart": "A heart",
    "music": "Music notes",
    "plane": "A paper plane",
    "home": "A house",
    "code": "Code brackets",
}

_W = "#ffffff"


def _backdrop() -> str:
    return (
        '<circle cx="240" cy="180" r="158" fill="#fff" fill-opacity=".10"/>'
        '<circle cx="240" cy="180" r="112" fill="#fff" fill-opacity=".10"/>'
    )


def _motif_body(motif: str, a: str) -> str:
    """Shapes of one motif; `a` is the accent colour. Canvas is 480 x 360."""
    if motif == "coffee":
        return (
            '<ellipse cx="240" cy="290" rx="120" ry="20" fill="#fff" fill-opacity=".35"/>'
            '<path d="M325 185h20c28 0 28 56-6 56h-21" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round"/>'
            '<path d="M155 160h170v55c0 47-36 75-85 75s-85-28-85-75z" fill="#fff"/>'
            '<ellipse cx="240" cy="160" rx="85" ry="16" fill="%s"/>'
            '<g fill="none" stroke="#fff" stroke-opacity=".75" stroke-width="8" stroke-linecap="round">'
            '<path d="M205 132c-16-20 14-30-1-52"/><path d="M240 128c-16-20 14-30-1-52"/><path d="M275 132c-16-20 14-30-1-52"/></g>'
        ) % a
    if motif == "laptop":
        return (
            '<rect x="130" y="95" width="220" height="150" rx="14" fill="#fff"/>'
            '<rect x="143" y="108" width="194" height="124" rx="7" fill="%s" fill-opacity=".9"/>'
            '<g fill="#fff" fill-opacity=".9"><rect x="160" y="128" width="90" height="10" rx="5"/>'
            '<rect x="172" y="150" width="130" height="10" rx="5"/><rect x="172" y="172" width="70" height="10" rx="5"/>'
            '<rect x="160" y="194" width="110" height="10" rx="5"/></g>'
            '<path d="M95 255h290l-22 26H117z" fill="#fff" fill-opacity=".92"/>'
        ) % a
    if motif == "camera":
        return (
            '<rect x="118" y="132" width="244" height="152" rx="26" fill="#fff"/>'
            '<rect x="190" y="108" width="100" height="34" rx="10" fill="#fff"/>'
            '<circle cx="240" cy="210" r="56" fill="%s"/><circle cx="240" cy="210" r="38" fill="#0f172a" fill-opacity=".8"/>'
            '<circle cx="240" cy="210" r="16" fill="#fff" fill-opacity=".55"/>'
            '<circle cx="330" cy="160" r="8" fill="%s"/>'
        ) % (a, a)
    if motif == "book":
        return (
            '<path d="M240 118C200 98 150 98 108 114V268c42-16 92-16 132 4z" fill="#fff"/>'
            '<path d="M240 118c40-20 90-20 132-4V268c-42-16-92-16-132 4z" fill="#fff" fill-opacity=".86"/>'
            '<g fill="%s" fill-opacity=".85"><rect x="135" y="145" width="78" height="9" rx="4"/>'
            '<rect x="135" y="170" width="78" height="9" rx="4"/><rect x="135" y="195" width="55" height="9" rx="4"/>'
            '<rect x="267" y="145" width="78" height="9" rx="4"/><rect x="267" y="170" width="78" height="9" rx="4"/></g>'
        ) % a
    if motif == "leaf":
        return (
            '<path d="M240 66c122 42 142 164 0 228C98 230 118 108 240 66z" fill="#fff"/>'
            '<g fill="none" stroke="%s" stroke-width="9" stroke-linecap="round"><path d="M240 92v200"/>'
            '<path d="M240 150l-46-32M240 192l-56-38M240 150l46-32M240 192l56-38"/></g>'
            '<path d="M120 300c40-4 70-30 80-62-40 6-72 28-80 62z" fill="#fff" fill-opacity=".6"/>'
        ) % a
    if motif == "rocket":
        return (
            '<g fill="#fff" fill-opacity=".7"><circle cx="110" cy="90" r="5"/><circle cx="385" cy="130" r="4"/>'
            '<circle cx="360" cy="270" r="5"/><circle cx="125" cy="250" r="4"/></g>'
            '<path d="M215 258q25 82 50 0z" fill="%s"/>'
            '<path d="M190 200l-42 52 44-4zM290 200l42 52-44-4z" fill="%s"/>'
            '<path d="M240 56c64 42 74 134 50 204H190c-24-70-14-162 50-204z" fill="#fff"/>'
            '<circle cx="240" cy="140" r="27" fill="%s"/><circle cx="240" cy="140" r="15" fill="#fff" fill-opacity=".55"/>'
        ) % (a, a, a)
    if motif == "chart":
        return (
            '<g fill="#fff"><rect x="120" y="200" width="46" height="80" rx="8" fill-opacity=".7"/>'
            '<rect x="190" y="160" width="46" height="120" rx="8" fill-opacity=".8"/>'
            '<rect x="260" y="120" width="46" height="160" rx="8" fill-opacity=".9"/></g>'
            '<rect x="330" y="80" width="46" height="200" rx="8" fill="%s"/>'
            '<path d="M110 292h280" stroke="#fff" stroke-width="6" stroke-linecap="round"/>'
            '<path d="M120 170l70-40 70-30 70-40" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-dasharray="2 14"/>'
        ) % a
    if motif == "heart":
        return (
            '<path d="M240 292C96 192 118 86 190 86c30 0 46 20 50 36 4-16 20-36 50-36 72 0 94 106-50 206z" fill="#fff"/>'
            '<path d="M176 130c-22 0-34 20-30 44" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round"/>'
        ) % a
    if motif == "music":
        return (
            '<g fill="#fff"><ellipse cx="182" cy="262" rx="36" ry="26"/><ellipse cx="318" cy="238" rx="36" ry="26"/>'
            '<rect x="208" y="104" width="14" height="158" rx="6"/><rect x="344" y="80" width="14" height="158" rx="6"/></g>'
            '<path d="M215 104l136-26v38l-136 26z" fill="%s"/>'
        ) % a
    if motif == "plane":
        return (
            '<path d="M88 192L392 86 304 292 250 218z" fill="#fff"/>'
            '<path d="M250 218L392 86 214 236z" fill="#fff" fill-opacity=".7"/>'
            '<path d="M250 218l-6 64 36-44" fill="%s"/>'
            '<path d="M60 250c40 10 70-6 96-26" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="6" stroke-linecap="round" stroke-dasharray="2 12"/>'
        ) % a
    if motif == "home":
        return (
            '<path d="M104 196L240 82l136 114z" fill="%s"/>'
            '<rect x="140" y="190" width="200" height="104" rx="8" fill="#fff"/>'
            '<rect x="214" y="224" width="52" height="70" rx="8" fill="%s"/>'
            '<rect x="158" y="214" width="38" height="34" rx="6" fill="%s" fill-opacity=".45"/>'
            '<rect x="284" y="214" width="38" height="34" rx="6" fill="%s" fill-opacity=".45"/>'
        ) % (a, a, a, a)
    # code
    return (
        '<g fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="22">'
        '<path d="M186 130L130 190l56 60" stroke="#fff"/><path d="M294 130l56 60-56 60" stroke="#fff"/>'
        '<path d="M264 118l-48 148" stroke="%s"/></g>'
    ) % a


def render_hero_art(motif: str, accent: str) -> str:
    """The hero illustration: transparent, drawn in white and the accent colour."""
    label = escape(MOTIFS[motif], quote=True)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 360" width="480" height="360" '
        'role="img" aria-label="%s">%s%s</svg>\n' % (label, _backdrop(), _motif_body(motif, accent))
    )


def render_card_art(n: int, primary: str, accent: str, deep: str) -> str:
    """A 480 x 180 banner on a card (n = 1, 2 or 3 picks one of three compositions)."""
    shapes = {
        1: '<circle cx="390" cy="40" r="90" fill="{a}" fill-opacity=".55"/>'
           '<circle cx="90" cy="170" r="70" fill="#fff" fill-opacity=".16"/>'
           '<circle cx="250" cy="120" r="34" fill="#fff" fill-opacity=".22"/>',
        2: '<path d="M0 120C80 70 140 170 240 120S400 70 480 120V180H0z" fill="{a}" fill-opacity=".6"/>'
           '<path d="M0 150C90 110 160 190 260 150S410 110 480 150V180H0z" fill="#fff" fill-opacity=".2"/>'
           '<circle cx="90" cy="46" r="26" fill="#fff" fill-opacity=".3"/>',
        3: '<g fill="#fff" fill-opacity=".28">%s</g>'
           '<rect x="330" y="36" width="96" height="96" rx="24" fill="{a}" fill-opacity=".7" transform="rotate(12 378 84)"/>'
           % "".join('<circle cx="%d" cy="%d" r="4"/>' % (30 + 40 * i, 30 + 40 * j) for i in range(8) for j in range(4)),
    }
    body = shapes[n].replace("{a}", accent)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 180" width="480" height="180" '
        'preserveAspectRatio="xMidYMid slice" role="img" aria-label="Decorative illustration">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
        '<rect width="480" height="180" fill="url(#g)"/>%s</svg>\n' % (primary, deep, body)
    )


CARD_ART_VARIANTS = 3
HERO_ART_PATH = "images/hero.svg"


def card_art_path(n: int) -> str:
    return "images/art-%d.svg" % n
