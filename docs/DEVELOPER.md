# Seva Sakhi: developer reference

Setup details, endpoints, scheme packs, providers and open tasks. For the overview, see the [README](../README.md).

Marathi-first voice co-pilot for the Maharashtra Ladki Bahin application:
voice question -> answer from verified chunks + source -> document checklist -> spoken-number read-back -> Rejection Shield.

**STATUS: the knowledge base is SAMPLE - NOT OFFICIAL.** Official GR/FAQ text could not be downloaded
(see TODO). Rule values (age 21-65, income Rs 2.5 lakh, yearly eKYC) come from third-party news and are UNVERIFIED.

## Run (Windows PowerShell)
```powershell
git clone https://github.com/allen1407/seva-sakhi-unified.git
cd seva-sakhi-unified
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # MOCK_MODE=1 works with no key
python -m pytest -q
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000 . Microphone works on `localhost` (browsers need localhost/HTTPS).
Check: `curl http://localhost:8000/api/health`. Note: PowerShell/curl mangles Marathi in command-line args; test /api/ask from the web UI or Python.

Real mode: put your key in `.env` (`SARVAM_API_KEY=...`) and set `MOCK_MODE=0`. Optional `USE_LLM=1` lets Sarvam chat
rephrase the retrieved chunk (temperature 0, context-only prompt); default is extractive (safest).

## Frontend (no build step)
`/` landing page (EN | मराठी toggle, bento, how-it-works, roadmap) and `/app` guided 4-step demo (Ask, Documents, Check form, Review).
Files: `static/index.html`, `static/app.html`, `static/css/{site,app}.css`, `static/js/{common,app}.js`. Fonts load from Google Fonts.
Voice in demo (mock) mode uses the browser's speech recognition and a browser Marathi voice if installed; with a Bhashini or Sarvam key the server does both.

## Endpoints
- `GET /api/health`
- `POST /api/ask` multipart: `text` or `audio` -> `{transcript, found, answer, source, chunk_id, checklist, audio_b64}`
- `POST /api/validate` JSON form (name_aadhaar, name_bank, age, income, has_income_cert, ekyc_done, bank_dbt_linked) -> flags (Marathi + English + rule id + source)
- `POST /api/readback` `{kind: aadhaar|amount|date|digits|auto, value}` -> Marathi words (+ audio)

## Scheme packs
A scheme is data, not code: `data/schemes/<id>.json` (fields + declarative rules) plus knowledge text in `data/sources/<id>/`.
Packs are auto-discovered at import (`app/schemes`, `app.schemes.load_packs()` reloads). A malformed pack is skipped with a warning.
Bundled (both status SAMPLE, every rule `verified:false`, numbers UNVERIFIED): `ladki_bahin`, `sanjay_gandhi_pension`.
API: `GET /api/schemes`; `/api/ask` (form field `scheme`) and `/api/validate?scheme=` default to `ladki_bahin`; unknown scheme -> 404 JSON.
Python: `list_schemes()`, `get_pack(id)`, `validate_form(id, form)`, `search(id, query, k)`. `app.shield.validate` still works (ladki_bahin).

Add a scheme in 5 steps:
1. Create `data/sources/<id>/` and put knowledge `.txt` files there (`SOURCE:` header, then `---` / `ID: <chunk>` / text blocks; lines starting `- ` become the spoken checklist).
2. Create `data/schemes/<id>.json` with `id, name_mr, name_en, status, disclaimer_mr/en, knowledge_dir` (e.g. `data/sources/<id>`).
3. Add `fields` (`id, type name|int|amount|yesno|date, prompt_mr/en, help_mr/en, required, min, max`).
4. Add `rules`: types `range` (min/max), `max` (value), `required_true`, `required`, `name_match` (fields: [a, b]). Each has `id, severity high|warn, mr, en, source, verified`. Messages are `str.format` templates using form values and `{min} {max} {cap}` (name_match: `{a} {b}`). Optional `missing: {id,severity,mr,en}` fires when the value is absent; name_match also takes `spelling: {...}` for cross-script alike names.
5. Add tests (see `tests/test_schemes.py`, `tests/forms_pensions/`) and keep `verified:false` until the clause is checked against the official GR.

## Evaluation tools
- `python -m tools.eval_wer manifest.csv` Marathi WER/CER per dialect on your own recordings (real mode).
- `python -m tools.sus sus.csv` System Usability Scale scoring.
- Test protocol, consent wording and data sheet: `docs/TEST_KIT.md`.

## Name matching (Rejection Shield)
Same-script names must match exactly (order/case-insensitive). If one is Devanagari and the other Latin and they sound alike
(consonant skeleton), it raises a warning (`R-NAME-SPELLING`) instead of a hard mismatch. This is a heuristic, not a transliteration engine.

- `POST /api/speak` `{text}` -> `{audio_b64, mock}` (speak any Marathi text)
- `/api/ask` also returns `confidence` (high|low: share of query words covered by the top chunk) and `provider`
- `GET /` landing (static/index.html), `GET /app` (static/app.html), assets under `/static` (404 JSON if a page is missing)

