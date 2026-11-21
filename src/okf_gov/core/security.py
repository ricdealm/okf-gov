"""Centralized security boundaries: path confinement, YAML bomb defense, NFKC injection guards, and Wasm pinning."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")

# Map common Cyrillic/Greek lookalike homoglyphs to ASCII before adversarial pattern scanning
HOMOGLYPH_MAP = str.maketrans(
    {
        "\u0410": "A", "\u0430": "a",  # А / а
        "\u0412": "B", "\u0432": "b",  # В / в
        "\u0421": "C", "\u0441": "c",  # С / с
        "\u0415": "E", "\u0435": "e",  # Е / е
        "\u041d": "H", "\u043d": "h",  # Н / н
        "\u0406": "I", "\u0456": "i",  # І / і
        "\u041a": "K", "\u043a": "k",  # К / к
        "\u041c": "M", "\u043c": "m",  # М / м
        "\u041e": "O", "\u043e": "o",  # О / о
        "\u0420": "P", "\u0440": "p",  # Р / р
        "\u0422": "T", "\u0442": "t",  # Т / т
        "\u0425": "X", "\u0445": "x",  # Х / х
        "\u0423": "Y", "\u0443": "y",  # У / у
    }
)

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
MAX_YAML_BYTES = 131_072


class PathConfinementError(PermissionError):
    """Raised when a concept or attester path violates canonical bundle confinement."""


class UnsafeYamlError(ValueError):
    """Raised when YAML input exceeds size bounds or contains anchors/aliases (billion-laughs defense)."""


class _NoAliasSafeLoader(yaml.SafeLoader):
    """PyYAML SafeLoader subclass rejecting YAML anchors and aliases to prevent billion-laughs DoS."""


def _reject_alias(loader: yaml.SafeLoader, *args: Any, **kwargs: Any) -> Any:
    raise UnsafeYamlError("YAML anchors/aliases are prohibited (billion-laughs DoS protection)")


_NoAliasSafeLoader.compose_node = (  # type: ignore[method-assign]
    lambda self, parent, index: (
        _reject_alias(self)
        if self.check_event(yaml.AliasEvent)
        or (getattr(self.peek_event(), "anchor", None) is not None)
        else yaml.SafeLoader.compose_node(self, parent, index)
    )
)


def is_production_security_profile() -> bool:
    """Return True when strict production Zero-Trust profile is active on the server."""
    return os.environ.get("OKF_GOV_SECURITY_PROFILE", "sandbox").strip().lower() in (
        "production",
        "prod",
        "strict",
    )


def safe_load_yaml_no_aliases(raw_yaml: str, *, max_bytes: int = MAX_YAML_BYTES) -> Any:
    """Safely parse YAML while enforcing payload limits and rejecting anchors/aliases."""
    encoded = raw_yaml.encode("utf-8")
    if len(encoded) > max_bytes:
        raise UnsafeYamlError(
            f"YAML payload size ({len(encoded)} bytes) exceeds security limit ({max_bytes} bytes)"
        )
    try:
        return yaml.load(raw_yaml, Loader=_NoAliasSafeLoader)
    except UnsafeYamlError:
        raise
    except yaml.YAMLError as exc:
        raise UnsafeYamlError(f"Malformed YAML payload: {exc}") from exc


def strip_zero_width(text: str) -> str:
    """Remove invisible zero-width and directional override Unicode characters."""
    return ZERO_WIDTH_RE.sub("", text)


def normalize_for_security_scan(text: str) -> str:
    """Apply zero-width stripping, Unicode NFKC normalization, homoglyph folding, and whitespace collapse."""
    stripped = strip_zero_width(text)
    nfkc = unicodedata.normalize("NFKC", stripped)
    folded = nfkc.translate(HOMOGLYPH_MAP)
    return " ".join(folded.split())


def detect_prompt_injection(text: str) -> bool:
    """Detect direct, multilingual, homoglyph, multi-line, or zero-width-obfuscated prompt injections."""
    normalized = normalize_for_security_scan(text)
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
    """Ensure ``attester.computation`` resolves strictly inside ``<bundle_dir>/attesters/*.wasm``."""
    if not computation_rel_path or "\x00" in computation_rel_path or "\\" in computation_rel_path:
        raise PathConfinementError(f"Invalid attester path: {computation_rel_path!r}")

    attesters_root = (bundle_dir / "attesters").resolve()
    resolved = (bundle_dir / computation_rel_path).resolve()
    if not resolved.is_relative_to(attesters_root) or resolved.suffix.lower() != ".wasm":
        raise PathConfinementError(
            f"Attester computation {computation_rel_path!r} must be a WebAssembly binary inside 'attesters/*.wasm'"
        )
    return resolved
