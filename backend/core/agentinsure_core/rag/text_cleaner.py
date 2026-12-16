"""Text cleaning for insurance policy content."""

import re
from collections import Counter


def clean_text(text: str) -> str:
    """Normalize whitespace without removing policy terminology or numbering."""
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip(" -\t") for line in text.splitlines()]
    lines = [re.sub(r"\s+", " ", line) for line in lines]
    lines = [line for line in lines if line]
    text = "\n".join(lines)
    text = re.sub(r"\b(\w+[.!?:])\n(?=[a-z])", r"\1 ", text)
    text = re.sub(r"(?<!\d)\n(?!\d)", " ", text)
    return re.sub(r" +", " ", text).strip()


def remove_repeated_headers(text_by_page: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Remove lines repeated on at least half of the pages as header/footer candidates."""
    if len(text_by_page) < 3:
        return text_by_page
    counts: Counter[str] = Counter()
    for _, text in text_by_page:
        lines = {line.strip() for line in text.splitlines() if len(line.strip()) > 3}
        counts.update(lines)
    repeated = {
        line for line, count in counts.items() if count >= max(2, len(text_by_page) // 2)
    }
    cleaned = []
    for page_number, text in text_by_page:
        lines = [
            line for line in text.splitlines()
            if line.strip() not in repeated
        ]
        cleaned.append((page_number, "\n".join(lines)))
    return cleaned
