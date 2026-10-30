# Marathi voice data kit (recording + consent + manifest)

Purpose: collect a small, consented set of Marathi voice clips to **evaluate** speech recognition (WER per dialect with
`python -m tools.eval_wer`) and to tune the glossary / post-correction. Read the last section ("Training vs evaluating")
before promising anyone anything.

> **The Marathi text in this file is a first draft and needs review by a native Marathi speaker** (spelling, naturalness,
> register) before recording starts. Dialect speakers may change words to how they really speak; see the rules below.

---

## 1. Recording instructions

**Equipment.** A normal smartphone is fine. Use the built-in voice recorder app. No headset needed.

**Format.** Best: WAV, 16 kHz, mono. Also acceptable: m4a or webm (we convert with ffmpeg). Do not apply filters,
noise removal, or "enhance voice" effects.

**Length.** One sentence per file, **3 to 25 seconds**. The speech-to-text API limit is 30 seconds, so never go over 25.
If you make a mistake, stop and record the same sentence again; keep only the good take. If you stumble but carry on, that is
fine, but then the reference text must contain what was actually said.

**Room and distance.**
- Quiet room, door and windows closed, fan/TV/cooler off. A small room with curtains or a sofa sounds better than an empty hall.
- Hold the phone 15 to 25 cm (a hand span) from your mouth, microphone at chin height, slightly to the side so breath does not pop.
- Do not move the phone while speaking. Do not cover the microphone with your fingers.

**Pace and style.**
- Speak the way you normally speak at home, at a natural, steady pace. Not slow, not like a news reader.
- Leave about one second of silence before and after the sentence.
- Say the sentence in **your own dialect**. If a word in the script is not what you would say, say your word.
  Tell the coordinator, who will write the true transcript in the `reference` column (a "reference" is always what was said).
- For sentences 35 to 40 (free speech) there is no script: answer in your own words for 10 to 25 seconds.

**Numbers: say them in words, never read digits as digits.** The script already writes numbers as words
(for example "पस्तीस", "पंधराशे"). Say them as people really say them in your area. For long digit strings (the fake Aadhaar,
phone and OTP numbers), say each digit one by one, in a natural rhythm, grouped as written.

**Privacy rules.**
- Do **not** say your real Aadhaar, phone, bank, or OTP numbers. Use only the **fake numbers printed in the script**.
- Names and addresses in the script are fictional. Read them as printed.
- In free speech, do not give your own full name, phone number, or house address.

---

## 2. Naming convention

`P01_varhadi_s07.wav` = speaker **P01**, dialect **varhadi**, sentence **s07**.

- Speaker id: `P` + two digits (`P01`, `P02`, ...). Keep a private paper list (name <-> id) only if needed for follow-up; do not put names in files or the manifest.
- Dialect codes (lowercase): `standard` (Pune/Mumbai), `varhadi`, `marathwada`, `konkan` (Konkan/Malvani), `ahirani` (Khandesh/Ahirani), or `other`.
- Sentence: `s01` to `s40`. If you retake, keep only the best take under the same name.
- Put all files for the project in one folder, e.g. `clips/`.

---

## 3. Script: 40 numbered sentences

### A. Scheme and service questions (s01 to s12)

| No. | Sentence |
|---|---|
| s01 | लाडकी बहीण योजनेसाठी अर्ज कसा करायचा? |
| s02 | या योजनेसाठी कोणती कागदपत्रे लागतात? |
| s03 | अर्ज करण्याची शेवटची तारीख कधी आहे? |
| s04 | माझ्या खात्यात पैसे कधी जमा होतील? |
| s05 | ई-केवायसी कशी करायची ते सांगा. |
| s06 | उत्पन्नाचा दाखला कुठून मिळतो? |
| s07 | अंगणवाडी सेविकेला कुठे भेटायचे? |
| s08 | माझा अर्ज मंजूर झाला की नाही हे कसे पाहायचे? |
| s09 | बँक खाते आधारशी जोडलेले नसेल तर काय करायचे? |
| s10 | रहिवासी दाखला नसेल तर दुसरा कोणता पुरावा चालतो? |
| s11 | अर्ज नाकारला गेला तर पुन्हा अर्ज करता येतो का? |
| s12 | संजय गांधी निराधार अनुदान योजनेचा लाभ कोणाला मिळतो? |

### B. Numbers, ages, amounts, dates, digit strings (s13 to s22)

All numbers below are fake or generic. Say numbers in words; for digit strings say one digit at a time.

