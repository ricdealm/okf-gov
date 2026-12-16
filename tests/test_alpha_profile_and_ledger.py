"""Tests for OKF-Gov Alpha Profile (Pure OKF v0.2, 15-Field Eq. 1a Sidecar Ledger, O(1) .okf/history/, Key Lifecycle, IndexTemplateSpec)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from okf_gov.artifacts.builder import (
    build_ledger_scaling_fixture,
    build_okf_wiki_alpha,
    load_okf_bundle,
    verify_okf_bundle_on_disk,
)
from okf_gov.core.cel_attester import execute_attester_contract
from okf_gov.core.crypto import (
    compute_delta_hash,
    compute_markdown_bytes_sha256,
    verify_delta_with_manifest,
)
from okf_gov.core.index_builder import (
    INDEX_TEMPLATE_REL_PATH,
    IndexTemplateSpec,
    UnsafeTemplateError,
    is_template_only_index_update,
    render_directory_index,
    write_progressive_indexes,
)
from okf_gov.core.ledger import (
    FRONTMATTER_RE,
    HISTORY_REL_DIR,
    HUMAN_LOG_REL_PATH,
    LEDGER_REL_PATH,
    LedgerImmutabilityError,
    SidecarLedger,
    serialize_concept_markdown,
)
from okf_gov.core.models import ConceptFrontmatter


def test_pure_okf_v02_files_have_zero_cryptographic_clutter(tmp_path: Path) -> None:
    bundle = build_okf_wiki_alpha(tmp_path / "repo", num_concepts=50)
    assert len(bundle.nodes) == 50

    ok, errs = verify_okf_bundle_on_disk(tmp_path / "repo")
    assert ok is True
    assert errs == []

    # Verify on-disk layout matches Alpha Profile strictly
    assert (tmp_path / "repo" / LEDGER_REL_PATH).exists()
    assert (tmp_path / "repo" / HISTORY_REL_DIR).is_dir()
    assert (tmp_path / "repo" / HUMAN_LOG_REL_PATH).exists()
    assert (tmp_path / "repo" / ".well-known" / "okf-manifest.json").exists()
    assert not (tmp_path / "repo" / "root_manifest.md").exists()
    assert not (tmp_path / "repo" / "policies" / "log.md").exists()

    # Check pure OKF v0.3 frontmatter on Platinum concept & root index.md
    root_idx_raw = (tmp_path / "repo" / "index.md").read_text(encoding="utf-8")
    m_root = FRONTMATTER_RE.match(root_idx_raw)
    assert m_root is not None
    root_fm = yaml.safe_load(m_root.group(1))
    assert root_fm["okf_version"] == "0.3"

    plat_raw = (tmp_path / "repo" / "policies" / "credit_tier_platinum.md").read_text(
        encoding="utf-8"
    )
    m = FRONTMATTER_RE.match(plat_raw)
    assert m is not None
    fm = yaml.safe_load(m.group(1))
    assert fm["type"] == "Enterprise Product Policy"
    assert fm["status"] == "stable"
    assert isinstance(fm["generated"], dict) and fm["generated"]["by"]
    assert isinstance(fm["verified"], list) and fm["verified"][0]["by"] == "human:risk-steward"
    assert fm["attester"]["runtime"] == "cel"
    assert "content_sha256" not in fm
    assert "last_delta_id" not in fm
    assert "epistemic_status" not in fm
    assert "ed25519_signature" not in fm

    # Native CEL attester evaluates cleanly using body-extracted min_liquidity_ratio (Appendix A.2)
    att_ok, att_msg = execute_attester_contract(bundle.nodes["policies/credit_tier_platinum.md"])
    assert att_ok is True, att_msg

    # Native JSON-Schema attester also evaluates cleanly
    kyc_ok, kyc_msg = execute_attester_contract(bundle.nodes["compliance/kyc_verification_standard.md"])
    assert kyc_ok is True, kyc_msg


def test_15_field_eq1a_hash_chain_and_key_revocation_preserves_historical_audit(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=15)

    # Check .okf/ledger.jsonl line schema matches Appendix A.4 (15 preimage fields + delta_sha256 + ed25519_signature)
    lines = (repo / LEDGER_REL_PATH).read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(bundle.ledger.records)
    sample = json.loads(lines[0])
    assert set(sample.keys()) == {
        "delta_id",
        "concept_path",
        "delta_type",
        "effective_from",
        "recorded_at",
        "supersedes_delta_id",
        "content_sha256",
        "prev_delta_sha256",
        "epistemic_status",
        "governance_tier",
        "author",
        "proposed_by",
        "approved_by",
        "rationale",
        "signing_key_id",
        "delta_sha256",
        "ed25519_signature",
    }

    # Verify recomputed Eq. (1a) matches delta_sha256
    rec = bundle.ledger.records[0]
    recomputed = compute_delta_hash(
        approved_by=rec.approved_by,
        author=rec.author,
        concept_path=rec.concept_path,
        content_sha256=rec.content_sha256,
        delta_id=rec.delta_id,
        delta_type=rec.delta_type,
        effective_from=rec.effective_from,
        epistemic_status=rec.epistemic_status,
        governance_tier=rec.governance_tier,
        prev_delta_sha256=rec.prev_delta_sha256,
        proposed_by=rec.proposed_by,
        rationale=rec.rationale,
        recorded_at=rec.recorded_at,
        signing_key_id=rec.signing_key_id,
        supersedes_delta_id=rec.supersedes_delta_id,
    )
    assert recomputed == rec.delta_sha256

    # Revoke key on 2026-06-01 -> v1 (recorded 2025-01-10) stays valid; v2 (recorded 2026-06-15) fails closed
    revoked_manifest = bundle.manifest.model_copy(deep=True)
    revoked_manifest.keys[0].revoked_at = "2026-06-01T00:00:00Z"

    v1_node, v1_delta, v1_reason = bundle.ledger.reconstruct_concept_at(
        "policies/credit_tier_platinum.md",
        "2026-05-01T00:00:00Z",
        revoked_manifest,
        bundle_dir=repo,
    )
    assert v1_node is not None and "1.25" in v1_node.body and v1_reason == "verified"
    assert v1_delta is not None and v1_delta.delta_id == "delta-2026-01-10-0019"

    v2_node, _, v2_reason = bundle.ledger.reconstruct_concept_at(
        "policies/credit_tier_platinum.md",
        "2026-11-16T12:00:00Z",
        revoked_manifest,
        bundle_dir=repo,
    )
    assert v2_node is None
    assert "revoked" in v2_reason


def test_o1_snapshot_tamper_detection_and_append_only_guard(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=10)

    # Attempting to truncate .okf/ledger.jsonl fails immutability guard
    truncated = SidecarLedger(records=bundle.ledger.records[:-1], bundle_dir=repo)
    with pytest.raises(LedgerImmutabilityError):
        truncated.save(repo)

    # Inline edit on working .md file fails verify_bundle and fail-closed reconstruction
    target = repo / "policies" / "credit_tier_platinum.md"
    target.write_text(target.read_text(encoding="utf-8").replace("1.35", "0.25"), encoding="utf-8")
    ok, errs = verify_okf_bundle_on_disk(repo)
    assert ok is False
    assert any("Inline tamper detected" in e for e in errs)

    # Volatile telemetry usage_count and crypto ledger clutter are rejected at schema level
    with pytest.raises(ValueError, match="usage_count"):
        ConceptFrontmatter.model_validate({"type": "Policy", "usage_count": 42})
    with pytest.raises(ValueError, match="prohibited"):
        ConceptFrontmatter.model_validate({"type": "Policy", "content_sha256": "abc"})


def test_legacy_okf_v02_profile_backward_compatibility(tmp_path: Path) -> None:
    """Confirm v1 OKF v0.2 profile (enterprise_credit_alpha.yaml) still builds and verifies 100%."""
    v1_profile = Path(__file__).resolve().parents[1] / "config" / "profiles" / "enterprise_credit_alpha.yaml"
    repo_v1 = tmp_path / "repo_v1"
    bundle = build_okf_wiki_alpha(repo_v1, num_concepts=15, profile_path=v1_profile)
    assert len(bundle.nodes) == 15
    assert bundle.nodes["policies/credit_tier_platinum.md"].frontmatter.status == "active"
    ok, errs = verify_okf_bundle_on_disk(repo_v1, strict_working_tree=True)
    assert ok is True, errs


def test_generalizable_index_template_spec_custom_and_safe(tmp_path: Path) -> None:
    repo = tmp_path / "custom_repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=10)

    # Custom domain-agnostic template in Portuguese using verified frontmatter placeholders only
    custom_spec = IndexTemplateSpec(
        sort_by=["title"],
        root_template="# Catálogo {canonical_domain}\n\n{entries}\n",
        root_entry_template="- [{dir_name}]({dir_name}/index.md) ({concept_count} itens)",
        directory_template="# Diretório {dir_name}\n\n{entries}\n",
        concept_entry_template="- [{title}]({filename}) [{fm.status}] ({type})",
    )
    (repo / INDEX_TEMPLATE_REL_PATH).write_text(
        yaml.safe_dump(custom_spec.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )
    reloaded = load_okf_bundle(repo)
    assert reloaded.template_spec.sort_by == ["title"]
    write_progressive_indexes(
        repo,
        reloaded.nodes,
        canonical_domain=reloaded.manifest.canonical_domain,
        template_spec=reloaded.template_spec,
    )
    pol_idx_text = (repo / "policies" / "index.md").read_text(encoding="utf-8")
    assert pol_idx_text.startswith("# Diretório policies")
    assert is_template_only_index_update(
        "policies/index.md",
        reloaded.nodes,
        pol_idx_text,
        canonical_domain=reloaded.manifest.canonical_domain,
        template_spec=reloaded.template_spec,
    )
    assert not is_template_only_index_update(
        "policies/index.md",
        reloaded.nodes,
        pol_idx_text + "\nTexto livre não autorizado.\n",
        canonical_domain=reloaded.manifest.canonical_domain,
        template_spec=reloaded.template_spec,
    )

    # Disallowed template injection attempts fail closed
    with pytest.raises((UnsafeTemplateError, ValidationError)):
        IndexTemplateSpec(concept_entry_template="- [{title.__class__}]({filename})")
    with pytest.raises((UnsafeTemplateError, ValidationError)):
        IndexTemplateSpec(concept_entry_template="- [{body}]({filename})")


def test_bitemporal_scaling_fixture_o1_reconstruction(tmp_path: Path) -> None:
    scaled, info = build_ledger_scaling_fixture(tmp_path / "scale_100", depth=100)
    assert len(scaled.ledger.records) == 100
    for cp in info["checkpoints"]:
        node, delta, reason = scaled.ledger.reconstruct_concept_at(
            info["concept_path"],
            cp["tau"],
            scaled.manifest,
            bundle_dir=scaled.bundle_dir,
        )
        assert reason == "verified"
        assert node is not None and cp["expected_ratio"] in node.body
        assert delta is not None and delta.delta_id == cp["delta_id"]
