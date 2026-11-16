"""Tests for Two-Tier cryptography, Appendix A exact vector verification, and Merkle log.md."""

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
    derive_ed25519_keypair,
    generate_ephemeral_keypair,
    sign_digest_hex,
    verify_delta_with_manifest,
    verify_digest_signature,
)
from okf_gov.core.ledger import (
    LedgerImmutabilityError,
    MerkleLedger,
    parse_concept_markdown,
    serialize_concept_markdown,
)

ARTIFACTS_WIKI = Path(__file__).resolve().parents[1] / "artifacts" / "okf_wiki_repo"


def test_appendix_a_exact_cryptographic_vectors() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    ok, errors = verify_okf_bundle_on_disk(ARTIFACTS_WIKI)
    assert ok, f"Bundle verification errors: {errors}"

    latest = bundle.ledger.records[-1]
    assert latest.delta_id == "delta-2026-06-15-0042"
    assert (
        latest.concept_content_sha256
        == "3b61f64b74f33a4190e76e59b385997bb76aa2d4cdbfa2cdc23a6138002c4833"
    )
    assert (
        latest.prev_delta_sha256
        == "0be55e3b65cb2f6a504dfa2f7b711939b47a16511f6167759d98b96355a4c45a"
    )
    assert (
        latest.bundle_merkle_root
        == "a4a338dd6f80cd34f42df5974cad4ebb13703fa9eb1afee0dd754fc131f4c815"
    )
    assert (
        latest.delta_sha256
        == "72c3ea328c101486716c5d0ae27bf4a3bf80f03c5ea8a87ff69157a99e9a1ead"
    )
    assert len(latest.ed25519_signature) == 128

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
    assert may_delta.delta_id == "delta-2025-01-10-0001"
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

    # 1. Truncation must fail
    truncated = MerkleLedger(bundle.ledger.records[:-1])
    with pytest.raises(LedgerImmutabilityError, match="Truncation prohibited"):
        truncated.save(wiki_dir / "log.md")

    # 2. Modifying an existing delta must fail
    mutated = copy.deepcopy(bundle.ledger)
    mutated.records[0].rationale = "tampered historical rationale"
    with pytest.raises(LedgerImmutabilityError, match="cannot be modified"):
        mutated.save(wiki_dir / "log.md")

    # 3. Silent inline overwrite on disk must fail CI bundle verification
    plat_file = wiki_dir / "policies" / "credit_tier_platinum.md"
    plat_file.write_text(plat_file.read_text(encoding="utf-8").replace("1.35", "0.50"), encoding="utf-8")
    ok, errs = verify_okf_bundle_on_disk(wiki_dir)
    assert not ok
    assert any("Inline overwrite detected" in e for e in errs)


def test_tier1_rejects_spoofed_domain_or_rogue_key() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    rogue_priv, _, _ = generate_ephemeral_keypair()
    bad_delta = copy.deepcopy(bundle.ledger.records[-1])
    bad_delta.ed25519_signature = sign_digest_hex(rogue_priv, bad_delta.delta_sha256)
    res = verify_delta_with_manifest(
        bundle.manifest, bundle.dns_txt_record, bad_delta, "enterprise.example.com"
    )
    assert not res.valid
    assert "Ed25519 signature verification failed" in res.reason

    res_domain = verify_delta_with_manifest(
        bundle.manifest, bundle.dns_txt_record, bundle.ledger.records[-1], "evil.example"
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