| No. | Sentence |
|---|---|
| s13 | माझे वय पस्तीस वर्षे आहे. |
| s14 | आमच्या कुटुंबाचे वार्षिक उत्पन्न दोन लाख रुपये आहे. |
| s15 | मला दर महिन्याला पंधराशे रुपये मिळतात. |
| s16 | माझ्या आधार क्रमांकाचे पहिले चार अंक एक, दोन, तीन, चार आहेत. |
| s17 | माझा आधार क्रमांक एक दोन तीन चार, पाच सहा सात आठ, नऊ शून्य एक दोन असा आहे. (खोटा क्रमांक) |
| s18 | माझ्या मुलीचे वय सतरा वर्षे आणि मुलाचे वय बारा वर्षे आहे. |
| s19 | अर्ज पंधरा ऑक्टोबरपर्यंत भरायचा आहे. |
| s20 | माझा मोबाईल नंबर नऊ आठ सात सहा, पाच चार तीन दोन, एक शून्य असा आहे. (खोटा क्रमांक) |
| s21 | गेल्या महिन्यात माझ्या खात्यात तीन हजार रुपये जमा झाले. |
| s22 | माझा ओटीपी चार, शून्य, नऊ, एक, सात, दोन असा आहे. (खोटा क्रमांक) |

### C. Names and addresses (s23 to s28) — all fictional

| No. | Sentence |
|---|---|
| s23 | माझे नाव सुनीता रामराव पाटील आहे. |
| s24 | माझ्या पतीचे नाव गजानन शंकर देशमुख आहे. |
| s25 | मी वर्धा जिल्ह्यातील सेलू तालुक्यात राहते. |
| s26 | माझा पत्ता मु. पो. कोरेगाव, तालुका पैठण, जिल्हा छत्रपती संभाजीनगर असा आहे. |
| s27 | आमचे गाव रत्नागिरी जिल्ह्यातील देवरुख आहे. |
| s28 | मी जळगाव जिल्ह्यातील चोपडा येथे राहतो. |

### D. Yes/no and command phrases (s29 to s34)

| No. | Sentence |
|---|---|
| s29 | हो. |
| s30 | नाही. |
| s31 | पुन्हा सांगा. |
| s32 | थोडे हळू बोला. |
| s33 | हो, बरोबर आहे. |
| s34 | नाही, हे चुकीचे आहे. |

### E. Free speech (s35 to s40): answer in your own dialect, 10 to 25 seconds

Expected reference is **left blank on purpose**: a human must listen and type exactly what was said.

| No. | Prompt | Expected reference |
|---|---|---|
| s35 | तुमच्या गावात अर्ज कसा भरतात ते सांगा. | (blank, human transcript) |
| s36 | तुम्ही आज सकाळी काय केले ते सांगा. | (blank, human transcript) |
| s37 | तुमच्या गावात सरकारी कार्यालय कुठे आहे आणि तिथे कसे जातात ते सांगा. | (blank, human transcript) |
| s38 | तुम्हाला कोणती सरकारी योजना माहीत आहे आणि ती कशी मिळते ते सांगा. | (blank, human transcript) |
| s39 | बँकेत पैसे काढायला गेल्यावर काय करावे लागते ते सांगा. | (blank, human transcript) |
| s40 | तुमच्या घरात सण कसा साजरा करतात ते सांगा. | (blank, human transcript) |

Suggested plan: one speaker records all 40 sentences (about 15 minutes). Aim for 5 or more speakers per dialect and
a mix of ages and genders.

---

## 4. Manifest (CSV)

Template: `docs/manifest_template.csv`. Save as UTF-8. One row per clip.

| Column | Meaning |
|---|---|
| `audio_path` | path to the clip, relative to the CSV file (used by `tools/eval_wer.py`) |
| `reference` | exactly what was said. For read sentences s01 to s34 copy the script text, **unless the speaker said different words, then type what was said**. For s35 to s40 a human types it. Leave a clip out of evaluation if the reference is still empty |
| `dialect` | `standard`, `varhadi`, `marathwada`, `konkan`, `ahirani`, `other` (used by `tools/eval_wer.py` for grouping) |
| `speaker_id` | `P01`... (no real names) |
| `age_band` | `18-25`, `26-35`, `36-50`, `51-65`, `65+` |
| `gender_optional` | `F`, `M`, `other`, or empty |
| `device` | phone model, e.g. `Redmi Note 11` |
| `noise_level` | `quiet`, `some` (fan/street in the background), `noisy` |
| `consent_yes` | `yes` only after the consent below was given. **Rows without `yes` must not be used.** |

