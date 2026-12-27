# *IEEE Access* Submission Checklist — OKF-Gov

Use this checklist right before uploading to the [IEEE Access ScholarOne portal](https://mc.manuscriptcentral.com/ieee-access).

## 1. Template & Compilation (Overleaf / Official IEEE Template)
- [ ] Download official *IEEE Access* LaTeX template from the [IEEE Template Selector](https://template-selector.ieee.org/) or open directly on Overleaf.
- [ ] Upload `paper/ieee_access/main.tex`, `paper/ieee_access/references.bib`, and `paper/ieee_access/figures/fig1..4.pdf`.
- [ ] Replace `figures/author_photo_placeholder.png` with a 1 in × 1.25 in passport-style headshot (300 DPI PNG/JPG).
- [ ] Compile cleanly with zero missing references (`[?]`) and verify there is **no `"DRAFT"` watermark**.
- [ ] Confirm main manuscript stays **under 20 pages** (no page-limit justification needed).
- [ ] Compile `supplementary_material.tex` as a separate PDF for the **Supplementary Material** upload slot.
- [ ] Upload **both** the compiled main PDF and the matching LaTeX source `.zip` (exact content parity required).

## 2. Author Metadata & Required IEEE Access Disclosures
Search `main.tex` for `[AUTHOR:` and replace every marker:
- [x] **ORCID iD:** Add public, populated ORCID iD (`0009-0008-4973-0027`) in `\corresp{...}` (reminder: link it to your ScholarOne account).
- [ ] **Funding:** Confirm *"This work received no external funding."* or insert sponsor/grant numbers in `\tfootnote{...}` and `Acknowledgment`.
- [ ] **Competing Interests:** Confirm no conflicts OR disclose relevant employer/cloud-platform affiliation (e.g., Google Cloud) clearly.
- [ ] **Generative AI Disclosure:** Confirm exact AI tool names and usage scope inside `Acknowledgment` (mandatory per IEEE Access 2026 policy).
- [ ] **Author Biography:** Finalize biography (≤ 100 words: degrees, institutions, years, role, research interests) in `\begin{IEEEbiography}`.
- [ ] **Article Type:** Select **`Research Article`** in ScholarOne (safe default; `Applied Research` also fits quantitative validation).
- [ ] **Index Terms:** Confirm all 8 terms in alphabetical order (portal requires 3–10 keywords).

## 3. Grammar, Style & PDF Quality Checks
- [ ] Run the **IEEE Grammar Checker** (or equivalent academic proofreading) recommended by *IEEE Access* before final upload — poor grammar triggers desk rejection.
- [ ] Validate compiled PDF formatting and embedded fonts if requested via **IEEE PDF eXpress**.
- [ ] Spot-check Table III (`binary-probability (noul)/choice/score`), Equations `(1a)`, `(1b)`, `(2)`, and `Algorithm 1`.
- [ ] Verify Figures 1–4 render crisply at print zoom (vector PDFs embedded cleanly).

## 4. Code Archiving & Permanent DOI (Recommended)
- [x] Fill your public ORCID (`0009-0008-4973-0027`) inside root `CITATION.cff`.
- [ ] Tag a release on GitHub (e.g., `v0.4.0` / `v5.2.0`) and enable Zenodo–GitHub integration to mint a permanent DOI.
- [ ] Paste the Zenodo DOI into the `Code and Data Availability` paragraph at the end of Section VII before camera-ready submission.
- [ ] Confirm repository `LICENSE` (`Apache-2.0`) is visible on GitHub.

## 5. Pre-Submission Automated Audit (Already Passing Locally)
- [x] Abstract word count within **150–250 words** (single paragraph, zero citations, zero numbered equations).
- [x] All **19 original references** verified (0 retractions; 5 upgraded from arXiv preprints to peer-reviewed venues).
- [x] Expanded to **36 verified references** (72.2% peer-reviewed + formal IETF/W3C standards).
- [x] All numerical results in Tables IV–VII and Appendix Table A-II match canonical JSON reports (`benchmark_report.json`).
- [x] `"noul"` clarified as Vertex Decisions API binary-probability type (not changed to `"null"`).
- [x] Appendix A moved to `supplementary_material.tex` to keep main paper comfortably under 20 pages.
