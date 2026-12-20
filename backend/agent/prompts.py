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