## Speech providers (Sarvam / Bhashini)
`SPEECH_PROVIDER=auto|bhashini|sarvam` (default auto): Bhashini if `BHASHINI_USER_ID` + `BHASHINI_ULCA_API_KEY` are set,
else Sarvam if `SARVAM_API_KEY` is set, else mock; if the first fails the other is tried. `MOCK_MODE=1` forces mock.
`/api/health` reports `providers: {stt, tts}` (names only, never keys). Bhashini flow: config call
(`POST https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline`, headers `userID`, `ulcaApiKey`), then inference
at the returned `callbackUrl` with the returned `inferenceApiKey` as `Authorization`. Browser webm/opus audio is converted to
16 kHz WAV with ffmpeg (PATH or `FFMPEG_PATH`); without ffmpeg Bhashini ASR errors clearly and Sarvam is tried.
Sources and unconfirmed points are at the top of `app/bhashini.py`. Real Bhashini calls are UNTESTED (mocked tests only).
Set `MOCK_MODE=0` in `.env` to use real providers.

## Privacy
Audio is held in memory only, never written. `logs/requests.jsonl` stores timestamp, endpoint, found/not-found, chunk id and
text with digits/emails masked (`<NUM>`). Read-back values are never logged. No IPs/user IDs. UI shows a Marathi consent line.
Names in free text are NOT masked (no NER) - see risks.

## Sarvam API references used (docs.sarvam.ai, checked 2026-10-29)
- STT: `POST https://api.sarvam.ai/speech-to-text` (multipart `file`, `model=saaras:v4`, `language_code=mr-IN`; header `api-subscription-key`; <30 s audio)
- TTS: `POST https://api.sarvam.ai/text-to-speech` (JSON `text`, `language_code`, `model=bulbul:v3`, `speaker`, `pace`; returns base64 WAV in `audios`; 2500 chars max)
- Chat: `POST https://api.sarvam.ai/v1/chat/completions` (`sarvam-105b-conversations`, temperature 0)
Speaker names/models change; confirm `shubh` is valid for bulbul:v3 on your account.

## TODO - what you must supply
1. **SARVAM_API_KEY** in `.env` (never commit). Real STT/TTS path is UNTESTED without it.
2. **Official documents** (portal ladakibahin.maharashtra.gov.in returned HTTP 403 to scripts; gr.maharashtra.gov.in has only a search form):
   download manually in a browser: the original GR (28 June 2024, Women & Child Development Dept), later amendments (age/income),
   the Sept 2025 eKYC GR, and the portal FAQ. Save each in its own folder under `data/raw/`.
3. Cut them into chunks in `data/sources/<name>.txt` (format in `app/retrieval.py`; `SOURCE:` = official doc name + GR number/date),
   then **delete `sample_ladki_bahin.txt`**.
4. Update `AGE_MIN/AGE_MAX/INCOME_CAP` and the `SRC` string in `app/shield.py` (set `verified` True) from the official text.
5. Have a native Marathi speaker review `app/readback.py` number words and the UI/sample Marathi.
6. Add real consent wording approved by your mentor/legal if collecting data.

## Spoken form-filling (dialogue manager)
`POST /api/dialog/start {scheme}` then `POST /api/dialog/turn` (session_id + text or audio) asks one field at a time, reads each value back
in Marathi words for yes/no confirmation, handles repeat/back/skip, then runs the scheme's rules. Marathi number/yes-no parsing is in
`app/nlu_mr.py` (limits listed in its tests). Sessions are in memory (30 min), nothing personal is logged. UI: step 3, "बोलून तपासा".

## Tools and data kit
- `python -m tools.check_keys [--provider bhashini|sarvam]` verifies your keys with one TTS, STT and translate call (prints no secrets).
- `python -m tools.ingest FILE --source "..." --out data/sources/<scheme>/<name>.txt` turns official text/HTML/PDF into knowledge chunks
  (refuses garbled legacy-font PDFs).
- `app/postprocess.py` + `data/glossary_mr.txt` correct ASR output against scheme terms (applied to /api/ask audio).
- `docs/RECORDING_SCRIPT.md` + `docs/manifest_template.csv`: voice recording kit for dialect evaluation; `python -m tools.eval_wer manifest.csv`.
- `docs/MARATHI_REVIEW.md` + `docs/marathi_strings.csv`: every Marathi string for native-speaker proofreading.

## Grievance service (merged from Takrar Setu)

One site, two services: **scheme help** (`/app`) and **grievance registration** (`/grievance`), plus an **officer view** (`/officer`).
"Stuck?" on the scheme page, and the button shown when no answer is found, open the grievance flow with the scheme filled in.

Flow: name, phone and consent -> speak in Marathi (or type) -> check the text -> register -> number read back in Marathi words.

- Code: `app/grievance/` (API, transcription of up to 90 s, analysis, storage), `static/grievance.html`, `static/officer.html`.
- Speech uses the same providers as the rest of the app. With Sarvam, non-Devanagari speech (for example English) is rejected.
  In `MOCK_MODE` nothing is transcribed and the citizen types.
- Analysis (category, department, urgency, summary) uses OpenRouter if `OPENROUTER_API_KEY` is set; otherwise the grievance is saved for manual review.
- Storage: SQLite at `data/grievances.db`, or `DATABASE_URL` for Postgres. `/officer` needs `OFFICER_KEY`.
- **Privacy difference:** question audio is still never written. A grievance recording **is saved**, only with the citizen's consent, for officers.
- Endpoints: `POST /api/grievance/transcribe`, `POST /api/grievance/register`, `GET /api/grievance/{id}/speak`,
  `GET /api/grievance/officer/list`, `GET /api/grievance/officer/{id}/audio` (header `X-Officer-Key`).
- Tests: `tests/test_grievance.py`. Not yet reviewed by a native speaker: the new Marathi strings. Categories and departments are illustrative.

On macOS or Linux: `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt && cp .env.example .env && .venv/bin/python -m uvicorn app.main:app --port 8000`
