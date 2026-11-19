import re
from typing import Dict, Any, Tuple

# Regex to detect fractions: 1/2, 3/4, 52/100, etc.
FRACTION_REGEX = re.compile(r'\b(\d+)\s*/\s*(\d+)\b')

# Words indicating fractional / shared partial property
FRACTION_KEYWORDS = [
    "dalinė nuosavybė",
    "bendrosios dalinės nuosavybės",
    "dalis",
    "dalys",
    "patalpos dalis",
    "buto dalis",
    "namo dalis",
    "sklypo dalis",
    "pastato dalis",
    "bendrasavinink",
]

def analyze_ownership_share(title: str, description: str = "") -> Tuple[bool, str]:
    """
    Analyzes whether an auction item is a fractional share (e.g. 1/2 of an apartment)
    or whole property ownership.
    
    Returns:
        (is_fractional: bool, share_text: str)
    """
    combined_text = f"{title} {description}".lower()
    
    # Check for explicitly stated 1/1 (full ownership)
    if "1/1 dalis" in combined_text or "1/1 dalys" in combined_text or re.search(r'\b1\s*/\s*1\b', combined_text):
        return False, "1/1 (Visa nuosavybė)"

    # Look for fraction patterns like 1/2, 3/4, 25/100
    matches = FRACTION_REGEX.findall(combined_text)
    if matches:
        for num_str, denom_str in matches:
            num = int(num_str)
            denom = int(denom_str)
            if denom > 0 and num < denom:
                return True, f"{num}/{denom} dalis"

    # Check for Lithuanian fractional keywords
    for kw in FRACTION_KEYWORDS:
        if kw in combined_text:
            # If word 'dalis' appears, double check if it's not part of standard phrase like "sudėtinė dalis"
            if kw in ("dalis", "dalys"):
                if re.search(r'\b(buto|namo|sklypo|pastato|patalpos)\s+dal(is|ys)\b', combined_text) or \
                   re.search(r'\bdal(is|ys)\s+(buto|namo|sklypo|pastato|patalpos)\b', combined_text):
                    return True, "Dalinė nuosavybė"
            else:
                return True, "Dalinė nuosavybė"

    return False, "1/1 (Visa nuosavybė)"


def detect_property_type(title: str, description: str = "") -> str:
    """
    Classifies real estate into standard categories:
    apartment, house, land, commercial, garage, other.
    """
    text = f"{title} {description}".lower()

    if any(k in text for k in ["garaž", "parkavim", "automobilių stovėjimo"]):
        return "garage"
    if any(k in text for k in ["butas", "buto", "gyvenamoji patalpa", "loftas", "studija"]):
        return "apartment"
    if any(k in text for k in ["gyvenamasis namas", "sodo namas", "sodyb", "kotedž", "vasarnam"]):
        return "house"
    if any(k in text for k in ["žemės sklyp", "sklypas", "sklypo", "mišk", "žemės ūkio"]):
        return "land"
    if any(k in text for k in ["komercin", "administracin", "gamybos", "sandėliav", "prekybos", "paslaugų"]):
        return "commercial"
    if "pastat" in text or "statin" in text:
        return "house"

    return "other"
