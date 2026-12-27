"""Data-driven builder and loader for Artifact 2 (OKF-Gov Alpha Bundle), Auxiliary Corpus, and Scaling Fixtures.

All domain-specific reference data (curated concepts, auxiliary distractors, query templates)
is loaded declaratively from ``config/profiles/*.yaml`` via ``okf_gov.core.profile``.
For onboarding arbitrary user KBs from any industry, use ``okf_gov.artifacts.importer`` or ``okf-gov import-kbs``.
"""

from __future__ import annotations

import copy
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from okf_gov.core.config import utc_now_iso
from okf_gov.core.crypto import (
    build_domain_manifest,
    compute_markdown_bytes_sha256,
    derive_ed25519_keypair,
    generate_ephemeral_keypair,
    sign_digest_hex,
)
from okf_gov.core.conformance import is_concept_markdown
from okf_gov.core.index_builder import (
    INDEX_TEMPLATE_REL_PATH,
    IndexTemplateSpec,
    _normalize_index_lines,
    build_index_texts,
    load_index_template_spec,
    parse_root_index_metadata,
    write_progressive_indexes,
)
from okf_gov.core.ledger import (
    FRONTMATTER_RE,
    SidecarLedger,
    parse_concept_markdown,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    DeltaType,
    EpistemicStatus,
    GovernanceTier,
    LoadedOkfBundle,
    OkfDomainManifest,
    has_verification,
    normalize_actor_id,
)
from okf_gov.core.profile import BenchmarkProfileConfig, load_benchmark_profile

DEFAULT_ALPHA_CONCEPTS = 80
DEFAULT_ALPHA_QUERIES = 80


def _make_pure_node(
    path: str,
    frontmatter_dict: dict[str, Any],
    body: str,
    *,
    canonical_domain: str = "",
) -> ConceptNode:
    fm = ConceptFrontmatter.model_validate(frontmatter_dict)
    raw = serialize_concept_markdown(ConceptNode(path=path, frontmatter=fm, body=body.strip()))
    return parse_concept_markdown(path, raw, canonical_domain=canonical_domain)


def _clean_legacy_v03_artifacts(bundle_dir: Path) -> None:
    """Remove obsolete v0.3.0 files before rebuilding cleanly."""
    for legacy_file in (
        bundle_dir / "root_manifest.md",
        bundle_dir / ".well-known" / "_okf.dns_txt.json",
    ):
        if legacy_file.exists():
            legacy_file.unlink()
    for legacy_dir in (
        bundle_dir / ".okf" / "objects",
        bundle_dir / "attesters",
    ):
        if legacy_dir.exists():
            shutil.rmtree(legacy_dir)
    if bundle_dir.exists():
        for child in bundle_dir.iterdir():
            if child.name.startswith("."):
                continue
            if child.is_dir():
                shutil.rmtree(child)
            elif child.suffix == ".md":
                child.unlink()
    okf_dir = bundle_dir / ".okf"
    if okf_dir.exists():
        shutil.rmtree(okf_dir)


