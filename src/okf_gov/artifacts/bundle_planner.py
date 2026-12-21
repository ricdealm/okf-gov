"""Unified OKF v0.3 Bundle Planner: Metadata Cascade, Date Inference & Recursive Size-Bounded Topic Splitting.

Provides a single reusable engine shared across:
- Architecture Debugger Sandbox (``/architecture`` Tab 2 Analyze -> Review -> Build)
- FastAPI KB Onboarding endpoints (``/api/kb/import-batch``, ``/api/kb/upload-batch``)
- CLI (``okf-gov import-kbs --split-by-topics --dry-run-plan ...``)

Invariants preserved:
- 100% pure OKF v0.3 concept frontmatter (zero hashes, ledger pointers, or volatile telemetry)
- 100% lossless verbatim body preservation (never paraphrases, drops, or breaks fenced code / tables)
- Hard ceiling enforcement over ``max_concept_tokens`` (both deterministically and post-LLM)
- Explicit ``date_origin`` provenance for every inferred or overridden ``effective_from`` date
"""

from __future__ import annotations

import inspect
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
import yaml
from pydantic import BaseModel, Field, model_validator

from okf_gov.core.config import utc_now_iso
from okf_gov.core.ledger import FRONTMATTER_RE, parse_iso8601
from okf_gov.core.models import FORBIDDEN_CRYPTO_FRONTMATTER_KEYS
from okf_gov.core.security import safe_load_yaml_no_aliases, validate_safe_concept_path
from okf_gov.routing.selective_router import count_tokens

_DOMAIN_SLUG_RE = re.compile(r"[^a-z0-9_-]+")
_SLUG_INVALID_RE = re.compile(r"[^a-z0-9]+")
_MD_HEADING_RE = re.compile(r"^\s{0,3}(#{1,4})\s+(.+)$")

_ISO_FULL_RE = re.compile(
    r"(?<!\d)(20\d{2}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?(?!\d)"
)
_ISO_DATE_RE = re.compile(r"(?<!\d)(20\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?!\d)")
_ISO_MONTH_RE = re.compile(r"(?<!\d)(20\d{2})[-_](0[1-9]|1[0-2])(?!\d|[-_](?:0[1-9]|[12]\d|3[01])(?!\d))")
_QUARTER_RE_1 = re.compile(r"\bQ([1-4])[\s_-]*(20\d{2})\b", re.IGNORECASE)
_QUARTER_RE_2 = re.compile(r"\b(20\d{2})[\s_-]*Q([1-4])\b", re.IGNORECASE)
_BR_DATE_RE = re.compile(r"\b(0?[1-9]|[12]\d|3[01])/(0?[1-9]|1[0-2])/(20\d{2})\b")
_NUMERIC_DMY_MDY_RE = re.compile(
    r"(?<!\d)(0?[1-9]|[12]\d|3[01])([-_/])(0?[1-9]|[12]\d|3[01])\2(20\d{2})(?!\d)"
)


def infer_batch_date_order(texts: list[str]) -> Literal["dmy", "mdy"] | None:
    """Mathematically infer ``DMY`` vs ``MDY`` order across a batch of numeric dates (language-agnostic).

    - If any first field exceeds 12 while every second field stays in 1..12 -> ``"dmy"``.
    - If any second field exceeds 12 while every first field stays in 1..12 -> ``"mdy"``.
    - Otherwise returns ``None`` (ambiguous batch).
    """
    saw_first_gt12 = False
    saw_second_gt12 = False
    for raw in texts:
        if not raw:
            continue
        for m in _NUMERIC_DMY_MDY_RE.finditer(raw):
            a = int(m.group(1))
            b = int(m.group(3))
            if a > 12 and b <= 12:
                saw_first_gt12 = True
            elif b > 12 and a <= 12:
                saw_second_gt12 = True
    if saw_first_gt12 and not saw_second_gt12:
        return "dmy"
    if saw_second_gt12 and not saw_first_gt12:
        return "mdy"
    return None


def _parse_numeric_triplet(
    a: int, b: int, yr: int, *, date_order: Literal["auto", "dmy", "mdy"] = "auto", sep: str = "/"
) -> datetime | None:
    order: Literal["dmy", "mdy"] | None = None
    if date_order in ("dmy", "mdy"):
        order = date_order
    elif a > 12 and b <= 12:
        order = "dmy"
    elif b > 12 and a <= 12:
        order = "mdy"
    elif sep == "/" and a <= 31 and b <= 12:
        # Preserve backward-compatibility for standalone DD/MM/YYYY inputs
        order = "dmy"
    if order is None:
        return None
    day, month = (a, b) if order == "dmy" else (b, a)
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    try:
        return datetime(yr, month, day, tzinfo=timezone.utc)
    except ValueError:
        return None

_MONTH_NAMES: dict[str, int] = {
    # English
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
    # Portuguese (diacritics folded)
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}
_MONTH_ALT = "|".join(sorted(_MONTH_NAMES.keys(), key=len, reverse=True))
_MONTH_YEAR_RE = re.compile(
    rf"\b({_MONTH_ALT})\.?\s+(?:de\s+)?(20\d{{2}})\b", re.IGNORECASE
)
_DAY_MONTH_YEAR_RE = re.compile(
    rf"\b(0?[1-9]|[12]\d|3[01])\s+(?:de\s+)?({_MONTH_ALT})\.?\s+(?:de\s+)?(20\d{{2}})\b",
    re.IGNORECASE,
)

_GENERIC_SECTION_TITLES = {
    "overview", "summary", "resumo", "intro", "introduction", "introducao",
    "requirements", "requisitos", "pricing", "precos", "faq", "details",
    "detalhes", "notes", "notas", "changelog", "updates", "novidades",
    "highlights", "destaques", "security", "seguranca", "limits", "limites",
}

_THEME_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("security", ("security", "seguranca", "guardrail", "model armor", "encryption", "criptograf", "auth", "iam", "rbac", "token", "injection", "prompt injection", "zero trust", "sso", "oauth", "dlp")),
    ("compliance", ("compliance", "lgpd", "gdpr", "privacy", "privacidade", "audit", "auditoria", "regulamento", "regulatory", "iso 27001", "soc 2", "sox")),
    ("risk", ("risk", "risco", "underwriting", "exposure", "threshold", "stress test", "kyc", "aml", "fraud", "fraude")),
    ("contracts", ("contract", "contrato", "agreement", "clausula", "clause", "addendum", "aditivo", "terms of service", "termo de adesao")),
    ("policies", ("policy", "politica", "covenant", "guideline", "diretriz", "mandate", "governance", "governanca", "charter")),
    ("schemas", ("schema", "table definition", "data dictionary", "json schema", "sql", "ddl", "column", "primary key", "endpoint", "openapi")),
    ("operations", ("sla", "uptime", "runbook", "incident", "incidente", "latency", "latencia", "response time", "monitoring", "observability", "deploy")),
    ("procedures", ("sop", "procedure", "procedimento", "playbook", "step by step", "passo a passo", "onboarding", "checklist", "workflow")),
    ("agents", ("agent", "agente", "adk", "mcp", "multi agent", "tool use", "orchestration", "orquestracao", "agent platform", "a2a", "reasoning engine")),
    ("models", ("gemini", "claude", "llm", "embedding", "model", "modelo", "fine tuning", "inference", "context window", "multimodal", "flash", "pro", "veo", "imagen")),
    ("enterprise_app", ("enterprise app", "workspace", "notebooklm", "chat", "assistant", "copilot", "ui", "a2ui", "dashboard", "portal", "search app")),
    ("releases", ("release note", "novidades", "changelog", "roadmap", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")),
]


def _fold_ascii(text: str) -> str:
    if not text:
        return ""
    cleaned_chars: list[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat[0] in ("L", "N") or ch in (" ", "-", "/"):
            cleaned_chars.append(ch)
        else:
            cleaned_chars.append(" ")
    normalized = unicodedata.normalize("NFKD", "".join(cleaned_chars))
    ascii_ish = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"\s+", " ", ascii_ish).strip(" -/")


def _normalize_domain(raw_domain: str | None) -> str:
    cleaned = (raw_domain or "").replace("\\", "/").strip().strip("/").lower()
    if not cleaned or cleaned == "auto":
        return ""
    parts = [
        _DOMAIN_SLUG_RE.sub("_", p).strip("_")
        for p in cleaned.split("/")
        if p and p not in (".", "..")
    ]
    return "/".join(p for p in parts if p)


def _slugify(text: str, max_len: int = 56) -> str:
    ascii_txt = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii").lower()
    slug = _SLUG_INVALID_RE.sub("_", ascii_txt).strip("_")
    return (slug[:max_len].rstrip("_")) or "concept"


def _infer_theme(title: str, body: str, fallback: str = "concepts") -> str:
    hay = _fold_ascii(f"{title} {body[:1200]}")
    best_folder = fallback
    best_score = 0
    for folder, keywords in _THEME_RULES:
        score = sum(1 for kw in keywords if kw in hay)
        if score > best_score:
            best_score = score
            best_folder = folder
    return best_folder if best_score > 0 else (fallback or "concepts")


def _compose_title(parent_title: str, sec_title: str) -> str:
    clean_parent = re.sub(r"\s+", " ", (parent_title or "").strip())
    clean_sec = re.sub(r"\s+", " ", (sec_title or "").strip())
    if not clean_sec:
        return (clean_parent or "Untitled Concept")[:160]
    if not clean_parent:
        return clean_sec[:160]
    norm_parent = _fold_ascii(clean_parent)
    norm_sec = _fold_ascii(clean_sec)
    if not norm_sec:
        return clean_parent[:160]
    if not norm_parent:
        return clean_sec[:160]
    if norm_sec == norm_parent or norm_sec.startswith(norm_parent) or norm_parent in norm_sec:
        return clean_sec[:160]
    if norm_parent.startswith(norm_sec) and len(norm_sec) >= 10:
        return clean_parent[:160]
    if len(clean_sec) >= 24 and norm_sec not in _GENERIC_SECTION_TITLES:
        return clean_sec[:160]
    return f"{clean_parent[:48].rstrip()} — {clean_sec}"[:160]


_BOILERPLATE_DESC_PREFIXES = (
    "atomic concept extracted from",
    "atomic concept synthesized from",
    "imported markdown knowledge concept from",
    "imported text knowledge concept from",
    "imported pdf knowledge concept from",
)
_MD_LINK_LINE_RE = re.compile(r"^\s*[-*+]\s+\[[^\]]+\]\([^)]+\)\s*$")
_URL_RE = re.compile(r"https?://\S+")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def strip_emojis_for_metadata(text: str) -> str:
    """Remove decorative emojis/pictographs for clean YAML metadata without touching body prose."""
    if not text:
        return ""
    out_chars: list[str] = []
    for ch in text:
        cp = ord(ch)
        cat = unicodedata.category(ch)
        if cp in (0xFE0E, 0xFE0F, 0x200D, 0x20E3):
            continue
        # Regional indicator symbols (flags) & skin tone modifiers
        if 0x1F1E6 <= cp <= 0x1F1FF or 0x1F3FB <= cp <= 0x1F3FF:
            continue
        # Pictographs, emoticons, dingbats, symbols (keep common typographic/math chars)
        if cat == "So" and cp > 0x00FF:
            continue
        if 0x2600 <= cp <= 0x27BF or 0x1F000 <= cp <= 0x1FAFF:
            continue
        out_chars.append(ch)
    cleaned = re.sub(r"\s+", " ", "".join(out_chars)).strip()
    cleaned = re.sub(r"^[\s\-–—:|]+", "", cleaned).strip()
    return cleaned


def _collapse_consecutive_duplicate_headings(body: str) -> str:
    """Remove immediately repeated identical Markdown heading lines separated only by blank lines."""
    if not body:
        return ""
    lines = body.splitlines()
    out: list[str] = []
    last_heading_norm: str | None = None
    pending_blanks: list[str] = []
    in_fence = False

    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.extend(pending_blanks)
            pending_blanks.clear()
            out.append(ln)
            last_heading_norm = None
            continue
        if in_fence:
            out.append(ln)
            continue
        if not stripped:
            pending_blanks.append(ln)
            continue
        hm = _MD_HEADING_RE.match(ln)
        if hm:
            h_norm = _fold_ascii(strip_emojis_for_metadata(hm.group(2)))
            if last_heading_norm is not None and h_norm and h_norm == last_heading_norm:
                pending_blanks.clear()
                continue
            out.extend(pending_blanks)
            pending_blanks.clear()
            out.append(ln)
            last_heading_norm = h_norm
        else:
            out.extend(pending_blanks)
            pending_blanks.clear()
            out.append(ln)
            last_heading_norm = None
    return "\n".join(out).strip()


def _count_substantive_words(body: str) -> int:
    """Count meaningful prose/data words ignoring headings, code fences, URLs, markdown syntax, and emojis."""
    if not body:
        return 0
    lines: list[str] = []
    in_fence = False
    for ln in body.splitlines():
        st = ln.strip()
        if st.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and _MD_HEADING_RE.match(ln):
            continue
        if not st or re.fullmatch(r"[\s|\-:]+", st):
            continue
        lines.append(st)
    cleaned = "\n".join(lines)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = strip_emojis_for_metadata(cleaned)
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:[.\-][A-Za-z0-9]+)*", cleaned)
    return sum(1 for w in words if len(w) >= 2 or w.isdigit())


