"""Generalizable CLI for initializing, importing KBs into, and verifying OKF-Gov Alpha repositories.

Usage:
    okf-gov init --target ./my_okf_repo --config config/okf_gov.yaml
    okf-gov import-kbs --source ./raw_kbs --target ./my_okf_repo --bootstrap-sign
    okf-gov verify --target ./my_okf_repo
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from okf_gov.artifacts.builder import load_okf_bundle, verify_okf_bundle_on_disk
from okf_gov.artifacts.bundle_planner import (
    BundleAnalysisReport,
    BundleBuildSpec,
    BundleSizeBudget,
    ConceptMetadataInput,
    load_bundle_spec_file,
)
from okf_gov.artifacts.importer import import_kb_directory, init_governed_repository
from okf_gov.core.config import load_repository_config
from okf_gov.core.conformance import lint_okf_bundle, migrate_bundle_to_v03
from okf_gov.core.profile import (
    DEFAULT_PROFILES_DIR,
    ProfileImmutabilityError,
    resolve_benchmark_profile_by_id,
)
from okf_gov.evaluation.profile_builder import (
    commit_profile_version_to_disk,
    compose_next_profile_version,
    evaluate_profile_statistical_readiness,
    list_benchmark_profiles_detailed,
    synthesize_kb_benchmark_contribution,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="okf-gov",
        description="OKF-Gov Alpha CLI — initialize governed OKF repositories, import custom KBs, and verify cryptographic integrity.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser(
        "init",
        help="Initialize an empty governed OKF repository from config/okf_gov.yaml.",
    )
    p_init.add_argument("--target", type=Path, required=True, help="Target repository directory.")
    p_init.add_argument("--config", type=Path, default=None, help="Path to okf_gov.yaml config.")
    p_init.add_argument("--domain", type=str, default=None, help="Override canonical_domain.")
    p_init.add_argument("--overwrite", action="store_true", help="Overwrite existing manifest.")

    p_imp = sub.add_parser(
        "import-kbs",
        help="Import a folder of Markdown, text, or PDF KBs via the 3-Stage ADK Ingestion Skill.",
    )
    p_imp.add_argument("--source", type=Path, required=True, help="Source folder of .md/.markdown/.txt/.pdf KBs.")
    p_imp.add_argument("--target", type=Path, required=True, help="Target OKF-Gov repository directory.")
    p_imp.add_argument("--config", type=Path, default=None, help="Path to okf_gov.yaml config.")
    p_imp.add_argument("--domain", type=str, default=None, help="Override canonical_domain.")
    p_imp.add_argument(
        "--default-dir",
        type=str,
        default="concepts",
        help="Default domain subdirectory for root-level source files (default: concepts).",
    )
    p_imp.add_argument(
        "--bootstrap-sign",
        action="store_true",
        help="Sign imported baseline concepts with the active Tier B Steward key (sandbox bootstrap only).",
    )
    p_imp.add_argument(
        "--live",
        action="store_true",
        help="Run the ADK ingestion agents using the live LLM configured in config/llm_config.yaml.",
    )
    p_imp.add_argument("--llm-model", type=str, default=None, help="Override live LLM model.")
    p_imp.add_argument("--metadata-file", type=Path, default=None, help="Path to okf_bundle_spec.yaml/.json.")
    p_imp.add_argument("--effective-from", type=str, default=None, help="Default document/release date (YYYY-MM-DD or ISO-8601).")
    p_imp.add_argument("--stale-after-days", type=int, default=None, help="Default freshness TTL in days.")
    p_imp.add_argument("--author", type=str, default=None, help="Default author attribution.")
    p_imp.add_argument("--tags", type=str, default=None, help="Comma-separated default tags.")
    p_imp.add_argument("--split-by-topics", action="store_true", help="Recursively split large files into atomic topic concepts.")
    p_imp.add_argument("--max-concept-tokens", type=int, default=900, help="Hard ceiling in tokens per concept (default: 900).")
    p_imp.add_argument("--architect-model", type=str, default=None, help="Override Architect LLM model for structuring/planning (defaults to llm_config.yaml architect_model).")
    p_imp.add_argument("--keep-empty", action="store_true", help="Keep heading-only/empty sections instead of auto-dropping them during build.")
    p_imp.add_argument("--dry-run-plan", action="store_true", help="Output BundleAnalysisReport JSON without writing files.")

    p_ver = sub.add_parser(
        "verify",
        help="Cryptographically verify .okf/ledger.jsonl, Ed25519 signatures, .okf/history/, and working .md files.",
    )
    p_ver.add_argument("--target", type=Path, required=True, help="Target OKF-Gov repository directory.")
    p_ver.add_argument(
        "--strict-working-tree",
        action="store_true",
        help="Also verify zero pending .okf/proposals/*.json, all .md files governed & asserted, and synced index.md files.",
    )

    p_prom = sub.add_parser(
        "promote-proposal",
        help="Promote a staged .okf/proposals/<id>.json draft into full .okf/ledger.jsonl, .okf/history/, and index.md.",
    )
    p_prom.add_argument("--target", type=Path, required=True, help="Target OKF-Gov repository directory.")
    p_prom.add_argument("--proposal", type=Path, required=True, help="Path to .okf/proposals/<id>.json file.")
    p_prom.add_argument("--config", type=Path, default=None, help="Path to okf_gov.yaml config.")
    p_prom.add_argument("--steward", type=str, default=None, help="Override Steward ID.")
    p_prom.add_argument("--signing-key", type=str, default=None, help="Override Tier B signing key ID.")

    p_lint = sub.add_parser(
        "lint",
        help="Validate an OKF repository against OKF v0.3 RFC 2119 conformance rules.",
    )
    p_lint.add_argument("--target", type=Path, required=True, help="Target OKF repository directory.")
    p_lint.add_argument(
        "--strict-v03",
        action="store_true",
        help="Enforce strict OKF v0.3 rules (okf_version=='0.3', structured generated/verified, status='stable').",
    )

    p_mig = sub.add_parser(
        "migrate-v03",
        help="Upgrade an OKF v0.2 bundle to OKF v0.3 conformance (optionally committing signed ledger deltas).",
    )
    p_mig.add_argument("--target", type=Path, required=True, help="Target OKF repository directory.")
    p_mig.add_argument("--config", type=Path, default=None, help="Path to okf_gov.yaml config.")
    p_mig.add_argument("--dry-run", action="store_true", help="Preview migration actions without writing files.")
    p_mig.add_argument(
        "--portable-links",
        action="store_true",
        help="Convert legacy [[wikilinks]] to RFC 3986 percent-encoded relative Markdown links.",
    )
    p_mig.add_argument(
        "--migrate-x-keys",
        action="store_true",
        help="Convert legacy underscored x_* extension keys to hyphenated x-okfgov-* keys.",
    )
    p_mig.add_argument(
        "--sign",
        action="store_true",
        help="Commit signed Tier B ledger deltas for migrated concept files (sandbox signing).",
    )
    p_mig.add_argument("--steward", type=str, default=None, help="Override Steward actor identity.")

    p_bp = sub.add_parser(
        "benchmark-profile",
        help="Manage immutable versioned benchmark profiles and statistical readiness gates.",
    )
    bp_sub = p_bp.add_subparsers(dest="bp_action", required=True)

    p_bp_list = bp_sub.add_parser("list", help="List benchmark profile families, versions, and statistical readiness.")
    p_bp_list.add_argument("--profiles-dir", type=Path, default=DEFAULT_PROFILES_DIR, help="Profiles directory.")

    p_bp_insp = bp_sub.add_parser("inspect", help="Inspect a benchmark profile's statistical readiness and lineage.")
    p_bp_insp.add_argument("--profile", type=str, required=True, help="Profile ID or path to profile YAML.")
    p_bp_insp.add_argument("--profiles-dir", type=Path, default=DEFAULT_PROFILES_DIR, help="Profiles directory.")

    p_bp_add = bp_sub.add_parser(
        "add-kb",
        help="Synthesize benchmark probes from 1+ KBs and write a new immutable benchmark profile version.",
    )
    p_bp_add.add_argument("--target", type=Path, required=True, help="Governed OKF-Gov repository directory.")
    p_bp_add.add_argument("--concept", action="append", required=True, help="Concept path inside target repo (repeatable).")
    bp_mode_grp = p_bp_add.add_mutually_exclusive_group(required=True)
    bp_mode_grp.add_argument("--extend", type=str, default=None, help="Existing profile ID or YAML path to extend (creates vN+1).")
    bp_mode_grp.add_argument("--new-family", type=str, default=None, help="Brand-new benchmark family slug (creates v1).")
    p_bp_add.add_argument("--profiles-dir", type=Path, default=DEFAULT_PROFILES_DIR, help="Profiles output directory.")
    p_bp_add.add_argument("--author", type=str, default="CLI Steward", help="Author identity recorded on version.")
    p_bp_add.add_argument("--rationale", type=str, default="", help="Changelog / version rationale.")
    p_bp_add.add_argument("--live", action="store_true", help="Enable optional LLM probe synthesis.")
    p_bp_add.add_argument("--llm-model", type=str, default=None, help="Override LLM model for live probe synthesis.")

    p_cal = sub.add_parser(
        "calibrate-reranker",
        help="Calibrate Stage 3 (tau_rr, tau_margin) thresholds from a held-out per_query_audit.jsonl file.",
    )
    p_cal.add_argument("--audit-jsonl", type=Path, required=True, help="Path to per_query_audit.jsonl.")
    p_cal.add_argument("--mode", type=str, default="okf_gov", help="Retrieval mode to calibrate (default: okf_gov).")
    p_cal.add_argument(
        "--hallucination-penalty",
        type=float,
        default=2.0,
        help="Penalty weight for answering an unanswerable query (default: 2.0).",
    )
    p_cal.add_argument(
        "--abstention-penalty",
        type=float,
        default=1.0,
        help="Penalty weight for abstaining on an answerable query (default: 1.0).",
    )

    args = parser.parse_args(argv)

    if args.command == "init":
        cfg = load_repository_config(args.config)
        if args.domain:
            cfg.canonical_domain = args.domain.strip()
        bundle = init_governed_repository(
            args.target,
            repo_config=cfg,
            overwrite_manifest=args.overwrite,
        )
        print(
            json.dumps(
                {
                    "status": "initialized",
                    "target": str(args.target),
                    "canonical_domain": bundle.manifest.canonical_domain,
                    "keys": [
                        {"key_id": k.key_id, "role_scope": k.role_scope, "public_key": k.public_key}
                        for k in bundle.manifest.keys
                    ],
                },
                indent=2,
            )
        )
        return 0

    if args.command == "import-kbs":
        cfg = load_repository_config(args.config)
        if args.domain:
            cfg.canonical_domain = args.domain.strip()
        spec: BundleBuildSpec | None = None
        if args.metadata_file is not None:
            spec = load_bundle_spec_file(args.metadata_file)
        if any(
            v is not None
            for v in (args.effective_from, args.stale_after_days, args.author, args.tags)
        ):
            spec = spec or BundleBuildSpec()
            defaults_data = spec.defaults.model_dump()
            if args.effective_from is not None:
                defaults_data["effective_from"] = args.effective_from
            if args.stale_after_days is not None:
                defaults_data["stale_after_days"] = args.stale_after_days
            if args.author is not None:
                defaults_data["author"] = args.author
            if args.tags is not None:
                defaults_data["tags"] = [t.strip() for t in args.tags.split(",") if t.strip()]
            spec.defaults = ConceptMetadataInput.model_validate(defaults_data)
        if args.split_by_topics or args.dry_run_plan or args.architect_model or args.keep_empty:
            spec = spec or BundleBuildSpec()
            if args.split_by_topics or args.dry_run_plan:
                spec.split_by_topics = True
            if args.architect_model:
                spec.architect_model = args.architect_model.strip()
            if args.keep_empty:
                spec.auto_drop_empty = False
            spec.size_budget = BundleSizeBudget(
                target_concept_tokens=min(spec.size_budget.target_concept_tokens, args.max_concept_tokens),
                max_concept_tokens=args.max_concept_tokens,
                min_concept_tokens=min(spec.size_budget.min_concept_tokens, args.max_concept_tokens),
                separate_distinct_topics=spec.size_budget.separate_distinct_topics,
            )

        result = import_kb_directory(
            args.source,
            args.target,
            repo_config=cfg,
            bootstrap_sign=args.bootstrap_sign,
            prefer_live=args.live,
            model_name=args.llm_model,
            default_domain_dir=args.default_dir,
            bundle_spec=spec,
            split_by_topics=args.split_by_topics,
            max_concept_tokens=args.max_concept_tokens,
            dry_run_plan=args.dry_run_plan,
        )
        if isinstance(result, BundleAnalysisReport):
            print(result.model_dump_json(indent=2))
            return 0
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        return 0 if result.verified and result.succeeded == result.total_files else 1

    if args.command == "verify":
        ok, errs = verify_okf_bundle_on_disk(
            args.target, strict_working_tree=args.strict_working_tree
        )
        print(
            json.dumps(
                {
                    "target": str(args.target),
                    "strict_working_tree": args.strict_working_tree,
                    "verified": ok,
                    "errors": errs,
                },
                indent=2,
            )
        )
        return 0 if ok else 1

    if args.command == "promote-proposal":
        from okf_gov.artifacts.publisher import promote_proposal_file_on_disk

        cfg = load_repository_config(args.config)
        res = promote_proposal_file_on_disk(
            args.target,
            args.proposal,
            repo_config=cfg,
            steward_id=args.steward,
            signing_key_id=args.signing_key,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("verified") else 1

    if args.command == "lint":
        report = lint_okf_bundle(args.target, strict_v03=args.strict_v03)
        print(report.model_dump_json(indent=2))
        return 0 if report.conformant else 1

    if args.command == "migrate-v03":
        cfg = load_repository_config(args.config)
        mig_report = migrate_bundle_to_v03(
            args.target,
            dry_run=args.dry_run,
            portable_links=args.portable_links,
            migrate_x_keys=args.migrate_x_keys,
            sign_migration=args.sign,
            repo_config=cfg,
            steward_actor=args.steward,
        )
        print(mig_report.model_dump_json(indent=2))
        if not args.dry_run and args.sign and mig_report.verified_after is False:
            return 1
        return 0

    if args.command == "benchmark-profile":
        if args.bp_action == "list":
            payload = list_benchmark_profiles_detailed(args.profiles_dir)
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return 0

        if args.bp_action == "inspect":
            try:
                p_path, p_obj = resolve_benchmark_profile_by_id(
                    args.profile, profiles_dir=args.profiles_dir
                )
            except FileNotFoundError as exc:
                print(json.dumps({"error": str(exc)}, indent=2))
                return 1
            readiness = evaluate_profile_statistical_readiness(p_obj)
            print(
                json.dumps(
                    {
                        "profile_id": p_obj.profile_id,
                        "family_id": p_obj.effective_family_id,
                        "version": p_obj.version,
                        "file_path": str(p_path),
                        "parent_profile_id": p_obj.parent_profile_id,
                        "parent_profile_sha256": p_obj.parent_profile_sha256,
                        "statistical_readiness": readiness,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 0

        if args.bp_action == "add-kb":
            bundle = load_okf_bundle(args.target)
            nodes = []
            for cp in args.concept:
                node = bundle.nodes.get(cp)
                if node is None:
                    print(json.dumps({"error": f"Concept not found in {args.target}: {cp}"}, indent=2))
                    return 1
                nodes.append(node)

            try:
                mode = "extend_existing" if args.extend else "create_new"
                base_prof = None
                if mode == "extend_existing":
                    _, base_prof = resolve_benchmark_profile_by_id(
                        args.extend, profiles_dir=args.profiles_dir
                    )
                draft = synthesize_kb_benchmark_contribution(
                    nodes,
                    base_profile=base_prof,
                    base_bundle=bundle,
                    author=args.author,
                    rationale=args.rationale,
                    prefer_live=args.live,
                    model_name=args.llm_model,
                )
                next_prof, out_filename, _, _ = compose_next_profile_version(
                    draft,
                    mode=mode,
                    base_profile_id=args.extend,
                    new_family_id=args.new_family,
                    profiles_dir=args.profiles_dir,
                    changelog_summary=args.rationale,
                    author_name=args.author,
                )
                saved = commit_profile_version_to_disk(
                    next_prof,
                    out_filename,
                    profiles_dir=args.profiles_dir,
                )
                print(json.dumps(saved, indent=2, ensure_ascii=False))
                return 0
            except (ProfileImmutabilityError, FileNotFoundError) as exc:
                print(json.dumps({"error": str(exc)}, indent=2))
                return 1

    if args.command == "calibrate-reranker":
        from okf_gov.evaluation.reranker_calibration import (
            calibrate_reranker_thresholds,
            load_calibration_samples_from_audit_jsonl,
        )

        try:
            samples = load_calibration_samples_from_audit_jsonl(
                args.audit_jsonl, mode=args.mode
            )
            result = calibrate_reranker_thresholds(
                samples,
                hallucination_penalty=args.hallucination_penalty,
                abstention_penalty=args.abstention_penalty,
            )
        except (FileNotFoundError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}, indent=2))
            return 1
        print(json.dumps(result, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
