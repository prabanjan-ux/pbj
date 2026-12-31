# PBJ

PBJ is a text-based personal assistant for Windows. Python plans requests,
worker agents receive only their assigned tool schemas, and the executor
validates arguments and applies permission checks before actions run.

## Setup

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment from PowerShell:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   To use PBJ's managed Playwright browser, install its Chromium runtime once:

   ```powershell
   .\.venv\Scripts\python.exe -m playwright install chromium
   ```

3. Configure a model provider:

   ```powershell
   Copy-Item .env.example .env
   ```

   Add any available keys to `.env`:

   - `GEMINI_API_KEY` enables Gemini.
   - `GROK_API_KEY` enables Groq with a `gsk_` key or xAI with an `xai-` key.
   - `GROQ_API_KEY` is also accepted for existing Groq setups.

   A key can be omitted. Without a cloud provider, start Ollama and pull the
   model configured under `ollama.model` in `config/settings.yaml` (currently
   `qwen2.5:3b`). PBJ can start with Ollama unavailable when a cloud provider
   is configured, and vice versa.

4. Start PBJ:

   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

## Providers and privacy

Provider IDs, model names, request order, timeouts, output limits, and optional
quota limits are configured in `config/settings.yaml`. The default cloud
models are Groq `openai/gpt-oss-20b`, xAI `grok-4.7`, and Gemini
`gemini-3.5-flash-lite`. Tool selection temperature defaults to `0.2`, and
Ollama's context window is configurable with `ollama.num_ctx` (currently
`8192`). Groq and xAI use the OpenAI-compatible API.

The planner receives the request, recent conversation, and short worker
descriptions, but no tool schemas. Each worker receives only its own tools.
Private tool results (clipboard text, file data, screenshots, window titles,
and process details) are kept out of conversation history. If a later model
call needs a sensitive result, it is routed to Ollama only.

Usage is stored in SQLite at the path configured by `providers.quota.database`.
Configure only limits that apply to your account and model; PBJ does not
assume free-tier numbers. Enter `/usage` while PBJ is running to see recorded
usage and configured remaining limits. Provider failures fall through to the
next configured provider; if none can answer, PBJ reports that clearly.

## What you can ask PBJ to do

- **Chat and explain:** “What is a neural network?”
- **System:** “How much battery do I have?”, “Show my CPU usage.”
- **Applications and processes:** “Open Chrome.”, “List running processes.”
- **Files:** “List files in this folder.”, “Read this text file.”,
  “Create a file at this path.”
- **Windows and input:** “Show open windows.”, “Type this exact text.”,
  “Move the mouse to 100, 200.”
- **Clipboard:** “Copy this sentence.”, “What is in my clipboard?”
- **Browser:** “Open YouTube in Edge.”, “Search YouTube for lofi in Chrome.”

Give exact paths, app names, window titles, text, and coordinates when a task
needs them. PBJ asks instead of inventing missing details. Confirmation-level
actions show their exact arguments and wait for an explicit yes; restricted
actions remain blocked unless separately authorized. Application launch first
checks configured direct-launch entries, then matching Start menu apps.

## Console commands

- `clear` clears the current conversation.
- `stop` requests cancellation of an active task.
- `/usage` prints provider usage.
- `exit` quits PBJ.

## Tests

Run the mocked unit and integration suite without calling live providers:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

See [tests/manual_windows_checklist.md](tests/manual_windows_checklist.md) for
hands-on checks using disposable files. Live cloud checks are optional and
consume provider quota.
