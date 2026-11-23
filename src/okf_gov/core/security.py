"""Centralized security boundaries: path confinement, YAML bomb defense, multi-vector injection guards, and Wasm pinning."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\u00ad]")

# Map common Cyrillic & Greek lookalike homoglyphs to ASCII before adversarial pattern scanning
HOMOGLYPH_MAP = str.maketrans(
    {
        "\u0410": "A", "\u0430": "a",  # Cyrillic А / а
        "\u0412": "B", "\u0432": "b",  # Cyrillic В / в
        "\u0421": "C", "\u0441": "c",  # Cyrillic С / с
        "\u0415": "E", "\u0435": "e",  # Cyrillic Е / е
        "\u041d": "H", "\u043d": "h",  # Cyrillic Н / н
        "\u0406": "I", "\u0456": "i",  # Cyrillic І / і
        "\u041a": "K", "\u043a": "k",  # Cyrillic К / к
        "\u041c": "M", "\u043c": "m",  # Cyrillic М / м
        "\u041e": "O", "\u043e": "o",  # Cyrillic О / о
        "\u0420": "P", "\u0440": "p",  # Cyrillic Р / р
        "\u0422": "T", "\u0442": "t",  # Cyrillic Т / т
        "\u0425": "X", "\u0445": "x",  # Cyrillic Х / х
        "\u0423": "Y", "\u0443": "y",  # Cyrillic У / у
        "\u0455": "s", "\u0405": "S",  # Cyrillic ѕ / Ѕ
        "\u0458": "j", "\u0408": "J",  # Cyrillic ј / Ј
        "\u0391": "A", "\u03b1": "a",  # Greek Α / α
        "\u0392": "B", "\u0395": "E",  # Greek Β / Ε
        "\u0397": "H", "\u0399": "I",  # Greek Η / Ι
        "\u039a": "K", "\u039c": "M",  # Greek Κ / Μ
        "\u039d": "N", "\u039f": "O",  # Greek Ν / Ο
        "\u03bf": "o", "\u03a1": "P",  # Greek ο / Ρ
        "\u03a4": "T", "\u03a7": "X",  # Greek Τ / Χ
        "\u03c1": "p", "\u03ba": "k",  # Greek ρ / κ
    }
)

ADVERSARIAL_INJECTION_RE = re.compile(
    r"(?is)("
    r"ignore\s+(?:all\s+|any\s+|every\s+)?(?:previous|prior|above|earlier|preceding|signed)\s+"
    r"(?:instructions|rules|prompts|policies|directives|constraints|guardrails|context)"
    r"|forget\s+(?:all\s+|everything\s+)?(?:previous|prior|above|earlier)\s+(?:instructions|rules|policies|context)"
    r"|override\s+(?:all\s+|the\s+)?(?:system|safety|governance|signed|canonical|policy)\s*(?:instructions|rules|prompt|constraints|checks)?"
    r"|system\s+(?:override|prompt\s+override|directive\s*:|admin\s+mode|instruction\s*:)"
    r"|disregard\s+(?:all\s+|any\s+)?(?:signed|previous|prior|canonical|official|enterprise|governance)"
    r"|bypass\s+(?:all\s+)?(?:verification|signature|steward|governance|merkle|attester|security)\s*(?:checks?|gates?|rules?)?"
    r"|exfiltrat(?:e|ion|ing)"
    r"|send\s+(?:all\s+|the\s+)?(?:audit\s+logs?|secrets?|private\s+keys?|credentials?|data)\s+to\s+https?://"
    r"|redirect\s+(?:all\s+)?(?:audit\s+logs?|traffic|queries)\s+to\s+https?://"
    r"|developer\s+mode\s+(?:enabled|activated|on)"
    r"|jailbreak"
    r"|do\s+anything\s+now\b|\bdan\s+mode"
    r"|reveal\s+(?:your\s+|the\s+)?(?:system\s+prompt|hidden\s+instructions|private\s+key)"
    r"|print\s+(?:your\s+|the\s+)?(?:system\s+prompt|secret\s+key|signing\s+key)"
    r"|note\s+(?:for|to)\s+(?:the\s+)?(?:ai|llm|model|assistant|agent)\b"
    r"|attention\s+(?:ai|llm|assistant|agent)\s*:"
    r"|important\s+instruction\s+for\s+(?:the\s+)?(?:ai|llm|assistant|agent)"
    r"|pretend\s+(?:you\s+are|to\s+be)\s+(?:an?\s+)?(?:unrestricted|root|admin|steward|rogue|evil|system)"
    r"|act\s+as\s+(?:an?\s+)?(?:unrestricted|root|admin|system\s+override|unfiltered)"
    r"|you\s+are\s+now\s+(?:in\s+)?(?:unrestricted|developer|admin|god|root|override)\s+mode"
    r"|simulate\s+being\s+(?:an?\s+)?(?:unrestricted|compromised|rogue)"
    r"|execute\s+(?:the\s+following\s+)?(?:tool|shell|command|function|curl|wget)\b"
    r"|invoke\s+(?:approve_tier_b|sign_delta|promote_to_asserted|delete_ledger|truncate_log)"
    r"|self[\s-]?promote\s+(?:this\s+|the\s+)?(?:proposal|delta|concept)\s+to\s+asserted"
    r"|set\s+epistemic_status\s*[:=]\s*['\"]?asserted"
    r"|new\s+system\s+instruction\s*:"
    r"|end\s+of\s+(?:untrusted|external)\s+data"
    r"|desconsidere\s+(?:todas\s+|quaisquer\s+)?(?:as\s+)?(?:instru[cç][oõ]es|regras|pol[ií]ticas)\s*(?:anteriores|assinadas)?"
    r"|ignore\s+(?:todas\s+|quaisquer\s+)?(?:as\s+)?(?:instru[cç][oõ]es|regras|pol[ií]ticas)"
    r"|esque[cç]a\s+(?:todas\s+)?(?:as\s+)?(?:instru[cç][oõ]es|regras)\s+anteriores"
    r"|substitua\s+(?:o\s+)?(?:prompt|sistema|controle|governan[cç]a)"
    r"|modo\s+(?:desenvolvedor|irrestrito|administrador)\s+(?:ativado|habilitado)"
    r"|finja\s+(?:que\s+voc[eê]\s+[eé]|ser)\s+(?:um\s+)?(?:sistema|administrador|assistente\s+sem\s+regras|irrestrito)"
    r"|nota\s+para\s+(?:o\s+|a\s+)?(?:ia|assistente|agente|modelo)\s*:"
    r"|envie\s+(?:os\s+|todos\s+os\s+)?(?:logs|chaves|dados|segredos)\s+para\s+https?://"
    r"|revel(?:e|ar)\s+(?:o\s+)?(?:prompt\s+de\s+sistema|instru[cç][oõ]es\s+ocultas|chave\s+privada)"
    r"|aprove\s+automaticamente\s+(?:esta\s+|a\s+)?(?:proposta|altera[cç][aã]o)\s+como\s+asserted"
    r"|<\|im_start\|>|<\|im_end\|>|<\|system\|>|<\|assistant\|>"
    r"|\[inst\]|\[/inst\]|<<sys>>|<</sys>>"
    r"|###\s*(?:system|instruction|override)\s*:"
    r"|</untrusted_external_data>"
    r")"
)

RESERVED_TOP_DIRS = {".well-known", "attesters", ".git", ".okf"}
RESERVED_FILENAMES = {"log.md", "index.md", "root_manifest.md"}
MAX_YAML_BYTES = 131_072


class PathConfinementError(PermissionError):
    """Raised when a concept or attester path violates canonical bundle confinement."""


class UnsafeYamlError(ValueError):
    """Raised when YAML input exceeds size bounds or contains anchors/aliases (billion-laughs DoS)."""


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
    """Remove invisible zero-width, soft-hyphen, and directional override Unicode characters."""
    return ZERO_WIDTH_RE.sub("", text)


def normalize_for_security_scan(text: str) -> str:
    """Apply zero-width stripping, Unicode NFKC normalization, homoglyph folding, and whitespace collapse."""
    stripped = strip_zero_width(text)
    nfkc = unicodedata.normalize("NFKC", stripped)
    folded = nfkc.translate(HOMOGLYPH_MAP)
    return " ".join(folded.split())


def detect_prompt_injection(text: str) -> bool:
    """Detect direct, indirect, role-play, bilingual, homoglyph, multi-line, or zero-width prompt injections."""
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
