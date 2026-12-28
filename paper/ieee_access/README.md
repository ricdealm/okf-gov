# OKF-Gov — *IEEE Access* Public Reproducibility Package

This directory contains the public reproducibility artifacts accompanying the *IEEE Access* research article *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*.

## Directory Contents

| File | Description |
| :--- | :--- |
| `supplementary_material.tex` | Companion Supplementary Material containing verbatim OKF-Gov profile specification examples, immutable profile SHA-256 checksums, upstream bundle pin, GraphRAG indexing overhead, and cold-start stage-level latency decomposition. |
| `architecture_evolution_guide.md` | Concise engineering overview of the architecture and benchmark evolution (`v4.4 → v5.0 → v5.2 → v6 → v6.1.0`), component reference matrix, and final verified empirical scorecard. |
| `figures/fig1..5.{svg,pdf,png}` | Five publication-grade vector (SVG/PDF) and raster (PNG) figures; Figures 4 and 5 are generated directly from canonical JSON evaluation reports. |
| `scripts/generate_figures.py` | Reproducible Python script generating all five figures (Chrome headless SVG → PDF + macOS `sips` PDF → PNG). |

## Reproducing Figures & Tests

```bash
# 1. Offline deterministic test suite (127 non-live tests, incl. v6.1.0 opt-in audit/calibration)
.venv/bin/pytest -q -k "not live"

# 2. Regenerate figures directly from canonical JSON reports
python3 paper/ieee_access/scripts/generate_figures.py

# 3. Optional v6.1.0 held-out reranker calibration (does not alter v6.0.0 runs)
.venv/bin/okf-gov calibrate-reranker --audit-jsonl per_query_audit.jsonl --mode okf_gov
```

## Note on `"noul"` in Table III

`"noul"` is **not** a typo for `"null"`. It is the Vertex Decisions API question type for continuous binary-probability scoring (`[0, 1]`), documented in `src/okf_gov/core/decision_provider.py`.
