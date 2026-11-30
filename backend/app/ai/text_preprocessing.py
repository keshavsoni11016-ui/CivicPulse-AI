"""Text preprocessing utilities for municipal grievance descriptions."""

from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "for",
    "from", "has", "have", "in", "is", "it", "its", "of", "on", "or", "that",
    "the", "their", "there", "these", "this", "to", "was", "were", "will", "with",
    "near", "beside", "outside", "along", "across", "since", "even", "after",
    "before", "during", "around", "about", "into", "onto", "due", "per",
}

ABBREVIATIONS = {
    r"\brd\b": "road",
    r"\bst\b": "street",
    r"\bopp\b": "opposite",
    r"\bdept\b": "department",
    r"\battn\b": "attention",
    r"\bblk\b": "block",
    r"\bph\b": "phase",
    r"\bjct\b": "junction",
    r"\bhwy\b": "highway",
    r"\bwaterlog\b": "waterlogging",
    r"\bwater-log\b": "waterlogging",
}


def preprocess_text(text: str | None) -> str:
    """Normalize complaint text while retaining domain-specific civic infrastructure terms."""
    if not text:
        return ""
    cleaned = text.lower().strip()
    for pattern, repl in ABBREVIATIONS.items():
        cleaned = re.sub(pattern, repl, cleaned)
    cleaned = re.sub(r"[^a-z0-9\s-]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    tokens = [tok for tok in cleaned.split(" ") if tok and tok not in STOPWORDS and len(tok) > 1]
    return " ".join(tokens)
