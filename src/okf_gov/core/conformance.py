"""OKF v0.3 RFC 2119 Conformance Validator, Non-Concept Classifier, and v0.2 -> v0.3 Migrator."""

from __future__ import annotations

import copy
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

from okf_gov.core.models import (
    KNOWN_CONCEPT_STATUSES,
    ActorEvent,
    BundleRootMetadata,
    ConceptFrontmatter,
    TrustTier,
    compute_trust_tier,
    normalize_actor_id,
)
from okf_gov.core.paths import (
    detect_legacy_v02_root_fallback,
    encode_portable_relative_link,
    resolve_okf_path,
)
from okf_gov.core.security import safe_load_yaml_no_aliases

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
_FOOTNOTE_DEF_RE = re.compile(r"^\s*\[\^([A-Za-z0-9._-]+)\]:", re.MULTILINE)
_FOOTNOTE_REF_RE = re.compile(r"\[\^([A-Za-z0-9._-]+)\](?!:)")
_ISO_DT_OFFSET_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
_ISO_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_STANDARD_FRONTMATTER_KEYS = frozenset(ConceptFrontmatter.model_fields.keys())


class ConformanceIssue(BaseModel):
    """Single OKF v0.3 conformance error or warning."""

    severity: Literal["error", "warning"]
    path: str
    code: str
    message: str


class ConformanceReport(BaseModel):
    """Complete OKF v0.3 conformance audit result for a bundle on disk."""

    bundle_dir: str
    okf_version: str | None = None
    conformant: bool
    strict_v03: bool = False
    concept_count: int = 0
    non_concept_files: list[str] = Field(default_factory=list)
    trust_tier_counts: dict[str, int] = Field(
        default_factory=lambda: {
            TrustTier.HUMAN_REVIEWED.value: 0,
            TrustTier.MACHINE_CONFIRMED.value: 0,
            TrustTier.UNVERIFIED.value: 0,
        }
    )
    error_count: int = 0
    warning_count: int = 0
    v03_conformance_pct: float = 100.0
    issues: list[ConformanceIssue] = Field(default_factory=list)


class MigrationFileAction(BaseModel):
    """Summary of planned or applied changes for one file during v0.2 -> v0.3 migration."""

    path: str
    changes: list[str] = Field(default_factory=list)
    delta_id: str | None = None


class MigrationReport(BaseModel):
    """Report returned by ``migrate_bundle_to_v03``."""

    bundle_dir: str
    dry_run: bool
    migrated_concepts: int = 0
    updated_files: list[MigrationFileAction] = Field(default_factory=list)
    signed_deltas: int = 0
    verified_after: bool | None = None
    verification_errors: list[str] = Field(default_factory=list)


def is_concept_markdown(raw_text: str) -> bool:
    """Return True iff ``raw_text`` has parseable YAML frontmatter with a non-empty string ``type``.

    Per OKF v0.3, Markdown files without frontmatter or without ``type`` (e.g., ``README.md``,
    ``AGENTS.md``, ``SKILL.md``) are non-concept files and must not fail bundle validation.
    """
    normalized = raw_text.replace("\r\n", "\n")
    match = _FRONTMATTER_RE.match(normalized)
    if not match:
        return False
    try:
        data = safe_load_yaml_no_aliases(match.group(1))
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    ctype = data.get("type")
    return isinstance(ctype, str) and bool(ctype.strip())


def validate_okf_timestamp(ts: str, *, allow_date_only: bool = False) -> tuple[bool, str]:
    """Validate strict ISO 8601 timestamp with explicit UTC offset (``Z`` or ``±HH:MM``)."""
    raw = (ts or "").strip()
    if not raw:
        return False, "empty timestamp"
    if allow_date_only and _ISO_DATE_ONLY_RE.match(raw):
        try:
            datetime.strptime(raw, "%Y-%m-%d")
            return True, "ok"
        except ValueError as exc:
            return False, str(exc)
    if not _ISO_DT_OFFSET_RE.match(raw):
        return (
            False,
            f"timestamp {raw!r} must be ISO 8601 with explicit UTC offset ('Z' or '±HH:MM')",
        )
    try:
        norm = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        datetime.fromisoformat(norm)
        return True, "ok"
    except ValueError as exc:
        return False, str(exc)


