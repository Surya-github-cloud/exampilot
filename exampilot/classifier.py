"""Offline question classification: MCQ, coding or general."""
import re

MCQ, CODING, GENERAL = "mcq", "coding", "general"
LABELS = {MCQ: "Multiple choice", CODING: "Coding", GENERAL: "General"}

# "A) x", "b. x", "(c) x", "1) x", "(2) x". Bare "1." is left out: problem statements use it.
_OPTION = re.compile(r"^\s*(?:\(([A-Ha-h1-8])\)|([A-Ha-h])[.):\]]|([1-8])\))\s*(\S.*)$")

_STRONG_CODING = [
    r"\b(write|implement|design|complete)\b[^.\n]{0,60}\b(function|program|method|class|algorithm|code|solution)\b",
    r"\b(input|output) format\b",
    r"\bconstraints?\s*:",
    r"\breturn the\b[^\n]{0,80}\b(array|list|string|number|index|indices|node|sum|count|length)\b",
    r"\bgiven an? (array|string|linked list|binary tree|integer|matrix|graph)\b",
]
_WEAK_CODING = [r"\bexample\s*\d*\s*:", r"\bsample (input|output)\b", r"<=|≤", r"\bleetcode\b",
                r"\bdef \w+\(", r"\btime complexity\b"]


def parse_options(text: str) -> list[tuple[str, str]]:
    """Return the longest run of consecutive options (A, B, C... or 1, 2, 3...)."""
    best: list[tuple[str, str]] = []
    run: list[tuple[str, str]] = []
    for line in text.splitlines():
        match = _OPTION.match(line)
        if not match:
            continue
        label = (match[1] or match[2] or match[3]).upper()
        if label in ("A", "1"):
            run = [(label, match[4].strip())]
        elif run and ord(label) == ord(run[-1][0]) + 1:
            run.append((label, match[4].strip()))
        else:
            continue
        if len(run) > len(best):
            best = list(run)
    return best if len(best) >= 2 else []


def classify(text: str) -> str:
    lowered = text.lower()
    strong = sum(bool(re.search(p, lowered)) for p in _STRONG_CODING)
    weak = sum(bool(re.search(p, lowered)) for p in _WEAK_CODING)
    if parse_options(text):
        return MCQ
    if re.search(r"\bwhich of the following\b|\btrue or false\b", lowered):
        return MCQ
    if strong >= 1 or weak >= 2:
        return CODING
    return GENERAL