Run an evaluation (needs a Sarvam key, `MOCK_MODE=0`): `python -m tools.eval_wer docs/my_manifest.csv > results.md`.
`eval_wer` reads the first four columns; the extra columns are ignored, so you can still filter and analyse them yourself.
Report file and word counts next to every WER number; with small samples the numbers are noisy.

---

## 5. Consent script (read aloud and record the "yes", or have it signed)

### Marathi (needs native-speaker review)

> नमस्कार. मी सेवा सखी या प्रकल्पासाठी मराठी बोलणे ओळखण्याची अचूकता तपासत आहे.
> तुमचा आवाज फक्त हे तंत्रज्ञान किती बरोबर मराठी समजते हे तपासण्यासाठी वापरला जाईल.
> तुमचे नाव साठवले जाणार नाही; तुम्हाला फक्त एक क्रमांक (उदा. P01) दिला जाईल.
> तुमचा आवाज इतर कोणालाही विकला किंवा जाहिरातीसाठी वापरला जाणार नाही.
> तुम्ही केव्हाही सांगून तुमची रेकॉर्डिंग काढून टाकायला सांगू शकता, त्यासाठी कारण द्यावे लागणार नाही.
> कृपया तुमचा खरा आधार क्रमांक, फोन नंबर, बँक तपशील किंवा ओटीपी सांगू नका; फक्त स्क्रिप्टमधील खोटे क्रमांक वापरा.
> जर तुमचे वय अठरा वर्षांपेक्षा कमी असेल, तर पालकांची परवानगी आणि उपस्थिती आवश्यक आहे.
> या सर्व गोष्टी तुम्हाला मान्य आहेत का? कृपया "हो" म्हणा.

### English

> Hello. I am testing how accurately speech recognition understands Marathi for the Seva Sakhi project.
> Your voice will be used only to test how accurately the technology understands Marathi.
> Your name will not be stored; you will only be given a code (for example P01).
> Your voice will not be sold or used in advertising.
> You can ask at any time for your recordings to be deleted, without giving a reason.
> Please do not say your real Aadhaar number, phone number, bank details or OTP; use only the fake numbers in the script.
> If you are under 18, a parent or guardian must give permission and be present.
> Do you agree to all of this? Please say "yes".

Handling rules for the coordinator:
- Record the spoken "हो / yes" as `P01_consent.wav` (or keep a signed paper), and set `consent_yes=yes` only afterward.
- Store clips in a private folder (not a public repository, not a shared link). Keep the speaker-name list, if any, separate.
- If someone withdraws, delete their clips and rows. Consider a written statement if the data will ever be shared or used for training: this consent covers **evaluation only**. A later use for training needs a new, explicit consent.
- Do not collect clips from anyone who has not heard the consent text.

---

## 6. Training vs evaluating: what we can and cannot do (honest version)

**What this kit gives us (evaluation).**
- Measure word and character error rate per dialect with a few hundred clips (roughly 100 to 300 clips is enough to see big gaps between dialects, not to claim small differences).
- Find which scheme words the ASR gets wrong and add them to `data/glossary_mr.txt` (the post-correction in `app/postprocess.py`). This is the cheapest real improvement.
- Choose between providers (Bhashini vs Sarvam) on our own use case.

**What we cannot do with this data.**
- **We do not train a TTS voice.** The spoken replies come from pretrained voices offered by Bhashini or Sarvam. We only choose among them. Cloning anybody's voice would need separate, explicit consent and is out of scope.
- **We cannot fine-tune an ASR model with 100 to 300 clips.** Useful ASR fine-tuning needs tens of hours of transcribed audio. A few hundred short clips (well under one hour) is far too little, and it would overfit to the few speakers.
- The consent above covers evaluation only, not training.

**Realistic path if we want a better Marathi ASR later.**
1. Start from an open multilingual model (for example a Whisper or IndicConformer-class model) and use LoRA / adapter fine-tuning, which needs far less data and compute than full training.
2. Train on public Marathi data first (for example Kathbath and IndicVoices, check each licence), then add consented dialect data collected with this kit and expand it (many more speakers per dialect; target tens of hours in total).
3. Keep a held-out test set of speakers who are never used for training, and compare WER per dialect before and after.
4. Keep the glossary post-correction on top: it still helps with scheme-specific terms even after fine-tuning.

None of this is needed for the hackathon prototype; the evaluation and glossary work already supports an honest claim such as
"measured WER by dialect on N clips and corrected scheme terms", and nothing stronger.
