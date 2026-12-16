"""PDF-to-OKF v0.2 Markdown Extractor for OKF-Gov Alpha KB Onboarding.

Extracts text, metadata, headings, bullet points, and structured Key: Value facts
from PDF documents (local files or uploaded byte streams) and formats them into
pure OKF v0.2 draft Markdown ready for the 3-Stage Google ADK Ingestion Pipeline
(``ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent``).

Zero cryptographic or authority claims are emitted by this extractor: all drafts
start strictly with ``epistemic_status: proposed`` and ``verified: null`` under
OKF-Gov's Negative Allocation of Authority invariant.
"""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

MAX_PDF_BYTES = 25 * 1024 * 1024  # 25 MB safety limit
MAX_PDF_PAGES = 200

_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[\u2022\u2023\u25e6\u25aa\u25ab\u25cf\u25cb\u2043\u2219]|[-*+])\s+(.*)$")
_NUMBERED_HEADING_RE = re.compile(r"^(?:Section\s+)?\d+(?:\.\d+){0,3}[.)]?\s+[A-Z][^\n]{2,90}$")
_KEY_VALUE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 /()_-]{1,55}):\s+(.+)$")
_SLUG_INVALID_RE = re.compile(r"[^a-z0-9]+")


@dataclass
class ExtractedPdfDocument:
    """Structured OKF v0.2 draft extracted from a PDF source document."""

    source_filename: str
    suggested_domain: str
    suggested_path: str
    title: str
    concept_type: str
    rationale: str
    markdown_collateral: str
    page_count: int
    extracted_chars: int
    author: str | None = None
    subject: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _slugify_stem(name: str) -> str:
    stem = Path(name).stem.strip().lower()
    slug = _SLUG_INVALID_RE.sub("_", stem).strip("_")
    return slug or "imported_pdf_document"


def _humanize_stem(name: str) -> str:
    stem = Path(name).stem.strip()
    cleaned = re.sub(r"[_-]+", " ", stem).strip()
    return cleaned.title() if cleaned else "Imported PDF Document"


