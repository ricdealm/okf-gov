"""Generalizable, schema-driven deterministic ``index.md`` template renderer & Tier A AST verifier."""

from __future__ import annotations

import re
import string
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator
import yaml

from okf_gov.core.models import BundleRootMetadata, ConceptNode, compute_trust_tier
from okf_gov.core.security import safe_load_yaml_no_aliases

_INDEX_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)

INDEX_TEMPLATE_REL_PATH = ".okf/index_template.yaml"

ALLOWED_ROOT_FIELDS = {
    "canonical_domain",
    "directory_count",
    "concept_count",
    "entries",
}
ALLOWED_ROOT_ENTRY_FIELDS = {
    "dir_name",
    "concept_count",
    "preview_titles",
    "unique_types",
    "unique_tags",
    "tags_suffix",
}
ALLOWED_DIR_FIELDS = {
    "canonical_domain",
    "dir_name",
    "concept_count",
    "entries",
}
ALLOWED_CONCEPT_ENTRY_FIELDS = {
    "path",
    "filename",
    "dir_name",
    "title",
    "type",
    "status",
    "stale_after",
    "tags",
    "tags_suffix",
    "trust_tier",
    "description",
    "description_suffix",
}

ALLOWED_SORT_KEYS = {"path", "title", "type", "status", "filename"}


class UnsafeTemplateError(ValueError):
    """Raised when an index template attempts arbitrary attribute/index traversal or disallowed fields."""


class _SafePlaceholderFormatter(string.Formatter):
    """Restricted string formatter permitting only explicit flat placeholder keys (zero code execution)."""

    def __init__(self, allowed_fields: set[str], *, allow_fm_prefix: bool = False) -> None:
        super().__init__()
        self._allowed_fields = allowed_fields
        self._allow_fm_prefix = allow_fm_prefix

    def get_field(self, field_name: str, args: Any, kwargs: Any) -> tuple[Any, str]:
        if "[" in field_name or "]" in field_name or "!" in field_name:
            raise UnsafeTemplateError(f"Disallowed template expression: {field_name!r}")
        if field_name in self._allowed_fields:
            return kwargs[field_name], field_name
        if self._allow_fm_prefix and field_name.startswith("fm."):
            subkey = field_name[3:]
            if "." in subkey or subkey.startswith("_") or not subkey:
                raise UnsafeTemplateError(f"Disallowed frontmatter placeholder: {field_name!r}")
            fm_map = kwargs.get("_fm_scalars", {})
            return fm_map.get(subkey, ""), field_name
        raise UnsafeTemplateError(
            f"Template placeholder {field_name!r} is not in the verified metadata whitelist"
        )

    def convert_field(self, value: Any, conversion: str | None) -> Any:
        if conversion is not None:
            raise UnsafeTemplateError("Format conversions (!r/!s/!a) are disabled in index templates")
        return value


def _validate_template_placeholders(
    template: str, allowed_fields: set[str], *, allow_fm_prefix: bool = False
) -> str:
    formatter = _SafePlaceholderFormatter(allowed_fields, allow_fm_prefix=allow_fm_prefix)
    for _, field_name, _, conversion in formatter.parse(template):
        if conversion is not None:
            raise UnsafeTemplateError("Format conversions are disabled in index templates")
        if field_name is None:
            continue
        if "[" in field_name or "]" in field_name:
            raise UnsafeTemplateError(f"Disallowed template syntax in {field_name!r}")
        if field_name in allowed_fields:
            continue
        if allow_fm_prefix and field_name.startswith("fm."):
            subkey = field_name[3:]
            if "." not in subkey and subkey and not subkey.startswith("_"):
                continue
        raise UnsafeTemplateError(
            f"Template placeholder {field_name!r} is not allowed; permitted: {sorted(allowed_fields)}"
        )
    return template


