# Manual Windows checklist

Run from the repository root in PowerShell. Use a disposable folder and files.
Do not paste API keys or private file/clipboard content into logs or reports.
Cloud checks are optional and consume quota.

## Start PBJ

1. If needed, copy `.env.example` to `.env`; do not overwrite an existing
   `.env`.
2. To test local-only mode in this PowerShell window, clear cloud keys for
   this process:
   `$env:GEMINI_API_KEY = ""; $env:GROK_API_KEY = ""; $env:GROQ_API_KEY = ""`
3. Start Ollama and make sure the model in `config/settings.yaml` is available.
4. Run `.\.venv\Scripts\python.exe main.py`.
5. Ask `What is a neural network?` and confirm PBJ replies without opening an
   application.
6. Ask `How much battery do I have?` and confirm the answer reflects the
   Windows tool result.

## Multi-step and website actions

1. Ask `open chrome and search youtube for lofi`. Confirm Chrome opens first
   and the YouTube search opens in Chrome.
2. Ask `open edge and go to youtube`. Confirm Edge opens and then navigates to
   YouTube.
3. If an app is not a configured direct-launch entry, test an installed Start
   menu app by its displayed name. Confirm PBJ reports the app it opened.

## Confirmation and disposable file checks

1. Create a disposable directory and file:

   ```powershell
   $testDir = Join-Path $env:USERPROFILE 'Documents\PBJ-disposable-test'
   New-Item -ItemType Directory -Force $testDir | Out-Null
   Set-Content (Join-Path $testDir 'note.txt') 'Disposable test text.'
   ```

2. Ask PBJ to read `note.txt`. Confirm the response contains the file text.
3. Ask PBJ to rename or delete only that disposable file. Confirm the prompt
   shows the exact tool name and arguments. Answer `no` and confirm no change;
   repeat and answer `yes` to check the authorized action.
4. In a blank Notepad document, ask PBJ to type a disposable sentence, press
   Enter, or use a shortcut that can submit/close/delete. Confirm each risky
   key action prompts once with its exact arguments. Answer `no` first and
   verify it did not run.
5. Ask PBJ to read the clipboard only if it contains disposable text. Confirm
   the output matches the disposable value.
6. Close PBJ before cleaning up:

   ```powershell
   Remove-Item -LiteralPath $testDir -Recurse
   ```

## Optional provider and quota checks

1. Only continue if you choose to spend live provider quota. Put keys in `.env`
   and set only known account limits in `config/settings.yaml`.
2. Start PBJ with Ollama stopped and a cloud provider configured. Send a
   non-sensitive question and confirm PBJ starts.
3. Enter `/usage`, restart PBJ, and enter `/usage` again to confirm usage
   persists in the configured SQLite database.
4. If multiple cloud providers are configured, temporarily make the preferred
   one unavailable and confirm fallback. Restore all settings afterward.
