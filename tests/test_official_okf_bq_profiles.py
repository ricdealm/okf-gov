"""Verify immutable SHA-256 lineage and 3D statistical readiness for B3 (v1->v2->v3) and B1 (v2->v3)."""

from __future__ import annotations

from okf_gov.core.config import PROJECT_ROOT
from okf_gov.core.conformance import lint_okf_bundle
from okf_gov.core.profile import compute_profile_file_sha256, load_benchmark_profile
from okf_gov.evaluation.profile_builder import evaluate_profile_statistical_readiness


def test_b3_official_okf_bigquery_lineage_and_readiness_progression() -> None:
    pdir = PROJECT_ROOT / "config" / "profiles"
    v1_p = pdir / "okf_official_bigquery__v1.yaml"
    v2_p = pdir / "okf_official_bigquery__v2.yaml"
    v3_p = pdir / "okf_official_bigquery__v3.yaml"

    v1 = load_benchmark_profile(v1_p)
    v2 = load_benchmark_profile(v2_p)
    v3 = load_benchmark_profile(v3_p)

    # Immutable parent SHA-256 chain
    assert v2.parent_profile_sha256 == compute_profile_file_sha256(v1_p)
    assert v3.parent_profile_sha256 == compute_profile_file_sha256(v2_p)

    # Zero synthetic query padding across the family
    assert v1.allow_query_padding is False
    assert v2.allow_query_padding is False
    assert v3.allow_query_padding is False

    r1 = evaluate_profile_statistical_readiness(v1)
    r2 = evaluate_profile_statistical_readiness(v2)
    r3 = evaluate_profile_statistical_readiness(v3)
    assert r1["tier"] == "incubating_evaluator"
    assert r2["tier"] == "statistically_valid"
    assert r3["tier"] == "preprint_grade"
    assert r3["effective_queries"] >= 60

    # Verify upstream SQL gold queries exist and cover all 3 public datasets
    from okf_gov.artifacts.builder import build_stratified_alpha_queries, load_okf_bundle

    gold_sqls = [
        q.get("gold_sql", "")
        for key in ("canonical", "conflicts")
        for q in (v3.query_templates.get(key) or [])
        if q.get("gold_sql")
    ]
    assert len(gold_sqls) >= 15
    joined = "\n".join(gold_sqls)
    assert "ga4_obfuscated_sample_ecommerce" in joined
    assert "stackoverflow" in joined
    assert "crypto_bitcoin" in joined

    # Verify build_stratified_alpha_queries preserves bq_required/gold_sql across strata
    v3_repo = PROJECT_ROOT / "artifacts" / "profiles" / "okf-official-bigquery__v3" / "okf_wiki_repo"
    if v3_repo.exists():
        b3 = load_okf_bundle(v3_repo)
        qs = build_stratified_alpha_queries(b3, profile=v3)
        assert len(qs) == 60
        assert sum(1 for q in qs if q.get("gold_sql")) == 16
        assert sum(1 for q in qs if q["category"] == "conflict_and_outdated_noise" and q.get("gold_sql")) >= 2
        assert sum(1 for q in qs if q["category"] == "negative_rejection" and q.get("bq_required")) >= 4


def test_b1_v3_unpadded_lineage_and_preprint_grade() -> None:
    pdir = PROJECT_ROOT / "config" / "profiles"
    v2_p = pdir / "enterprise_credit_alpha__v2.yaml"
    v3_p = pdir / "enterprise_credit_alpha__v3.yaml"

    v3 = load_benchmark_profile(v3_p)
    assert v3.parent_profile_sha256 == compute_profile_file_sha256(v2_p)
    assert v3.allow_query_padding is False

    ready = evaluate_profile_statistical_readiness(v3)
    assert ready["tier"] == "preprint_grade"
    assert ready["query_padding_enabled"] is False
    assert ready["effective_queries"] == 60

    # Materialized v3 bundles pass strict OKF v0.3 conformance & verbatim expected_facts check
    for slug in ("okf-official-bigquery__v3", "enterprise-credit-alpha__v3"):
        repo_dir = PROJECT_ROOT / "artifacts" / "profiles" / slug / "okf_wiki_repo"
        if repo_dir.exists():
            rep = lint_okf_bundle(repo_dir, strict_v03=True)
            assert rep.conformant is True
            assert rep.v03_conformance_pct == 100.0

    b1_repo = PROJECT_ROOT / "artifacts" / "profiles" / "enterprise-credit-alpha__v3" / "okf_wiki_repo"
    if b1_repo.exists():
        from okf_gov.artifacts.builder import load_okf_bundle

        b1 = load_okf_bundle(b1_repo)
        qt = v3.query_templates
        for stratum in ("canonical", "conflicts", "disentanglement"):
            for q in qt.get(stratum) or []:
                tau = str(q.get("tau") or v3.default_tau)
                paths = list(q.get("expected_paths") or [])
                if not paths:
                    continue
                blob = "\n".join(
                    f"{n.frontmatter.title or ''}\n{n.body}"
                    for p in paths
                    if (n := b1.ledger.reconstruct_concept_at(p, tau, b1.manifest, bundle_dir=b1.bundle_dir)[0]) is not None
                ).lower()
                for fact in q.get("expected_facts") or []:
                    assert str(fact).lower() in blob, f"Missing {fact!r} in {paths} at {tau}"