def _is_toc_or_link_only(body: str) -> bool:
    """Return True if >=80% of non-empty non-heading lines are pure bulleted links (TOC / nav block)."""
    non_heading: list[str] = []
    link_lines = 0
    for ln in body.splitlines():
        st = ln.strip()
        if not st or _MD_HEADING_RE.match(ln):
            continue
        non_heading.append(st)
        if _MD_LINK_LINE_RE.match(ln):
            link_lines += 1
    if len(non_heading) < 2:
        return False
    return (link_lines / len(non_heading)) >= 0.8


def _clean_md_inline(text: str) -> str:
    txt = _MD_LINK_RE.sub(r"\1", text or "")
    txt = _URL_RE.sub("", txt)
    txt = re.sub(r"[*_`~]+", "", txt)
    txt = strip_emojis_for_metadata(txt)
    txt = re.sub(r"\s+", " ", txt).strip(" -:|;")
    return txt


def _is_boilerplate_description(desc: str | None) -> bool:
    low = strip_emojis_for_metadata(desc or "").lower().strip()
    if not low or len(low) < 12:
        return True
    return any(low.startswith(pref) for pref in _BOILERPLATE_DESC_PREFIXES)


def synthesize_extractive_description(title: str, body: str, max_chars: int = 240) -> str:
    """Build a concise, fact-dense description directly from body prose, specs, and sub-headings."""
    clean_title = strip_emojis_for_metadata(title or "") or "Concept"
    norm_title = _fold_ascii(clean_title)

    prose_candidates: list[str] = []
    kv_candidates: list[str] = []
    sub_headings: list[str] = []
    in_fence = False

    for raw_ln in (body or "").splitlines():
        st = raw_ln.strip()
        if st.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not st or re.fullmatch(r"[\s|\-:]+", st):
            continue
        hm = _MD_HEADING_RE.match(raw_ln)
        if hm:
            h_txt = _clean_md_inline(hm.group(2))
            if h_txt and _fold_ascii(h_txt) != norm_title and h_txt not in sub_headings:
                sub_headings.append(h_txt)
            continue
        if _MD_LINK_LINE_RE.match(raw_ln):
            continue
        kv_m = re.match(r"^[-*+]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$", st)
        if kv_m:
            k_txt = _clean_md_inline(kv_m.group(1))
            v_txt = _clean_md_inline(kv_m.group(2))
            if k_txt and v_txt:
                kv_candidates.append(f"{k_txt}: {v_txt}")
            continue
        if st.startswith("|") and st.endswith("|"):
            cells = [_clean_md_inline(c) for c in st.strip("|").split("|")]
            cells = [c for c in cells if c and not re.fullmatch(r"[-:]+", c)]
            if len(cells) >= 2:
                kv_candidates.append(" — ".join(cells[:3]))
            continue
        plain = re.sub(r"^[-*+]\s+|\d+\.\s+|>\s*", "", st)
        plain = _clean_md_inline(plain)
        if plain and _fold_ascii(plain) != norm_title and len(plain) >= 18:
            prose_candidates.append(plain)

    # Split prose lines into sentences and pick the most informative lead sentences
    parts: list[str] = []
    seen_norm: set[str] = {norm_title}
    cur_len = 0

    def _add_part(cand: str, sep: str = " ") -> bool:
        nonlocal cur_len
        c = cand.strip()
        if not c:
            return False
        cn = _fold_ascii(c)
        if not cn or cn in seen_norm:
            return False
        add_len = len(c) + (len(sep) if parts else 0)
        if parts and cur_len + add_len > max_chars:
            return False
        parts.append(c)
        seen_norm.add(cn)
        cur_len += add_len
        return True

    for line in prose_candidates:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip()]
        for sent in sentences:
            if not sent.endswith((".", "!", "?", ":")):
                sent += "."
            _add_part(sent)
            if cur_len >= int(max_chars * 0.72) or len(parts) >= 3:
                break
        if cur_len >= int(max_chars * 0.72) or len(parts) >= 3:
            break

    if cur_len < 90 and kv_candidates:
        for kv in kv_candidates[:3]:
            entry = kv if kv.endswith(".") else f"{kv}."
            if not _add_part(entry, sep=" "):
                break
            if cur_len >= int(max_chars * 0.85):
                break

    if cur_len < 70 and sub_headings:
        topics = ", ".join(sub_headings[:4])
        _add_part(f"Covers: {topics}.", sep=" ")

    if not parts:
        return f"{clean_title} (heading-only section without substantive body text)."[:max_chars]

    summary = " ".join(parts).strip()
    if len(summary) > max_chars:
        cut = summary[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
        summary = (cut or summary[: max_chars - 1]) + "…"
    return summary


def _derive_subpart_title(base_title: str, body: str, part_idx: int, total_parts: int) -> str:
    """Derive a descriptive emoji-free sub-part title from internal headings/lead-ins before falling back to (Part N/M)."""
    clean_base = strip_emojis_for_metadata(base_title) or "Concept"
    norm_base = _fold_ascii(clean_base)
    candidate = ""

    for ln in (body or "").splitlines():
        st = ln.strip()
        if not st:
            continue
        hm = _MD_HEADING_RE.match(ln)
        if hm:
            h_clean = _clean_md_inline(hm.group(2))
            h_norm = _fold_ascii(h_clean)
            if h_clean and h_norm and h_norm != norm_base and not norm_base.endswith(h_norm):
                candidate = h_clean
                break
        bm = re.match(r"^(?:[-*+]\s+)?\*\*([^*:]{3,60}):?\*\*", st)
        if bm:
            b_clean = _clean_md_inline(bm.group(1))
            b_norm = _fold_ascii(b_clean)
            if b_clean and b_norm and b_norm != norm_base:
                candidate = b_clean
                break

    if candidate:
        # Remove trailing "(Part X/Y)" from base_title if already present
        stripped_base = re.sub(r"\s*\(Part\s+\d+/\d+\)\s*$", "", clean_base, flags=re.IGNORECASE).strip()
        composed = f"{stripped_base} — {candidate}"
        if len(composed) <= 140:
            return composed
        return f"{stripped_base[:80].rstrip()} — {candidate[:55].rstrip()}"

    stripped_base = re.sub(r"\s*\(Part\s+\d+/\d+\)\s*$", "", clean_base, flags=re.IGNORECASE).strip()
    return f"{stripped_base} (Part {part_idx}/{total_parts})"[:160]


def normalize_date_to_iso_utc(
    raw: str | None,
    *,
    date_order: Literal["auto", "dmy", "mdy"] = "auto",
) -> str | None:
    """Normalize ``YYYY-MM-DD``, ``YYYY-MM``, ``Q[1-4] YYYY``, ``AA[-_/]BB[-_/]YYYY``, or ISO-8601 into UTC ``Z`` format."""
    if raw is None:
        return None
    cleaned = str(raw).strip()
    if not cleaned:
        return None

    # Full ISO-8601 / RFC 3339
    try:
        if "T" in cleaned or " " in cleaned and ":" in cleaned:
            dt = parse_iso8601(cleaned)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass

    # YYYY-MM-DD
    m_date = re.fullmatch(r"(20\d{2})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", cleaned)
    if m_date:
        dt = datetime(int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3)), tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    # YYYY-MM
    m_mon = re.fullmatch(r"(20\d{2})-(0[1-9]|1[0-2])", cleaned)
    if m_mon:
        dt = datetime(int(m_mon.group(1)), int(m_mon.group(2)), 1, tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Quarter (Q4 2026 or 2026-Q4)
    m_q1 = _QUARTER_RE_1.fullmatch(cleaned)
    m_q2 = _QUARTER_RE_2.fullmatch(cleaned)
    if m_q1 or m_q2:
        q = int(m_q1.group(1)) if m_q1 else int(m_q2.group(2))
        yr = int(m_q1.group(2)) if m_q1 else int(m_q2.group(1))
        month = (q - 1) * 3 + 1
        return datetime(yr, month, 1, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # AA[-_/]BB[-_/]YYYY (language-agnostic numeric triplet using batch/explicit date_order)
    m_num = _NUMERIC_DMY_MDY_RE.fullmatch(cleaned)
    if m_num:
        dt = _parse_numeric_triplet(
            int(m_num.group(1)),
            int(m_num.group(3)),
            int(m_num.group(4)),
            date_order=date_order,
            sep=m_num.group(2),
        )
        if dt is not None:
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    raise ValueError(
        f"Invalid date format {cleaned!r}. Use YYYY-MM-DD, YYYY-MM, Q1-Q4 YYYY, DD/MM/YYYY, or ISO-8601."
    )


def is_future_iso_date(iso_ts: str | None, *, now_utc: datetime | None = None) -> bool:
    """Return True if ``iso_ts`` is strictly in the future relative to ``now_utc``."""
    if not iso_ts:
        return False
    try:
        dt = parse_iso8601(iso_ts)
    except ValueError:
        return False
    ref = now_utc or datetime.now(timezone.utc)
    return dt > ref


def infer_date_from_text(
    text: str,
    *,
    date_order: Literal["auto", "dmy", "mdy"] = "auto",
) -> tuple[str | None, str | None]:
    """Deterministically extract a candidate UTC ISO-8601 date from filename, heading, or text."""
    if not text:
        return None, None
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")

    m_full = _ISO_FULL_RE.search(folded)
    if m_full:
        try:
            iso = normalize_date_to_iso_utc(m_full.group(0), date_order=date_order)
            return iso, m_full.group(0)
        except ValueError:
            pass

    m_iso = _ISO_DATE_RE.search(folded)
    if m_iso:
        try:
            iso = normalize_date_to_iso_utc(m_iso.group(0), date_order=date_order)
            return iso, m_iso.group(0)
        except ValueError:
            pass

    m_dmy = _DAY_MONTH_YEAR_RE.search(folded)
    if m_dmy:
        day = int(m_dmy.group(1))
        mon = _MONTH_NAMES.get(m_dmy.group(2).lower())
        yr = int(m_dmy.group(3))
        if mon:
            try:
                dt = datetime(yr, mon, day, tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), m_dmy.group(0)
            except ValueError:
                pass

    m_num = _NUMERIC_DMY_MDY_RE.search(folded)
    if m_num:
        dt = _parse_numeric_triplet(
            int(m_num.group(1)),
            int(m_num.group(3)),
            int(m_num.group(4)),
            date_order=date_order,
            sep=m_num.group(2),
        )
        if dt is not None:
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), m_num.group(0)

    m_my = _MONTH_YEAR_RE.search(folded)
    if m_my:
        mon = _MONTH_NAMES.get(m_my.group(1).lower())
        yr = int(m_my.group(2))
        if mon:
            return datetime(yr, mon, 1, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), m_my.group(0)

    m_q1 = _QUARTER_RE_1.search(folded)
    if m_q1:
        q, yr = int(m_q1.group(1)), int(m_q1.group(2))
        return datetime(yr, (q - 1) * 3 + 1, 1, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), m_q1.group(0)

    m_q2 = _QUARTER_RE_2.search(folded)
    if m_q2:
        yr, q = int(m_q2.group(1)), int(m_q2.group(2))
        return datetime(yr, (q - 1) * 3 + 1, 1, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), m_q2.group(0)

    m_ym = _ISO_MONTH_RE.search(folded)
    if m_ym:
        yr, mon = int(m_ym.group(1)), int(m_ym.group(2))
        return datetime(yr, mon, 1, tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), m_ym.group(0)

    return None, None


def sanitize_custom_metadata(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Validate and normalize custom producer metadata to OKF v0.3 ``x-<producer>-<name>`` keys.

    Strictly rejects cryptographic sidecar fields and volatile ``usage_count``.
    """
    if not raw:
        return {}
    cleaned: dict[str, Any] = {}
    for raw_k, val in raw.items():
        key = str(raw_k).strip()
        if not key:
            continue
        low = key.lower()
        if low in FORBIDDEN_CRYPTO_FRONTMATTER_KEYS or low == "usage_count":
            raise ValueError(
                f"Metadata key {key!r} is prohibited inside pure OKF v0.3 concept frontmatter."
            )
        if key.startswith("x-"):
            norm_key = key.lower()
        elif key.startswith("x_"):
            norm_key = "x-okfgov-" + re.sub(r"[^a-z0-9-]+", "-", low[2:].replace("_", "-")).strip("-")
        else:
            norm_key = "x-okfgov-" + re.sub(r"[^a-z0-9-]+", "-", low.replace("_", "-")).strip("-")
        if norm_key in ("x-okfgov-", "x-"):
            continue
        cleaned[norm_key] = val
    return cleaned


def _dedupe_tags(tags: list[str] | None) -> list[str]:
    if not tags:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw_t in tags:
        t = re.sub(r"\s+", "-", str(raw_t).strip().lower()).strip("-")
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out[:12]


class ConceptMetadataInput(BaseModel):
    """Optional structured metadata supplied at bundle, file, or concept level."""

    effective_from: str | None = None
    stale_after: str | None = None
    stale_after_days: int | None = Field(default=None, ge=1, le=3650)
    author: str | None = None
    source_url: str | None = None
    source_title: str | None = None
    concept_type: str | None = None
    status: str | None = None
    superseded_by: str | None = None
    tags: list[str] = Field(default_factory=list)
    domain: str | None = None
    title: str | None = None
    description: str | None = None
    custom_metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_fields(self) -> ConceptMetadataInput:
        if self.effective_from is not None:
            self.effective_from = normalize_date_to_iso_utc(self.effective_from)
        if self.stale_after is not None:
            self.stale_after = normalize_date_to_iso_utc(self.stale_after)
        if self.status is not None:
            st = self.status.strip().lower()
            if st and st not in {"stable", "active", "draft", "deprecated"}:
                raise ValueError(
                    f"Unsupported status {self.status!r}; expected stable, active, draft, or deprecated."
                )
            self.status = st or None
        if self.custom_metadata:
            self.custom_metadata = sanitize_custom_metadata(self.custom_metadata)
        self.tags = _dedupe_tags(self.tags)
        return self


class BundleSizeBudget(BaseModel):
    """Token-budget guardrails ensuring atomic KBs never grow too large for retrieval/reranking."""

    target_concept_tokens: int = Field(default=550, ge=150, le=3000)
    max_concept_tokens: int = Field(default=900, ge=250, le=4000)
    min_concept_tokens: int = Field(default=120, ge=40, le=600)
    separate_distinct_topics: bool = True

    @model_validator(mode="after")
    def _validate_bounds(self) -> BundleSizeBudget:
        if self.target_concept_tokens > self.max_concept_tokens:
            self.target_concept_tokens = self.max_concept_tokens
        if self.min_concept_tokens > self.target_concept_tokens:
            self.min_concept_tokens = min(self.min_concept_tokens, self.target_concept_tokens)
        return self


class BundleBuildSpec(BaseModel):
    """Complete declarative specification for planning and building an OKF v0.3 bundle."""

    defaults: ConceptMetadataInput = Field(default_factory=ConceptMetadataInput)
    per_file: dict[str, ConceptMetadataInput] = Field(default_factory=dict)
    per_concept_overrides: dict[str, ConceptMetadataInput] = Field(default_factory=dict)
    size_budget: BundleSizeBudget = Field(default_factory=BundleSizeBudget)
    use_llm_structuring: bool = False
    split_by_topics: bool = True
    excluded_concept_ids: list[str] = Field(default_factory=list)
    auto_drop_empty: bool = True
    architect_model: str | None = None
    use_embeddings_clustering: bool = True


QualityFlag = Literal[
    "ok",
    "empty_or_heading_only",
    "low_information",
    "near_duplicate",
    "discard_recommended",
]


DateOrigin = Literal[
    "manual",
    "per_file",
    "frontmatter",
    "filename",
    "content_inferred",
    "bundle_default",
    "build_timestamp",
]


class ProposedConceptPlan(BaseModel):
    """Previewable and editable planned concept emitted by ``plan_bundle_concepts``."""

    concept_id: str
    concept_path: str
    subfolder: str
    slug: str
    title: str
    concept_type: str
    description: str
    tags: list[str] = Field(default_factory=list)
    block_ids: list[str] = Field(default_factory=list)
    source_files: list[str] = Field(default_factory=list)
    token_count: int
    size_health: Literal["optimal", "near_limit", "split_enforced"] = "optimal"
    effective_from: str
    date_origin: DateOrigin = "build_timestamp"
    is_future_date: bool = False
    stale_after: str | None = None
    author: str | None = None
    source_url: str | None = None
    source_title: str | None = None
    status: str = "stable"
    superseded_by: str | None = None
    custom_metadata: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    quality_flag: QualityFlag = "ok"
    quality_reason: str = ""
    recommended_include: bool = True
    body_preview: str = ""


class BundleAnalysisReport(BaseModel):
    """Summary diagnostic report produced before (dry-run/preview) or during bundle creation."""

    mode: str
    rationale: str = ""
    warning: str | None = None
    architect_model_used: str | None = None
    embedding_clustering_used: bool = False
    input_file_count: int
    total_blocks: int
    proposed_concept_count: int
    low_value_count: int = 0
    discarded_count: int = 0
    directories: list[str] = Field(default_factory=list)
    size_budget: BundleSizeBudget
    max_tokens_observed: int = 0
    avg_tokens_observed: float = 0.0
    oversized_splits_applied: int = 0
    inferred_date_count: int = 0
    future_date_count: int = 0
    concepts: list[ProposedConceptPlan] = Field(default_factory=list)


def load_bundle_spec_file(spec_path: Path) -> BundleBuildSpec:
    """Load a declarative ``okf_bundle_spec.yaml`` or JSON spec safely."""
    raw_text = spec_path.read_text(encoding="utf-8")
    if spec_path.suffix.lower() == ".json":
        data = json.loads(raw_text) or {}
    else:
        data = safe_load_yaml_no_aliases(raw_text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Bundle spec {spec_path} must be a YAML/JSON object.")
    return BundleBuildSpec.model_validate(data)


def _split_markdown_by_heading_level(body: str, level: int, fallback_title: str) -> list[tuple[str, str]]:
    rx = re.compile(rf"^\s{{0,3}}#{{{level}}}\s+(.+)$")
    lines = body.splitlines()
    sections: list[tuple[str, str]] = []
    preamble: list[str] = []
    cur_title = ""
    cur_buf: list[str] = []
    saw_heading = False
    in_code_fence = False

    for ln in lines:
        if ln.strip().startswith("```"):
            in_code_fence = not in_code_fence
        hm = rx.match(ln) if not in_code_fence else None
        if hm:
            if not saw_heading and preamble:
                pre_text = "\n".join(preamble).strip()
                if pre_text:
                    sections.append((fallback_title, pre_text))
                preamble = []
            elif cur_buf:
                sec_text = "\n".join(cur_buf).strip()
                if sec_text:
                    sections.append((cur_title or fallback_title, sec_text))
            saw_heading = True
            cur_title = hm.group(1).strip()
            cur_buf = [ln]
        else:
            if saw_heading:
                cur_buf.append(ln)
            else:
                preamble.append(ln)

    if saw_heading and cur_buf:
        sec_text = "\n".join(cur_buf).strip()
        if sec_text:
            sections.append((cur_title or fallback_title, sec_text))
    elif preamble:
        pre_text = "\n".join(preamble).strip()
        if pre_text:
            sections.append((fallback_title, pre_text))

    return sections


def _split_into_atomic_units(text: str) -> list[str]:
    """Break Markdown text into indivisible units preserving fenced code blocks and tables verbatim."""
    lines = text.splitlines()
    units: list[str] = []
    buf: list[str] = []
    in_fence = False
    in_table = False

    def _flush() -> None:
        if buf:
            chunk = "\n".join(buf).strip()
            if chunk:
                units.append(chunk)
            buf.clear()

    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith("```"):
            if not in_fence:
                _flush()
                in_fence = True
                buf.append(ln)
            else:
                buf.append(ln)
                in_fence = False
                _flush()
            continue

        if in_fence:
            buf.append(ln)
            continue

        is_table_line = stripped.startswith("|") and stripped.endswith("|") and len(stripped) >= 3
        if is_table_line:
            if not in_table:
                _flush()
                in_table = True
            buf.append(ln)
            continue
        elif in_table:
            in_table = False
            _flush()

        if not stripped:
            _flush()
            continue

        buf.append(ln)

    _flush()
    return units


def _split_oversized_leaf(heading: str, body: str, max_tokens: int) -> list[tuple[str, str]]:
    """Split a leaf section exceeding ``max_tokens`` along paragraph/table/code-block boundaries."""
    if count_tokens(body) <= max_tokens:
        return [(heading, body)]

    units = _split_into_atomic_units(body)
    if len(units) <= 1:
        # Single atomic unit (e.g. giant table or code block): keep verbatim rather than corrupting syntax
        return [(heading, body)]

    # Keep leading heading line attached to first unit if present
    lead_heading = ""
    if units and _MD_HEADING_RE.match(units[0].splitlines()[0]):
        lead_heading = units[0].splitlines()[0].strip()

    chunks: list[list[str]] = []
    cur: list[str] = []
    cur_toks = 0
    overhead_reserve = count_tokens(lead_heading or f"## {heading}") + 16
    effective_cap = max(80, max_tokens - overhead_reserve)

    for unit in units:
        u_toks = count_tokens(unit)
        if cur and (cur_toks + u_toks > effective_cap):
            chunks.append(cur)
            cur = [unit]
            cur_toks = u_toks
        else:
            cur.append(unit)
            cur_toks += u_toks
    if cur:
        chunks.append(cur)

    if len(chunks) <= 1:
        return [(heading, body)]

    result: list[tuple[str, str]] = []
    total = len(chunks)
    for idx, ch_units in enumerate(chunks, start=1):
        part_text = "\n\n".join(ch_units).strip()
        if idx > 1 and not _MD_HEADING_RE.match(part_text.splitlines()[0]):
            hdr = f"## {heading} (Part {idx}/{total})"
            part_text = f"{hdr}\n\n{part_text}"
        result.append((f"{heading} (Part {idx}/{total})", part_text))
    return result


def _recursive_split_section(
    heading: str,
    body: str,
    *,
    next_level: int,
    max_tokens: int,
) -> list[tuple[str, str]]:
    if count_tokens(body) <= max_tokens:
        return [(heading, body)]

    for lvl in range(next_level, 5):
        subs = _split_markdown_by_heading_level(body, lvl, heading)
        if len(subs) >= 2:
            out: list[tuple[str, str]] = []
            for sub_h, sub_b in subs:
                out.extend(
                    _recursive_split_section(
                        sub_h, sub_b, next_level=lvl + 1, max_tokens=max_tokens
                    )
                )
            return out

    return _split_oversized_leaf(heading, body, max_tokens)


def _extract_frontmatter_dict(md_text: str) -> tuple[dict[str, Any], str]:
    fm_match = FRONTMATTER_RE.match(md_text or "")
    if not fm_match:
        return {}, (md_text or "").strip()
    try:
        data = safe_load_yaml_no_aliases(fm_match.group(1)) or {}
    except Exception:
        data = {}
    return (data if isinstance(data, dict) else {}), fm_match.group(2).strip()


def _infer_frontmatter_date(fm_dict: dict[str, Any]) -> tuple[str | None, str | None]:
    sources = fm_dict.get("sources")
    if isinstance(sources, list):
        for src in sources:
            if isinstance(src, dict) and src.get("last_modified"):
                iso, snip = infer_date_from_text(str(src["last_modified"]))
                if iso:
                    return iso, snip
    gen = fm_dict.get("generated")
    if isinstance(gen, dict) and gen.get("at"):
        iso, snip = infer_date_from_text(str(gen["at"]))
        if iso:
            return iso, snip
    for key in ("x-okfgov-document-date", "x-okfgov-release-date", "date"):
        if fm_dict.get(key):
            iso, snip = infer_date_from_text(str(fm_dict[key]))
            if iso:
                return iso, snip
    return None, None


def extract_size_bounded_blocks(
    base_trace: dict[str, Any],
    *,
    size_budget: BundleSizeBudget,
    start_index: int = 1,
    explicit_domain: str = "",
    date_order: Literal["auto", "dmy", "mdy"] = "auto",
) -> list[dict[str, Any]]:
    """Extract ordered verbatim Markdown blocks guaranteed to fit within ``size_budget.max_concept_tokens``."""
    md = str(base_trace.get("markdown_draft") or "")
    fm_dict, body = _extract_frontmatter_dict(md)
    if not body:
        return []

    base_title = str(base_trace.get("title") or fm_dict.get("title") or "Document")
    filename = str(base_trace["filename"])

    fm_date, _ = _infer_frontmatter_date(fm_dict)
    fn_date, _ = infer_date_from_text(filename, date_order=date_order)

    # First pass split at ## (fallback to ### if < 2 sections)
    raw_sections = _split_markdown_by_heading_level(body, 2, base_title)
    if len(raw_sections) < 2:
        raw_sections = _split_markdown_by_heading_level(body, 3, base_title)
        next_level = 4
    else:
        next_level = 3

    # Reserve ~185 tokens for OKF v0.3 YAML frontmatter header so final .md stays <= max_concept_tokens
    body_token_cap = max(80, size_budget.max_concept_tokens - 185)

    final_sections: list[tuple[str, str]] = []
    for sec_h, sec_b in raw_sections:
        final_sections.extend(
            _recursive_split_section(
                sec_h, sec_b, next_level=next_level, max_tokens=body_token_cap
            )
        )

    # Fold pure heading-only sections (0 substantive words) as parent context into next sibling
    folded_sections: list[tuple[str, str]] = []
    pending_parent_heading: str | None = None
    pending_parent_lines: list[str] = []
    for sec_h, sec_b in final_sections:
        cleaned_b = _collapse_consecutive_duplicate_headings(sec_b)
        sub_words = _count_substantive_words(cleaned_b)
        if sub_words == 0:
            # Pure heading wrapper — fold into the next sibling section in the same file
            pending_parent_heading = sec_h
            for ln in cleaned_b.splitlines():
                if ln.strip():
                    pending_parent_lines.append(ln)
            continue
        if pending_parent_lines:
            merged_raw = "\n".join(pending_parent_lines) + "\n\n" + cleaned_b
            cleaned_b = _collapse_consecutive_duplicate_headings(merged_raw)
            eff_heading = (
                _compose_title(pending_parent_heading or "", sec_h)
                if pending_parent_heading
                else sec_h
            )
            pending_parent_heading = None
            pending_parent_lines.clear()
            folded_sections.append((eff_heading, cleaned_b))
        else:
            folded_sections.append((sec_h, cleaned_b))

    # Trailing orphan heading-only section with no following sibling: keep flagged as empty_or_heading_only
    if pending_parent_lines:
        orphan_body = _collapse_consecutive_duplicate_headings("\n".join(pending_parent_lines))
        folded_sections.append((pending_parent_heading or base_title, orphan_body))

    blocks: list[dict[str, Any]] = []
    for offset, (heading, sec_body) in enumerate(folded_sections):
        bid = f"B{start_index + offset}"
        clean_title = strip_emojis_for_metadata(_compose_title(base_title, heading)) or strip_emojis_for_metadata(base_title) or "Concept"
        tok_count = count_tokens(sec_body)
        sub_words = _count_substantive_words(sec_body)
        if sub_words < 8:
            q_flag: QualityFlag = "empty_or_heading_only"
            q_reason = f"Heading-only or <8 substantive words ({sub_words} words)."
            rec_include = False
        elif _is_toc_or_link_only(sec_body):
            q_flag = "low_information"
            q_reason = "Table of contents or link-only navigation block."
            rec_include = True
        elif sub_words < 22:
            q_flag = "low_information"
            q_reason = f"Very thin section ({sub_words} substantive words)."
            rec_include = True
        else:
            q_flag = "ok"
            q_reason = ""
            rec_include = True

        # Per-block date inference: prefer block heading/first non-empty lines over file-level date
        non_empty_head = [ln for ln in sec_body.splitlines() if ln.strip()][:6]
        sec_head_sample = "\n".join([heading, *non_empty_head])
        content_date, _ = infer_date_from_text(sec_head_sample, date_order=date_order)
        inferred_date: str | None = None
        inferred_origin: DateOrigin | None = None
        if content_date:
            inferred_date, inferred_origin = content_date, "content_inferred"
        elif fm_date:
            inferred_date, inferred_origin = fm_date, "frontmatter"
        elif fn_date:
            inferred_date, inferred_origin = fn_date, "filename"

        theme = _normalize_domain(explicit_domain) or _infer_theme(clean_title, sec_body, fallback="concepts")
        was_oversized_split = "(Part " in heading
        blocks.append(
            {
                "block_id": bid,
                "filename": filename,
                "heading": clean_title,
                "raw_heading": heading,
                "body": sec_body,
                "char_count": len(sec_body),
                "token_count": tok_count,
                "substantive_words": sub_words,
                "quality_flag": q_flag,
                "quality_reason": q_reason,
                "recommended_include": rec_include,
                "prev_similarity": None,
                "topic_boundary": False,
                "duplicate_of": None,
                "preview": re.sub(r"\s+", " ", sec_body)[:500],
                "explicit_domain": _normalize_domain(explicit_domain),
                "inferred_theme": theme,
                "inferred_date": inferred_date,
                "inferred_date_origin": inferred_origin,
                "frontmatter_date": fm_date,
                "filename_date": fn_date,
                "source_format": str(base_trace.get("source_format") or "markdown"),
                "page_count": base_trace.get("page_count"),
                "base_title": strip_emojis_for_metadata(base_title) or base_title,
                "base_type": str(base_trace.get("concept_type") or fm_dict.get("type") or "Knowledge Concept"),
                "base_status": str(fm_dict.get("status") or "stable"),
                "base_tags": _dedupe_tags(fm_dict.get("tags") if isinstance(fm_dict.get("tags"), list) else []),
                "base_custom": sanitize_custom_metadata(
                    {
                        k: v
                        for k, v in fm_dict.items()
                        if k.startswith(("x-", "x_")) and k not in ("x-okfgov-source-format", "x-okfgov-source-filename")
                    }
                ),
                "warnings": list(base_trace.get("warnings") or []),
                "was_oversized_split": was_oversized_split,
            }
        )
    return blocks


def group_blocks_deterministically(
    blocks: list[dict[str, Any]],
    size_budget: BundleSizeBudget,
    *,
    pinned_domains_by_file: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Group verbatim blocks without ever mixing distinct topics or exceeding ``max_concept_tokens``.

    - Never merges blocks from different source files or different inferred themes.
    - Never merges distinct major topics merely to hit ``min_concept_tokens`` when
      ``size_budget.separate_distinct_topics`` is True.
    - Coalesces consecutive tiny sub-sections (< ``min_concept_tokens``) only when they share
      the same file, theme, and combined tokens remain <= ``target_concept_tokens``.
    """
    if not blocks:
        return []
    pinned = {
        k: _normalize_domain(v)
        for k, v in (pinned_domains_by_file or {}).items()
        if _normalize_domain(v)
    }
    body_cap = max(80, size_budget.max_concept_tokens - 185)
    target_cap = min(body_cap, max(80, size_budget.target_concept_tokens - 185))

    groups: list[list[dict[str, Any]]] = []
    for blk in blocks:
        if not groups:
            groups.append([blk])
            continue
        prev_grp = groups[-1]
        prev_last = prev_grp[-1]
        same_file = prev_last["filename"] == blk["filename"]
        same_theme = prev_last["inferred_theme"] == blk["inferred_theme"]
        same_date = (prev_last.get("inferred_date") or "") == (blk.get("inferred_date") or "")
        prev_tokens = sum(int(x["token_count"]) for x in prev_grp)
        cur_tokens = int(blk["token_count"])
        tiny_pair = (
            prev_tokens < size_budget.min_concept_tokens
            or cur_tokens < size_budget.min_concept_tokens
        )
        can_coalesce = (
            same_file
            and same_theme
            and same_date
            and not prev_last.get("was_oversized_split")
            and not blk.get("was_oversized_split")
            and not (size_budget.separate_distinct_topics and prev_last["raw_heading"] != blk["raw_heading"])
            and tiny_pair
            and (prev_tokens + cur_tokens) <= target_cap
        )
        if can_coalesce:
            prev_grp.append(blk)
        else:
            groups.append([blk])

    raw_concepts: list[dict[str, Any]] = []
    file_group_counts: dict[str, int] = {}
    for grp in groups:
        fn = grp[0]["filename"]
        file_group_counts[fn] = file_group_counts.get(fn, 0) + 1
    file_group_seen: dict[str, int] = {}
    for grp in groups:
        first = grp[0]
        fname = first["filename"]
        subfolder = pinned.get(fname) or first.get("explicit_domain") or first["inferred_theme"] or "concepts"
        title = first["heading"]
        if file_group_counts[fname] > 1:
            seq = file_group_seen.get(fname, 0) + 1
            file_group_seen[fname] = seq
            parent_stem = _slugify(Path(fname).stem, max_len=28)
            short_slug = _slugify(title, max_len=36)
            slug = f"{parent_stem}__{seq:02d}_{short_slug}"
        else:
            slug = _slugify(title, max_len=48)
        grp_body = "\n\n".join(b["body"].strip() for b in grp if b["body"].strip()).strip()
        clean_title = strip_emojis_for_metadata(title) or "Concept"
        raw_concepts.append(
            {
                "subfolder": subfolder,
                "slug": slug,
                "title": clean_title,
                "concept_type": first["base_type"],
                "description": synthesize_extractive_description(clean_title, grp_body, max_chars=240),
                "tags": list(first.get("base_tags") or []),
                "block_ids": [b["block_id"] for b in grp],
                "effective_from": first.get("inferred_date"),
                "split_enforced": any(bool(b.get("was_oversized_split")) for b in grp),
            }
        )
    return raw_concepts


def cluster_blocks_with_embeddings(
    blocks: list[dict[str, Any]],
    *,
    prefer_live: bool,
    max_batch_blocks: int = 16,
) -> tuple[list[list[dict[str, Any]]], bool]:
    """Use SemanticEmbedder (Gemini Embeddings cached in sqlite, or offline hash fallback) to:
    1. Detect near-duplicate substantive blocks (cosine >= 0.96).
    2. Annotate adjacent topic boundaries (cosine < 0.62) within the same file.
    3. Partition blocks into semantically coherent LLM batches of <= ``max_batch_blocks``.
    """
    if not blocks:
        return [], False
    from okf_gov.routing.selective_router import SemanticEmbedder

    embedder = SemanticEmbedder(prefer_live=prefer_live)
    texts = [
        f"{strip_emojis_for_metadata(str(b.get('heading') or ''))}\n{str(b.get('body') or '')[:1200]}"
        for b in blocks
    ]
    mat = np.asarray(embedder.embed_batch(texts, task_type="RETRIEVAL_DOCUMENT"), dtype=np.float64)
    if mat.ndim != 2 or mat.shape[0] != len(blocks):
        batches = [blocks[i : i + max_batch_blocks] for i in range(0, len(blocks), max_batch_blocks)]
        return batches, False

    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    safe_norms = np.where(norms > 1e-12, norms, 1.0)
    unit = mat / safe_norms
    sim_matrix = unit @ unit.T

    # 1. Near-duplicate detection for substantive blocks (never compare empty/tiny headings).
    # Compare body-only normalized text as well so identical prose under slightly different titles is caught.
    body_only_texts = [
        re.sub(r"^\s*#{1,6}\s+.*$", "", str(b.get("body") or ""), flags=re.MULTILINE).strip()[:1200]
        for b in blocks
    ]
    body_mat = np.asarray(
        embedder.embed_batch(
            [bt or texts[idx] for idx, bt in enumerate(body_only_texts)],
            task_type="RETRIEVAL_DOCUMENT",
        ),
        dtype=np.float64,
    )
    if body_mat.shape == mat.shape:
        b_norms = np.linalg.norm(body_mat, axis=1, keepdims=True)
        b_safe = np.where(b_norms > 1e-12, b_norms, 1.0)
        body_sim_matrix = (body_mat / b_safe) @ (body_mat / b_safe).T
    else:
        body_sim_matrix = sim_matrix

    for i in range(len(blocks)):
        if int(blocks[i].get("substantive_words", 0)) < 8:
            continue
        if blocks[i].get("quality_flag") == "near_duplicate":
            continue
        for j in range(i + 1, len(blocks)):
            if int(blocks[j].get("substantive_words", 0)) < 8:
                continue
            if blocks[j].get("quality_flag") == "near_duplicate":
                continue
            sim = max(float(sim_matrix[i, j]), float(body_sim_matrix[i, j]))
            if sim >= 0.96:
                blocks[j]["quality_flag"] = "near_duplicate"
                blocks[j]["quality_reason"] = (
                    f"Near-duplicate of {blocks[i]['block_id']} (cosine={sim:.2f})."
                )
                blocks[j]["recommended_include"] = False
                blocks[j]["duplicate_of"] = blocks[i]["block_id"]

    # 2. Adjacent similarity & topic boundary hints within each source file
    for i in range(1, len(blocks)):
        if blocks[i]["filename"] == blocks[i - 1]["filename"]:
            adj_sim = float(sim_matrix[i - 1, i])
            blocks[i]["prev_similarity"] = round(adj_sim, 3)
            blocks[i]["topic_boundary"] = adj_sim < 0.62
        else:
            blocks[i]["prev_similarity"] = None
            blocks[i]["topic_boundary"] = True

    # 3. Partition into semantically coherent batches <= max_batch_blocks
    cap = max(4, max_batch_blocks)
    min_cut = max(2, cap // 2)
    batches: list[list[dict[str, Any]]] = []
    start = 0
    n = len(blocks)
    while start < n:
        if n - start <= cap:
            batches.append(blocks[start:])
            break
        end_limit = start + cap
        best_cut = end_limit
        best_sim = 2.0
        for cut in range(start + min_cut, end_limit + 1):
            if cut >= n:
                best_cut = n
                break
            if blocks[cut]["filename"] != blocks[cut - 1]["filename"]:
                best_cut = cut
                break
            adj = float(sim_matrix[cut - 1, cut])
            if adj < best_sim:
                best_sim = adj
                best_cut = cut
        batches.append(blocks[start:best_cut])
        start = best_cut

    return batches, bool(embedder.is_live_neural)


def _parse_llm_json_object(raw_text: str) -> dict[str, Any]:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.IGNORECASE)
        txt = re.sub(r"\s*```$", "", txt)
    start = txt.find("{")
    end = txt.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM structuring response did not contain a valid JSON object.")
    parsed = json.loads(txt[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM structuring response root must be a JSON object.")
    return parsed


def _call_generate_live_text(
    gen_fn: Any,
    prompt: str,
    *,
    system_instruction: str,
    model_name: str,
    max_tokens: int = 16384,
) -> str:
    """Invoke ``generate_live_text`` while staying compatible with legacy test monkeypatches."""
    sig_params = inspect.signature(gen_fn).parameters
    kwargs: dict[str, Any] = {
        "system_instruction": system_instruction,
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "json_mode": True,
    }
    if "model_name" in sig_params or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
    ):
        kwargs["model_name"] = model_name
    return gen_fn(prompt, **kwargs)


def propose_size_bounded_llm_plan(
    blocks: list[dict[str, Any]],
    *,
    size_budget: BundleSizeBudget,
    pinned_domains_by_file: dict[str, str] | None = None,
    architect_model: str | None = None,
    block_batches: list[list[dict[str, Any]]] | None = None,
    embedding_used: bool = False,
) -> dict[str, Any]:
    """Use the configured live Architect LLM in coherent batches to organize blocks into clean OKF v0.3 concepts."""
    from okf_gov.agents.adk_model import generate_live_text
    from okf_gov.core.config import load_llm_config

    cfg = load_llm_config()
    primary_model = (architect_model or "").strip() or cfg.resolved_architect_model
    fallback_model = cfg.model if cfg.model and cfg.model != primary_model else ""
    candidate_models = [primary_model] + ([fallback_model] if fallback_model else [])

    pinned = {
        k: _normalize_domain(v)
        for k, v in (pinned_domains_by_file or {}).items()
        if _normalize_domain(v)
    }
    batches = block_batches or [blocks[i : i + 16] for i in range(0, len(blocks), 16)]

    body_cap = max(80, size_budget.max_concept_tokens - 185)
    target_cap = max(80, size_budget.target_concept_tokens - 185)
    system_instruction = (
        "You are OKF-Gov's ParserAgent Semantic Architect. Organize uploaded document blocks into a clean, "
        "atomic multi-folder OKF v0.3 knowledge base optimized for high-recall retrieval and provenance.\n\n"
        "STRICT RULES:\n"
        "1. Include EVERY block_id from the input outline exactly once across your concepts.\n"
        "2. SEPARATE distinct topics, products, models, policies, or entities into DISTINCT concept files "
        "(do NOT merge unrelated subjects just because they are short).\n"
        f"3. Keep EVERY concept's combined token_count <= {body_cap} tokens (target ~{target_cap} body tokens).\n"
        "4. Use 2 to 6 clean lowercase snake_case thematic subfolders (e.g., models, agents, enterprise_app, "
        "security, governance, policies, operations, procedures, contracts, compliance, risk, releases, schemas).\n"
        "5. If a block has a non-null 'pinned_subfolder', use that subfolder.\n"
        "6. Write CLEAN, EMOJI-FREE, topic-specific 'title' values (never generic '(Part N/M)' suffixes).\n"
        "7. Write a FACT-DENSE 1-2 sentence 'description' (120-260 chars) naming concrete models, products, "
        "APIs, metrics, capabilities, policies, or dates present in the text. NEVER write boilerplate like "
        "'Atomic concept extracted from...' or 'Imported markdown from...'.\n"
        "8. Provide 3 to 6 specific lowercase entity/topic 'tags', a clear 'concept_type', a clean lowercase "
        "snake_case 'slug', and optional 'effective_from' (YYYY-MM-DD) when the block carries a specific date.\n"
        "9. Set 'quality_verdict' to 'keep', 'low_value', or 'discard_recommended' (for empty headings, "
        "duplicated titles, boilerplate TOCs, or meaningless fragments) with a short 'quality_reason' if not 'keep'.\n"
        "10. Output STRICT JSON only matching:\n"
        '{"rationale": "<brief taxonomy summary>", "concepts": [{"subfolder": "...", "slug": "...", '
        '"title": "...", "concept_type": "...", "description": "...", "tags": ["..."], '
        '"effective_from": "YYYY-MM-DD or null", "quality_verdict": "keep", "quality_reason": "", '
        '"block_ids": ["B1"]}]}'
    )

    last_exc: Exception | None = None
    for model_cand in candidate_models:
        try:
            merged_concepts: list[dict[str, Any]] = []
            rationales: list[str] = []
            for batch_idx, batch in enumerate(batches, start=1):
                outline = [
                    {
                        "block_id": b["block_id"],
                        "filename": b["filename"],
                        "heading": b["heading"],
                        "token_count": b["token_count"],
                        "substantive_words": b.get("substantive_words"),
                        "quality_flag": b.get("quality_flag", "ok"),
                        "prev_similarity": b.get("prev_similarity"),
                        "topic_boundary": b.get("topic_boundary", False),
                        "inferred_date": b.get("inferred_date"),
                        "inferred_theme": b.get("inferred_theme"),
                        "preview": b["preview"],
                        "pinned_subfolder": pinned.get(b["filename"]) or b.get("explicit_domain") or None,
                    }
                    for b in batch
                ]
                emb_note = (
                    " (batches pre-grouped with semantic embeddings; respect topic_boundary=true hints)"
                    if embedding_used
                    else ""
                )
                prompt = (
                    f"Batch {batch_idx}/{len(batches)}{emb_note}. Organize these {len(outline)} verbatim blocks "
                    f"into atomic OKF v0.3 concepts (hard body limit: {body_cap} tokens per concept):\n"
                    f"{json.dumps(outline, ensure_ascii=False, indent=2)}"
                )
                raw = _call_generate_live_text(
                    generate_live_text,
                    prompt,
                    system_instruction=system_instruction,
                    model_name=model_cand,
                    max_tokens=16384,
                )
                plan = _parse_llm_json_object(raw)
                raw_concepts = plan.get("concepts")
                if not isinstance(raw_concepts, list) or not raw_concepts:
                    raise ValueError(
                        f"LLM structuring JSON for batch {batch_idx} must include a non-empty 'concepts' list."
                    )
                merged_concepts.extend(raw_concepts)
                r_txt = str(plan.get("rationale") or "").strip()
                if r_txt:
                    rationales.append(r_txt)
            return {
                "rationale": " | ".join(rationales)[:500],
                "concepts": merged_concepts,
                "model_used": model_cand,
            }
        except Exception as exc:
            last_exc = exc
            continue

    assert last_exc is not None
    raise last_exc


def enforce_plan_invariants(
    blocks: list[dict[str, Any]],
    raw_concepts: list[dict[str, Any]],
    size_budget: BundleSizeBudget,
    *,
    pinned_domains_by_file: dict[str, str] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Deterministically enforce 100% lossless block coverage and ``max_concept_tokens`` hard cap."""
    blocks_by_id = {b["block_id"]: b for b in blocks}
    pinned = {
        k: _normalize_domain(v)
        for k, v in (pinned_domains_by_file or {}).items()
        if _normalize_domain(v)
    }
    body_cap = max(80, size_budget.max_concept_tokens - 185)

    seen_ids: set[str] = set()
    enforced: list[dict[str, Any]] = []
    oversized_splits = 0

    def _emit_concept_chunks(entry: dict[str, Any], chosen: list[dict[str, Any]], *, rescued: bool) -> None:
        nonlocal oversized_splits
        # Partition sequentially if the LLM grouped more blocks than max_concept_tokens allows
        chunks: list[list[dict[str, Any]]] = []
        cur: list[dict[str, Any]] = []
        cur_toks = 0
        for blk in chosen:
            bt = int(blk["token_count"])
            if cur and (cur_toks + bt > body_cap):
                chunks.append(cur)
                cur = [blk]
                cur_toks = bt
            else:
                cur.append(blk)
                cur_toks += bt
        if cur:
            chunks.append(cur)

        split_here = len(chunks) > 1 or any(bool(b.get("was_oversized_split")) for b in chosen)
        if len(chunks) > 1:
            oversized_splits += len(chunks) - 1

        for part_idx, part_blocks in enumerate(chunks, start=1):
            base_title = strip_emojis_for_metadata(
                str(entry.get("title") or part_blocks[0]["heading"]).strip()
            ) or "Concept"
            part_body = "\n\n".join(b["body"].strip() for b in part_blocks if b["body"].strip()).strip()
            raw_slug = str(entry.get("slug") or "").strip().lower()
            if raw_slug and re.fullmatch(r"[a-z0-9_]+", raw_slug):
                base_slug = raw_slug[:56].rstrip("_")
            else:
                base_slug = _slugify(raw_slug or base_title, max_len=48)
            title = (
                base_title
                if len(chunks) == 1
                else _derive_subpart_title(base_title, part_body, part_idx, len(chunks))
            )
            slug = base_slug if len(chunks) == 1 else f"{base_slug}_p{part_idx}"
            raw_desc = strip_emojis_for_metadata(str(entry.get("description") or "").strip())
            if len(chunks) > 1 or _is_boilerplate_description(raw_desc):
                desc = synthesize_extractive_description(title, part_body, max_chars=240)
            else:
                desc = raw_desc[:260]
            chosen_files = {b["filename"] for b in part_blocks}
            pinned_folder = ""
            if len(chosen_files) == 1:
                only_file = next(iter(chosen_files))
                pinned_folder = pinned.get(only_file, "") or part_blocks[0].get("explicit_domain", "")
            subfolder = (
                pinned_folder
                or _normalize_domain(str(entry.get("subfolder") or ""))
                or part_blocks[0].get("inferred_theme")
                or "concepts"
            )
            enforced.append(
                {
                    "subfolder": subfolder,
                    "slug": slug,
                    "title": title,
                    "concept_type": str(entry.get("concept_type") or part_blocks[0]["base_type"]),
                    "description": desc,
                    "tags": _dedupe_tags(entry.get("tags") if isinstance(entry.get("tags"), list) else []),
                    "chosen_blocks": part_blocks,
                    "llm_effective_from": entry.get("effective_from"),
                    "quality_verdict": str(entry.get("quality_verdict") or "keep").strip().lower(),
                    "quality_reason": str(entry.get("quality_reason") or "").strip(),
                    "rescued": rescued,
                    "split_enforced": split_here or bool(entry.get("split_enforced")),
                    "size_split_applied": len(chunks) > 1,
                }
            )

    for entry in raw_concepts:
        if not isinstance(entry, dict):
            continue
        req_ids = entry.get("block_ids")
        if not isinstance(req_ids, list):
            continue
        chosen: list[dict[str, Any]] = []
        for raw_id in req_ids:
            bid = str(raw_id).strip()
            if bid in blocks_by_id and bid not in seen_ids:
                seen_ids.add(bid)
                chosen.append(blocks_by_id[bid])
        if chosen:
            _emit_concept_chunks(entry, chosen, rescued=False)

    # Zero-loss rescue for any block omitted by LLM
    missing_by_file: dict[str, list[dict[str, Any]]] = {}
    for blk in blocks:
        if blk["block_id"] not in seen_ids:
            missing_by_file.setdefault(blk["filename"], []).append(blk)
    for fname, missed_blocks in missing_by_file.items():
        first = missed_blocks[0]
        _emit_concept_chunks(
            {
                "subfolder": pinned.get(fname, "") or first.get("explicit_domain", "") or first["inferred_theme"],
                "slug": f"{_slugify(fname, max_len=36)}_additional",
                "title": f"{first['base_title']} — Additional Sections",
                "concept_type": first["base_type"],
                "description": f"Auto-rescued verbatim sections from {fname} ensuring zero content loss.",
                "tags": ["rescued", "verbatim"],
                "effective_from": first.get("inferred_date"),
            },
            missed_blocks,
            rescued=True,
        )

    return enforced, oversized_splits


def _lookup_file_meta(
    per_file: dict[str, ConceptMetadataInput],
    source_files: list[str],
) -> ConceptMetadataInput | None:
    if not per_file or not source_files:
        return None
    for fname in source_files:
        if fname in per_file:
            return per_file[fname]
        base = Path(fname).name
        if base in per_file:
            return per_file[base]
    return None


def resolve_concept_metadata(
    *,
    concept_key: str,
    candidate_path: str,
    chosen_blocks: list[dict[str, Any]],
    spec: BundleBuildSpec,
    llm_effective_from: str | None = None,
    llm_tags: list[str] | None = None,
    llm_title: str | None = None,
    llm_subfolder: str | None = None,
    now_iso: str,
) -> dict[str, Any]:
    """Resolve metadata via strict cascade: override > per_file > frontmatter > filename > content > default > now."""
    source_files = sorted({b["filename"] for b in chosen_blocks})
    first = chosen_blocks[0]
    file_meta = _lookup_file_meta(spec.per_file, source_files)
    ovr_meta = (
        spec.per_concept_overrides.get(concept_key)
        or spec.per_concept_overrides.get(candidate_path)
    )
    defaults = spec.defaults

    # 1. effective_from + date_origin
    eff_from: str = now_iso
    date_origin: DateOrigin = "build_timestamp"

    if ovr_meta and ovr_meta.effective_from:
        eff_from, date_origin = ovr_meta.effective_from, "manual"
    elif file_meta and file_meta.effective_from:
        eff_from, date_origin = file_meta.effective_from, "per_file"
    elif first.get("frontmatter_date"):
        eff_from, date_origin = str(first["frontmatter_date"]), "frontmatter"
    elif first.get("filename_date"):
        eff_from, date_origin = str(first["filename_date"]), "filename"
    elif first.get("inferred_date") and first.get("inferred_date_origin"):
        eff_from, date_origin = str(first["inferred_date"]), first["inferred_date_origin"]
    elif llm_effective_from:
        try:
            norm_llm = normalize_date_to_iso_utc(str(llm_effective_from))
            if norm_llm:
                eff_from, date_origin = norm_llm, "content_inferred"
        except ValueError:
            pass
    elif defaults.effective_from:
        eff_from, date_origin = defaults.effective_from, "bundle_default"

    # 2. stale_after
    stale_after: str | None = None
    for layer in (ovr_meta, file_meta, defaults):
        if layer is None:
            continue
        if layer.stale_after:
            stale_after = layer.stale_after
            break
        if layer.stale_after_days:
            base_dt = parse_iso8601(eff_from)
            stale_after = (base_dt + timedelta(days=int(layer.stale_after_days))).strftime("%Y-%m-%dT%H:%M:%SZ")
            break
    if stale_after is None:
        base_dt = parse_iso8601(eff_from)
        stale_after = (base_dt + timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 3. scalar fields
    author = (
        (ovr_meta.author if ovr_meta and ovr_meta.author else None)
        or (file_meta.author if file_meta and file_meta.author else None)
        or defaults.author
        or "OKF-Gov Bundle Builder"
    )
    source_url = (
        (ovr_meta.source_url if ovr_meta and ovr_meta.source_url else None)
        or (file_meta.source_url if file_meta and file_meta.source_url else None)
        or defaults.source_url
    )
    source_title = (
        (ovr_meta.source_title if ovr_meta and ovr_meta.source_title else None)
        or (file_meta.source_title if file_meta and file_meta.source_title else None)
        or defaults.source_title
        or ", ".join(source_files)
    )
    concept_type = (
        (ovr_meta.concept_type if ovr_meta and ovr_meta.concept_type else None)
        or (file_meta.concept_type if file_meta and file_meta.concept_type else None)
        or defaults.concept_type
        or str(first["base_type"])
    )
    status = (
        (ovr_meta.status if ovr_meta and ovr_meta.status else None)
        or (file_meta.status if file_meta and file_meta.status else None)
        or defaults.status
        or str(first.get("base_status") or "stable")
    )
    superseded_by = (
        (ovr_meta.superseded_by if ovr_meta and ovr_meta.superseded_by else None)
        or (file_meta.superseded_by if file_meta and file_meta.superseded_by else None)
        or defaults.superseded_by
    )
    raw_title = (
        (ovr_meta.title if ovr_meta and ovr_meta.title else None)
        or (file_meta.title if file_meta and file_meta.title else None)
        or llm_title
        or str(first["heading"])
    )
    title = strip_emojis_for_metadata(raw_title) or raw_title
    desc_override = (
        (ovr_meta.description if ovr_meta and ovr_meta.description else None)
        or (file_meta.description if file_meta and file_meta.description else None)
        or None
    )
    if desc_override:
        desc_override = strip_emojis_for_metadata(desc_override) or desc_override
    subfolder = (
        _normalize_domain(ovr_meta.domain if ovr_meta else None)
        or _normalize_domain(file_meta.domain if file_meta else None)
        or _normalize_domain(llm_subfolder)
        or _normalize_domain(defaults.domain)
        or first["inferred_theme"]
        or "concepts"
    )

    # 4. merged tags & custom_metadata
    merged_tags = _dedupe_tags(
        list(defaults.tags)
        + list(first.get("base_tags") or [])
        + list(llm_tags or [])
        + (list(file_meta.tags) if file_meta else [])
        + (list(ovr_meta.tags) if ovr_meta else [])
    )
    merged_custom: dict[str, Any] = {}
    merged_custom.update(defaults.custom_metadata)
    merged_custom.update(first.get("base_custom") or {})
    if file_meta:
        merged_custom.update(file_meta.custom_metadata)
    if ovr_meta:
        merged_custom.update(ovr_meta.custom_metadata)

    return {
        "effective_from": eff_from,
        "date_origin": date_origin,
        "is_future_date": is_future_iso_date(eff_from),
        "stale_after": stale_after,
        "author": author,
        "source_url": source_url,
        "source_title": source_title,
        "concept_type": concept_type,
        "status": status,
        "superseded_by": superseded_by,
        "title": title,
        "description_override": desc_override,
        "subfolder": subfolder,
        "tags": merged_tags,
        "custom_metadata": merged_custom,
        "source_files": source_files,
    }


def _deduplicate_path(path: str, used: set[str]) -> str:
    if path not in used:
        used.add(path)
        return path
    stem = path[:-3] if path.endswith(".md") else path
    n = 2
    while f"{stem}_{n}.md" in used:
        n += 1
    cand = f"{stem}_{n}.md"
    used.add(cand)
    return cand


def _extract_headings_and_kv(markdown_body: str) -> tuple[list[str], list[dict[str, str]]]:
    headings: list[str] = []
    kv_bullets: list[dict[str, str]] = []
    for line in markdown_body.splitlines():
        stripped = line.strip()
        hm = _MD_HEADING_RE.match(stripped)
        if hm:
            headings.append(hm.group(2).strip())
            continue
        kv_m = re.match(r"^[-*+]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$", stripped)
        if kv_m:
            kv_bullets.append({"key": kv_m.group(1).strip(), "value": kv_m.group(2).strip()})
    return headings[:12], kv_bullets[:12]


def _compute_concept_quality(
    chosen_blocks: list[dict[str, Any]],
    llm_verdict: str,
    llm_reason: str,
) -> tuple[QualityFlag, str, bool]:
    """Aggregate block-level quality flags and LLM Architect verdict into a concept-level curation flag."""
    b_flags = [str(b.get("quality_flag") or "ok") for b in chosen_blocks]
    b_reasons = [str(b.get("quality_reason") or "").strip() for b in chosen_blocks if b.get("quality_reason")]

    if all(f == "empty_or_heading_only" for f in b_flags):
        return "empty_or_heading_only", (b_reasons[0] if b_reasons else "Heading-only or empty section."), False
    if all(f == "near_duplicate" for f in b_flags):
        return "near_duplicate", (b_reasons[0] if b_reasons else "Near-duplicate of an earlier concept."), False
    if llm_verdict == "discard_recommended":
        return "discard_recommended", (llm_reason or "LLM Architect recommended discarding this fragment."), False
    if llm_verdict == "low_value":
        return "low_information", (llm_reason or (b_reasons[0] if b_reasons else "Low-information section.")), True
    if all(f in ("low_information", "empty_or_heading_only") for f in b_flags):
        return "low_information", (b_reasons[0] if b_reasons else "Low-information or thin section."), True
    return "ok", "", True


def plan_bundle_concepts(
    base_traces: list[dict[str, Any]],
    spec: BundleBuildSpec | None = None,
    *,
    pinned_domains_by_file: dict[str, str] | None = None,
    is_preview: bool = False,
) -> tuple[list[dict[str, Any]], BundleAnalysisReport]:
    """Run full planning pipeline: recursive verbatim splitting, embeddings clustering, LLM architect, metadata cascade, and curation."""
    active_spec = spec or BundleBuildSpec()
    size_budget = active_spec.size_budget
    pinned = {
        k: _normalize_domain(v)
        for k, v in (pinned_domains_by_file or {}).items()
        if _normalize_domain(v)
    }

    # Layer explicit per_file.domain pins into pinned map
    for fname, fmeta in active_spec.per_file.items():
        norm_d = _normalize_domain(fmeta.domain)
        if norm_d:
            pinned[fname] = norm_d

    batch_date_order: Literal["auto", "dmy", "mdy"] = (
        infer_batch_date_order([str(bt.get("filename") or "") for bt in base_traces]) or "auto"
    )
    all_blocks: list[dict[str, Any]] = []
    for bt in base_traces:
        fname = str(bt["filename"])
        explicit_dom = pinned.get(fname) or pinned.get(Path(fname).name) or str(bt.get("explicit_domain") or "")
        all_blocks.extend(
            extract_size_bounded_blocks(
                bt,
                size_budget=size_budget,
                start_index=len(all_blocks) + 1,
                explicit_domain=explicit_dom,
                date_order=batch_date_order,
            )
        )

    if not all_blocks:
        empty_report = BundleAnalysisReport(
            mode="deterministic_empty",
            input_file_count=len(base_traces),
            total_blocks=0,
            proposed_concept_count=0,
            size_budget=size_budget,
        )
        return [], empty_report

    # Stage 2: Optional semantic embeddings clustering & near-duplicate detection
    block_batches: list[list[dict[str, Any]]] | None = None
    embedding_used = False
    if active_spec.use_embeddings_clustering:
        try:
            block_batches, embedding_used = cluster_blocks_with_embeddings(
                all_blocks,
                prefer_live=active_spec.use_llm_structuring,
                max_batch_blocks=16,
            )
        except Exception:
            block_batches = None
            embedding_used = False

    mode = "deterministic_topic_bounded"
    rationale = ""
    warning: str | None = None
    architect_model_used: str | None = None
    raw_concepts: list[dict[str, Any]]

    if active_spec.use_llm_structuring:
        try:
            llm_out = propose_size_bounded_llm_plan(
                all_blocks,
                size_budget=size_budget,
                pinned_domains_by_file=pinned,
                architect_model=active_spec.architect_model,
                block_batches=block_batches,
                embedding_used=embedding_used,
            )
            raw_concepts = list(llm_out["concepts"])
            rationale = str(llm_out.get("rationale") or "")
            architect_model_used = str(llm_out.get("model_used") or "") or None
            mode = "llm_semantic_architect"
        except Exception as exc:
            warning = f"LLM Semantic Architect unavailable ({exc}); used deterministic topic-bounded fallback."
            mode = "deterministic_fallback"
            raw_concepts = group_blocks_deterministically(
                all_blocks, size_budget, pinned_domains_by_file=pinned
            )
    else:
        raw_concepts = group_blocks_deterministically(
            all_blocks, size_budget, pinned_domains_by_file=pinned
        )

    enforced_entries, oversized_splits = enforce_plan_invariants(
        all_blocks,
        raw_concepts,
        size_budget,
        pinned_domains_by_file=pinned,
    )

    now_iso = utc_now_iso()
    excluded_set = {str(x).strip() for x in (active_spec.excluded_concept_ids or []) if str(x).strip()}
    used_paths: set[str] = set()
    assembled_traces: list[dict[str, Any]] = []
    concept_plans: list[ProposedConceptPlan] = []
    inferred_count = 0
    future_count = 0
    low_value_count = 0
    discarded_count = 0
    total_tokens = 0
    max_tokens_seen = 0
    kept_candidates: list[tuple[dict[str, Any], ProposedConceptPlan, bool]] = []

    for idx, item in enumerate(enforced_entries, start=1):
        chosen_blocks = item["chosen_blocks"]
        concept_id = f"C{idx:03d}"
        base_slug = item["slug"]
        provisional_path = f"{item['subfolder']}/{base_slug}.md"

        meta = resolve_concept_metadata(
            concept_key=concept_id,
            candidate_path=provisional_path,
            chosen_blocks=chosen_blocks,
            spec=active_spec,
            llm_effective_from=item.get("llm_effective_from"),
            llm_tags=item.get("tags"),
            llm_title=item.get("title"),
            llm_subfolder=item.get("subfolder"),
            now_iso=now_iso,
        )

        # Preserve pre-built structured slug (e.g. parent__01_slug) unless user overrode title
        clean_item_title = strip_emojis_for_metadata(item["title"]) or item["title"]
        final_slug = (
            _slugify(meta["title"], max_len=48)
            if meta["title"] != clean_item_title
            else base_slug
        )
        raw_cpath = validate_safe_concept_path(f"{meta['subfolder']}/{final_slug}.md")
        concept_path = _deduplicate_path(raw_cpath, used_paths)

        body_text = "\n\n".join(b["body"].strip() for b in chosen_blocks if b["body"].strip()).strip()
        src_files = meta["source_files"]
        block_ids = [b["block_id"] for b in chosen_blocks]
        raw_item_desc = strip_emojis_for_metadata(item.get("description") or "")
        if meta.get("description_override"):
            description = str(meta["description_override"])[:260]
        elif not _is_boilerplate_description(raw_item_desc):
            description = raw_item_desc[:260]
        else:
            description = synthesize_extractive_description(meta["title"], body_text, max_chars=240)

        q_flag, q_reason, rec_include = _compute_concept_quality(
            chosen_blocks,
            str(item.get("quality_verdict") or "keep"),
            str(item.get("quality_reason") or ""),
        )
        if q_flag != "ok":
            low_value_count += 1

        explicitly_excluded = concept_id in excluded_set or concept_path in excluded_set
        explicitly_overridden = (
            concept_id in active_spec.per_concept_overrides
            or concept_path in active_spec.per_concept_overrides
        )
        auto_dropped = (
            not is_preview
            and not explicitly_excluded
            and not explicitly_overridden
            and active_spec.auto_drop_empty
            and q_flag == "empty_or_heading_only"
        )
        is_discarded = explicitly_excluded or auto_dropped

        fm: dict[str, Any] = {
            "type": meta["concept_type"][:80],
            "title": meta["title"][:160],
            "description": description,
            "status": meta["status"],
            "stale_after": meta["stale_after"],
            "sources": [
                {
                    "id": "source-1",
                    "resource": meta["source_url"] or f"urn:okf:imported:{concept_path}",
                    "title": meta["source_title"],
                    "author": meta["author"],
                    "last_modified": meta["effective_from"],
                }
            ],
            "x-okfgov-source-format": chosen_blocks[0]["source_format"],
            "x-okfgov-structuring-mode": (
                f"{mode}_rescued" if item["rescued"] else mode
            ),
            "x-okfgov-source-files": src_files,
            "x-okfgov-block-ids": block_ids,
        }
        if meta["superseded_by"]:
            fm["superseded_by"] = meta["superseded_by"]
        if meta["tags"]:
            fm["tags"] = meta["tags"]
        for ck, cv in meta["custom_metadata"].items():
            fm[ck] = cv

        yaml_block = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
        md_draft = f"---\n{yaml_block}\n---\n\n{body_text}\n"
        tok_count = count_tokens(md_draft)

        if item.get("split_enforced") or item.get("size_split_applied"):
            size_health: Literal["optimal", "near_limit", "split_enforced"] = "split_enforced"
        elif tok_count >= int(size_budget.max_concept_tokens * 0.85):
            size_health = "near_limit"
        else:
            size_health = "optimal"

        if meta["date_origin"] in ("frontmatter", "filename", "content_inferred"):
            inferred_count += 1
        if meta["is_future_date"]:
            future_count += 1

        warnings: list[str] = []
        for blk in chosen_blocks:
            for w in blk.get("warnings") or []:
                if w not in warnings:
                    warnings.append(w)
        if item.get("rescued"):
            warnings.append("Auto-rescued block(s) omitted by LLM to guarantee 100% lossless preservation.")
        if item.get("size_split_applied"):
            warnings.append(
                f"Auto-split concept to satisfy max_concept_tokens={size_budget.max_concept_tokens}."
            )
        if meta["is_future_date"]:
            warnings.append(
                f"Future effective_from ({meta['effective_from'][:10]}): Gate I_valid(v, tau=now) will hold this concept until that date."
            )
        if q_flag != "ok" and q_reason:
            warnings.append(f"Quality [{q_flag}]: {q_reason}")

        headings, kv_bullets = _extract_headings_and_kv(body_text)
        trace_obj = {
            "concept_id": concept_id,
            "filename": src_files[0] if len(src_files) == 1 else f"{len(src_files)} files ({', '.join(src_files[:2])})",
            "source_format": chosen_blocks[0]["source_format"],
            "size_bytes": len(md_draft.encode("utf-8")),
            "page_count": chosen_blocks[0].get("page_count"),
            "concept_path": concept_path,
            "domain_dir": meta["subfolder"],
            "explicit_domain": meta["subfolder"],
            "title": fm["title"],
            "concept_type": fm["type"],
            "effective_from": meta["effective_from"],
            "date_origin": meta["date_origin"],
            "is_future_date": meta["is_future_date"],
            "stale_after": meta["stale_after"],
            "author": meta["author"],
            "source_url": meta["source_url"],
            "source_title": meta["source_title"],
            "status": meta["status"],
            "superseded_by": meta["superseded_by"],
            "tags": meta["tags"],
            "custom_metadata": meta["custom_metadata"],
            "raw_excerpt": body_text[:1200],
            "markdown_draft": md_draft,
            "steps_trace": [
                {
                    "stage": "1. Topic & Size-Bounded Grouping",
                    "detail": (
                        f"Grouped {len(block_ids)} verbatim block(s) ({', '.join(block_ids)}) "
                        f"-> {tok_count} tok (limit {size_budget.max_concept_tokens})"
                    ),
                },
                {
                    "stage": "2. Metadata Cascade",
                    "detail": (
                        f"effective_from={meta['effective_from'][:10]} ({meta['date_origin']}), "
                        f"author='{meta['author']}', tags={meta['tags'] or ['none']}"
                    ),
                },
                {
                    "stage": "3. Structure Detection",
                    "detail": f"Preserved {len(headings)} heading(s) & {len(kv_bullets)} Key: Value spec(s)",
                },
                {
                    "stage": "4. Semantic Folder Routing",
                    "detail": f"Placed in '{meta['subfolder']}/' -> {concept_path}",
                },
            ],
            "headings": headings,
            "kv_bullets": kv_bullets,
            "cel_params": {},
            "okf_tokens": tok_count,
            "vanilla_chunks": [],
            "warnings": warnings,
        }

        plan_obj = ProposedConceptPlan(
            concept_id=concept_id,
            concept_path=concept_path,
            subfolder=meta["subfolder"],
            slug=final_slug,
            title=fm["title"],
            concept_type=fm["type"],
            description=description,
            tags=meta["tags"],
            block_ids=block_ids,
            source_files=src_files,
            token_count=tok_count,
            size_health=size_health,
            effective_from=meta["effective_from"],
            date_origin=meta["date_origin"],
            is_future_date=meta["is_future_date"],
            stale_after=meta["stale_after"],
            author=meta["author"],
            source_url=meta["source_url"],
            source_title=meta["source_title"],
            status=meta["status"],
            superseded_by=meta["superseded_by"],
            custom_metadata=meta["custom_metadata"],
            warnings=warnings,
            quality_flag=q_flag,
            quality_reason=q_reason,
            recommended_include=(False if explicitly_excluded else rec_include),
            body_preview=body_text[:500],
        )
        kept_candidates.append((trace_obj, plan_obj, is_discarded))

    # Safety guard: if auto_drop_empty (not explicit user exclusion) would wipe out every concept, keep all
    non_discarded = [x for x in kept_candidates if not x[2]]
    explicit_all_excluded = bool(excluded_set) and all(
        (p.concept_id in excluded_set or p.concept_path in excluded_set)
        for _, p, _ in kept_candidates
    )
    if not is_preview and not non_discarded and not explicit_all_excluded and kept_candidates:
        kept_candidates = [(t, p, False) for t, p, _ in kept_candidates]

    for trace_obj, plan_obj, is_discarded in kept_candidates:
        if is_preview:
            concept_plans.append(plan_obj)
            total_tokens += plan_obj.token_count
            max_tokens_seen = max(max_tokens_seen, plan_obj.token_count)
            if not is_discarded:
                assembled_traces.append(trace_obj)
            else:
                discarded_count += 1
        else:
            if is_discarded:
                discarded_count += 1
                continue
            assembled_traces.append(trace_obj)
            concept_plans.append(plan_obj)
            total_tokens += plan_obj.token_count
            max_tokens_seen = max(max_tokens_seen, plan_obj.token_count)

    avg_tokens = round(total_tokens / max(1, len(concept_plans)), 1)
    report = BundleAnalysisReport(
        mode=mode,
        rationale=rationale,
        warning=warning,
        architect_model_used=architect_model_used,
        embedding_clustering_used=embedding_used,
        input_file_count=len(base_traces),
        total_blocks=len(all_blocks),
        proposed_concept_count=len(concept_plans),
        low_value_count=low_value_count,
        discarded_count=discarded_count,
        directories=sorted({c.subfolder for c in concept_plans}),
        size_budget=size_budget,
        max_tokens_observed=max_tokens_seen,
        avg_tokens_observed=avg_tokens,
        oversized_splits_applied=oversized_splits,
        inferred_date_count=inferred_count,
        future_date_count=future_count,
        concepts=concept_plans,
    )
    return assembled_traces, report