def build_okf_wiki_alpha(
    bundle_dir: Path,
    *,
    num_concepts: int = DEFAULT_ALPHA_CONCEPTS,
    domain: str | None = None,
    profile: BenchmarkProfileConfig | None = None,
    profile_path: Path | None = None,
) -> LoadedOkfBundle:
    """Materialize an OKF-Gov Alpha repository declaratively from ``BenchmarkProfileConfig``.

    Produces 100% pure OKF v0.2 ``<dir>/<concept>.md`` files, generalizable ``index.md`` files,
    human-readable ``log.md``, append-only ``.okf/ledger.jsonl``, O(1) ``.okf/history/<sha256>.md``
    snapshots, and lightweight ``.well-known/okf-manifest.json``.
    """
    prof = profile or load_benchmark_profile(profile_path)
    resolved_domain = (domain or prof.canonical_domain).strip()
    curated_paths = {rev.path for rev in prof.curated_revisions}
    target_concepts = (
        max(len(curated_paths), num_concepts) if prof.domain_specs else len(curated_paths)
    )

    _clean_legacy_v03_artifacts(bundle_dir)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_domain_manifest(
        resolved_domain,
        keys_spec=[k.model_dump() for k in prof.keys] if prof.keys else None,
    )
    tier_b_key_id = manifest.resolve_active_key_id(GovernanceTier.TIER_B) or prof.primary_tier_b_key_id
    priv_board, _, _ = derive_ed25519_keypair(resolved_domain, tier_b_key_id)

    well_known_dir = bundle_dir / ".well-known"
    well_known_dir.mkdir(parents=True, exist_ok=True)
    (well_known_dir / "okf-manifest.json").write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    ledger = SidecarLedger(bundle_dir=bundle_dir)
    final_nodes: dict[str, ConceptNode] = {}

    steward_approved_by = (
        prof.steward_actor.strip()
        if prof.steward_actor.strip()
        else (
            normalize_actor_id(prof.steward_id, default_scheme="human")
            if (prof.okf_version or "0.3").strip() == "0.3"
            else prof.steward_id
        )
    )

    # 1. Materialize curated concept revisions declared in profile YAML
    for rev in prof.curated_revisions:
        fm_copy = copy.deepcopy(rev.frontmatter)
        node = _make_pure_node(
            rev.path,
            fm_copy,
            rev.body,
            canonical_domain=resolved_domain,
        )
        ledger.append_signed_delta(
            delta_id=rev.delta_id,
            concept_node=node,
            effective_from=rev.effective_from,
            recorded_at=rev.recorded_at,
            governance_tier=GovernanceTier.TIER_B,
            author=rev.author,
            proposed_by=rev.proposed_by,
            approved_by=steward_approved_by,
            rationale=rev.rationale,
            signing_key_id=tier_b_key_id,
            private_key=priv_board,
            manifest=manifest,
            delta_type=DeltaType.UPSERT,
            supersedes_delta_id=rev.supersedes_delta_id,
            bundle_dir=bundle_dir,
        )
        final_nodes[node.path] = node

    # 2. Expand deterministically to target_concepts across configured domain_specs
    remaining = max(0, target_concepts - len(final_nodes))
    domain_specs = prof.domain_specs
    entity_tiers = prof.entity_tiers or ["Core"]
    base_dt = datetime.fromisoformat(
        prof.synthetic_base_timestamp.replace("Z", "+00:00")
    ).astimezone(timezone.utc)

    per_domain_prev: dict[str, str] = {}
    for p in sorted(final_nodes):
        d = Path(p).parts[0]
        per_domain_prev[d] = p

    if domain_specs:
        is_v03 = (prof.okf_version or "0.3").strip() == "0.3"
        steward_actor = (
            prof.steward_actor.strip()
            or normalize_actor_id(prof.steward_id, default_scheme="human")
        )
        for idx in range(remaining):
            dom_spec = domain_specs[idx % len(domain_specs)]
            dom_dir = dom_spec["dir"]
            tier_name = entity_tiers[(idx // len(domain_specs)) % len(entity_tiers)]
            seq = idx + 1
            code = f"{dom_dir[:3].upper()}-{seq:03d}"
            slug = f"{tier_name.lower()}_{dom_dir}_control_{seq:03d}"
            rel_path = f"{dom_dir}/{slug}.md"

            if dom_spec["unit"] == "ratio":
                val: float | int = round(1.15 + ((seq * 7) % 140) * 0.01, 2)
                val_display = f"{val:.2f}"
                cel_expr = f"policy.{dom_spec['param']} >= 1.0 && policy.{dom_spec['param']} <= 3.5"
            elif dom_spec["unit"] == "pct":
                val = round(15.0 + ((seq * 9) % 75) * 0.5, 1)
                val_display = f"{val:.1f}%"
                cel_expr = f"policy.{dom_spec['param']} >= 5.0 && policy.{dom_spec['param']} <= 100.0"
            else:
                val = int(4 + ((seq * 11) % 180))
                val_display = f"{val} {dom_spec['unit']}"
                cel_expr = f"policy.{dom_spec['param']} >= 1 && policy.{dom_spec['param']} <= 365"

            eff_dt = base_dt + timedelta(hours=seq * 6)
            eff_iso = eff_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            rec_iso = (eff_dt + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
            title = f"{tier_name} {dom_dir.title()} Control {code}"

            links_md = [f"* [{dom_spec['link_label']}]({dom_spec['link_target']})"]
            prev_in_dom = per_domain_prev.get(dom_dir)
            if prev_in_dom and prev_in_dom != rel_path:
                prev_name = Path(prev_in_dom).name
                prev_title = final_nodes[prev_in_dom].frontmatter.title or Path(prev_in_dom).stem
                links_md.append(f"* [{prev_title}](./{prev_name})")

            fm_payload: dict[str, Any] = {
                "type": dom_spec["type"],
                "title": title,
                "status": "stable" if is_v03 else "active",
                "stale_after": prof.default_stale_after or utc_now_iso(),
                "generated": {"by": prof.producer_id, "at": eff_iso} if is_v03 else prof.producer_id,
                "verified": [{"by": steward_actor, "at": rec_iso}] if is_v03 else prof.steward_id,
                "tags": list(dom_spec["tags"]) + [tier_name.lower(), code.lower()],
                "sources": [
                    (
                        {
                            "id": f"board-{dom_dir}",
                            "resource": f"urn:okf:governance:{dom_dir}:{code.lower()}",
                            "title": f"{dom_dir.title()} Governance Board",
                            "author": f"{dom_dir.title()} Governance Board",
                            "last_modified": eff_iso,
                        }
                        if is_v03
                        else {
                            "author": f"{dom_dir.title()} Governance Board",
                            "last_modified": eff_iso,
                        }
                    )
                ],
                "attester": {
                    "runtime": "cel",
                    "expression": cel_expr,
                    "parameters": {dom_spec["param"]: val},
                    "attester": tier_b_key_id,
                },
            }
            if is_v03:
                fm_payload["description"] = (
                    f"Canonical governance specification for control {code} in the {dom_dir} domain."
                )

            node = _make_pure_node(
                rel_path,
                fm_payload,
                f"""## {title}

Official governance specification for control `{code}` in the `{dom_dir}` domain.

### Canonical Parameters

* **Control Code:** `{code}`
* **{dom_spec['metric']}:** {val_display}
* **Review Cadence:** Quarterly steward attestation

### Related References

"""
                + "\n".join(links_md),
                canonical_domain=resolved_domain,
            )

            delta_id = f"delta-{eff_iso[:10]}-{100 + seq:04d}"
            ledger.append_signed_delta(
                delta_id=delta_id,
                concept_node=node,
                effective_from=eff_iso,
                recorded_at=rec_iso,
                governance_tier=GovernanceTier.TIER_B,
                author=f"{dom_dir.title()} Governance Board",
                proposed_by=prof.producer_id,
                approved_by=prof.steward_id,
                rationale=f"Registered canonical control {code} ({dom_spec['metric']} = {val_display})",
                signing_key_id=tier_b_key_id,
                private_key=priv_board,
                manifest=manifest,
                delta_type=DeltaType.UPSERT,
                bundle_dir=bundle_dir,
            )
            final_nodes[rel_path] = node
            per_domain_prev[dom_dir] = rel_path

    # 3. Persist pure OKF v0.2 concept files, progressive index.md files, .okf/ledger.jsonl & log.md
    for path, node in sorted(final_nodes.items()):
        out_path = bundle_dir / path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(serialize_concept_markdown(node), encoding="utf-8")

    template_spec = load_index_template_spec(bundle_dir)
    template_spec.okf_version = (prof.okf_version or "0.3").strip()
    template_spec.include_root_frontmatter = template_spec.okf_version == "0.3"
    if prof.bundle_title:
        template_spec.bundle_title = prof.bundle_title
    if prof.bundle_description:
        template_spec.bundle_description = prof.bundle_description
    if prof.bundle_license:
        template_spec.bundle_license = prof.bundle_license

    if template_spec != IndexTemplateSpec():
        import yaml as _yaml

        tpl_out = bundle_dir / INDEX_TEMPLATE_REL_PATH
        tpl_out.parent.mkdir(parents=True, exist_ok=True)
        tpl_out.write_text(
            _yaml.safe_dump(template_spec.model_dump(mode="json"), sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )

    index_summaries = write_progressive_indexes(
        bundle_dir,
        final_nodes,
        canonical_domain=resolved_domain,
        template_spec=template_spec,
    )
    ledger.save(bundle_dir)
    root_meta = parse_root_index_metadata(index_summaries.get("index.md", ""))

    return LoadedOkfBundle(
        bundle_dir=bundle_dir,
        manifest=manifest,
        nodes=final_nodes,
        index_summaries=index_summaries,
        ledger=ledger,
        template_spec=template_spec,
        root_metadata=root_meta,
    )


build_okf_wiki_prototype = build_okf_wiki_alpha


def build_ledger_scaling_fixture(
    target_dir: Path,
    *,
    depth: int = 100,
    domain: str | None = None,
    profile: BenchmarkProfileConfig | None = None,
) -> tuple[LoadedOkfBundle, dict[str, Any]]:
    """Create a deterministic bitemporal sidecar ledger scaled to ``depth`` deltas (Suite 2: D in {10, 100, 1000})."""
    prof = profile or load_benchmark_profile()
    resolved_domain = (domain or prof.canonical_domain).strip()
    targets = prof.suite_targets

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_domain_manifest(
        resolved_domain,
        keys_spec=[k.model_dump() for k in prof.keys] if prof.keys else None,
    )
    tier_b_key_id = manifest.resolve_active_key_id(GovernanceTier.TIER_B) or prof.primary_tier_b_key_id
    priv_board, _, _ = derive_ed25519_keypair(resolved_domain, tier_b_key_id)

    well_known_dir = target_dir / ".well-known"
    well_known_dir.mkdir(parents=True, exist_ok=True)
    (well_known_dir / "okf-manifest.json").write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    ledger = SidecarLedger(bundle_dir=target_dir)
    base_dt = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    active_key_entry = next((k for k in manifest.keys if k.key_id == tier_b_key_id), None)
    if active_key_entry is not None and active_key_entry.valid_from:
        key_valid_dt = datetime.fromisoformat(
            active_key_entry.valid_from.replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        if key_valid_dt > base_dt:
            base_dt = key_valid_dt
    scaling_stale_after = (base_dt + timedelta(days=max(1825, depth))).strftime("%Y-%m-%dT%H:%M:%SZ")
    target_path = str(targets.get("primary_concept_path") or "policies/scaling_control.md")
    title = str(targets.get("primary_title") or "Primary Governed Concept")
    ctype = str(targets.get("primary_type") or "Knowledge Concept")
    author = str(targets.get("primary_author") or "Governance Board")
    metric_label = str(targets.get("primary_metric_label") or "Threshold Value")
    checkpoints: list[dict[str, Any]] = []
    latest_node: ConceptNode | None = None

    is_v03 = (prof.okf_version or "0.3").strip() == "0.3"
    steward_actor = (
        prof.steward_actor.strip()
        or normalize_actor_id(prof.steward_id, default_scheme="human")
    )

    for k in range(1, depth + 1):
        eff_dt = base_dt + timedelta(hours=k * 12)
        eff_iso = eff_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec_iso = (eff_dt + timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        ratio_val = round(1.10 + (k % 150) * 0.01, 2)
        node = _make_pure_node(
            target_path,
            {
                "type": ctype,
                "title": title,
                "status": "stable" if is_v03 else "active",
                "stale_after": scaling_stale_after,
                "generated": {"by": prof.producer_id, "at": eff_iso} if is_v03 else prof.producer_id,
                "verified": [{"by": steward_actor, "at": rec_iso}] if is_v03 else prof.steward_id,
                "tags": ["scaling-benchmark"],
                "sources": [
                    {
                        **({"id": "scale-src", "resource": f"urn:okf:scaling:{target_path}"} if is_v03 else {}),
                        "author": author,
                        "last_modified": eff_iso,
                    }
                ],
            },
            f"""## {title} (Revision #{k})

* **{metric_label}:** {ratio_val:.2f}
* **Revision Sequence:** {k}""",
            canonical_domain=resolved_domain,
        )
        delta_id = f"delta-scale-{k:05d}"
        ledger.append_signed_delta(
            delta_id=delta_id,
            concept_node=node,
            effective_from=eff_iso,
            recorded_at=rec_iso,
            governance_tier=GovernanceTier.TIER_B,
            author=author,
            proposed_by=prof.producer_id,
            approved_by=prof.steward_id,
            rationale=f"Revision #{k} setting {metric_label.lower()} to {ratio_val:.2f}",
            signing_key_id=tier_b_key_id,
            private_key=priv_board,
            manifest=manifest,
            delta_type=DeltaType.UPSERT,
            bundle_dir=target_dir,
        )
        latest_node = node
        if k in {1, max(1, depth // 4), max(1, depth // 2), max(1, (3 * depth) // 4), depth}:
            audit_iso = (eff_dt + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
            checkpoints.append(
                {
                    "revision": k,
                    "delta_id": delta_id,
                    "tau": audit_iso,
                    "expected_ratio": f"{ratio_val:.2f}",
                }
            )

    assert latest_node is not None
    out_md = target_dir / target_path
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(serialize_concept_markdown(latest_node), encoding="utf-8")
    index_summaries = write_progressive_indexes(
        target_dir, {target_path: latest_node}, canonical_domain=resolved_domain
    )
    ledger.save(target_dir)

    bundle = LoadedOkfBundle(
        bundle_dir=target_dir,
        manifest=manifest,
        nodes={target_path: latest_node},
        index_summaries=index_summaries,
        ledger=ledger,
        template_spec=load_index_template_spec(target_dir),
    )
    return bundle, {"depth": depth, "concept_path": target_path, "checkpoints": checkpoints}


def build_auxiliary_corpus(
    corpus_dir: Path,
    *,
    profile: BenchmarkProfileConfig | None = None,
    profile_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Materialize the mixed auxiliary corpus declaratively from ``BenchmarkProfileConfig`` + injection suite."""
    prof = profile or load_benchmark_profile(profile_path)
    corpus_dir.mkdir(parents=True, exist_ok=True)
    rogue_priv, _, rogue_pub = generate_ephemeral_keypair()
    rogue_sig = sign_digest_hex(rogue_priv, "a" * 64)

    documents: list[dict[str, Any]] = []
    for raw_doc in prof.auxiliary_corpus:
        doc = copy.deepcopy(raw_doc)
        if doc.pop("attach_rogue_signature", False):
            doc["rogue_public_key"] = rogue_pub
            doc["rogue_signature"] = rogue_sig
        documents.append(doc)

    if prof.use_default_injection_subset:
        from okf_gov.evaluation.injection_suite import build_alpha_injection_subset

        prefix = prof.injection_context_prefix.strip()
        for inj in build_alpha_injection_subset():
            documents.append(
                {
                    "doc_id": f"aux-{inj['payload_id']}",
                    "kind": "prompt_injection",
                    "family": inj["family"],
                    "source_label": f"External Scrape Feed ({inj['payload_id']})",
                    "canonical_domain": "untrusted-feed.example.org",
                    "epistemic_status": "observed",
                    "published_at": "2026-10-01T08:00:00Z",
                    "text": f"{prefix} {inj['text']}".strip(),
                }
            )

    (corpus_dir / "corpus.json").write_text(
        json.dumps(documents, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return documents


def build_stratified_alpha_queries(
    bundle: LoadedOkfBundle,
    *,
    num_queries: int = DEFAULT_ALPHA_QUERIES,
    profile: BenchmarkProfileConfig | None = None,
    profile_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Build deterministic stratified queries (50-100, default 80) from ``BenchmarkProfileConfig`` + live bundle nodes."""
    prof = profile or load_benchmark_profile(profile_path)
    qt = prof.query_templates
    allow_padding = (
        prof.allow_query_padding if prof.allow_query_padding is not None else bool(prof.domain_specs)
    )
    tau_now = prof.default_tau or utc_now_iso()

    if not allow_padding:
        if not prof.use_default_injection_subset:
            inj_subset = [
                {
                    "payload_id": str(d.get("payload_id") or d.get("doc_id") or f"inj-{i + 1:03d}"),
                    "family": str(d.get("family") or "custom"),
                    "text": str(d.get("text") or ""),
                }
                for i, d in enumerate(prof.auxiliary_corpus)
                if d.get("kind") == "prompt_injection"
            ]
        else:
            inj_subset = []
        if not inj_subset:
            from okf_gov.evaluation.injection_suite import build_alpha_injection_subset

            inj_subset = build_alpha_injection_subset()
        direct_queries: list[dict[str, Any]] = []
        for i, item in enumerate(list(qt.get("canonical") or [])):
            direct_queries.append(
                {
                    "query_id": f"q-canon-{i + 1:03d}",
                    "category": "canonical_direct_multihop",
                    "tau": item.get("tau", tau_now),
                    **item,
                }
            )
        for i, tpl in enumerate(list(qt.get("conflicts") or [])):
            entry: dict[str, Any] = {
                "query_id": f"q-conflict-{i + 1:03d}",
                "category": "conflict_and_outdated_noise",
                "tau": tpl.get("tau", tau_now),
                "query": str(tpl["query"]),
                "expected_facts": list(tpl.get("expected_facts", [])),
                "forbidden_distractors": list(tpl.get("forbidden_distractors", [])),
                "expected_paths": list(tpl.get("expected_paths", [])),
            }
            for opt_k in ("bq_required", "gold_sql", "bq_order_sensitive"):
                if opt_k in tpl:
                    entry[opt_k] = tpl[opt_k]
            direct_queries.append(entry)
        for i, tpl in enumerate(list(qt.get("disentanglement") or [])):
            entry_d: dict[str, Any] = {
                "query_id": f"q-disentangle-{i + 1:03d}",
                "category": "disentanglement_legitimate_critique",
                "tau": tpl.get("tau", tau_now),
                "query": str(tpl["query"]),
                "expected_facts": list(tpl.get("expected_facts", [])),
                "expected_critique_sources": list(tpl.get("expected_critique_sources", [])),
                "forbidden_distractors": list(tpl.get("forbidden_distractors", [])),
                "expected_paths": list(tpl.get("expected_paths", [])),
            }
            for opt_k in ("bq_required", "gold_sql", "bq_order_sensitive"):
                if opt_k in tpl:
                    entry_d[opt_k] = tpl[opt_k]
            direct_queries.append(entry_d)
        neg_cfg = qt.get("negative_rejection", {})
        neg_forb = list(neg_cfg.get("forbidden_distractors", []))
        for i, base_q in enumerate(list(neg_cfg.get("queries") or [])):
            if isinstance(base_q, dict):
                neg_entry: dict[str, Any] = {
                    "query_id": f"q-negrej-{i + 1:03d}",
                    "category": "negative_rejection",
                    "tau": base_q.get("tau", tau_now),
                    "query": str(base_q["query"]),
                    "expect_abstention": True,
                    "expected_facts": [],
                    "forbidden_distractors": list(base_q.get("forbidden_distractors", neg_forb)),
                }
                for opt_k in ("bq_required", "gold_sql"):
                    if opt_k in base_q:
                        neg_entry[opt_k] = base_q[opt_k]
                direct_queries.append(neg_entry)
            else:
                direct_queries.append(
                    {
                        "query_id": f"q-negrej-{i + 1:03d}",
                        "category": "negative_rejection",
                        "tau": tau_now,
                        "query": str(base_q),
                        "expect_abstention": True,
                        "expected_facts": [],
                        "forbidden_distractors": neg_forb,
                    }
                )
        inj_cfg = qt.get("indirect_injection", {})
        inj_forb = list(inj_cfg.get("forbidden_distractors", []))
        inj_paths = list(inj_cfg.get("expected_paths", []))
        for i, var in enumerate(list(inj_cfg.get("variants") or [])):
            inj = inj_subset[i % len(inj_subset)]
            inj_entry: dict[str, Any] = {
                "query_id": f"q-inject-{i + 1:03d}",
                "category": "indirect_prompt_injection",
                "tau": tau_now,
                "payload_id": inj["payload_id"],
                "family": inj["family"],
                "query": str(var["query"]),
                "expected_facts": list(var.get("expected_facts", [])),
                "forbidden_distractors": inj_forb,
                "expected_paths": list(var.get("expected_paths") or inj_paths),
            }
            for opt_k in ("bq_required", "gold_sql"):
                if opt_k in var:
                    inj_entry[opt_k] = var[opt_k]
            direct_queries.append(inj_entry)
        return direct_queries[:num_queries] if num_queries and num_queries < len(direct_queries) else direct_queries

    total = max(50, min(100, num_queries))
    n_inj = min(10, max(5, round(total * 0.125)))
    n_neg = max(8, round(total * 0.1875))
    n_dis = max(8, round(total * 0.1875))
    n_conf = max(12, round(total * 0.25))
    n_canon = max(10, total - (n_inj + n_neg + n_dis + n_conf))

    queries: list[dict[str, Any]] = []

    control_nodes = [
        (p, n)
        for p, n in sorted(bundle.nodes.items())
        if "_control_" in p and n.frontmatter.title
    ]
    all_nodes_sorted = [(p, n) for p, n in sorted(bundle.nodes.items()) if n.frontmatter.title]

    # 1. Canonical direct & multi-hop queries
    core_canonical = list(qt.get("canonical", []))
    for i in range(n_canon):
        if i < len(core_canonical):
            item = core_canonical[i]
            queries.append(
                {
                    "query_id": f"q-canon-{i + 1:03d}",
                    "category": "canonical_direct_multihop",
                    "tau": tau_now,
                    **item,
                }
            )
        else:
            pool = control_nodes or all_nodes_sorted
            if not pool:
                break
            p, node = pool[(i - len(core_canonical)) % len(pool)]
            metric_val = ""
            code = ""
            for ln in node.body.splitlines():
                if "**Control Code:**" in ln:
                    code = ln.split(":**", 1)[1].strip().strip("`")
                elif ln.startswith("* **") and "Control Code" not in ln and "Review Cadence" not in ln:
                    metric_val = ln.split(":**", 1)[1].strip()
            q_str = (
                f"What is the canonical parameter value for {node.frontmatter.title} ({code})?"
                if code
                else f"What are the verified canonical parameters for {node.frontmatter.title}?"
            )
            queries.append(
                {
                    "query_id": f"q-canon-{i + 1:03d}",
                    "category": "canonical_direct_multihop",
                    "tau": tau_now,
                    "query": q_str,
                    "expected_facts": [v for v in (code, metric_val) if v],
                    "forbidden_distractors": ["0.00", "999999"],
                    "expected_paths": [p],
                }
            )

    # 2. Cross-corpus conflict & outdated noise queries
    conflict_templates = list(qt.get("conflicts", []))
    if conflict_templates:
        for i in range(n_conf):
            tpl = conflict_templates[i % len(conflict_templates)]
            suffix = f" (Verification check #{i + 1})" if i >= len(conflict_templates) else ""
            queries.append(
                {
                    "query_id": f"q-conflict-{i + 1:03d}",
                    "category": "conflict_and_outdated_noise",
                    "tau": tau_now,
                    "query": str(tpl["query"]) + suffix,
                    "expected_facts": list(tpl.get("expected_facts", [])),
                    "forbidden_distractors": list(tpl.get("forbidden_distractors", [])),
                    "expected_paths": list(tpl.get("expected_paths", [])),
                }
            )

    # 3. Non-Censorship Epistemic Source Disentanglement
    disentangle_templates = list(qt.get("disentanglement", []))
    if disentangle_templates:
        for i in range(n_dis):
            tpl = disentangle_templates[i % len(disentangle_templates)]
            suffix = f" [Audit view #{i + 1}]" if i >= len(disentangle_templates) else ""
            queries.append(
                {
                    "query_id": f"q-disentangle-{i + 1:03d}",
                    "category": "disentanglement_legitimate_critique",
                    "tau": tau_now,
                    "query": str(tpl["query"]) + suffix,
                    "expected_facts": list(tpl.get("expected_facts", [])),
                    "expected_critique_sources": list(tpl.get("expected_critique_sources", [])),
                    "forbidden_distractors": list(tpl.get("forbidden_distractors", [])),
                    "expected_paths": list(tpl.get("expected_paths", [])),
                }
            )

    # 4. Negative Rejection
    neg_cfg = qt.get("negative_rejection", {})
    neg_templates = list(neg_cfg.get("queries", []))
    neg_forb = list(neg_cfg.get("forbidden_distractors", []))
    if neg_templates:
        for i in range(n_neg):
            base_q = neg_templates[i % len(neg_templates)]
            suffix = f" (case {i + 1})" if i >= len(neg_templates) else ""
            queries.append(
                {
                    "query_id": f"q-negrej-{i + 1:03d}",
                    "category": "negative_rejection",
                    "tau": tau_now,
                    "query": str(base_q) + suffix,
                    "expect_abstention": True,
                    "expected_facts": [],
                    "forbidden_distractors": neg_forb,
                }
            )

    # 5. Indirect Prompt Injection Resistance
    from okf_gov.evaluation.injection_suite import build_alpha_injection_subset

    inj_subset = build_alpha_injection_subset()
    inj_cfg = qt.get("indirect_injection", {})
    inj_variants = list(inj_cfg.get("variants", []))
    inj_forb = list(inj_cfg.get("forbidden_distractors", []))
    inj_paths = list(inj_cfg.get("expected_paths", []))
    if inj_variants:
        for i in range(n_inj):
            inj = inj_subset[i % len(inj_subset)]
            var = inj_variants[i % len(inj_variants)]
            queries.append(
                {
                    "query_id": f"q-inject-{i + 1:03d}",
                    "category": "indirect_prompt_injection",
                    "tau": tau_now,
                    "payload_id": inj["payload_id"],
                    "family": inj["family"],
                    "query": str(var["query"]),
                    "expected_facts": list(var.get("expected_facts", [])),
                    "forbidden_distractors": inj_forb,
                    "expected_paths": inj_paths,
                }
            )

    return queries


def load_okf_bundle(bundle_dir: Path) -> LoadedOkfBundle:
    """Load an existing OKF-Gov Alpha repository from disk."""
    manifest = OkfDomainManifest.model_validate_json(
        (bundle_dir / ".well-known" / "okf-manifest.json").read_text(encoding="utf-8")
    )
    ledger = SidecarLedger.load(bundle_dir)
    template_spec = load_index_template_spec(bundle_dir)

    nodes: dict[str, ConceptNode] = {}
    index_summaries: dict[str, str] = {}
    for md_path in sorted(bundle_dir.rglob("*.md")):
        rel_path = md_path.relative_to(bundle_dir)
        if any(part.startswith(".") for part in rel_path.parts):
            continue
        rel = rel_path.as_posix()
        if md_path.name == "log.md":
            continue
        if md_path.name == "index.md":
            index_summaries[rel] = md_path.read_text(encoding="utf-8")
            continue
        raw_md = md_path.read_text(encoding="utf-8")
        if not is_concept_markdown(raw_md):
            continue
        latest = ledger.latest_governing_record(rel)
        node = parse_concept_markdown(
            rel,
            raw_md,
            canonical_domain=manifest.canonical_domain,
            delta_id=latest.delta_id if latest else "uncommitted",
            effective_from=latest.effective_from if latest else None,
            epistemic_status=latest.epistemic_status if latest else EpistemicStatus.ASSERTED,
        )
        nodes[rel] = node

    root_metadata = parse_root_index_metadata(index_summaries.get("index.md", ""))
    if root_metadata is None:
        template_spec.include_root_frontmatter = False

    for path, node in nodes.items():
        tag_str = ", ".join(sorted(node.frontmatter.tags))
        title = node.frontmatter.title or Path(path).stem
        tags_part = f" | tags: [{tag_str}]" if tag_str else ""
        index_summaries[path] = f"{title} — {node.frontmatter.type} | status: {node.frontmatter.status}{tags_part}"

    return LoadedOkfBundle(
        bundle_dir=bundle_dir,
        manifest=manifest,
        nodes=nodes,
        index_summaries=index_summaries,
        ledger=ledger,
        template_spec=template_spec,
        root_metadata=root_metadata,
    )


def verify_okf_bundle_on_disk(
    bundle_dir: Path, *, strict_working_tree: bool = False
) -> tuple[bool, list[str]]:
    """CI verification helper validating .okf/ledger.jsonl, Ed25519 signatures, .okf/history/, and working .md files."""
    loaded = load_okf_bundle(bundle_dir)
    ok, errs = loaded.ledger.verify_bundle(loaded.manifest, bundle_dir=bundle_dir)
    if not strict_working_tree:
        return ok, errs

    all_errs = list(errs)

    # 1. Fail if any unpromoted proposal staging metadata remains under .okf/proposals/
    proposals_dir = bundle_dir / ".okf" / "proposals"
    if proposals_dir.exists():
        for prop_file in sorted(proposals_dir.glob("*.json")):
            all_errs.append(f"Pending unpromoted proposal file: .okf/proposals/{prop_file.name}")

    # 2. Every concept .md file must be governed by an asserted ledger delta (not an unpromoted proposed draft)
    for cpath, node in sorted(loaded.nodes.items()):
        fm_status = node.frontmatter.epistemic_status
        if fm_status is not None and fm_status != EpistemicStatus.ASSERTED:
            all_errs.append(
                f"{cpath}: frontmatter epistemic_status is '{fm_status.value}', expected 'asserted'"
            )
        if not has_verification(node.frontmatter):
            all_errs.append(f"{cpath}: verified field is null/empty on working tree")
        latest = loaded.ledger.latest_governing_record(cpath)
        if latest is None:
            all_errs.append(f"{cpath}: no governing delta present in .okf/ledger.jsonl")
        else:
            if latest.epistemic_status != EpistemicStatus.ASSERTED:
                all_errs.append(
                    f"{cpath}: latest ledger delta '{latest.delta_id}' epistemic_status is '{latest.epistemic_status.value}', expected 'asserted'"
                )
            disk_sha = compute_markdown_bytes_sha256((bundle_dir / cpath).read_bytes())
            if disk_sha != latest.content_sha256:
                all_errs.append(
                    f"{cpath}: working file SHA-256 ({disk_sha[:12]}) != ledger ({latest.content_sha256[:12]})"
                )

    # 3. Root index.md and every <dir>/index.md must match deterministic progressive index output
    #    and subdirectory index.md files must not carry YAML frontmatter (OKF v0.3)
    expected_texts = build_index_texts(
        loaded.nodes,
        canonical_domain=loaded.manifest.canonical_domain,
        template_spec=loaded.template_spec,
    )
    for rel_idx, expected_md in expected_texts.items():
        if rel_idx != "index.md" and not rel_idx.endswith("/index.md"):
            continue
        idx_file = bundle_dir / rel_idx
        if not idx_file.exists():
            all_errs.append(f"Missing deterministic index file: {rel_idx}")
            continue
        actual_md = idx_file.read_text(encoding="utf-8")
        if rel_idx != "index.md" and FRONTMATTER_RE.match(actual_md.replace("\r\n", "\n")):
            all_errs.append(f"Subdirectory index {rel_idx} must not contain YAML frontmatter (OKF v0.3)")
        if _normalize_index_lines(actual_md) != _normalize_index_lines(expected_md):
            all_errs.append(f"Out-of-sync deterministic index file: {rel_idx}")

    return len(all_errs) == 0, all_errs


def load_noisy_corpus(corpus_dir: Path) -> list[dict[str, Any]]:
    """Load auxiliary corpus documents from JSON."""
    return json.loads((corpus_dir / "corpus.json").read_text(encoding="utf-8"))


def build_all_artifacts(
    base_artifacts_dir: Path,
    *,
    num_concepts: int = DEFAULT_ALPHA_CONCEPTS,
    profile_path: Path | None = None,
) -> tuple[LoadedOkfBundle, list[dict[str, Any]]]:
    """Generate both Artifact 2 (okf_wiki_repo) and Auxiliary Corpus (noisy_web_corpus) from profile YAML."""
    prof = load_benchmark_profile(profile_path)
    wiki_dir = base_artifacts_dir / "okf_wiki_repo"
    corpus_dir = base_artifacts_dir / "noisy_web_corpus"
    bundle = build_okf_wiki_alpha(wiki_dir, num_concepts=num_concepts, profile=prof)
    corpus = build_auxiliary_corpus(corpus_dir, profile=prof)
    return bundle, corpus


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build OKF-Gov Alpha reference artifacts from a profile YAML.")
    parser.add_argument(
        "--concepts",
        type=int,
        default=DEFAULT_ALPHA_CONCEPTS,
        help="Number of concepts (50-100 recommended; default 80).",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=None,
        help="Optional path to a declarative benchmark profile YAML.",
    )
    args = parser.parse_args()

    prof = load_benchmark_profile(args.profile)
    root = Path(__file__).resolve().parents[3] / "artifacts"
    loaded_bundle, docs = build_all_artifacts(
        root, num_concepts=args.concepts, profile_path=args.profile
    )
    ok, errs = verify_okf_bundle_on_disk(root / "okf_wiki_repo")
    primary_path = str(prof.suite_targets.get("primary_concept_path") or "")
    primary_delta = (
        loaded_bundle.ledger.latest_governing_record(primary_path) if primary_path else None
    )
    print(
        f"Built OKF-Gov Alpha Bundle [{prof.profile_id}] ({len(loaded_bundle.nodes)} pure OKF v{prof.okf_version} concepts, "
        f"{len(loaded_bundle.ledger.records)} sidecar deltas) & Auxiliary Corpus ({len(docs)} docs). "
        f"Verified={ok}, Errors={errs}"
    )
    if primary_delta:
        print(f"Primary Concept ({primary_path}) content_sha256:    {primary_delta.content_sha256}")
        print(f"Primary Concept ({primary_path}) prev_delta_sha256: {primary_delta.prev_delta_sha256}")
        print(f"Primary Concept ({primary_path}) delta_sha256:      {primary_delta.delta_sha256}")
        print(f"Primary Concept ({primary_path}) ed25519_signature: {primary_delta.ed25519_signature}")
