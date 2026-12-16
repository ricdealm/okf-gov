# OKF-Gov KB & Benchmark Governance Rules

1. **Strict Privilege Separation (`proposed` vs. `asserted`):**
   Every ingested or updated Knowledge Base draft MUST enter `GovernanceGateway` with `epistemic_status: proposed` and `verified: null`. Never forge cryptographic signatures, never hold Tier B private signing keys inside ingestion agents, and never bypass fail-closed AST Tier A/B gating.

2. **Pure OKF v0.3 / v0.2 Concept Files:**
   Never inject `content_sha256`, `last_delta_id`, `prev_delta_sha256`, `ed25519_signature`, or `usage_count` into concept YAML frontmatter. Preserve custom producer keys (`x-<producer>-<name>` and legacy `x_*`) losslessly, and never add YAML frontmatter to `log.md` or subdirectory `<dir>/index.md` files.

3. **Write-Once Immutable Benchmark Profiles (Never Overwrite):**
   Never edit, overwrite, or delete an existing file under `config/profiles/*.yaml` when adding a new KB to a benchmark.
   - To include a new or updated KB in an existing benchmark, ALWAYS mint a new version (`<family>__v<N+1>.yaml`) chained via `parent_profile_sha256` using `okf-gov benchmark-profile add-kb --extend ...` or `POST /api/benchmarks/profiles/commit-version`.
   - To create a brand-new benchmark family, ALWAYS mint `<family>__v1.yaml` via `--new-family` / `mode="create_new"`.

4. **Statistical Honesty (`Evaluator` vs. `Benchmark`):**
   Never present an `incubating_evaluator` profile (`< 5` distinct curated KBs, `< 2` domains, `0` multi-version `v1 -> v2` concepts, or `< 30` genuine stratified queries across all 5 Suite 1 categories) as a statistically validated `H1`/`H2` benchmark. Always surface its exact missing dimensions until it graduates to `statistically_valid` or `preprint_grade`.
