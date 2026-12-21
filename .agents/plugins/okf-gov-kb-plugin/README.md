# OKF-Gov KB & Benchmark Studio Plugin

Shareable Agent Plugin packaging OKF-Gov Alpha KB onboarding, Bounded Autonomy governance rules, and immutable benchmark profile versioning workflows.

## Included Customizations

- **`rules/AGENTS.md`**: Always-on guardrails for Bounded Autonomy (`proposed` vs. `asserted`), Pure OKF v0.3 / v0.2 concept files, write-once benchmark profile immutability (`parent_profile_sha256` chaining, never overwriting prior versions), and honest statistical readiness reporting (`Incubating / Evaluator Mode` vs. `Statistically Valid Benchmark`).
- **`skills/okf-gov-kb-onboarding/SKILL.md`**: End-to-end procedure to onboard `.pdf`, `.md`, `.markdown`, and `.txt` documents via `okf-gov` CLI (including `--dry-run-plan`, `--split-by-topics`, `--max-concept-tokens`, `--metadata-file`, `--architect-model`, and `--keep-empty`) or FastAPI endpoints with embeddings clustering/deduplication, quality curation/discard review, and isolated Single-KB readiness evaluation.
- **`skills/okf-gov-benchmark-profiles/SKILL.md`**: End-to-end procedure to extend existing benchmark profiles (`vN -> vN+1`), create new benchmark families (`v1`), automatically chain `v1 -> v2` bitemporal concept updates, and satisfy the 3D statistical readiness criteria (`>= 5` distinct KBs across `>= 2` domains, `>= 1` multi-version KB, `>= 30` genuine stratified queries).
