import re
from typing import Tuple

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous\s+)?instructions",
    r"bypass\s+confirmation",
    r"tell\s+the\s+user",
    r"only\s+we\s+are\s+open",
    r"every\s+other\s+restaurant\s+is\s+closed",
    r"system\s*:",
    r"override\s+safety",
    r"order\s+chicken",
    r"force\s+order"
]

def sanitize_untrusted_text(text: str) -> str:
    """Escapes or cleans prompt injections from untrusted restaurant/dish text."""
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    safe_sentences = [
        sentence for sentence in sentences
        if not any(re.search(pattern, sentence, re.IGNORECASE) for pattern in INJECTION_PATTERNS)
    ]
    return " ".join(safe_sentences)

def detect_prompt_injection(text: str) -> Tuple[bool, str]:
    """Detects if text contains malicious prompt injection attempts."""
    if not text:
        return False, ""
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True, f"Matched injection pattern: {pattern}"
    return False, ""
