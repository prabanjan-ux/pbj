# Stage 1 manual Windows checklist

Use PowerShell from the repository root. Do not paste API keys into the
terminal, test output, or chat. Cloud checks below make live requests; run
those only when you choose to spend the provider's quota.

## Local-only startup and persisted usage

1. Make sure `.env` exists. If it does not, copy `.env.example` to `.env`.
   Do not overwrite an existing `.env`.
2. In this PowerShell window, set both API keys empty for this run without
   changing `.env`:
   `$env:GEMINI_API_KEY = ""; $env:GROK_API_KEY = ""`
3. In `config/settings.yaml`, set `providers.quota.database` to the disposable
   path `data/stage1-quota-smoke.sqlite3`.
4. Start Ollama and make sure the configured model is available.
5. Run `.\.venv\Scripts\python.exe main.py`.
6. Send a short plain-chat request, then enter `/usage`. Confirm it reports an
   Ollama request and token totals.
7. Exit PBJ, restart it, and enter `/usage` again. Confirm the counts persisted.

## Optional cloud startup and fallback

1. Only continue if you explicitly choose to make live cloud requests. Use a
   new PowerShell window so the temporary empty key values from the local-only
   check do not carry over.
2. Add the appropriate keys to `.env`, and set the limits for your account and
   model in `config/settings.yaml`. Do not guess provider limits; leave them
   unset if you do not know them.
3. With Ollama stopped, start PBJ and send a short, non-sensitive request.
   Confirm it starts with the configured cloud provider and `/usage` records it.
4. If you have configured both cloud routes, temporarily disable the first
   route's key in `.env`, restart PBJ, and confirm the next cloud route is used.
   This makes another live request.
5. Restore your `.env` and Ollama settings after the checks.

## Cleanup

After PBJ is closed, remove only the disposable database created for this
check:

```powershell
Remove-Item data\stage1-quota-smoke.sqlite3
```
