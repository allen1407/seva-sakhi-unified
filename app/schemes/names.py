"""Name normalisation + cross-script skeleton matching (moved from shield.py unchanged)."""
import re
import unicodedata


def norm_name(s) -> str:
    """Case/space/punctuation-insensitive normalisation (NFC; keeps Devanagari + Latin letters)."""
    s = unicodedata.normalize("NFC", str(s or "")).lower()
    s = re.sub(r"[^\wऀ-ॿ ]", " ", s)
    toks = sorted(t for t in s.split() if t)  # order-insensitive (Sharma Sunita == Sunita Sharma)
    return " ".join(toks)


_CONS = {"क": "k", "ख": "k", "ग": "g", "घ": "g", "च": "c", "छ": "c", "ज": "j", "झ": "j", "ट": "t", "ठ": "t",
         "ड": "d", "ढ": "d", "ण": "n", "त": "t", "थ": "t", "द": "d", "ध": "d", "न": "n", "प": "p", "फ": "p",
         "ब": "b", "भ": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v", "श": "s", "ष": "s",
         "स": "s", "ह": "h"}
_VOWELS = set("aeiouy")


def _skeleton_token(tok: str) -> str:
    """Rough consonant skeleton so 'सुनीता', 'Sunita' and 'Suneeta' compare equal across scripts.
    Vowels are dropped, so it is deliberately loose (Patil == Patel), which is why validate() only uses
    it when the two names are in different scripts; same-script names must match exactly."""
    out = []
    for ch in tok:
        if ch in _CONS:
            out.append(_CONS[ch])
        elif "ऀ" <= ch <= "ॿ":
            continue  # vowels, matras, anusvara, halant: dropped
        else:
            out.append(ch)
    s = "".join(out)
    for a, b in (("ph", "p"), ("f", "p"), ("sh", "s"), ("ch", "c"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks")):
        s = s.replace(a, b)
    s = "".join(c for c in s if c not in _VOWELS and c != "h")
    return re.sub(r"(.)\1+", r"\1", s)


def _is_deva(s) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in str(s or ""))


def name_skeleton(s) -> str:
    return " ".join(sorted(_skeleton_token(t) for t in norm_name(s).split()))