class IndexTemplateSpec(BaseModel):
    """Repository-configurable declarative specification for deterministic ``index.md`` generation.

    Any OKF-Gov repository may supply ``.okf/index_template.yaml`` to customize layout, language,
    or visible frontmatter fields without hardcoding domain-specific strings in tooling.
    Modifying ``.okf/index_template.yaml`` itself always escalates to Tier B Steward review.
    """

    version: int = 1
    okf_version: str = "0.3"
    include_root_frontmatter: bool = True
    bundle_title: str = ""
    bundle_description: str = ""
    bundle_license: str = ""
    sort_by: list[str] = Field(default_factory=lambda: ["path"])
    max_root_preview_items: int = Field(default=12, ge=1, le=200)
    max_root_tags: int = Field(default=20, ge=0, le=200)
    root_template: str = (
        "# {canonical_domain} — Knowledge Index\n\n"
        "Progressive-disclosure index ({concept_count} verified concepts across {directory_count} directories).\n\n"
        "## Directories\n"
        "{entries}\n"
    )
    root_entry_template: str = (
        "- [{dir_name}/index.md]({dir_name}/index.md) — "
        "{concept_count} concepts ({preview_titles}){tags_suffix}"
    )
    directory_template: str = (
        "# `{dir_name}/` Directory Index\n\n"
        "## Concepts ({concept_count})\n"
        "{entries}\n"
    )
    concept_entry_template: str = (
        "- [{title}]({filename}) — {type} | status: {status}{tags_suffix}{description_suffix}"
    )

    @field_validator("sort_by")
    @classmethod
    def _validate_sort_by(cls, value: list[str]) -> list[str]:
        if not value:
            return ["path"]
        for key in value:
            if key not in ALLOWED_SORT_KEYS:
                raise UnsafeTemplateError(
                    f"Unsupported sort_by key {key!r}; allowed: {sorted(ALLOWED_SORT_KEYS)}"
                )
        return value

    @field_validator("root_template")
    @classmethod
    def _validate_root_tpl(cls, value: str) -> str:
        return _validate_template_placeholders(value, ALLOWED_ROOT_FIELDS)

    @field_validator("root_entry_template")
    @classmethod
    def _validate_root_entry_tpl(cls, value: str) -> str:
        return _validate_template_placeholders(value, ALLOWED_ROOT_ENTRY_FIELDS)

    @field_validator("directory_template")
    @classmethod
    def _validate_dir_tpl(cls, value: str) -> str:
        return _validate_template_placeholders(value, ALLOWED_DIR_FIELDS)

    @field_validator("concept_entry_template")
    @classmethod
    def _validate_concept_entry_tpl(cls, value: str) -> str:
        return _validate_template_placeholders(
            value, ALLOWED_CONCEPT_ENTRY_FIELDS, allow_fm_prefix=True
        )


def parse_root_index_metadata(raw_text: str) -> BundleRootMetadata | None:
    """Parse optional OKF v0.3 YAML frontmatter from bundle-root ``index.md``."""
    match = _INDEX_FRONTMATTER_RE.match((raw_text or "").replace("\r\n", "\n"))
    if not match:
        return None
    data = safe_load_yaml_no_aliases(match.group(1)) or {}
    if not isinstance(data, dict):
        return None
    return BundleRootMetadata.model_validate(data)


def load_index_template_spec(bundle_dir: Path | None = None) -> IndexTemplateSpec:
    """Load repository-specific ``.okf/index_template.yaml`` if present, else neutral OKF v0.3 default."""
    if bundle_dir is not None:
        tpl_path = bundle_dir / INDEX_TEMPLATE_REL_PATH
        if tpl_path.exists():
            raw = safe_load_yaml_no_aliases(tpl_path.read_text(encoding="utf-8")) or {}
            return IndexTemplateSpec.model_validate(raw)
    return IndexTemplateSpec()


def _extract_scalar_frontmatter(node: ConceptNode) -> dict[str, str]:
    dumped = node.frontmatter.model_dump(mode="json", exclude_none=True)
    scalars: dict[str, str] = {}
    for k, v in dumped.items():
        if isinstance(v, (str, int, float, bool)):
            scalars[k] = str(v)
    return scalars


def _sort_nodes(nodes: list[ConceptNode], sort_by: list[str]) -> list[ConceptNode]:
    def _key(node: ConceptNode) -> tuple[str, ...]:
        parts: list[str] = []
        for field_name in sort_by:
            if field_name == "path":
                parts.append(node.path)
            elif field_name == "filename":
                parts.append(Path(node.path).name)
            elif field_name == "title":
                parts.append((node.frontmatter.title or Path(node.path).stem).lower())
            elif field_name == "type":
                parts.append(node.frontmatter.type.lower())
            elif field_name == "status":
                parts.append(node.frontmatter.status.lower())
        parts.append(node.path)
        return tuple(parts)

    return sorted(nodes, key=_key)


