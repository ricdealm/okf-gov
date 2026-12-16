"""Unified OKF v0.3 §6.2 path & hyperlink resolution with RFC 3986 percent-decoding and escape guards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal
from urllib.parse import quote, unquote

_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass(frozen=True)
class ResolvedOkfPath:
    """Result of resolving a path or Markdown hyperlink target under OKF v0.3 §6.2 rules."""

    raw: str
    kind: Literal["external_uri", "bundle_root", "file_relative"]
    resolved_posix: str | None
    fragment: str | None
    escaped_root: bool = False


def _normalize_posix_segments(raw_segments: list[str]) -> tuple[str | None, bool]:
    """Resolve ``.`` and ``..`` segments, returning ``(normalized_posix, escaped_root)``."""
    stack: list[str] = []
    for seg in raw_segments:
        if seg in ("", "."):
            continue
        if seg == "..":
            if not stack:
                return None, True
            stack.pop()
        else:
            stack.append(seg)
    return "/".join(stack), False


def resolve_okf_path(source_concept_path: str, raw_target: str) -> ResolvedOkfPath:
    """Resolve a Markdown link or frontmatter path field per OKF v0.3 §6.2.

    - Targets with a URI scheme (e.g. ``https:``, ``http:``, ``mailto:``, ``urn:``) are external URIs.
    - Targets starting with ``/`` resolve from the bundle root.
    - Bare relative targets resolve strictly from the containing file's own directory.
    - Percent-encoded segments (e.g. ``%20``) are decoded per RFC 3986.
    - Any ``..`` traversal escaping above the bundle root sets ``escaped_root=True`` fail-closed.
    """
    cleaned = (raw_target or "").strip()
    if not cleaned:
        return ResolvedOkfPath(
            raw=raw_target,
            kind="file_relative",
            resolved_posix="",
            fragment=None,
            escaped_root=False,
        )

    if _URI_SCHEME_RE.match(cleaned):
        return ResolvedOkfPath(
            raw=raw_target,
            kind="external_uri",
            resolved_posix=None,
            fragment=None,
            escaped_root=False,
        )

    if "#" in cleaned:
        path_part, frag = cleaned.split("#", 1)
    else:
        path_part, frag = cleaned, None

    decoded = unquote(path_part).replace("\\", "/").strip()
    if not decoded and frag is not None:
        # Same-document anchor link (#section)
        src_norm = PurePosixPath(source_concept_path.replace("\\", "/").lstrip("/")).as_posix()
        return ResolvedOkfPath(
            raw=raw_target,
            kind="file_relative",
            resolved_posix=src_norm,
            fragment=frag,
            escaped_root=False,
        )

    if decoded.startswith("/"):
        norm, escaped = _normalize_posix_segments(decoded.lstrip("/").split("/"))
        return ResolvedOkfPath(
            raw=raw_target,
            kind="bundle_root",
            resolved_posix=norm,
            fragment=frag,
            escaped_root=escaped,
        )

    src_parent = PurePosixPath(source_concept_path.replace("\\", "/").lstrip("/")).parent
    base_parts = list(src_parent.parts) if src_parent.parts not in ((), (".",)) else []
    norm, escaped = _normalize_posix_segments(base_parts + decoded.split("/"))
    return ResolvedOkfPath(
        raw=raw_target,
        kind="file_relative",
        resolved_posix=norm,
        fragment=frag,
        escaped_root=escaped,
    )


def detect_legacy_v02_root_fallback(
    source_concept_path: str,
    raw_target: str,
    known_paths: set[str],
) -> str | None:
    """Detect a legacy v0.2 bare path that fails file-local resolution but matches a bundle-root path."""
    resolved = resolve_okf_path(source_concept_path, raw_target)
    if resolved.kind != "file_relative" or resolved.escaped_root:
        return None
    if resolved.resolved_posix and resolved.resolved_posix in known_paths:
        return None
    path_only = unquote((raw_target or "").split("#", 1)[0]).replace("\\", "/").strip().lstrip("./")
    if path_only and path_only in known_paths:
        return path_only
    return None


def encode_portable_relative_link(from_concept: str, to_concept: str) -> str:
    """Compute a portable RFC 3986 percent-encoded relative Markdown link from ``from_concept`` to ``to_concept``."""
    from_parts = PurePosixPath(from_concept.replace("\\", "/").lstrip("/")).parent.parts
    to_parts = PurePosixPath(to_concept.replace("\\", "/").lstrip("/")).parts
    common = 0
    for a, b in zip(from_parts, to_parts[:-1]):
        if a == b:
            common += 1
        else:
            break
    ups = [".."] * (len(from_parts) - common)
    rel_parts = ups + [quote(seg, safe="") for seg in to_parts[common:]]
    return "/".join(rel_parts)
