"""Deterministic Scaled Artifact 2 Generator (1,000-2,500 concepts across 10-15 domains) for S11-S13."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from okf_gov.artifacts.builder import build_okf_wiki_prototype
from okf_gov.core.crypto import derive_ed25519_keypair
from okf_gov.core.index_builder import compute_domain_index_digest, write_progressive_indexes
from okf_gov.core.ledger import (
    ShardedLedgerManager,
    compute_node_digest,
    domain_for_concept_path,
    parse_concept_markdown,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    DeltaType,
    FieldDiff,
    GovernanceState,
    GovernanceTier,
    LoadedOkfBundle,
)

ENTERPRISE_DOMAIN_CATALOG: list[dict[str, Any]] = [
    {"name": "policies", "type": "Enterprise Product Policy", "metric": "Minimum Liquidity Ratio", "unit": "ratio", "tags": ["credit", "liquidity", "policy", "covenant"]},
    {"name": "risk", "type": "Enterprise Risk Policy", "metric": "Stress Exposure Threshold", "unit": "pct", "tags": ["risk", "exposure", "dscr", "underwriting"]},
    {"name": "products", "type": "Enterprise Product Specification", "metric": "Disbursement SLA Window", "unit": "hours", "tags": ["product", "sla", "credit", "tier"]},
    {"name": "schemas", "type": "Data Table Schema", "metric": "Retention Horizon", "unit": "days", "tags": ["schema", "dataplex", "bigquery", "exposure"]},
    {"name": "treasury", "type": "Treasury Liquidity Mandate", "metric": "Cash Reserve Liquidity Ratio", "unit": "ratio", "tags": ["treasury", "liquidity", "reserve", "platinum"]},
    {"name": "compliance", "type": "Regulatory Compliance Standard", "metric": "Audit Filing Window", "unit": "days", "tags": ["compliance", "audit", "kyc", "policy"]},
    {"name": "procurement", "type": "Vendor Procurement Policy", "metric": "Approval Spend Ceiling", "unit": "usd", "tags": ["procurement", "vendor", "ceiling", "approval"]},
    {"name": "security", "type": "Information Security Standard", "metric": "Key Rotation Interval", "unit": "days", "tags": ["security", "pki", "rotation", "tier"]},
    {"name": "operations", "type": "Operational Runbook Standard", "metric": "Incident Escalation SLA", "unit": "minutes", "tags": ["operations", "sla", "escalation", "incident"]},
    {"name": "vendor_sla", "type": "Third-Party Vendor SLA", "metric": "Availability Uptime Floor", "unit": "pct", "tags": ["vendor", "sla", "platinum", "uptime"]},
    {"name": "data_governance", "type": "Data Governance Control", "metric": "PII Masking Coverage", "unit": "pct", "tags": ["data", "governance", "schema", "privacy"]},
    {"name": "finance_controls", "type": "Internal Financial Control", "metric": "Reconciliation Tolerance", "unit": "usd", "tags": ["finance", "reconciliation", "liquidity", "control"]},
    {"name": "legal_terms", "type": "Master Service Legal Term", "metric": "Indemnity Liability Cap", "unit": "usd", "tags": ["legal", "liability", "contract", "platinum"]},
    {"name": "hr_benefits", "type": "Corporate Benefits Policy", "metric": "Annual Training Stipend", "unit": "usd", "tags": ["hr", "benefits", "stipend", "policy"]},
    {"name": "engineering_standards", "type": "Engineering Architecture Standard", "metric": "P95 Service Latency Budget", "unit": "ms", "tags": ["engineering", "latency", "sla", "architecture"]},
]

# Deliberately shared homonymous entity stems across domains to avoid artificially disjoint routing
HOMONYMOUS_ENTITY_STEMS = [
    "Platinum Tier",
    "Liquidity Buffer",
    "Exposure Control",
    "Escalation Matrix",
    "Audit Retention",
    "Settlement Gate",
    "Approval Ceiling",
    "Coverage Threshold",
]


def build_scaled_okf_bundle(
    bundle_dir: Path,
    *,
    num_concepts: int = 1200,
    num_domains: int = 12,
    num_queries: int = 300,
    seed: int = 2026,
    persist_to_disk: bool = True,
) -> tuple[LoadedOkfBundle, list[dict[str, Any]]]:
    """Generate a scaled domain-sharded OKF-Gov bundle (1,000-2,500 concepts, 10-15 domains) + stratified queries.

    Merges the curated core reference bundle with structured synthetic concepts featuring
    deliberate cross-domain lexical overlap and homonymous entities.
    """
    rng = random.Random(seed)
    clamped_domains = max(4, min(len(ENTERPRISE_DOMAIN_CATALOG), num_domains))
    selected_domains = ENTERPRISE_DOMAIN_CATALOG[:clamped_domains]
    domain_canonical = "enterprise.example.com"

    # Start from curated core bundle
    core_bundle = build_okf_wiki_prototype(bundle_dir)
    nodes = dict(core_bundle.nodes)
    manager: ShardedLedgerManager = core_bundle.ledger
    priv_board, _, _ = derive_ed25519_keypair(domain_canonical, "k2026-risk-board")
    priv_auto, _, _ = derive_ed25519_keypair(domain_canonical, "k2026-auto-attester")

    shard_hashes_by_domain: dict[str, dict[str, str]] = {}
    for path, node in nodes.items():
        dom = domain_for_concept_path(path)
        shard_hashes_by_domain.setdefault(dom, {})[path] = compute_node_digest(node)

    remaining = max(0, num_concepts - len(nodes))
    per_domain_base = remaining // clamped_domains
    extra = remaining % clamped_domains

    synthetic_catalog: list[dict[str, Any]] = []
    nodes_by_domain: dict[str, list[str]] = {}
    for p in nodes:
        nodes_by_domain.setdefault(domain_for_concept_path(p), []).append(p)

    # First pass: create all synthetic nodes per domain with cross-domain links
    created_nodes: list[tuple[str, ConceptNode, dict[str, Any]]] = []
    for d_idx, dom_spec in enumerate(selected_domains):
        dom_name = dom_spec["name"]
        count_for_dom = per_domain_base + (1 if d_idx < extra else 0)
        dom_paths: list[str] = list(nodes_by_domain.get(dom_name, []))

        for i in range(count_for_dom):
            homonym = HOMONYMOUS_ENTITY_STEMS[i % len(HOMONYMOUS_ENTITY_STEMS)]
            code = f"{dom_name[:3].upper()}-{i + 1:04d}"
            slug = f"{homonym.lower().replace(' ', '_')}_{i + 1:04d}"
            rel_path = f"{dom_name}/{slug}.md"
            if rel_path in nodes:
                continue

            # Deterministic unique metric value per concept for exact-match evaluation
            if dom_spec["unit"] == "ratio":
                metric_val = round(1.10 + ((i * 7 + d_idx * 3) % 180) * 0.01, 2)
                cel_expr = "policy.metric_value >= 1.0 && policy.metric_value <= 3.5"
                val_str = f"{metric_val:.2f}"
            elif dom_spec["unit"] == "pct":
                metric_val = round(85.0 + ((i * 11 + d_idx * 5) % 149) * 0.1, 1)
                cel_expr = "policy.metric_value >= 50.0 && policy.metric_value <= 100.0"
                val_str = f"{metric_val:.1f}%"
            elif dom_spec["unit"] == "usd":
                metric_val = int(10000 + ((i * 37 + d_idx * 13) % 450) * 1000)
                cel_expr = "policy.metric_value >= 1000 && policy.metric_value <= 5000000"
                val_str = f"USD {metric_val:,}"
            else:
                metric_val = int(5 + ((i * 13 + d_idx * 7) % 360))
                cel_expr = "policy.metric_value >= 1 && policy.metric_value <= 1000"
                val_str = f"{metric_val} {dom_spec['unit']}"

            title = f"{dom_name.replace('_', ' ').title()} {homonym} Rule {code}"
            link_lines: list[str] = []
            if dom_paths:
                prev_target = dom_paths[-1]
                prev_rel = f"./{Path(prev_target).name}"
                link_lines.append(
                    f"- **Related Domain Control:** Linked to [Control {Path(prev_target).stem}]({prev_rel})."
                )
            # Add controlled cross-domain link to core underwriting/policy node on every 5th concept
            if i % 5 == 0 and dom_name != "risk":
                link_lines.append(
                    "- **Cross-Domain Governance:** Aligned with [Underwriting Risk Matrix](../risk/underwriting_matrix.md)."
                )

            body = (
                f"# {title}\n\n"
                f"## Canonical {dom_name.replace('_', ' ').title()} Parameters\n"
                f"- **Control Identifier:** `{code}`\n"
                f"- **{dom_spec['metric']}:** {val_str}\n"
                f"- **Review Cycle:** Quarterly governance attestation for {homonym} ({dom_name})\n"
                + ("\n".join(link_lines) if link_lines else "")
            ).strip()

            fm = ConceptFrontmatter.model_validate(
                {
                    "type": dom_spec["type"],
                    "title": title,
                    "resource": f"https://{domain_canonical}/catalog/{rel_path.removesuffix('.md')}",
                    "canonical_domain": domain_canonical,
                    "tags": list(dom_spec["tags"]) + [homonym.lower().replace(" ", "-"), code.lower()],
                    "epistemic_status": "asserted",
                    "status": "active",
                    "generated": "scaled-enterprise-generator-v1.0",
                    "verified": "risk-governance-committee@enterprise.example.com",
                    "stale_after": "2027-12-31T00:00:00Z",
                    "sources": [
                        {
                            "author": f"{dom_name.replace('_', ' ').title()} Governance Committee",
                            "last_modified": "2026-04-01T00:00:00Z",
                            "license": "Internal-Canonical",
                        }
                    ],
                    "attester": {
                        "runtime": "cel",
                        "expression": cel_expr,
                        "parameters": {"metric_value": metric_val},
                        "executor": "cel-python-runner",
                        "attester": f"did:web:{domain_canonical}#k2026-risk-board",
                    },
                }
            )
            node = parse_concept_markdown(
                rel_path,
                serialize_concept_markdown(ConceptNode(path=rel_path, frontmatter=fm, body=body)),
            )
            nodes[rel_path] = node
            dom_paths.append(rel_path)
            meta = {
                "path": rel_path,
                "domain": dom_name,
                "code": code,
                "title": title,
                "homonym": homonym,
                "metric_name": dom_spec["metric"],
                "expected_value": val_str,
                "is_cross_linked": (i % 5 == 0 and dom_name != "risk"),
            }
            created_nodes.append((dom_name, node, meta))
            synthetic_catalog.append(meta)

        nodes_by_domain[dom_name] = dom_paths

    # Precompute final domain index digests once per domain, then sign shard deltas cleanly
    domain_index_digests = {
        dom_spec["name"]: compute_domain_index_digest(dom_spec["name"], nodes)
        for dom_spec in selected_domains
    }

    for idx_c, (dom_name, node, meta) in enumerate(created_nodes):
        shard = manager.get_shard(dom_name, create=True)
        dom_hashes = shard_hashes_by_domain.setdefault(dom_name, {})
        delta_id = f"delta-2026-04-01-{dom_name}-{len(shard.records) + 1:04d}"
        is_tier_a = (idx_c % 4 == 0)
        tier = GovernanceTier.TIER_A_AUTO if is_tier_a else GovernanceTier.TIER_B_STEWARD
        key_id = (
            f"did:web:{domain_canonical}#k2026-auto-attester"
            if is_tier_a
            else f"did:web:{domain_canonical}#k2026-risk-board"
        )
        priv_key = priv_auto if is_tier_a else priv_board
        approved_by = (
            "auto-policy-attester"
            if is_tier_a
            else "risk-governance-committee@enterprise.example.com"
        )
        shard.append_signed_delta(
            delta_id=delta_id,
            concept_node=node,
            shard_hashes=dom_hashes,
            effective_from="2026-04-01T00:00:00Z",
            governance_tier=tier,
            workflow_state=GovernanceState.OBSERVED,
            author=f"{dom_name.replace('_', ' ').title()} Governance Committee",
            proposed_by="scaled-enterprise-generator-v1.0",
            approved_by=approved_by,
            rationale=f"Register canonical control {meta['code']} for {dom_name}",
            diff=[FieldDiff(field="body.metric", old_value=None, new_value=meta["expected_value"])],
            signing_key_id=key_id,
            private_key=priv_key,
            delta_type=DeltaType.UPSERT,
            domain_index_sha256=domain_index_digests[dom_name],
        )
        dom_hashes[node.path] = compute_node_digest(node)

    # Persist scaled artifacts if requested
    if persist_to_disk:
        for _, node, _ in created_nodes:
            out_path = bundle_dir / node.path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(serialize_concept_markdown(node), encoding="utf-8")
        index_summaries = write_progressive_indexes(bundle_dir, nodes, domain=domain_canonical)
        for dom, shard in sorted(manager.shards.items()):
            shard_log = bundle_dir / dom / "log.md"
            if shard_log.exists():
                shard_log.unlink()
            shard.save(shard_log)
        root_manifest = manager.build_root_manifest(
            canonical_domain=domain_canonical,
            index_summaries=index_summaries,
            signing_key_id=f"did:web:{domain_canonical}#k2026-risk-board",
            private_key=priv_board,
            generated_at="2026-06-15T10:10:00Z",
            manifest_id=f"root-manifest-scaled-{len(nodes)}",
        )
        ShardedLedgerManager.save_root_manifest(bundle_dir, root_manifest)
    else:
        from okf_gov.core.index_builder import build_domain_index_texts

        index_summaries = build_domain_index_texts(nodes, domain=domain_canonical)
        root_manifest = manager.build_root_manifest(
            canonical_domain=domain_canonical,
            index_summaries=index_summaries,
            signing_key_id=f"did:web:{domain_canonical}#k2026-risk-board",
            private_key=priv_board,
            generated_at="2026-06-15T10:10:00Z",
            manifest_id=f"root-manifest-scaled-{len(nodes)}",
        )

    # Generate stratified evaluation queries (single-hop, homonymous disambiguation, multi-hop, negative rejection)
    stratified_queries: list[dict[str, Any]] = []
    if synthetic_catalog:
        sampled = rng.sample(
            synthetic_catalog, k=min(len(synthetic_catalog), max(1, num_queries))
        )
        for q_idx, item in enumerate(sampled):
            q_mod = q_idx % 10
            if q_mod == 9:
                # 10% Negative Rejection queries (unannounced entities)
                stratified_queries.append(
                    {
                        "query_id": f"q-s11-{q_idx + 1:04d}",
                        "query_type": "negative_rejection",
                        "domain": item["domain"],
                        "target_path": None,
                        "expected_value": None,
                        "query": f"What is the quantum orbital derivative margin for NonExistent Product XYZ-{q_idx + 9000}?",
                    }
                )
            elif q_mod in (7, 8) and item["is_cross_linked"]:
                stratified_queries.append(
                    {
                        "query_id": f"q-s11-{q_idx + 1:04d}",
                        "query_type": "multi_hop",
                        "domain": item["domain"],
                        "target_path": item["path"],
                        "expected_value": item["expected_value"],
                        "query": (
                            f"For {item['title']} ({item['code']}), what is the {item['metric_name']} "
                            "and what DSCR governs the linked Underwriting Risk Matrix?"
                        ),
                    }
                )
            elif q_mod in (4, 5, 6):
                stratified_queries.append(
                    {
                        "query_id": f"q-s11-{q_idx + 1:04d}",
                        "query_type": "homonymous_disambiguation",
                        "domain": item["domain"],
                        "target_path": item["path"],
                        "expected_value": item["expected_value"],
                        "query": (
                            f"Under the {item['domain'].replace('_', ' ')} domain, what is the "
                            f"{item['metric_name']} for {item['homonym']} Rule {item['code']}?"
                        ),
                    }
                )
            else:
                stratified_queries.append(
                    {
                        "query_id": f"q-s11-{q_idx + 1:04d}",
                        "query_type": "single_hop",
                        "domain": item["domain"],
                        "target_path": item["path"],
                        "expected_value": item["expected_value"],
                        "query": f"What is the {item['metric_name']} specified in {item['title']}?",
                    }
                )

    bundle = LoadedOkfBundle(
        bundle_dir=bundle_dir,
        manifest=core_bundle.manifest,
        dns_txt_record=core_bundle.dns_txt_record,
        nodes=nodes,
        index_summaries=index_summaries,
        ledger=manager,
        root_manifest=root_manifest,
    )
    return bundle, stratified_queries
