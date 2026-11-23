"""Tests for Two-Tier cryptography, Domain-Sharded Merkle Ledgers, 16-field JCS Eq. (1a), and root_manifest.md."""

from __future__ import annotations

import copy
import time
from pathlib import Path

import pytest

from okf_gov.artifacts.builder import (
    build_okf_wiki_prototype,
    load_okf_bundle,
    verify_okf_bundle_on_disk,
)
from okf_gov.core.crypto import (
    decode_public_key_multibase,
    generate_ephemeral_keypair,
    sign_digest_hex,
    verify_delta_with_manifest,
    verify_digest_signature,
    verify_root_manifest,
)
from okf_gov.core.ledger import (
    LedgerImmutabilityError,
    MerkleLedger,
    parse_concept_markdown,
    serialize_concept_markdown,
)
from okf_gov.core.models import DeltaType

ARTIFACTS_WIKI = Path(__file__).resolve().parents[1] / "artifacts" / "okf_wiki_repo"


def test_appendix_a_exact_cryptographic_vectors() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    ok, errors = verify_okf_bundle_on_disk(ARTIFACTS_WIKI)
    assert ok, f"Bundle verification errors: {errors}"
    assert bundle.root_manifest is not None
    assert verify_root_manifest(bundle.manifest, bundle.dns_txt_record, bundle.root_manifest).valid

    pol_shard = bundle.ledger.get_shard("policies")
    latest = pol_shard.records[-1]
    assert latest.delta_id == "delta-2026-06-15-0042"
    assert latest.delta_type == DeltaType.UPSERT
    assert latest.supersedes_delta_id == "delta-2026-01-10-0019"

    plat = bundle.nodes["policies/credit_tier_platinum.md"]
    assert plat.frontmatter.attester is not None
    assert plat.frontmatter.attester.runtime == "cel"
    assert plat.frontmatter.attester.executor == "cel-python-runner"
    assert "min_liquidity_ratio >= 1.0" in (plat.frontmatter.attester.expression or "")
    assert len(latest.concept_content_sha256) == 64
    assert len(latest.prev_delta_sha256) == 64
    assert len(latest.shard_merkle_root) == 64
    assert len(latest.delta_sha256) == 64
    assert len(latest.ed25519_signature) == 128

    # Optional hermetic wasm32-wasi attester verified on underwriting_matrix.md
    risk_node = bundle.nodes["risk/underwriting_matrix.md"]
    assert risk_node.frontmatter.attester is not None
    assert risk_node.frontmatter.attester.runtime == "wasm32-wasi"
    assert risk_node.frontmatter.attester.computation == "./attesters/verify_policy_bounds.wasm"
    assert len(risk_node.frontmatter.attester.computation_sha256 or "") == 64

    # Verify W3C multibase decoding and signature verification
    board_key = bundle.manifest.keys[0]
    decode_public_key_multibase(board_key.public_key_multibase)
    assert verify_digest_signature(
        board_key.public_key_multibase, latest.delta_sha256, latest.ed25519_signature
    )


def test_point_in_time_reconstruction_and_latency() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)

    t0 = time.perf_counter()
    may_node, may_delta = bundle.ledger.reconstruct_at(
        "policies/credit_tier_platinum.md",
        "2026-05-01T00:00:00Z",
        manifest=bundle.manifest,
        dns_txt_record=bundle.dns_txt_record,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert may_node is not None and may_delta is not None
    assert may_delta.delta_id == "delta-2026-01-10-0019"
    assert "1.25" in may_node.body
    assert "1.35" not in may_node.body
    assert elapsed_ms < 250.0

    nov_node, nov_delta = bundle.ledger.reconstruct_at(
        "policies/credit_tier_platinum.md",
        "2026-11-16T12:00:00Z",
        manifest=bundle.manifest,
        dns_txt_record=bundle.dns_txt_record,
    )
    assert nov_node is not None and nov_delta is not None
    assert nov_delta.delta_id == "delta-2026-06-15-0042"
    assert "1.35" in nov_node.body


def test_ledger_rejects_truncation_and_inline_tamper(tmp_path: Path) -> None:
    wiki_dir = tmp_path / "okf_wiki_repo"
    bundle = build_okf_wiki_prototype(wiki_dir)
    pol_shard = bundle.ledger.get_shard("policies")

    # 1. Truncation must fail
    truncated = MerkleLedger(pol_shard.records[:-1], domain_name="policies")
    with pytest.raises(LedgerImmutabilityError, match="Truncation prohibited"):
        truncated.save(wiki_dir / "policies" / "log.md")

    # 2. Modifying an existing delta must fail
    mutated = copy.deepcopy(pol_shard)
    mutated.records[0].rationale = "tampered historical rationale"
    with pytest.raises(LedgerImmutabilityError, match="cannot be modified"):
        mutated.save(wiki_dir / "policies" / "log.md")

    # 3. Silent inline overwrite on disk must fail CI bundle verification
    plat_file = wiki_dir / "policies" / "credit_tier_platinum.md"
    plat_file.write_text(plat_file.read_text(encoding="utf-8").replace("1.35", "0.50"), encoding="utf-8")
    ok, errs = verify_okf_bundle_on_disk(wiki_dir)
    assert not ok
    assert any("Inline overwrite detected" in e for e in errs)


def test_tier1_rejects_spoofed_domain_or_rogue_key() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    rogue_priv, _, _ = generate_ephemeral_keypair()
    pol_latest = bundle.ledger.get_shard("policies").records[-1]
    bad_delta = copy.deepcopy(pol_latest)
    bad_delta.ed25519_signature = sign_digest_hex(rogue_priv, bad_delta.delta_sha256)
    res = verify_delta_with_manifest(
        bundle.manifest, bundle.dns_txt_record, bad_delta, "enterprise.example.com"
    )
    assert not res.valid
    assert "Ed25519 signature verification failed" in res.reason

    res_domain = verify_delta_with_manifest(
        bundle.manifest, bundle.dns_txt_record, pol_latest, "evil.example"
    )
    assert not res_domain.valid


def test_lossless_roundtrip_preserves_custom_producer_keys() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    schema_node = bundle.nodes["schemas/credit_exposure_table.md"]
    serialized = serialize_concept_markdown(schema_node)
    reparsed = parse_concept_markdown("schemas/credit_exposure_table.md", serialized)
    assert getattr(reparsed.frontmatter, "x_dataplex_custom") == {
        "catalog_project": "okf-prod-catalog",
        "retention_days": 2555,
    }
