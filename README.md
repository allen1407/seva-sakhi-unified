<div align="center">

[![Seva Sakhi: government schemes, in the language you speak](docs/images/cover.jpg)](https://seva-sakhi-unified.vercel.app)

# 🪷 Seva Sakhi · सेवा सखी

**Government schemes, in the language you speak.**<br>
**सरकारी योजना, तुमच्याच भाषेत.**

A Marathi voice helper for Maharashtra's welfare schemes. Ask a question out loud, catch form mistakes before they get you rejected, make sense of a confusing SMS, and register a grievance, all by talking.

## [▶️ Try the live demo](https://seva-sakhi-unified.vercel.app)

<sub>Nothing to install. Works on phones and laptops, in मराठी and English.</sub>

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-2D5D78.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-16794C.svg)
![No build step](https://img.shields.io/badge/frontend-no%20build%20step-EA730C.svg)
![Marathi first](https://img.shields.io/badge/Marathi-first-7A1F2E.svg)
![Status: prototype](https://img.shields.io/badge/status-prototype-F59A3C.svg)

### [Scheme help](https://seva-sakhi-unified.vercel.app/app) · [Explain a letter](https://seva-sakhi-unified.vercel.app/vachak) · [Register a grievance](https://seva-sakhi-unified.vercel.app/grievance) · [Run it yourself](#-run-it-yourself)

</div>

---

> [!IMPORTANT]
> This is a prototype for the **Seva First Innovation Challenge 2026**, not a government service. The scheme information is **sample data**, and the age and income limits are **not yet verified** against official documents. Please confirm with your Anganwadi sevika or the scheme office before you apply.

## 👩 Why we built it

Sunita, 47, can read a little but finds forms hard. She made two trips to the Setu Kendra and paid an agent each time. Her form was still rejected, because her name was spelled one way on her Aadhaar and another way at the bank. Nobody had told her.

**Seva Sakhi would have caught it at home, and told her in Marathi.**

<sub>Sunita's story is an illustration, not a real case.</sub>

## 🚶 From question to application

<table>
<tr>
<td width="50%"><img src="docs/images/ask.jpg" alt="The Ask step, with a large microphone button and a Marathi answer about the income limit"><br><b>1. Ask</b><br>Press the mic and ask in Marathi, or type. If it can't find an answer, it says so and sends you to your sevika.</td>
<td width="50%"><img src="docs/images/documents.jpg" alt="A checklist of six documents to carry"><br><b>2. Gather your documents</b><br>Get a checklist of what to carry, and tick things off as you go.</td>
</tr>
<tr>
<td><img src="docs/images/shield.jpg" alt="Rejection Shield listing problems with a sample form, including a name spelled differently"><br><b>3. Check the form</b><br><b>Rejection Shield</b> finds name mismatches, missing certificates and pending eKYC <i>before</i> you submit.</td>
<td><img src="docs/images/grievance.jpg" alt="The spoken grievance form asking for the citizen's full name in Marathi"><br><b>4. Still stuck? Say so</b><br>Register a grievance by answering four spoken questions, and hear your grievance number read back.</td>
</tr>
</table>

## 📩 Got a letter or SMS you can't follow?

<table>
<tr>
<td width="55%"><img src="docs/images/vachak.jpg" alt="Kagad Vachak warning that a message asking for an OTP and a fee may be a scam"></td>
<td>

**Kagad Vachak (कागद वाचक)** reads it for you. Take a photo or paste the text, and hear in Marathi:

- 📄 what it is
- ✅ what you need to do
- 📅 by when
- 🚨 whether it looks like a **scam**

It watches for requests for an OTP or PIN, demands for a fee, app installs, links, pressure to hurry, and requests for your Aadhaar or account number.

</td>
</tr>
</table>

## 🗂️ And for the officer

<img src="docs/images/officer.jpg" alt="The officer dashboard with made-up sample grievances, search, filters and priority tabs">

Grievances arrive in one place, with search, filters, priority and CSV download. The page is locked with an officer key. <sub>The names and numbers shown are made up.</sub>

## 🧪 Try these

- [ ] 🟢 **Easy:** ask *"उत्पन्नाची मर्यादा किती आहे?"* (What is the income limit?)
- [ ] 🟢 **Easy:** switch the whole site between मराठी and English
- [ ] 🟠 **Medium:** press **Load a problem example** in *Check form* and see what Rejection Shield finds
- [ ] 🟠 **Medium:** try an example message in [Kagad Vachak](https://seva-sakhi-unified.vercel.app/vachak)
- [ ] 🔴 **Hard:** fill in the whole form using only your voice

## ⚙️ How it works

```mermaid
flowchart LR
    A["🎙️ Marathi voice<br>or text"] --> B["Speech to text<br>Sarvam / Bhashini"]
    B --> C["Search the<br>scheme documents"]
    C -->|found| D["Answer<br>+ source"]
    C -->|not found| E["Ask your sevika,<br>or file a grievance"]
    D --> F["🛡️ Rejection Shield<br>checks the form"]
    F --> G["🔊 Spoken Marathi"]
```

**A scheme is data, not code.** Each one is a JSON file of fields and rules plus a folder of text, so adding a scheme needs no new Python. Two sample schemes are included: **Majhi Ladki Bahin Yojana** and the **Sanjay Gandhi Niradhar / senior-citizen pension**.

| Part | What it does |
|---|---|
| [`app/retrieval.py`](app/retrieval.py) | Finds the passage that answers a question |
| [`app/schemes/`](app/schemes) | Loads scheme packs and runs Rejection Shield's rules |
| [`app/dialog.py`](app/dialog.py) | Fills in the form by conversation, one question at a time |
| [`app/nlu_mr.py`](app/nlu_mr.py) | Understands spoken Marathi numbers and yes/no |
| [`app/readback.py`](app/readback.py) | Turns digits and amounts into Marathi words |
| [`app/vachak.py`](app/vachak.py) | Kagad Vachak: explains messages and spots scam signs |
| [`app/grievance/`](app/grievance) | Grievance registration, storage and the officer view |
| [`app/speech.py`](app/speech.py) | Picks Bhashini or Sarvam, and tries the other if one fails |
| [`static/`](static) | The website, in plain HTML, CSS and JavaScript |

## 🔒 What happens to your information

| What | Where it goes |
|---|---|
| 🎙️ A spoken question | Sent to the speech service to be understood. We never save the audio. |
| 🪪 Aadhaar card photo | Stays on your device. It isn't sent or saved. |
| 📩 A letter or SMS in Kagad Vachak | Sent to an AI service to be read. We don't store or log it. |
| 📢 A grievance | Saved for officers with your details, and your recording if you made one, only after you consent. |
| 🧾 Request logs | Numbers and email addresses are masked. Names typed into a question are **not** masked yet. |

## 🚀 Run it yourself

You need [Python 3.11+](https://www.python.org) and [Git](https://git-scm.com). **No API keys are needed to start.** In demo mode you can type everything, and your browser handles the voice where it can.

**macOS or Linux**

```bash
git clone https://github.com/allen1407/seva-sakhi-unified.git
cd seva-sakhi-unified
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --port 8000
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/allen1407/seva-sakhi-unified.git
cd seva-sakhi-unified
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --port 8000
```

Open **http://localhost:8000**. To run the tests, use `python -m pytest -q`.

<details>
<summary><b>Turn on real speech, AI and the officer page</b></summary>
<br>

Add these to `.env`, which must never be committed:

| Setting | What it turns on |
|---|---|
| `MOCK_MODE=0` | Leaves demo mode. Needed for real speech and for Kagad Vachak's AI. |
| `SARVAM_API_KEY` | Marathi speech through Sarvam |
| `BHASHINI_USER_ID` and `BHASHINI_ULCA_API_KEY` | Marathi speech through Bhashini. Not yet tested with real keys. |
| `OPENROUTER_API_KEY` | Photo reading in Kagad Vachak, and automatic sorting of grievances |
| `OFFICER_KEY` | The officer page at `/officer` |
| `DATABASE_URL` | Postgres for grievances, instead of a local SQLite file |

</details>

<details>
<summary><b>Add a new scheme</b></summary>
<br>

1. Put the scheme's text in `data/sources/<id>/`.
2. Describe its fields and rules in `data/schemes/<id>.json`.
3. Add tests, and keep `verified: false` until each rule is checked against the official Government Resolution.

The full format is in the [developer reference](docs/DEVELOPER.md#scheme-packs).

</details>

📖 Endpoints, providers, evaluation tools and open tasks are in the **[developer reference](docs/DEVELOPER.md)**.

## 🗺️ Where we are

| ✅ Now | 🔜 Next | 🔭 Later |
|---|---|---|
| Voice and text questions | Official scheme documents | WhatsApp and phone calls |
| Rejection Shield | Dialect accuracy benchmark | Offline mode |
| Kagad Vachak and grievances | Pilot at an Anganwadi or Setu Kendra | More schemes and departments |

## 🙌 Help make it better

**Speak Marathi?** You can help without writing any code. The wording still needs a native speaker's review: start with the [review guide](docs/MARATHI_REVIEW.md), then [open an issue](https://github.com/allen1407/seva-sakhi-unified/issues) for anything that sounds wrong. Links to official scheme documents are just as welcome.

Built by [@allen1407](https://github.com/allen1407) and [@Aarya-Mhatre69](https://github.com/Aarya-Mhatre69).

<div align="center">
<br>

**बोला. आम्ही ऐकतोय.** <sub>(Speak. We're listening.)</sub>

</div>
