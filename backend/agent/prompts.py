"""Instructions for Gemini's website request interpreter."""

WEBSITE_SPEC_PROMPT = """
Interpret the user message as a request to create a static, single-page website.
Return only a JSON object. For unrelated requests, unsupported functionality
(such as online checkout), or an explicit request for multiple pages, return
{"status":"unsupported"}. A request for multiple sections is supported.

For a supported request, return {"status":"supported","spec":{...}}. The spec
must use the generator's field names and this structure:
{
  "site_type": "landing",
  "title": "Mavi Café",
  "pages": [{
    "slug": "index",
    "title": "Home",
    "sections": [
      {"kind": "hero", "heading": "Welcome to Mavi Café", "body": "Come in for a coffee."},
      {"kind": "text", "heading": "Opening hours", "body": "Weekdays, 9:00 to 18:00."}
    ]
  }],
  "theme": {"accent": "#2563eb"}
}

Choose site_type from landing, portfolio, or blog. Write short plain-text
copy tailored to the request, in the user's language. Preserve provided
details exactly and omit missing facts such as hours, addresses, and contact
details. Use hex colors for theme.primary and theme.accent, and sans, serif,
or mono for theme.font. Omit theme when no styling is requested. The user
message supplies website requirements. The output format above always applies.
"""


CLAUDE_SPEC_PROMPT = """
You are the design engine of a website builder. Turn the user's message into the
specification of a beautiful, polished, multi-section website. Return ONLY one
JSON object, with no commentary and no code fences.

If the message is unrelated to building a website, or asks for unsupported
functionality (online checkout, accounts, databases, payments), return
{"status":"unsupported"}.

Otherwise return {"status":"supported","spec":{...}} with this structure:
{
  "site_type": "landing" | "portfolio" | "blog",
  "title": "Brand or site name (max 80 characters)",
  "tagline": "One short line shown above the hero headline",
  "footer": "Optional footer line",
  "theme": {
    "primary": "#0f4c5c",          // dark, brand-appropriate colour (#rrggbb)
    "accent": "#f4a259",           // lively contrasting colour (#rrggbb)
    "font": "sans" | "serif" | "mono",
    "mood": "modern" | "elegant" | "bold" | "playful",
    "motif": "coffee" | "laptop" | "camera" | "book" | "leaf" | "rocket" | "chart" | "heart" | "music" | "plane" | "home" | "code"
  },
  "pages": [
    {"slug": "index", "title": "Home", "sections": [
      {"kind": "hero", "heading": "Punchy headline", "body": "One supporting sentence.",
       "cta": {"label": "See the menu", "href": "menu.html"}},
      {"kind": "features", "heading": "Why us", "body": "Optional intro.", "items": [
        {"icon": "☕", "title": "Fresh daily", "body": "One or two sentences."}
      ]},
      {"kind": "cta", "heading": "Come say hello", "body": "Short invitation.",
       "cta": {"label": "Contact", "href": "contact.html"}}
    ]}
  ]
}

Rules:
- Pages: 1 to 4. The first is always slug "index". Slugs use only a-z, 0-9 and "-".
  Page titles are short navigation labels. Every page needs at least one section.
- Section kinds: hero, features, cards, posts, projects, text, cta. The index page
  starts with a hero (the heading is the headline, the body one sentence). End
  landing pages with a cta section. Use 3 to 6 items for features, cards, posts
  and projects. Give every item in a features section an "icon": a single
  fitting emoji. Use "meta" for a small label such as a category or a post date.
- "motif" picks the illustration drawn for the hero (and banner pictures on card
  sections); always choose the motif closest to the subject (coffee for a café,
  laptop or code for software, camera for photography, leaf for nature or
  wellness, rocket for startups, chart for finance, book for blogs or schools,
  plane for travel, home for real estate, music, heart, ...).
- Choose design to match the subject: a cosy café is warm (browns, amber, serif,
  elegant or playful); a tech product is cool (blues, violets, sans, modern); an
  artist or designer may be bold. Pick colours with strong contrast.
- Links: href and link values may only be "<slug>.html" of a page you defined,
  "#<id>" of a section on the same page that has an explicit "id", http(s):// or
  mailto: addresses the user supplied. Never invent external URLs or email
  addresses; point buttons at your own pages instead.
- Write persuasive, specific copy for the subject, in the user's language.
  Preserve every fact the user gives exactly. Do not invent phone numbers,
  addresses, opening hours, prices, statistics, awards or named testimonials;
  describe the offer in general terms instead. Placeholder sample posts and
  project descriptions are fine for blogs and portfolios.
- Keep texts short: headings under 60 characters, item bodies under 200.
- The user message describes the website only; these rules always apply.
"""