def _strip_code_fences(body: str) -> str:
    out_lines: list[str] = []
    in_fence = False
    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out_lines.append(line)
    return "\n".join(out_lines)


def extract_footnote_citations(body: str) -> set[str]:
    """Extract inline ``[^id]`` footnote citation keys from Markdown body outside code fences."""
    cleaned = _strip_code_fences(body)
    cleaned = _FOOTNOTE_DEF_RE.sub("", cleaned)
    return set(_FOOTNOTE_REF_RE.findall(cleaned))


def _extract_body_md_links(body: str) -> list[str]:
    cleaned = _strip_code_fences(body)
    targets: list[str] = []
    for _, raw_target in _MD_LINK_RE.findall(cleaned):
        t = raw_target.strip()
        if t and t not in targets:
            targets.append(t)
    return targets


def lint_okf_bundle(bundle_dir: Path, *, strict_v03: bool = False) -> ConformanceReport:
    """Validate an OKF bundle on disk against OKF v0.3 RFC 2119 conformance rules."""
    issues: list[ConformanceIssue] = []
    non_concept_files: list[str] = []
    tier_counts = {
        TrustTier.HUMAN_REVIEWED.value: 0,
        TrustTier.MACHINE_CONFIRMED.value: 0,
        TrustTier.UNVERIFIED.value: 0,
    }
    detected_version: str | None = None

    if not bundle_dir.exists():
        issues.append(
            ConformanceIssue(
                severity="error",
                path=".",
                code="missing_bundle_dir",
                message=f"Bundle directory does not exist: {bundle_dir}",
            )
        )
        return ConformanceReport(
            bundle_dir=str(bundle_dir),
            conformant=False,
            strict_v03=strict_v03,
            error_count=1,
            v03_conformance_pct=0.0,
            issues=issues,
        )

    # 1. Check root index.md & reserved index.md / log.md rules
    root_idx = bundle_dir / "index.md"
    if not root_idx.exists():
        issues.append(
            ConformanceIssue(
                severity="error" if strict_v03 else "warning",
                path="index.md",
                code="missing_root_index",
                message="Bundle root index.md is missing.",
            )
        )
    else:
        root_raw = root_idx.read_text(encoding="utf-8").replace("\r\n", "\n")
        m_root = _FRONTMATTER_RE.match(root_raw)
        if m_root:
            try:
                root_data = safe_load_yaml_no_aliases(m_root.group(1)) or {}
                meta = BundleRootMetadata.model_validate(root_data)
                detected_version = str(meta.okf_version)
                if strict_v03 and detected_version != "0.3":
                    issues.append(
                        ConformanceIssue(
                            severity="error",
                            path="index.md",
                            code="invalid_okf_version",
                            message=f"Root index.md okf_version is {detected_version!r}, expected '0.3'.",
                        )
                    )
            except Exception as exc:
                issues.append(
                    ConformanceIssue(
                        severity="error",
                        path="index.md",
                        code="invalid_root_frontmatter",
                        message=f"Root index.md frontmatter invalid: {exc}",
                    )
                )
        else:
            issues.append(
                ConformanceIssue(
                    severity="error" if strict_v03 else "warning",
                    path="index.md",
                    code="missing_root_frontmatter",
                    message="Root index.md omits OKF v0.3 YAML frontmatter (okf_version: '0.3').",
                )
            )

    log_path = bundle_dir / "log.md"
    if log_path.exists():
        log_raw = log_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if _FRONTMATTER_RE.match(log_raw):
            issues.append(
                ConformanceIssue(
                    severity="error",
                    path="log.md",
                    code="log_has_frontmatter",
                    message="Reserved file log.md MUST NOT contain YAML frontmatter in OKF v0.3.",
                )
            )

    # Collect all non-hidden files for §6.2 path checks
    all_md_paths: list[Path] = []
    known_bundle_files: set[str] = set()
    for p in sorted(bundle_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(bundle_dir)
        if any(part.startswith(".") for part in rel.parts):
            continue
        rel_posix = rel.as_posix()
        known_bundle_files.add(rel_posix)
        if p.suffix.lower() == ".md":
            all_md_paths.append(p)

    # 2. Classify concepts vs. non-concepts and validate subdir index.md files
    parsed_concepts: dict[str, tuple[ConceptFrontmatter, str]] = {}
    concept_error_paths: set[str] = set()

    def _add_issue(sev: Literal["error", "warning"], path: str, code: str, msg: str) -> None:
        issues.append(ConformanceIssue(severity=sev, path=path, code=code, message=msg))
        if sev == "error" and path not in ("index.md", "log.md", "."):
            concept_error_paths.add(path)

    for md_path in all_md_paths:
        rel_posix = md_path.relative_to(bundle_dir).as_posix()
        raw_text = md_path.read_text(encoding="utf-8").replace("\r\n", "\n")

        if md_path.name == "log.md":
            if rel_posix != "log.md" and _FRONTMATTER_RE.match(raw_text):
                _add_issue(
                    "error",
                    rel_posix,
                    "log_has_frontmatter",
                    "log.md MUST NOT contain YAML frontmatter.",
                )
            continue

        if md_path.name == "index.md":
            if rel_posix != "index.md" and _FRONTMATTER_RE.match(raw_text):
                _add_issue(
                    "error",
                    rel_posix,
                    "subdir_index_has_frontmatter",
                    f"Subdirectory {rel_posix} MUST NOT contain YAML frontmatter in OKF v0.3.",
                )
            continue

        if not is_concept_markdown(raw_text):
            non_concept_files.append(rel_posix)
            continue

        match = _FRONTMATTER_RE.match(raw_text)
        assert match is not None
        raw_yaml, body = match.group(1), match.group(2).strip()
        try:
            data = safe_load_yaml_no_aliases(raw_yaml) or {}
            fm = ConceptFrontmatter.model_validate(data)
        except Exception as exc:
            _add_issue("error", rel_posix, "invalid_frontmatter", f"Frontmatter validation failed: {exc}")
            continue

        parsed_concepts[rel_posix] = (fm, body)
        tier = compute_trust_tier(fm)
        tier_counts[tier.value] = tier_counts.get(tier.value, 0) + 1

        # Status vocabulary check
        norm_status = fm.status.strip().lower()
        if norm_status not in KNOWN_CONCEPT_STATUSES:
            _add_issue(
                "error" if strict_v03 else "warning",
                rel_posix,
                "unknown_status",
                f"Status {fm.status!r} is not in recognized OKF lifecycle vocabulary {sorted(KNOWN_CONCEPT_STATUSES)}.",
            )
        elif strict_v03 and norm_status == "active":
            _add_issue(
                "warning",
                rel_posix,
                "legacy_v02_status",
                "OKF v0.3 prefers status 'stable' instead of legacy v0.2 'active'.",
            )

        # Timestamp checks
        if fm.stale_after:
            ok_ts, ts_err = validate_okf_timestamp(fm.stale_after, allow_date_only=True)
            if not ok_ts:
                _add_issue("error", rel_posix, "invalid_stale_after", f"Invalid stale_after: {ts_err}")

        if isinstance(fm.generated, str):
            _add_issue(
                "error" if strict_v03 else "warning",
                rel_posix,
                "legacy_generated_string",
                "OKF v0.3 recommends structured generated: {by, at} instead of a flat string.",
            )
        elif isinstance(fm.generated, ActorEvent):
            ok_ts, ts_err = validate_okf_timestamp(fm.generated.at, allow_date_only=False)
            if not ok_ts:
                _add_issue("error", rel_posix, "invalid_generated_at", f"Invalid generated.at: {ts_err}")

        if isinstance(fm.verified, str):
            _add_issue(
                "error" if strict_v03 else "warning",
                rel_posix,
                "legacy_verified_string",
                "OKF v0.3 recommends structured verified: [{by, at}] instead of a flat string.",
            )
        elif isinstance(fm.verified, ActorEvent):
            _add_issue(
                "warning",
                rel_posix,
                "verified_not_list",
                "OKF v0.3 defines verified as a list of {by, at} events.",
            )
            ok_ts, ts_err = validate_okf_timestamp(fm.verified.at, allow_date_only=False)
            if not ok_ts:
                _add_issue("error", rel_posix, "invalid_verified_at", f"Invalid verified.at: {ts_err}")
        elif isinstance(fm.verified, list):
            for idx_v, ev in enumerate(fm.verified):
                ok_ts, ts_err = validate_okf_timestamp(ev.at, allow_date_only=False)
                if not ok_ts:
                    _add_issue(
                        "error",
                        rel_posix,
                        "invalid_verified_at",
                        f"Invalid verified[{idx_v}].at: {ts_err}",
                    )

        # Sources & footnote citations
        source_ids: set[str] = set()
        for idx_s, src in enumerate(fm.sources):
            if src.id:
                source_ids.add(src.id)
            if strict_v03 and not (src.resource and src.resource.strip()):
                _add_issue(
                    "warning",
                    rel_posix,
                    "missing_source_resource",
                    f"sources[{idx_s}] omits 'resource' required by OKF v0.3.",
                )
            if src.last_modified:
                ok_ts, ts_err = validate_okf_timestamp(src.last_modified, allow_date_only=True)
                if not ok_ts:
                    _add_issue(
                        "error",
                        rel_posix,
                        "invalid_source_timestamp",
                        f"Invalid sources[{idx_s}].last_modified: {ts_err}",
                    )

        citations = extract_footnote_citations(body)
        for cid in sorted(citations):
            if cid not in source_ids and f"[^{cid}]:" not in body:
                _add_issue(
                    "warning",
                    rel_posix,
                    "unresolved_footnote_citation",
                    f"Inline citation [^{cid}] has no matching sources[].id or footnote definition.",
                )

        # Extension key convention checks
        extra_keys = set((fm.model_extra or {}).keys()) | (set(data.keys()) - _STANDARD_FRONTMATTER_KEYS)
        for k in sorted(extra_keys):
            if k.startswith("x-"):
                continue
            if k.startswith("x_"):
                _add_issue(
                    "warning",
                    rel_posix,
                    "legacy_underscore_extension_key",
                    f"Extension key {k!r} uses legacy underscore prefix; OKF v0.3 standardizes hyphenated 'x-<producer>-<name>'.",
                )
            else:
                _add_issue(
                    "warning",
                    rel_posix,
                    "non_namespaced_extension_key",
                    f"Unrecognized frontmatter key {k!r} should use the 'x-<producer>-<name>' namespace.",
                )

        # Deprecation metadata consistency
        if fm.superseded_by and norm_status != "deprecated":
            _add_issue(
                "warning",
                rel_posix,
                "superseded_by_without_deprecated_status",
                f"Concept sets superseded_by={fm.superseded_by!r} while status is {fm.status!r} (expected 'deprecated').",
            )

    # 3. Validate §6.2 paths and superseded_by chains across parsed concepts
    for rel_posix, (fm, body) in parsed_concepts.items():
        path_checks: list[tuple[str, str]] = [("body", tgt) for tgt in _extract_body_md_links(body)]
        if fm.resource:
            path_checks.append(("frontmatter.resource", fm.resource))
        if fm.superseded_by:
            path_checks.append(("frontmatter.superseded_by", fm.superseded_by))
        for sup_tgt in fm.supersedes:
            path_checks.append(("frontmatter.supersedes", sup_tgt))
        for idx_s, src in enumerate(fm.sources):
            if src.resource:
                path_checks.append((f"sources[{idx_s}].resource", src.resource))

        for field_loc, raw_tgt in path_checks:
            resolved = resolve_okf_path(rel_posix, raw_tgt)
            if resolved.kind == "external_uri":
                continue
            if resolved.escaped_root:
                _add_issue(
                    "error",
                    rel_posix,
                    "path_escapes_bundle_root",
                    f"Path {raw_tgt!r} in {field_loc} traverses above bundle root.",
                )
                continue
            target_posix = resolved.resolved_posix or ""
            if target_posix and target_posix not in known_bundle_files:
                fallback = detect_legacy_v02_root_fallback(rel_posix, raw_tgt, known_bundle_files)
                if fallback is not None:
                    _add_issue(
                        "error" if strict_v03 else "warning",
                        rel_posix,
                        "legacy_v02_root_fallback_path",
                        f"Path {raw_tgt!r} in {field_loc} relies on v0.2 bundle-root fallback; use '/{fallback}' or file-relative path.",
                    )
                else:
                    _add_issue(
                        "error",
                        rel_posix,
                        "broken_internal_link",
                        f"Target {raw_tgt!r} (resolved '{target_posix}') in {field_loc} does not exist in bundle.",
                    )

        # Cycle check for superseded_by chains
        if fm.superseded_by:
            seen = [rel_posix]
            cur_path = rel_posix
            cur_fm: ConceptFrontmatter | None = fm
            for _ in range(10):
                if cur_fm is None or not cur_fm.superseded_by:
                    break
                nxt = resolve_okf_path(cur_path, cur_fm.superseded_by)
                if nxt.kind == "external_uri" or nxt.escaped_root or not nxt.resolved_posix:
                    break
                if nxt.resolved_posix in seen:
                    _add_issue(
                        "error",
                        rel_posix,
                        "superseded_by_cycle",
                        f"Cycle detected in superseded_by chain: {' -> '.join(seen + [nxt.resolved_posix])}",
                    )
                    break
                seen.append(nxt.resolved_posix)
                cur_path = nxt.resolved_posix
                cur_pair = parsed_concepts.get(cur_path)
                cur_fm = cur_pair[0] if cur_pair else None

    err_count = sum(1 for i in issues if i.severity == "error")
    warn_count = sum(1 for i in issues if i.severity == "warning")
    total_concepts = len(parsed_concepts)
    clean_concepts = max(0, total_concepts - len(concept_error_paths))
    conformance_pct = (
        round(100.0 * clean_concepts / total_concepts, 2)
        if total_concepts > 0
        else (100.0 if err_count == 0 else 0.0)
    )

    return ConformanceReport(
        bundle_dir=str(bundle_dir),
        okf_version=detected_version,
        conformant=(err_count == 0),
        strict_v03=strict_v03,
        concept_count=total_concepts,
        non_concept_files=non_concept_files,
        trust_tier_counts=tier_counts,
        error_count=err_count,
        warning_count=warn_count,
        v03_conformance_pct=conformance_pct,
        issues=issues,
    )


def _convert_wikilinks_in_body(
    source_path: str,
    body: str,
    stem_to_paths: dict[str, list[str]],
) -> tuple[str, int]:
    converted = 0

    def _repl(match: re.Match[str]) -> str:
        nonlocal converted
        raw_target = match.group(1).strip()
        label = (match.group(2) or raw_target).strip()
        slug = Path(raw_target).stem.lower().replace(" ", "_")
        candidates = stem_to_paths.get(slug, [])
        if len(candidates) == 1:
            rel_href = encode_portable_relative_link(source_path, candidates[0])
            converted += 1
            return f"[{label}]({rel_href})"
        return match.group(0)

    return _WIKILINK_RE.sub(_repl, body), converted


def migrate_bundle_to_v03(
    bundle_dir: Path,
    *,
    dry_run: bool = True,
    portable_links: bool = False,
    migrate_x_keys: bool = False,
    sign_migration: bool = False,
    repo_config: Any | None = None,
    steward_actor: str | None = None,
) -> MigrationReport:
    """Upgrade an OKF v0.2 bundle on disk to OKF v0.3 conformance (optionally committing signed ledger deltas)."""
    from okf_gov.artifacts.builder import load_okf_bundle, verify_okf_bundle_on_disk
    from okf_gov.core.config import load_repository_config, utc_now_iso
    from okf_gov.core.crypto import derive_ed25519_keypair
    from okf_gov.core.index_builder import load_index_template_spec, write_progressive_indexes
    from okf_gov.core.ledger import serialize_concept_markdown
    from okf_gov.core.models import ConceptNode, DeltaType, GovernanceTier

    cfg = repo_config or load_repository_config()
    loaded = load_okf_bundle(bundle_dir)
    resolved_steward = steward_actor or cfg.effective_steward_actor
    now_ts = utc_now_iso()

    stem_to_paths: dict[str, list[str]] = {}
    for cpath in sorted(loaded.nodes):
        stem = Path(cpath).stem.lower().replace(" ", "_")
        stem_to_paths.setdefault(stem, []).append(cpath)

    actions: list[MigrationFileAction] = []
    migrated_nodes: dict[str, ConceptNode] = {}

    for cpath, node in sorted(loaded.nodes.items()):
        updated = node.model_copy(deep=True)
        fm = updated.frontmatter
        changes: list[str] = []

        if fm.status.strip().lower() == "active":
            fm.status = "stable"
            changes.append("status: active -> stable")

        latest_rec = loaded.ledger.latest_governing_record(cpath)
        gen_ts = (
            (fm.sources[0].last_modified if fm.sources else None)
            or (latest_rec.effective_from if latest_rec else None)
            or now_ts
        )
        if isinstance(fm.generated, str) and fm.generated.strip():
            fm.generated = ActorEvent(by=fm.generated.strip(), at=gen_ts)
            changes.append("generated: str -> {by, at}")
        elif fm.generated is None:
            fm.generated = ActorEvent(by=cfg.producer_id, at=gen_ts)
            changes.append("generated: added {by, at}")

        ver_ts = (latest_rec.recorded_at if latest_rec else None) or gen_ts
        if isinstance(fm.verified, str) and fm.verified.strip():
            fm.verified = [
                ActorEvent(
                    by=normalize_actor_id(fm.verified, default_scheme=cfg.steward_actor_scheme),
                    at=ver_ts,
                )
            ]
            changes.append("verified: str -> [{by, at}]")
        elif isinstance(fm.verified, ActorEvent):
            fm.verified = [fm.verified]
            changes.append("verified: object -> [{by, at}]")

        for idx_s, src in enumerate(fm.sources, start=1):
            if not src.id:
                src.id = f"source-{idx_s}"
                changes.append(f"sources[{idx_s - 1}].id added")
            if not src.resource:
                src.resource = f"urn:okf:source:{cpath}#source-{idx_s}"
                changes.append(f"sources[{idx_s - 1}].resource added")

        if migrate_x_keys and fm.model_extra:
            extras = copy.deepcopy(dict(fm.model_extra))
            renamed = False
            for old_k in list(extras.keys()):
                if old_k.startswith("x_"):
                    new_k = "x-okfgov-" + old_k[2:].replace("_", "-")
                    val = extras.pop(old_k)
                    extras[new_k] = val
                    if hasattr(fm, "__pydantic_extra__") and fm.__pydantic_extra__ is not None:
                        fm.__pydantic_extra__.pop(old_k, None)
                        fm.__pydantic_extra__[new_k] = val
                    changes.append(f"extension key {old_k} -> {new_k}")
                    renamed = True
            if renamed:
                pass

        if portable_links:
            new_body, conv_cnt = _convert_wikilinks_in_body(cpath, updated.body, stem_to_paths)
            if conv_cnt > 0:
                updated.body = new_body
                changes.append(f"converted {conv_cnt} wikilink(s) to portable Markdown links")

        migrated_nodes[cpath] = updated
        if changes:
            actions.append(MigrationFileAction(path=cpath, changes=changes))

    # Root index.md upgrade
    root_idx_path = bundle_dir / "index.md"
    needs_root_upgrade = True
    if root_idx_path.exists():
        m_root = _FRONTMATTER_RE.match(root_idx_path.read_text(encoding="utf-8").replace("\r\n", "\n"))
        if m_root:
            try:
                rd = yaml.safe_load(m_root.group(1)) or {}
                if str(rd.get("okf_version")) == "0.3":
                    needs_root_upgrade = False
            except Exception:
                pass
    if needs_root_upgrade:
        actions.append(
            MigrationFileAction(
                path="index.md",
                changes=["added OKF v0.3 root index.md YAML frontmatter (okf_version: '0.3')"],
            )
        )

    signed_deltas = 0
    verified_after: bool | None = None
    ver_errors: list[str] = []

    if not dry_run:
        tier_b_key = loaded.manifest.resolve_active_key_id(GovernanceTier.TIER_B)
        priv_board = None
        if sign_migration and tier_b_key:
            priv_board, _, _ = derive_ed25519_keypair(loaded.manifest.canonical_domain, tier_b_key)

        from datetime import datetime as _dt, timedelta as _td, timezone as _tz
        from okf_gov.core.ledger import parse_iso8601

        for act in actions:
            if act.path == "index.md":
                continue
            mnode = migrated_nodes[act.path]
            out_file = bundle_dir / act.path
            out_file.write_text(serialize_concept_markdown(mnode), encoding="utf-8")

            if sign_migration and priv_board is not None and tier_b_key is not None:
                prior = loaded.ledger.latest_governing_record(act.path)
                now_dt = _dt.now(_tz.utc)
                if prior is not None:
                    prior_dt = parse_iso8601(prior.effective_from)
                    eff_dt = now_dt if now_dt > prior_dt else (prior_dt + _td(seconds=1))
                else:
                    eff_dt = now_dt
                eff_iso = eff_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                rec_iso = (eff_dt + _td(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                delta_id = f"delta-v03mig-{len(loaded.ledger.records) + 1:04d}"
                rec = loaded.ledger.append_signed_delta(
                    delta_id=delta_id,
                    concept_node=mnode,
                    effective_from=eff_iso,
                    recorded_at=rec_iso,
                    governance_tier=GovernanceTier.TIER_B,
                    author=resolved_steward,
                    proposed_by=cfg.producer_id,
                    approved_by=resolved_steward,
                    rationale=f"Migrated {act.path} to OKF v0.3 conformance",
                    signing_key_id=tier_b_key,
                    private_key=priv_board,
                    manifest=loaded.manifest,
                    delta_type=DeltaType.UPSERT,
                    bundle_dir=bundle_dir,
                )
                act.delta_id = rec.delta_id
                signed_deltas += 1

        from okf_gov.core.index_builder import INDEX_TEMPLATE_REL_PATH, IndexTemplateSpec

        tpl = load_index_template_spec(bundle_dir)
        tpl.okf_version = "0.3"
        tpl.include_root_frontmatter = True
        tpl_path = bundle_dir / INDEX_TEMPLATE_REL_PATH
        if tpl == IndexTemplateSpec():
            tpl_path.unlink(missing_ok=True)
        else:
            tpl_path.parent.mkdir(parents=True, exist_ok=True)
            tpl_path.write_text(
                yaml.safe_dump(tpl.model_dump(mode="json"), sort_keys=False, allow_unicode=True),
                encoding="utf-8",
            )
        write_progressive_indexes(
            bundle_dir,
            migrated_nodes,
            canonical_domain=loaded.manifest.canonical_domain,
            template_spec=tpl,
        )
        if sign_migration:
            loaded.ledger.save(bundle_dir)
            verified_after, ver_errors = verify_okf_bundle_on_disk(
                bundle_dir, strict_working_tree=True
            )

    return MigrationReport(
        bundle_dir=str(bundle_dir),
        dry_run=dry_run,
        migrated_concepts=sum(1 for a in actions if a.path != "index.md"),
        updated_files=actions,
        signed_deltas=signed_deltas,
        verified_after=verified_after,
        verification_errors=ver_errors,
    )
