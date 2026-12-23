# seng-461

## Designed sites with Claude (optional)

By default the agent uses an offline, rule-based interpreter. To let Claude interpret the request and design the site
(copy, colours, mood, several pages, hero and card illustrations), set these in the shell that starts the API:

```powershell
$env:LLM_PROVIDER = "claude"
$env:ANTHROPIC_API_KEY = "<your key>"      # never commit it
$env:CLAUDE_MODEL = "claude-sonnet-5-6"    # optional
python -m uvicorn backend.main:app --port 8001
```

Claude only returns a `WebsiteSpec` (validated like any other); the generator still writes every file, including the
`images/*.svg` pictures it draws itself. `LLM_PROVIDER=gemini` with `GEMINI_API_KEY` still works. Planning gets a
50 second budget with Claude (`PROVIDER_TIMEOUT_SECONDS` overrides it).