def _format_concept_entry(node: ConceptNode, spec: IndexTemplateSpec) -> str:
    formatter = _SafePlaceholderFormatter(ALLOWED_CONCEPT_ENTRY_FIELDS, allow_fm_prefix=True)
    tags_sorted = sorted(node.frontmatter.tags)
    tags_str = ", ".join(tags_sorted)
    tags_suffix = f" | tags: [{tags_str}]" if tags_sorted else ""
    dir_name = Path(node.path).parts[0] if len(Path(node.path).parts) > 1 else "root"
    title = node.frontmatter.title or Path(node.path).stem.replace("_", " ").title()
    desc_clean = re.sub(r"\s+", " ", (node.frontmatter.description or "").strip())[:160]
    description_suffix = f" — {desc_clean}" if desc_clean else ""
    return formatter.format(
        spec.concept_entry_template,
        path=node.path,
        filename=Path(node.path).name,
        dir_name=dir_name,
        title=title,
        type=node.frontmatter.type,
        status=node.frontmatter.status,
        stale_after=node.frontmatter.stale_after or "",
        tags=tags_str,
        tags_suffix=tags_suffix,
        trust_tier=compute_trust_tier(node.frontmatter).value,
        description=node.frontmatter.description or "",
        description_suffix=description_suffix,
        _fm_scalars=_extract_scalar_frontmatter(node),
    )


def render_directory_index(
    dir_name: str,
    nodes: list[ConceptNode],
    *,
    canonical_domain: str = "local.okf",
    template_spec: IndexTemplateSpec | None = None,
) -> str:
    """Deterministically render ``<dir_name>/index.md`` strictly from verified concept metadata."""
    spec = template_spec or IndexTemplateSpec()
    ordered = _sort_nodes(nodes, spec.sort_by)
    entries = "\n".join(_format_concept_entry(node, spec) for node in ordered)
    formatter = _SafePlaceholderFormatter(ALLOWED_DIR_FIELDS)
    rendered = formatter.format(
        spec.directory_template,
        canonical_domain=canonical_domain,
        dir_name=dir_name,
        concept_count=len(ordered),
        entries=entries,
    )
    return rendered.replace("\r\n", "\n").rstrip() + "\n"


def render_root_index(
    segment_map: dict[str, list[ConceptNode]],
    *,
    canonical_domain: str = "local.okf",
    template_spec: IndexTemplateSpec | None = None,
) -> str:
    """Deterministically render root ``index.md`` strictly from verified concept metadata."""
    spec = template_spec or IndexTemplateSpec()
    entry_formatter = _SafePlaceholderFormatter(ALLOWED_ROOT_ENTRY_FIELDS)
    root_formatter = _SafePlaceholderFormatter(ALLOWED_ROOT_FIELDS)

    entry_lines: list[str] = []
    total_concepts = 0
    for dir_name, dir_nodes in sorted(segment_map.items()):
        ordered = _sort_nodes(dir_nodes, spec.sort_by)
        total_concepts += len(ordered)
        titles_list = [
            (n.frontmatter.title or Path(n.path).stem.replace("_", " ").title())
            for n in ordered[: spec.max_root_preview_items]
        ]
        preview_titles = ", ".join(titles_list)
        if len(ordered) > spec.max_root_preview_items:
            preview_titles += f", ... (+{len(ordered) - spec.max_root_preview_items} more)"
        unique_types = ", ".join(sorted({n.frontmatter.type for n in ordered}))
        tags_sorted = sorted({tag for n in ordered for tag in n.frontmatter.tags})
        if spec.max_root_tags > 0:
            tags_sorted = tags_sorted[: spec.max_root_tags]
        else:
            tags_sorted = []
        unique_tags = ", ".join(tags_sorted)
        tags_suffix = f" | topics: [{unique_tags}]" if unique_tags else ""
        entry_lines.append(
            entry_formatter.format(
                spec.root_entry_template,
                dir_name=dir_name,
                concept_count=len(ordered),
                preview_titles=preview_titles,
                unique_types=unique_types,
                unique_tags=unique_tags,
                tags_suffix=tags_suffix,
            )
        )

    rendered = root_formatter.format(
        spec.root_template,
        canonical_domain=canonical_domain,
        directory_count=len(segment_map),
        concept_count=total_concepts,
        entries="\n".join(entry_lines),
    )
    body_text = rendered.replace("\r\n", "\n").rstrip() + "\n"
    if spec.include_root_frontmatter and spec.okf_version:
        root_fm: dict[str, Any] = {
            "okf_version": str(spec.okf_version),
            "title": spec.bundle_title.strip() or f"{canonical_domain} Knowledge Bundle",
            "description": spec.bundle_description.strip()
            or f"Governed OKF v{spec.okf_version} knowledge bundle for {canonical_domain}.",
        }
        if spec.bundle_license.strip():
            root_fm["license"] = spec.bundle_license.strip()
        fm_yaml = yaml.safe_dump(root_fm, sort_keys=False, allow_unicode=True).strip()
        return f"---\n{fm_yaml}\n---\n\n{body_text}"
    return body_text


