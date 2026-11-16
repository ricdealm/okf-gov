"""OKF-Gov Markdown/YAML parser, Triplet extractor, and Strictly Append-Only Merkle Ledger."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from okf_gov.core.crypto import (
    GENESIS_PREV_HASH,
    canonical_concept_hash,
    compute_delta_hash,
    compute_merkle_root,
    sign_digest_hex,
    verify_delta_with_manifest,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    FieldDiff,
    GovernanceState,
    GovernanceTier,
    OkfDomainManifest,
    TemporalDeltaRecord,
    Triplet,
)

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BULLET_KV_RE = re.compile(r"^\s*[-*]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$")
DELTA_BLOCK_RE = re.compile(
    r"###\s+Delta:\s+([^\n]+)\n+```yaml\n(.*?)\n```", re.DOTALL
)


class LedgerImmutabilityError(ValueError):
    """Raised when an operation attempts to truncate or mutate historical log.md entries."""


class ConceptIntegrityError(ValueError):
    """Raised when a concept file fails SHA-256 or Merkle ledger provenance checks."""


def parse_iso8601(ts: str) -> datetime:
    """Parse an RFC 3339 / ISO 8601 timestamp string into a UTC-aware datetime."""
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def extract_relative_links(body: str) -> list[str]:
    """Extract relative Markdown hyperlinks (excluding http/https/mailto) from body."""
    links: list[str] = []
    for _, target in MD_LINK_RE.findall(body):
        cleaned = target.split("#", 1)[0].strip()
        if cleaned and not cleaned.startswith(("http://", "https://", "mailto:")):
            if cleaned not in links:
                links.append(cleaned)
    return links


def resolve_link_path(source_concept_path: str, relative_target: str) -> str:
    """Normalize a relative Markdown hyperlink from a concept file to bundle-relative POSIX path."""
    if relative_target.startswith("/"):
        return relative_target.lstrip("/")
    base_dir = Path(source_concept_path).parent
    resolved = (base_dir / relative_target).as_posix()
    # Normalize ../ segments cleanly using PurePosixPath resolution
    parts: list[str] = []
    for part in resolved.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


def extract_triplets_from_node(
    concept_path: str,
    frontmatter: ConceptFrontmatter,
    body: str,
    effective_from: str | None = None,
) -> list[Triplet]:
    """Extract structured (Subject, Predicate, Object) triplets from concept metadata & Markdown."""
    subject = frontmatter.title or Path(concept_path).stem.replace("_", " ").title()
    delta_id = frontmatter.last_delta_id or "uncommitted"
    eff = effective_from or (
        frontmatter.sources[0].last_modified
        if frontmatter.sources
        else "1970-01-01T00:00:00Z"
    )
    triplets: list[Triplet] = []

    for line in body.splitlines():
        match = BULLET_KV_RE.match(line)
        if match:
            predicate = match.group(1).strip().rstrip(":")
            raw_obj = match.group(2).strip()
            # Clean markdown links [Title](path) -> Title for readable triplet text
            clean_obj = MD_LINK_RE.sub(r"\1", raw_obj).replace("`", "")
            triplets.append(
                Triplet(
                    subject=subject,
                    predicate=predicate,
                    obj=clean_obj,
                    concept_path=concept_path,
                    canonical_domain=frontmatter.canonical_domain,
                    epistemic_status=frontmatter.epistemic_status,
                    delta_id=delta_id,
                    effective_from=eff,
                )
            )

    if frontmatter.attester and frontmatter.attester.parameters:
        existing_objs_lower = {t.obj.lower() for t in triplets}
        for k, v in frontmatter.attester.parameters.items():
            val_str = str(v)
            if any(val_str.lower() in obj for obj in existing_objs_lower):
                continue
            triplets.append(
                Triplet(
                    subject=subject,
                    predicate=f"attested parameter {k.replace('_', ' ')}",
                    obj=val_str,
                    concept_path=concept_path,
                    canonical_domain=frontmatter.canonical_domain,
                    epistemic_status=frontmatter.epistemic_status,
                    delta_id=delta_id,
                    effective_from=eff,
                )
            )

    return triplets


def parse_concept_markdown(concept_path: str, raw_text: str) -> ConceptNode:
    """Parse a Markdown file with YAML frontmatter into a validated ``ConceptNode``."""
    match = FRONTMATTER_RE.match(raw_text)
    if not match:
        raise ValueError(f"Missing valid YAML frontmatter in {concept_path}")
    raw_yaml, body = match.group(1), match.group(2).strip()
    data = yaml.safe_load(raw_yaml) or {}
    frontmatter = ConceptFrontmatter.model_validate(data)
    links = [resolve_link_path(concept_path, lnk) for lnk in extract_relative_links(body)]
    triplets = extract_triplets_from_node(concept_path, frontmatter, body)
    return ConceptNode(
        path=concept_path,
        frontmatter=frontmatter,
        body=body,
        links=links,
        triplets=triplets,
    )


def serialize_concept_markdown(node: ConceptNode) -> str:
    """Serialize a ``ConceptNode`` losslessly back to YAML-frontmatter Markdown."""
    fm_dict = node.frontmatter.model_dump(mode="json", exclude_none=True)
    yaml_text = yaml.safe_dump(
        fm_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
    ).strip()
    return f"---\n{yaml_text}\n---\n\n{node.body.strip()}\n"


def compute_node_digest(node: ConceptNode) -> str:
    """Compute canonical SHA-256 digest H(x_v) for a ``ConceptNode``."""
    fm_dict = node.frontmatter.model_dump(mode="json", exclude_none=True)
    return canonical_concept_hash(fm_dict, node.body)


class MerkleLedger:
    """Strictly append-only Merkle Temporal Delta Ledger backed by ``log.md``."""

    HEADER = (
        "# OKF-Gov Merkle Temporal Delta Ledger (`log.md`)\n\n"
        "> Strictly append-only provenance ledger. Historical records are immutable;\n"
        "> inline overwrites or truncations are prohibited.\n\n"
    )

    def __init__(self, records: list[TemporalDeltaRecord] | None = None) -> None:
        self.records: list[TemporalDeltaRecord] = list(records or [])

    @classmethod
    def load(cls, log_path: Path) -> MerkleLedger:
        """Load and parse all delta records from a ``log.md`` file."""
        if not log_path.exists():
            return cls([])
        raw = log_path.read_text(encoding="utf-8")
        records: list[TemporalDeltaRecord] = []
        for _, yaml_block in DELTA_BLOCK_RE.findall(raw):
            data = yaml.safe_load(yaml_block)
            records.append(TemporalDeltaRecord.model_validate(data))
        return cls(records)

    def serialize(self) -> str:
        """Render the complete ``log.md`` document from the ordered delta sequence."""
        chunks = [self.HEADER]
        for rec in self.records:
            rec_dict = rec.model_dump(mode="json", exclude_none=False)
            yaml_text = yaml.safe_dump(
                rec_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
            ).strip()
            chunks.append(f"### Delta: {rec.delta_id}\n\n```yaml\n{yaml_text}\n```\n\n")
        return "".join(chunks)

    def save(self, log_path: Path) -> None:
        """Persist ``log.md`` while enforcing strict append-only immutability against existing disk state."""
        if log_path.exists():
            existing = self.load(log_path)
            self.assert_append_only_extension(existing.records, self.records)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(self.serialize(), encoding="utf-8")

    @staticmethod
    def assert_append_only_extension(
        previous: list[TemporalDeltaRecord], candidate: list[TemporalDeltaRecord]
    ) -> None:
        """Reject any truncation or historical modification (Scenario S10)."""
        if len(candidate) < len(previous):
            raise LedgerImmutabilityError(
                f"Truncation prohibited: existing log has {len(previous)} deltas, got {len(candidate)}"
            )
        for idx, old_rec in enumerate(previous):
            if candidate[idx].model_dump(mode="json") != old_rec.model_dump(mode="json"):
                raise LedgerImmutabilityError(
                    f"Historical delta at index {idx} ({old_rec.delta_id}) cannot be modified"
                )

    @property
    def head_hash(self) -> str:
        """Return H(Delta_{k-1}) for chaining the next delta."""
        if not self.records:
            return GENESIS_PREV_HASH
        return self.records[-1].delta_sha256

    def append_signed_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        bundle_hashes: dict[str, str],
        effective_from: str,
        governance_tier: GovernanceTier,
        workflow_state: GovernanceState,
        author: str,
        proposed_by: str,
        approved_by: str,
        rationale: str,
        diff: list[FieldDiff],
        signing_key_id: str,
        private_key: Any,
        effective_until: str | None = None,
    ) -> TemporalDeltaRecord:
        """Compute Merkle root, delta SHA-256 (Eq. 1a), Ed25519 signature (Eq. 1b), and append."""
        concept_digest = compute_node_digest(concept_node)
        updated_bundle_hashes = dict(bundle_hashes)
        updated_bundle_hashes[concept_node.path] = concept_digest
        merkle_root = compute_merkle_root(updated_bundle_hashes)
        prev_hash = self.head_hash
        delta_hash = compute_delta_hash(
            prev_delta_sha256=prev_hash,
            bundle_merkle_root=merkle_root,
            effective_from=effective_from,
            concept_path=concept_node.path,
            diff_items=diff,
        )
        signature = sign_digest_hex(private_key, delta_hash)

        # Update lightweight pointers on the returned/stored node snapshot
        concept_node.frontmatter.content_sha256 = concept_digest
        concept_node.frontmatter.last_delta_id = delta_id

        record = TemporalDeltaRecord(
            delta_id=delta_id,
            concept_path=concept_node.path,
            effective_from=effective_from,
            effective_until=effective_until,
            prev_delta_sha256=prev_hash,
            bundle_merkle_root=merkle_root,
            concept_content_sha256=concept_digest,
            epistemic_status=concept_node.frontmatter.epistemic_status,
            governance_tier=governance_tier,
            workflow_state=workflow_state,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            diff=diff,
            delta_sha256=delta_hash,
            signing_key_id=signing_key_id,
            ed25519_signature=signature,
            concept_snapshot={
                "frontmatter": concept_node.frontmatter.model_dump(mode="json", exclude_none=True),
                "body": concept_node.body.strip(),
            },
        )
        self.records.append(record)
        return record

    def verify_bundle(
        self,
        manifest: OkfDomainManifest,
        dns_txt_record: str | None,
        nodes_by_path: dict[str, ConceptNode],
    ) -> tuple[bool, list[str]]:
        """Verify full hash chain, Ed25519 signatures, Merkle roots, and inline file tampering."""
        errors: list[str] = []
        expected_prev = GENESIS_PREV_HASH

        for idx, rec in enumerate(self.records):
            if rec.prev_delta_sha256 != expected_prev:
                errors.append(
                    f"Broken hash chain at index {idx} ({rec.delta_id}): "
                    f"expected prev={expected_prev}, got {rec.prev_delta_sha256}"
                )
            node = nodes_by_path.get(rec.concept_path)
            domain = node.frontmatter.canonical_domain if node else manifest.canonical_domain
            res = verify_delta_with_manifest(manifest, dns_txt_record, rec, domain)
            if not res.valid:
                errors.append(f"Delta {rec.delta_id} failed crypto check: {res.reason}")
            expected_prev = rec.delta_sha256

        # Verify current on-disk concepts match their latest signed delta & final Merkle root
        latest_by_path: dict[str, TemporalDeltaRecord] = {}
        for rec in self.records:
            if rec.epistemic_status == EpistemicStatus.ASSERTED:
                latest_by_path[rec.concept_path] = rec

        active_hashes: dict[str, str] = {}
        for path, node in nodes_by_path.items():
            actual_digest = compute_node_digest(node)
            if node.frontmatter.content_sha256 != actual_digest:
                errors.append(
                    f"Inline overwrite detected on {path}: "
                    f"computed SHA-256 {actual_digest} != frontmatter {node.frontmatter.content_sha256}"
                )
            latest_rec = latest_by_path.get(path)
            if latest_rec is None:
                errors.append(f"Unlogged concept {path}: no asserted delta in log.md")
            elif latest_rec.concept_content_sha256 != actual_digest:
                errors.append(
                    f"Concept {path} digest mismatch against signed ledger delta {latest_rec.delta_id}"
                )
            active_hashes[path] = actual_digest

        if self.records and active_hashes:
            expected_root = compute_merkle_root(active_hashes)
            if self.records[-1].bundle_merkle_root != expected_root:
                errors.append(
                    f"Final bundle Merkle root mismatch: expected {expected_root}, "
                    f"got {self.records[-1].bundle_merkle_root}"
                )

        return len(errors) == 0, errors

    def _effective_interval(
        self, index: int, record: TemporalDeltaRecord
    ) -> tuple[datetime, datetime | None]:
        """Compute [t_start, t_end) for delta ``index`` without mutating historical records."""
        t_start = parse_iso8601(record.effective_from)
        t_end: datetime | None = (
            parse_iso8601(record.effective_until) if record.effective_until else None
        )
        # Check subsequent asserted deltas on the same concept_path for supersession timestamp
        for later in self.records[index + 1 :]:
            if (
                later.concept_path == record.concept_path
                and later.epistemic_status == EpistemicStatus.ASSERTED
            ):
                later_start = parse_iso8601(later.effective_from)
                if t_end is None or later_start < t_end:
                    t_end = later_start
                break
        return t_start, t_end

    def reconstruct_at(
        self,
        concept_path: str,
        tau: str | datetime,
        manifest: OkfDomainManifest | None = None,
        dns_txt_record: str | None = None,
    ) -> tuple[ConceptNode | None, TemporalDeltaRecord | None]:
        """Deterministically reconstruct verified concept state at timestamp ``tau``."""
        target_dt = parse_iso8601(tau) if isinstance(tau, str) else tau.astimezone(timezone.utc)
        matched_record: TemporalDeltaRecord | None = None

        for idx, rec in enumerate(self.records):
            if rec.concept_path != concept_path:
                continue
            if rec.epistemic_status != EpistemicStatus.ASSERTED:
                continue
            if manifest is not None:
                res = verify_delta_with_manifest(
                    manifest, dns_txt_record, rec, manifest.canonical_domain
                )
                if not res.valid:
                    continue
            t_start, t_end = self._effective_interval(idx, rec)
            if t_start <= target_dt and (t_end is None or target_dt < t_end):
                matched_record = rec

        if matched_record is None or matched_record.concept_snapshot is None:
            return None, None

        snap = matched_record.concept_snapshot
        fm = ConceptFrontmatter.model_validate(snap["frontmatter"])
        body = snap["body"]
        links = [resolve_link_path(concept_path, lnk) for lnk in extract_relative_links(body)]
        triplets = extract_triplets_from_node(
            concept_path, fm, body, effective_from=matched_record.effective_from
        )
        return (
            ConceptNode(
                path=concept_path,
                frontmatter=fm,
                body=body,
                links=links,
                triplets=triplets,
            ),
            matched_record,
        )
