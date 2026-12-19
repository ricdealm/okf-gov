---
name: okf-gov-benchmark-profiles
description: Synthesize benchmark evaluation artifacts from newly created or updated OKF v0.3 / v0.2 KBs, mint immutable parent-chained benchmark profile versions (v1, v2, ...), and enforce the 3D statistical readiness gate separating single-KB Evaluators from Statistically Valid Benchmarks.
---

# OKF-Gov Immutable Benchmark Profile Versioning Skill

## Purpose
Ensure every newly created or updated Knowledge Base (KB) can be evaluated cleanly in empirical benchmarks **without ever overwriting existing benchmark baselines** and **without mistaking an underpowered Evaluator for a statistically valid Benchmark**. Profiles natively support **OKF v0.3** (`okf_version: "0.3"`, `steward_actor: "human:<id>"`, `status: stable`/`deprecated` + `superseded_by`) alongside 100% backward-compatible OKF v0.2 baselines, with Suite 2 verifying strict RFC 2119 v0.3 conformance (`okf-gov lint --strict-v03`) and Suite 3 enforcing all **9 fail-closed tamper checks** (including forged `human-reviewed` YAML blocks and frontmatter-stripping disguise attacks).

## 3-Dimensional Statistical Readiness Gate
A profile is classified deterministically across three independent statistical axes (`evaluate_profile_statistical_readiness`):
1. **Corpus Breadth & Non-Pseudoreplication:** $\ge 5$ distinct curated KBs across $\ge 2$ domain folders (zero synthetic query cloning).
2. **Bitemporal & Cryptographic Depth:** $\ge 1$ concept with $\ge 2$ chained ledger revisions ($v_1 \rightarrow v_2$ with `supersedes_delta_id`) so Suites 2 & 3 empirically verify Point-in-Time reconstruction, temporal drift refutation, and key-revocation history preservation.
3. **Stratified Permutation Power:** $\ge 30$ genuine queries balanced across all 5 Suite 1 strata (`canonical`, `conflicts`, `disentanglement`, `negative_rejection`, `indirect_injection`, $\ge 4$ per stratum) so `paired_permutation_p_value` can cross $\alpha = 0.05$ ($p_{\min} \le 0.031$ per stratum).

Lifecycle tiers:
- **`incubating_evaluator`**: `< 5` KBs, `< 2` domains, `0` multi-version `v1 -> v2` KBs, or `< 30` queries. Allowed for `v1..vK` onboarding, with `h1_validated=False` and `h2_validated=False` and an exact gap checklist.
- **`statistically_valid`**: All 3 axes satisfied. Unlocks `Statistically Valid Benchmark` and empirical `H1` / `H2` hypothesis claims.
- **`preprint_grade`**: $\ge 8$ curated KBs (or $\ge 50$ total), $\ge 3$ domains, expired `stale_after` coverage, and $\ge 50$ stratified queries.

## Operations (CLI & API)

### 1. List Families, Versions & SHA-256 Lineage
```bash
okf-gov benchmark-profile list --profiles-dir config/profiles
```
API: `GET /api/benchmarks/profiles`

### 2. Extend an Existing Benchmark (Immutable `vN -> vN+1`)
Never modify the existing parent YAML. Always mint a new version chained by `parent_profile_sha256`:
```bash
okf-gov benchmark-profile add-kb \
  --target ./my_okf_repo \
  --concept policies/new_policy.md \
  --extend config/profiles/my_family__v1.yaml \
  --profiles-dir config/profiles
```
- If `policies/new_policy.md` already exists in the parent profile or repository ledger with different content, the synthesizer **automatically chains `v1 -> v2`** (`supersedes_delta_id`, `historical_tau`, `active_tau`, and a `temporal_drift` distractor).
- Pass `--live` to enable hybrid AST + configured LLM enrichment (screened by Prompt Guard).
- API workflow: `POST /api/benchmarks/profiles/preview-contribution` -> human review/edit -> `POST /api/benchmarks/profiles/commit-version`.

### 3. Create a Brand-New Benchmark Family (`v1`)
```bash
okf-gov benchmark-profile add-kb \
  --target ./my_okf_repo \
  --concept policies/first_policy.md \
  --new-family custom-domain-bench \
  --profiles-dir config/profiles
```
Check statistical readiness immediately afterward:
```bash
okf-gov benchmark-profile inspect --profile custom-domain-bench-v1 --profiles-dir config/profiles
```
Continue adding distinct KBs across domains and at least one `v1 -> v2` concept revision via `--extend` until `tier` graduates to `statistically_valid`.
