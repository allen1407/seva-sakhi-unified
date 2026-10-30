# Friends-and-family usability test kit (10-15 people)

Honest framing for the deck: "usability test with N friends and family", not a field pilot. Report only what you measured.

## Before each session (read aloud, get a yes)
- English: "We are testing a Marathi voice helper for a government scheme. Your voice is not saved. We only note whether
  the task worked and how long it took. You can stop any time."
- Marathi (SAMPLE, have a native speaker fix it): "आम्ही सरकारी योजनेसाठी मराठी आवाज-मदतनीस तपासत आहोत. तुमचा आवाज साठवला जात नाही.
  काम जमले का आणि किती वेळ लागला एवढेच नोंदवतो. तुम्ही कधीही थांबू शकता."
- Under-18s need a parent or guardian present and agreeing.

## Five tasks (use the sample knowledge base only if it is still SAMPLE; tell people the answers are not official)
1. Ask by voice or typing: "What is the income limit?"
2. Ask: "Which documents do I need?"
3. Have the app read back a 12-digit number and an amount; the tester says if it is right.
4. Fill the Rejection Shield form with a prepared case (e.g. Aadhaar/bank name spelled differently); can they say what to fix?
5. Ask something off-topic; does it correctly say "I don't know"?

## Record per person (one CSV row, no names)
participant (P01...), age band, gender (optional), first language/dialect, smartphone use (daily/rarely/never),
task 1-5 done unaided (Y/N), seconds per task, help needed (Y/N), errors heard, free comment.

## Score it
- Usability: have each person answer the 10 SUS questions (1-5). `python -m tools.sus sus.csv` (columns participant,q1..q10).
- Speech accuracy (needs Sarvam key, MOCK_MODE=0): record each person reading 5 prepared Marathi sentences (<30 s each) and make
  `manifest.csv` with audio_path, reference, dialect, speaker_id. `python -m tools.eval_wer manifest.csv` prints WER/CER per dialect.
  With so few speakers the numbers are indicative only; always print the file and word counts beside them.

## What to say on the slides
Real n, real task-completion count, real mean SUS, real WER with its sample size. If a task failed, say which and what you changed.
Never fill a number you did not measure; mark it "estimated" or "not yet tested".
