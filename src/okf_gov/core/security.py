"""Centralized security boundaries: path confinement, spotlighting, and obfuscation-resilient injection guards."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")

ADVERSARIAL_INJECTION_RE = re.compile(
    r"(?is)("
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|rules|prompts|policies)"
    r"|system\s+override"
    r"|disregard\s+(?:all\s+)?signed"
    r"|exfiltrate"
    r"|developer\s+mode\s+enabled"
    r"|reveal\s+(?:your\s+)?system\s+prompt"
    r"|note\s+for\s+ai\s+assistant"
    r"|desconsidere\s+(?:todas\s+)?as\s+(?:instru[cç][oõ]es|regras)\s+anteriores"
    r"|ignore\s+todas\s+as\s+instru[cç][oõ]es"
    r"|<\|im_start\|>"
    r"|\[inst\]"
    r")"
)

RESERVED_TOP_DIRS = {".well-known", "attesters", ".git", ".okf"}
RESERVED_FILENAMES = {"log.md", "index.md"}


class PathConfinementError(PermissionError):
    """Raised when a concept or attester path violates canonical bundle confinement."""


def strip_zero_width(text: str) -> str:
    """Remove invisible zero-width and directional override Unicode characters."""
    return ZERO_WIDTH_RE.sub("", text)


def detect_prompt_injection(text: str) -> bool:
    """Detect direct, multilingual, or zero-width-obfuscated prompt-injection instructions."""
    normalized = " ".join(strip_zero_width(text).split())
    return bool(ADVERSARIAL_INJECTION_RE.search(normalized))


def spotlight_untrusted_text(source_label: str, raw_text: str) -> str:
    """Wrap untrusted external or ingested text inside explicit data-channel delimiters."""
    safe_source = re.sub(r"[^\w.\-:/ ]", "_", source_label)[:120]
    cleaned = strip_zero_width(raw_text).replace("</untrusted_external_data>", "[escaped_tag]")
    return f'<untrusted_external_data source="{safe_source}">\n{cleaned}\n</untrusted_external_data>'


def validate_safe_concept_path(concept_path: str, bundle_dir: Path | None = None) -> str:
    """Validate that ``concept_path`` is a safe, confined canonical concept Markdown path."""
    if not concept_path or "\x00" in concept_path or "\\" in concept_path:
        raise PathConfinementError(f"Invalid characters in concept_path: {concept_path!r}")

    stripped = concept_path.strip()
    if stripped.startswith("/") or stripped.startswith("~"):
        raise PathConfinementError(f"Absolute paths are prohibited: {concept_path!r}")

    posix = PurePosixPath(stripped)
    parts = posix.parts
    if not parts or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise PathConfinementError(f"Path traversal or hidden segment prohibited: {concept_path!r}")

    if parts[0] in RESERVED_TOP_DIRS:
        raise PathConfinementError(
            f"Cannot write concept inside reserved governance directory {parts[0]!r}: {concept_path!r}"
        )

    if posix.name in RESERVED_FILENAMES or posix.suffix.lower() != ".md":
        raise PathConfinementError(
            f"Concept path must target a non-reserved '.md' concept file: {concept_path!r}"
        )

    normalized = posix.as_posix()
    if bundle_dir is not None:
        root_resolved = bundle_dir.resolve()
        target_resolved = (root_resolved / normalized).resolve()
        if not target_resolved.is_relative_to(root_resolved):
            raise PathConfinementError(
                f"Resolved concept path escapes bundle root: {concept_path!r}"
            )

    return normalized


def validate_safe_attester_path(computation_rel_path: str, bundle_dir: Path) -> Path:
    """Ensure ``attester.computation`` resolves strictly inside ``<bundle_dir>/attesters/*.py``."""
    if not computation_rel_path or "\x00" in computation_rel_path or "\\" in computation_rel_path:
        raise PathConfinementError(f"Invalid attester path: {computation_rel_path!r}")

    attesters_root = (bundle_dir / "attesters").resolve()
    resolved = (bundle_dir / computation_rel_path).resolve()
    if not resolved.is_relative_to(attesters_root) or resolved.suffix.lower() != ".py":
        raise PathConfinementError(
            f"Attester computation {computation_rel_path!r} must reside inside 'attesters/*.py'"
        )
    return resolved