def _group_by_directory(nodes: dict[str, ConceptNode]) -> dict[str, list[ConceptNode]]:
    segment_map: dict[str, list[ConceptNode]] = {}
    for path, node in sorted(nodes.items()):
        parts = Path(path).parts
        dir_name = parts[0] if len(parts) > 1 else "root"
        segment_map.setdefault(dir_name, []).append(node)
    return segment_map


def build_index_texts(
    nodes: dict[str, ConceptNode],
    *,
    canonical_domain: str = "local.okf",
    template_spec: IndexTemplateSpec | None = None,
) -> dict[str, str]:
    """Build deterministic root ``index.md``, per-directory ``<dir>/index.md``, and per-node summaries."""
    spec = template_spec or IndexTemplateSpec()
    segment_map = _group_by_directory(nodes)

    summaries: dict[str, str] = {}
    for dir_name, dir_nodes in sorted(segment_map.items()):
        summaries[f"{dir_name}/index.md"] = render_directory_index(
            dir_name,
            dir_nodes,
            canonical_domain=canonical_domain,
            template_spec=spec,
        )
        for node in _sort_nodes(dir_nodes, spec.sort_by):
            summaries[node.path] = _format_concept_entry(node, spec)

    summaries["index.md"] = render_root_index(
        segment_map,
        canonical_domain=canonical_domain,
        template_spec=spec,
    )
    return summaries


def write_progressive_indexes(
    bundle_dir: Path,
    nodes: dict[str, ConceptNode],
    *,
    canonical_domain: str = "local.okf",
    template_spec: IndexTemplateSpec | None = None,
) -> dict[str, str]:
    """Render and persist deterministic ``index.md`` files on disk using ``template_spec``."""
    spec = template_spec or load_index_template_spec(bundle_dir)
    summaries = build_index_texts(
        nodes, canonical_domain=canonical_domain, template_spec=spec
    )
    for key, text in summaries.items():
        if key == "index.md" or key.endswith("/index.md"):
            out_path = bundle_dir / key
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
    return summaries


def _normalize_index_lines(text: str) -> str:
    return "\n".join(
        line.rstrip() for line in text.replace("\r\n", "\n").strip().splitlines()
    )


def is_template_only_index_update(
    index_rel_path: str,
    verified_nodes: dict[str, ConceptNode],
    candidate_index_text: str,
    *,
    canonical_domain: str = "local.okf",
    template_spec: IndexTemplateSpec | None = None,
) -> bool:
    """Verify deterministically that a proposed ``index.md`` matches the repository template verbatim.

    - Supports both root ``index.md`` and ``<dir>/index.md``.
    - Returns ``True`` iff ``candidate_index_text`` equals the exact deterministic projection of
      already-verified concepts under ``template_spec`` (zero free-text edits, zero unsigned links).
    """
    spec = template_spec or IndexTemplateSpec()
    cleaned = index_rel_path.strip().lstrip("/")
    if cleaned == "index.md":
        expected = render_root_index(
            _group_by_directory(verified_nodes),
            canonical_domain=canonical_domain,
            template_spec=spec,
        )
    elif cleaned.endswith("/index.md"):
        dir_name = cleaned.removesuffix("/index.md")
        dir_nodes = [
            node
            for path, node in sorted(verified_nodes.items())
            if Path(path).parts and Path(path).parts[0] == dir_name
        ]
        expected = render_directory_index(
            dir_name,
            dir_nodes,
            canonical_domain=canonical_domain,
            template_spec=spec,
        )
    else:
        return False

    return _normalize_index_lines(expected) == _normalize_index_lines(candidate_index_text)