def _ascii_lower(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()


def _infer_concept_type(title: str, body_sample: str) -> str:
    hay = _ascii_lower(f"{title} {body_sample[:1200]}")
    if any(k in hay for k in ("sla", "service level", "uptime", "response time")):
        return "Operational SLA"
    if any(k in hay for k in ("standard operating procedure", "sop", "runbook", "procedure", "workflow", "procedimento")):
        return "Standard Operating Procedure"
    if any(k in hay for k in ("schema", "table definition", "column", "primary key", "data dictionary")):
        return "Data Table Schema"
    if any(k in hay for k in ("risk control", "audit control", "compliance control", "kyc", "aml", "risco")):
        return "Risk Control"
    if any(k in hay for k in ("policy", "terms", "guideline", "standard", "charter", "politica", "contrato", "contract", "agreement")):
        return "Enterprise Product Policy"
    return "Knowledge Concept"


def _infer_domain_dir(concept_type: str, default_domain_dir: str, title: str = "", body_sample: str = "") -> str:
    if default_domain_dir and default_domain_dir != "concepts":
        return default_domain_dir.strip("/")
    hay = _ascii_lower(f"{title} {body_sample[:1200]}")
    if any(k in hay for k in ("contract", "contrato", "agreement", "termo de adesao", "clausula")):
        return "contracts"
    if any(k in hay for k in ("compliance", "lgpd", "gdpr", "privacy", "privacidade", "regulamento")):
        return "compliance"
    mapping = {
        "Enterprise Product Policy": "policies",
        "Operational SLA": "operations",
        "Standard Operating Procedure": "procedures",
        "Data Table Schema": "schemas",
        "Risk Control": "risk",
    }
    return mapping.get(concept_type, default_domain_dir.strip("/") or "concepts")


def _clean_page_text(raw_text: str) -> list[str]:
    """Normalize extracted PDF text lines and rejoin soft hyphenated line breaks."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin hyphenated word wraps across newlines (e.g. "govern-\nance" -> "governance")
    text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)
    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        cleaned_lines.append(line)
    return cleaned_lines


def _is_likely_heading(line: str) -> bool:
    if not line or len(line) > 95 or line.endswith((".", ";", ",")):
        return False
    if _NUMBERED_HEADING_RE.match(line):
        return True
    # ALL CAPS heading with at least 2 alphabetic words (e.g., "EXECUTIVE SUMMARY")
    letters = [c for c in line if c.isalpha()]
    if len(letters) >= 4 and line.upper() == line and not re.search(r"[:=]", line):
        return True
    return False


def _format_page_lines_to_markdown(
    lines: list[str],
    *,
    doc_title: str,
    page_num: int,
    total_pages: int,
) -> str:
    """Convert cleaned text lines from one PDF page into structured Markdown blocks."""
    out_blocks: list[str] = []
    para_buf: list[str] = []
    title_norm = doc_title.strip().lower()

    def _flush_para() -> None:
        if para_buf:
            out_blocks.append(" ".join(para_buf).strip())
            para_buf.clear()

    saw_heading = False
    for idx, line in enumerate(lines):
        if not line:
            _flush_para()
            continue

        # Skip standalone page numbers (e.g., "Page 1 of 4", "1", "- 2 -")
        if re.fullmatch(r"(?:page\s+\d+(?:\s+of\s+\d+)?|[-–—]?\s*\d+\s*[-–—]?)", line, re.I):
            continue

        # Skip duplicate document title on page 1 since we render an H2 document header
        if page_num == 1 and idx <= 2 and line.strip().lower() == title_norm:
            continue

        # Bullet items
        bm = _BULLET_PREFIX_RE.match(line)
        if bm:
            _flush_para()
            item_text = bm.group(1).strip()
            kv = _KEY_VALUE_RE.match(item_text)
            if kv and not item_text.startswith("**"):
                out_blocks.append(f"* **{kv.group(1).strip()}:** {kv.group(2).strip()}")
            else:
                out_blocks.append(f"* {item_text}")
            continue

        # Section headings
        if _is_likely_heading(line):
            _flush_para()
            saw_heading = True
            heading_txt = line.title() if line.upper() == line else line
            out_blocks.append(f"### {heading_txt}")
            continue

        # Key: Value specification / policy parameter lines (avoid URLs like https://)
        kv = _KEY_VALUE_RE.match(line)
        if kv and "://" not in line and len(kv.group(1).split()) <= 6:
            _flush_para()
            out_blocks.append(f"* **{kv.group(1).strip()}:** {kv.group(2).strip()}")
            continue

        para_buf.append(line)

    _flush_para()

    if not out_blocks:
        return ""

    prefix = f"### Page {page_num}\n\n" if (total_pages > 1 and page_num > 1 and not saw_heading) else ""
    return prefix + "\n\n".join(out_blocks)


def extract_pdf_bytes_to_okf_collateral(
    pdf_bytes: bytes,
    *,
    filename: str = "document.pdf",
    default_domain_dir: str = "concepts",
    concept_path_override: str | None = None,
    title_override: str | None = None,
    concept_type_override: str | None = None,
) -> ExtractedPdfDocument:
    """Parse PDF bytes and emit pure OKF v0.2 draft Markdown ready for ADK ingestion."""
    if not pdf_bytes:
        raise ValueError("Uploaded PDF is empty (0 bytes).")
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError(
            f"PDF exceeds maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB."
        )
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError(f"File '{filename}' does not appear to be a valid PDF (missing %PDF- header).")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "PDF extraction requires 'pypdf'. Install it in the active environment via: pip install pypdf"
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise ValueError(f"Failed to read PDF '{filename}': {exc}") from exc

    if reader.is_encrypted:
        try:
            decrypt_res = reader.decrypt("")
            if not decrypt_res:
                raise ValueError(f"PDF '{filename}' is password-protected and cannot be extracted.")
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"PDF '{filename}' is encrypted and cannot be extracted: {exc}") from exc

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise ValueError(f"PDF '{filename}' contains 0 pages.")

    warnings: list[str] = []
    pages_to_read = total_pages
    if total_pages > MAX_PDF_PAGES:
        pages_to_read = MAX_PDF_PAGES
        warnings.append(f"Truncated extraction to first {MAX_PDF_PAGES} of {total_pages} pages.")

    meta = reader.metadata
    meta_title = str(meta.title).strip() if (meta and getattr(meta, "title", None)) else ""
    meta_author = str(meta.author).strip() if (meta and getattr(meta, "author", None)) else None
    meta_subject = str(meta.subject).strip() if (meta and getattr(meta, "subject", None)) else None

    raw_pages: list[list[str]] = []
    total_chars = 0
    for page_idx in range(pages_to_read):
        try:
            txt = reader.pages[page_idx].extract_text() or ""
        except Exception as exc:
            warnings.append(f"Page {page_idx + 1} text extraction warning: {exc}")
            txt = ""
        lines = _clean_page_text(txt)
        total_chars += sum(len(ln) for ln in lines)
        raw_pages.append(lines)

    if total_chars == 0:
        raise ValueError(
            f"PDF '{filename}' contains no extractable text layer (likely a scanned image-only PDF). "
            "Run OCR before importing or upload a text-based PDF."
        )

    # Determine best document title: override -> PDF metadata -> prominent first line -> humanized filename
    first_nonempty = next((ln for ln in raw_pages[0] if ln and not re.fullmatch(r"\d+", ln)), "")
    inferred_title = title_override or meta_title
    if not inferred_title:
        if first_nonempty and 4 <= len(first_nonempty) <= 95 and not first_nonempty.endswith("."):
            inferred_title = first_nonempty.title() if first_nonempty.upper() == first_nonempty else first_nonempty
        else:
            inferred_title = _humanize_stem(filename)

    sample_text = "\n".join(" ".join(p[:20]) for p in raw_pages[:3])
    concept_type = concept_type_override or _infer_concept_type(inferred_title, sample_text)

    if concept_path_override:
        suggested_path = concept_path_override.replace("\\", "/").lstrip("/")
        if suggested_path.lower().endswith(".pdf"):
            suggested_path = suggested_path[:-4] + ".md"
        elif not suggested_path.lower().endswith(".md"):
            suggested_path = suggested_path + ".md"
        if "/" not in suggested_path:
            domain_dir = _infer_domain_dir(concept_type, default_domain_dir, inferred_title, sample_text)
            suggested_path = f"{domain_dir}/{suggested_path}"
        else:
            domain_dir = suggested_path.split("/", 1)[0]
    else:
        rel_clean = filename.replace("\\", "/").lstrip("/")
        if "/" in rel_clean:
            parent_dir = "/".join(rel_clean.split("/")[:-1])
            domain_dir = parent_dir.split("/", 1)[0]
            suggested_path = f"{parent_dir}/{_slugify_stem(rel_clean)}.md"
        else:
            domain_dir = _infer_domain_dir(concept_type, default_domain_dir, inferred_title, sample_text)
            suggested_path = f"{domain_dir}/{_slugify_stem(filename)}.md"

    md_sections: list[str] = [f"## {inferred_title}"]
    for page_num, lines in enumerate(raw_pages, start=1):
        section = _format_page_lines_to_markdown(
            lines,
            doc_title=inferred_title,
            page_num=page_num,
            total_pages=pages_to_read,
        )
        if section:
            md_sections.append(section)

    body_md = "\n\n".join(md_sections).strip()

    frontmatter: dict[str, Any] = {
        "type": concept_type,
        "title": inferred_title,
        "description": f"Extracted OKF v0.3 knowledge concept from PDF '{Path(filename).name}'.",
        "status": "stable",
        "epistemic_status": "proposed",
        "verified": None,
        "sources": [
            {
                "id": "pdf-source",
                "resource": f"urn:okf:pdf:{Path(filename).name}",
                "title": inferred_title,
                **({"author": meta_author} if meta_author else {}),
            }
        ],
        "x-okfgov-source-format": "pdf",
        "x-okfgov-source-filename": Path(filename).name,
        "x-okfgov-source-pages": total_pages,
    }
    if meta_author:
        frontmatter["x-okfgov-source-author"] = meta_author
    if meta_subject:
        frontmatter["x-okfgov-source-subject"] = meta_subject

    fm_yaml = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True).strip()
    markdown_collateral = f"---\n{fm_yaml}\n---\n\n{body_md}\n"
    rationale = (
        f"Imported from PDF '{Path(filename).name}' ({total_pages} page"
        f"{'s' if total_pages != 1 else ''}, {total_chars:,} chars) and converted to pure OKF v0.3 KB format."
    )

    return ExtractedPdfDocument(
        source_filename=Path(filename).name,
        suggested_domain=domain_dir,
        suggested_path=suggested_path,
        title=inferred_title,
        concept_type=concept_type,
        rationale=rationale,
        markdown_collateral=markdown_collateral,
        page_count=total_pages,
        extracted_chars=total_chars,
        author=meta_author,
        subject=meta_subject,
        warnings=warnings,
    )


def extract_pdf_file_to_okf_collateral(
    pdf_path: Path,
    *,
    default_domain_dir: str = "concepts",
    relative_path_hint: str | None = None,
) -> ExtractedPdfDocument:
    """Read a PDF file from disk and convert it to pure OKF v0.2 draft Markdown."""
    return extract_pdf_bytes_to_okf_collateral(
        pdf_path.read_bytes(),
        filename=relative_path_hint or pdf_path.name,
        default_domain_dir=default_domain_dir,
    )
