# Marathi proofreading guide

All Marathi in this project was written by AI and **has not been reviewed by a native speaker**. Several users will be
older, rural women, so wording errors matter (a wrong word about money or documents can mislead someone).

## How to review

1. Regenerate the table any time: `python -m tools.extract_marathi` (writes `docs/marathi_strings.csv`).
2. Open `docs/marathi_strings.csv` in Excel or Google Sheets (UTF-8, Marathi shows correctly).
   Columns: `file`, `line`, `kind`, `string`, then **`reviewer_ok`** (put `yes`, or leave blank if you changed it) and **`suggestion`** (your corrected text).
3. Send the filled CSV back; every row has file and line, so each fix goes to the exact place.

What the `kind` column means:
- `string` / `json:...` / `html-text` / `html-attr` / `js-string` / `source-line`: text that a user may hear or read. Review fully.
- `string` in `app/nlu_mr.py`: mostly **keywords the app listens for** (what people might say). Check that real spoken forms and dialect variants are present; these are not shown to users.
- `source-line` in `data/sources/`: knowledge text used to answer questions. These are currently **sample, unofficial summaries**; they should be replaced by text from the official GR before real use (see `tools/ingest.py`).
- `docstring` / `comment`: developer notes, low priority.
- `data/glossary_mr.txt` rows list scheme terms and ASR misspellings: check that the first term is the correct official spelling and the aliases are real misspellings, not other valid words.

## Reviewer checklist

**Register and politeness**
- [ ] Uses respectful but simple address (आपण / तुम्ही, consistently). No curt commands where a polite request fits (e.g. "कृपया ...").
- [ ] Tone is warm and patient, like an anganwadi sevika or a helpful daughter, not like a government notice.
- [ ] Gender is correct where the speaker is a woman (मी करते / माझे), and neutral where we do not know.

**Simple words**
- [ ] Sentences short; one idea at a time, easy to follow when heard (voice output), no long chains with "की ... की ...".
- [ ] Everyday words preferred over heavy Sanskritised or bureaucratic words, unless the official term is needed (keep the official term and explain it once, e.g. "अधिवास प्रमाणपत्र (रहिवासी दाखला)").
- [ ] English words only where people really say them (ओटीपी, बँक, मोबाईल, फोटो).
- [ ] No Hindi forms slipped in (e.g. खाता vs खाते, बहन vs बहीण, कृपया OK, लेकिन vs पण, और vs आणि).

**Numerals**
- [ ] Choose one style: Devanagari digits (१५००) or Western digits (1500), and use it consistently in text. For voice output numbers should read naturally as words (पंधराशे रुपये).
- [ ] Amounts, ages, dates and percentages are correct and unambiguous (२.५ लाख, २१ ते ६५ वर्षे).
- [ ] Aadhaar-style or phone digit strings are shown in groups so they are easy to read.

**Spelling and variants**
- [ ] Standard spelling per current Marathi rules for common words (बहीण, लाडकी, पैसे, कागदपत्रे, अंगणवाडी, वयोमर्यादा, उत्पन्न, ई-केवायसी).
- [ ] Matras, anusvara and conjuncts correct (बँक vs बैंक, आधार, निर्णय, ज्ञ, श्र, द्य).
- [ ] Spelling variants that real users type or ASR produces are listed in `data/glossary_mr.txt` or in the `nlu_mr.py` keyword lists (बहिण / बहीण / बहिन, रहिवासी / रहिवाशी, ई-केवायसी / ई केवायसी / ekyc).
- [ ] Dialect forms that users may speak (Varhadi, Marathwada, Konkan/Malvani, Ahirani) are noted for the NLU keyword lists.

**Meaning and safety**
- [ ] Nothing promises approval or payment; it should say to confirm with the anganwadi sevika / official source.
- [ ] Refusal and "not known" messages are clear, kind, and tell the user what to do next.
- [ ] Questions asked in forms match what the official form asks (field names are the official ones).
