"""Clause-aware chunking for insurance policy documents."""

from dataclasses import dataclass
import re

from agentinsure_core.rag.text_cleaner import clean_text


@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    document_id: int
    insurer: str
    product_name: str
    insurance_type: str
    section_title: str
    clause_number: str | None
    page_number: int
    chunk_text: str
    source_filename: str


HEADING_PATTERN = re.compile(
    r"(?m)^(?P<clause>\d+(?:\.\d+)*)\.?\s+(?P<title>[A-Za-z][A-Za-z &()/,\-]{2,80}?)(?:\n|$)"
)


def detect_clauses(text: str) -> list[tuple[str | None, str, str]]:
    """Split text into clause sections without discarding clause references."""
    matches = list(HEADING_PATTERN.finditer(text))
    if not matches:
        return [(None, "Policy Terms", text.strip())]

    clauses: list[tuple[str | None, str, str]] = []
    cursor = 0
    for match_index, match in enumerate(matches):
        if match.start() > cursor:
            preamble = text[cursor:match.start()].strip()
            if preamble:
                clauses.append((None, "Policy Terms", preamble))
        clause_number = match.group("clause")
        section_title = match.group("title").strip()
        end = matches[match_index + 1].start() if match_index + 1 < len(matches) else len(text)
        body = text[match.end():end].strip()
        clauses.append((clause_number, section_title, body))
        cursor = end
    return clauses


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    document_id: int,
    insurer: str,
    product_name: str,
    insurance_type: str,
    source_filename: str,
    chunk_size: int = 900,
    chunk_overlap: int = 120,
    max_chunk_length: int = 1600,
) -> list[PolicyChunk]:
    """Create page-preserving clause chunks with optional overlap."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: list[PolicyChunk] = []
    for page_number, page_text in pages:
        cleaned = clean_text(page_text)
        if not cleaned:
            continue
        clauses = detect_clauses(cleaned)
        for clause_number, section_title, clause_text in clauses:
            if not clause_text.strip():
                continue
            start = 0
            while start < len(clause_text):
                end = min(start + chunk_size, len(clause_text), start + max_chunk_length)
                if end < len(clause_text):
                    whitespace = clause_text.rfind(" ", start, end)
                    if whitespace > start:
                        end = whitespace
                piece = clause_text[start:end].strip()
                if piece:
                    chunks.append(
                        PolicyChunk(
                            chunk_id=f"{document_id}-{page_number}-{len(chunks)+1}",
                            document_id=document_id,
                            insurer=insurer,
                            product_name=product_name,
                            insurance_type=insurance_type,
                            section_title=section_title,
                            clause_number=clause_number,
                            page_number=page_number,
                            chunk_text=piece,
                            source_filename=source_filename,
                        )
                    )
                if end >= len(clause_text):
                    break
                start = max(start + chunk_size - chunk_overlap, end - chunk_overlap)
    return chunks
