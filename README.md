# Seva Sakhi (सेवा सखी) - prototype scaffold

Marathi-first voice co-pilot for the Maharashtra Ladki Bahin application:
voice question -> answer from verified chunks + source -> document checklist -> spoken-number read-back -> Rejection Shield.

**STATUS: the knowledge base is SAMPLE - NOT OFFICIAL.** Official GR/FAQ text could not be downloaded
(see TODO). Rule values (age 21-65, income Rs 2.5 lakh, yearly eKYC) come from third-party news and are UNVERIFIED.

## Run (Windows PowerShell)
```powershell
cd C:\Users\aarya\OneDrive\Desktop\CODING\seva-sakhi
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
`/` landing page (EN | मराठी toggle, bento, how-it-works, roadmap) and `/app` guided 4-step demo (Ask, Documents, Check form, Hear numbers).
Files: `static/index.html`, `static/app.html`, `static/css/{site,app}.css`, `static/js/{common,app}.js`. Fonts load from Google Fonts.
Voice in demo (mock) mode uses the browser's speech recognition and a browser Marathi voice if installed; with a Bhashini or Sarvam key the server does both.

## Endpoints
- `GET /api/health`
- `POST /api/ask` multipart: `text` or `audio` -> `{transcript, found, answer, source, chunk_id, checklist, audio_b64}`
- `POST /api/validate` JSON form (name_aadhaar, name_bank, age, income, has_income_cert, ekyc_done, bank_dbt_linked) -> flags (Marathi + English + rule id + source)
- `POST /api/readback` `{kind: aadhaar|amount|date|digits|auto, value}` -> Marathi words (+ audio)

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
