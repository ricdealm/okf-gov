# OKF-Gov — Official *IEEE Access* Submission Package

This directory contains the complete, publication-ready submission package targeting ***IEEE Access*** (Research Article).

## Directory Contents

| File | Description |
| :--- | :--- |
| `main.tex` | Main manuscript formatted for the official `\documentclass{ieeeaccess}` template (double-column, drop-in compatible with Overleaf; Eq. `(2)` split across 2 lines for 3.5-in column width). |
| `OKF-Gov_IEEE_Access_DoubleColumn.pdf` | Ready-to-inspect **16-page US-Letter double-column PDF** (vector SVGs, full-width `table*`/`figure*` floats, Times serif, running headers, 2-column References). |
| `references.bib` | Verified and expanded IEEE bibliography (38 entries; 0 retractions). |
| `supplementary_material.tex` | Companion Supplementary Material containing former Appendix A (verbatim OKF-Gov artifacts) and full reproducibility manifest. |
| `manuscript_ieee_access.md` | 1:1 Markdown mirror synchronized with `main.tex` and the revised Google Doc tab (`v6 — IEEE Access Submission`). |
| `reference_audit_report.md` | Full audit trail of all 19 original references (5 upgraded to peer-reviewed venues) + 17 newly added archival references. |
| `architecture_evolution_guide.md` | Concise objective English summary of architectural and benchmark evolution (`v4.4 → v5.0 → v5.2 → v6`) mirrored to an auxiliary Google Doc tab. |
| `SUBMISSION_CHECKLIST.md` | Step-by-step ScholarOne / Overleaf / IEEE Grammar Checker / Zenodo DOI checklist. |
| `figures/fig1..5.{svg,pdf,png}` | 5 publication-grade vector (SVG/PDF) and raster (2400px PNG) figures; Figures 4 and 5 read directly from canonical JSON reports. |
| `scripts/generate_figures.py` | Reproducible Python script generating all 5 figures (Chrome headless SVG → PDF + macOS `sips` PDF → PNG). |
| `scripts/format_gdoc_ieee_two_col.py` | Generates native Google Docs API batch JSONs applying US-Letter IEEE margins, serif typography, and **12 two-column / 12 full-width one-column continuous sections** on Tab `t.bq40njc82akr`. |
| `scripts/build_ieee_preview_pdf.py` | Renders `OKF-Gov_IEEE_Access_DoubleColumn.pdf` via Chrome headless CSS multi-column layout + inline vector SVGs. |
| `scripts/verify_manuscript.py` | Automated audit validating Abstract word count, citation parity, metric parity vs. JSON reports, acronyms, and LaTeX balance. |

## Compiling on Overleaf

Because IEEE's proprietary `ieeeaccess.cls` class and header/logo assets (`logo.png`, `bullet.png`, `ieeelogo.png`) cannot be redistributed inside an Apache-2.0 repository:

1. Open the official **IEEE Access** template on Overleaf (or download from the [IEEE Template Selector](https://template-selector.ieee.org/)).
2. Upload `main.tex`, `references.bib`, and the `figures/` folder (`fig1..5.pdf` + your `author_photo.png` renamed or updated in `\begin{IEEEbiography}`).
3. Fill the remaining bracketed `[AUTHOR: ...]` metadata fields (funding, COI, AI-disclosure confirmation, Zenodo DOI, and ≤100-word bio; ORCID `0009-0008-4973-0027` is already filled).
4. Compile with **pdfLaTeX + BibTeX** and verify total page count is under the 20-page *IEEE Access* recommendation (~15–17 pages expected).
5. Compile `supplementary_material.tex` separately on Overleaf and upload as **Supplementary Material** in ScholarOne.

## Note on `"noul"` in Table III

`"noul"` is **not** a typo for `"null"`. It is the real Vertex Decisions API question type for continuous binary-probability scoring (`[0, 1]`), documented in `src/okf_gov/core/decision_provider.py`. Both `main.tex` and `manuscript_ieee_access.md` clarify this explicitly as `binary-probability (noul)/choice/score`.
