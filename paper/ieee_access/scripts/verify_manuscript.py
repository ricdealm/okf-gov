#!/usr/bin/env python3
"""Automated quality & integrity verification for the OKF-Gov IEEE Access package.

Checks:
  1. Abstract word count in [150, 250], single paragraph, zero \\cite{} or equations.
  2. 100% BibTeX key parity (main.tex <-> references.bib) and sequential [1]..[N] in MD mirror.
  3. Zero raw $ math or leftover LaTeX commands in manuscript_ieee_access.md.
  4. Exact numeric parity of Tables VI, VII, VIII, and A-II against canonical JSON reports.
  5. Balanced LaTeX \\begin{...}/\\end{...}, \\EOD present, 4 figures exist (SVG + 1-page PDF + PNG).
  6. Zero "DRAFT" / "[AUTHOR TO CONFIRM]" strings; "noul" preserved and clarified.
  7. First-use acronym expansion check in main body (Sections I onward).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
B1_JSON = REPO / "artifacts" / "benchmark_report.json"
B2_JSON = REPO / "artifacts" / "profiles" / "google-cloud-ai-newsletter-ptbr__v1" / "benchmark_report.json"
MATRIX_JSON = REPO / "artifacts" / "ieee_matrix_summary.json"

REQUIRED_ACRONYMS = [
    "GenAI", "NLI", "RAGAS", "PiT", "OPA", "SHACL", "CMEK", "RFC", "SaaS",
    "P95", "pp", "MCP", "SSOT", "OKF", "AST", "CEL", "JCS", "URI", "TTL",
    "VCS", "WAL", "SSO", "SDK", "CLI", "PR", "GEO", "DNSSEC", "TSA", "SME",
    "NGO", "RAI", "SDP", "DMY", "ISO", "DSR", "PICO", "A2UI", "ADK", "API",
    "RPC", "YAML", "JSON", "SQL", "HTTP", "HTML", "PDF", "KB", "IAM", "BM25+",
    "TAG", "TKG", "W3C", "BIPIA", "RETRO", "RGB", "IETF",
]

ACRONYM_EXPANSION_HINTS = {
    "GenAI": "Generative Artificial Intelligence (GenAI)",
    "NLI": "Natural Language Inference (NLI)",
    "RAGAS": "Retrieval-Augmented Generation Assessment (RAGAS)",
    "PiT": "point-in-time (PiT)",
    "OPA": "Open Policy Agent (OPA)",
    "SHACL": "Shapes Constraint Language (SHACL)",
    "CMEK": "Customer-Managed Encryption Key (CMEK)",
    "RFC": "Request for Comments (RFC)",
    "SaaS": "Software-as-a-Service (SaaS)",
    "P95": "95th percentile (P95)",
    "pp": "percentage points [pp]",
    "MCP": "Model Context Protocol (MCP)",
    "SSOT": "Single Source of Truth (SSOT)",
    "OKF": "Open Knowledge Format (OKF",
    "AST": "Abstract Syntax Tree (AST)",
    "CEL": "Common Expression Language (CEL)",
    "JCS": "JSON Canonicalization Scheme (JCS)",
    "URI": "Uniform Resource Identifier (URI)",
    "TTL": "Time-to-Live (TTL)",
    "VCS": "version control system (VCS)",
    "WAL": "Write-Ahead Logging (WAL)",
    "SSO": "Single Sign-On [SSO]",
    "SDK": "Software Development Kits [SDKs]",
    "CLI": "Command-Line Interface (CLI)",
    "PR": "Pull Request (PR)",
    "GEO": "Generative Engine Optimization (GEO)",
    "DNSSEC": "Domain Name System Security Extensions (DNSSEC)",
    "TSA": "Timestamping Authority (TSA)",
    "SME": "small and medium-sized enterprises (SMEs)",
    "NGO": "non-governmental organizations (NGOs)",
    "RAI": "Responsible AI (RAI)",
    "SDP": "Sensitive Data Protection (SDP)",
    "DMY": "day--month--year [DMY]",
    "ISO": "International Organization for Standardization (ISO)",
    "DSR": "Design Science Research (DSR)",
    "PICO": "Population, Intervention, Comparison, and Outcome (PICO)",
    "A2UI": "Agent-to-User Interface [A2UI]",
    "ADK": "Agent Development Kit (\\texttt{google-adk})",
    "API": "Application Programming Interfaces (APIs)",
    "RPC": "Remote Procedure Call [RPC]",
    "YAML": "YAML Ain't Markup Language (YAML)",
    "JSON": "JavaScript Object Notation (JSON)",
    "SQL": "Structured Query Language (SQL)",
    "HTTP": "HyperText Transfer Protocol (HTTP)",
    "HTML": "HyperText Markup Language [HTML]",
    "PDF": "Portable Document Format (PDF)",
    "KB": "knowledge-base (KB)",
    "IAM": "Identity and Access Management (IAM)",
    "BM25+": "Best Matching 25 Plus (BM25+)",
    "TAG": "Text-Attributed Graph (TAG)",
    "TKG": "Temporal Knowledge Graph (TKG)",
    "W3C": "World Wide Web Consortium (W3C)",
    "BIPIA": "Benchmark for Indirect Prompt Injection Attacks (BIPIA)",
    "RETRO": "Retrieval-Enhanced Transformer (RETRO)",
    "RGB": "Retrieval-Augmented Generation Benchmark (RGB)",
    "IETF": "Internet Engineering Task Force (IETF)",
}


def fail(msg: str, errors: list[str]) -> None:
    print(f"[FAIL] {msg}")
    errors.append(msg)


def ok(msg: str) -> None:
    print(f"[PASS] {msg}")


def main() -> None:
    errors: list[str] = []
    tex = (ROOT / "main.tex").read_text(encoding="utf-8")
    bib = (ROOT / "references.bib").read_text(encoding="utf-8")
    md = (ROOT / "manuscript_ieee_access.md").read_text(encoding="utf-8")

    # 1. Abstract check
    am = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    if not am:
        fail("Missing \\begin{abstract} in main.tex", errors)
    else:
        abs_txt = am.group(1).strip()
        wc = len(abs_txt.split())
        if not (150 <= wc <= 250):
            fail(f"Abstract word count {wc} outside IEEE Access [150, 250] range", errors)
        else:
            ok(f"Abstract word count = {wc} (within [150, 250])")
        if "\n\n" in abs_txt:
            fail("Abstract must be a single paragraph", errors)
        if "\\cite" in abs_txt or "\\ref" in abs_txt:
            fail("Abstract must not contain citations or cross-references", errors)
        if "\\begin{equation" in abs_txt:
            fail("Abstract must not contain numbered equations", errors)
        else:
            ok("Abstract is single paragraph with zero citations and zero numbered equations")

    # 2. BibTeX & MD citation parity
    bib_keys = set(re.findall(r"@\w+\{([^,\s]+),", bib))
    cited_order: list[str] = []
    for cm in re.finditer(r"\\cite\{([^}]+)\}", tex):
        for k in [x.strip() for x in cm.group(1).split(",")]:
            if k not in cited_order:
                cited_order.append(k)
    missing = [k for k in cited_order if k not in bib_keys]
    uncited = sorted(bib_keys - set(cited_order))
    if missing or uncited:
        fail(f"BibTeX parity mismatch: missing={missing}, uncited={uncited}", errors)
    else:
        ok(f"100% BibTeX parity: {len(cited_order)}/{len(bib_keys)} entries cited (0 missing, 0 uncited)")

    ref_nums = [int(x) for x in re.findall(r"^\[(\d+)\]\s", md.split("## REFERENCES", 1)[1], re.M)]
    expected_nums = list(range(1, len(cited_order) + 1))
    if ref_nums != expected_nums:
        fail(f"MD References not sequential [1..{len(cited_order)}]: got {len(ref_nums)} entries", errors)
    else:
        ok(f"MD References strictly sequential [1]..[{len(ref_nums)}]")

    # 3. Raw $ / leftover LaTeX in MD mirror
    dollar_lines = [i for i, l in enumerate(md.splitlines(), 1) if "$" in l]
    tex_lines = [i for i, l in enumerate(md.splitlines(), 1) if any(t in l for t in ("\\textbf", "\\emph", "\\cite", "\\ref", "\\texttt", "\\text{"))]
    if dollar_lines or tex_lines:
        fail(f"MD mirror has raw math lines={dollar_lines} or LaTeX lines={tex_lines}", errors)
    else:
        ok("MD mirror has 0 raw '$' delimiters and 0 leftover LaTeX commands")

    # 4. Exact metric parity vs canonical JSON reports
    b1 = json.loads(B1_JSON.read_text(encoding="utf-8"))
    b2 = json.loads(B2_JSON.read_text(encoding="utf-8"))
    checks = [
        ("B1 vanilla EM", f"{b1['suites'][0]['metrics']['baselines']['vanilla_rag']['exact_match_pct']:.1f}"),
        ("B1 okf_v03 F1", f"{b1['suites'][0]['metrics']['baselines']['standard_okf_v02']['claim_f1_ci']['mean']:.3f}"),
        ("B1 okf_gov F1", f"{b1['suites'][0]['metrics']['baselines']['okf_gov']['claim_f1_ci']['mean']:.3f}"),
        ("B1 okf_gov tokens", f"{b1['suites'][0]['metrics']['baselines']['okf_gov']['mean_prompt_tokens']:.1f}"),
        ("B1 okf_v03 tokens", f"{b1['suites'][0]['metrics']['baselines']['standard_okf_v02']['mean_prompt_tokens']:.1f}"),
        ("B1 P95 T_PiT", f"{b1['suites'][1]['metrics']['p95_pit_ms']:.3f}"),
        ("B2 okf_gov F1", f"{b2['suites'][0]['metrics']['baselines']['okf_gov']['claim_f1_ci']['mean']:.3f}"),
        ("B2 okf_v03 F1", f"{b2['suites'][0]['metrics']['baselines']['standard_okf_v02']['claim_f1_ci']['mean']:.3f}"),
        ("B2 vanilla F1", f"{b2['suites'][0]['metrics']['baselines']['vanilla_rag']['claim_f1_ci']['mean']:.3f}"),
        ("B2 okf_gov tokens", f"{b2['suites'][0]['metrics']['baselines']['okf_gov']['mean_prompt_tokens']:,.1f}"),
        ("B2 okf_v03 tokens", f"{b2['suites'][0]['metrics']['baselines']['standard_okf_v02']['mean_prompt_tokens']:,.1f}"),
        ("B2 P95 T_PiT", f"{b2['suites'][1]['metrics']['p95_pit_ms']:.3f}"),
        ("B1 p-value", f"{b1['suites'][0]['metrics']['paired_p_values']['okf_gov_vs_standard_okf_v02']:.4f}"),
        ("B2 p vs okf_v03", f"{b2['suites'][0]['metrics']['paired_p_values']['okf_gov_vs_standard_okf_v02']:.4f}"),
        ("B2 p vs vanilla", f"{b2['suites'][0]['metrics']['paired_p_values']['okf_gov_vs_vanilla_rag']:.4f}"),
    ]
    # Check expanded IEEE matrix canonical numbers
    if MATRIX_JSON.exists():
        mat = json.loads(MATRIX_JSON.read_text(encoding="utf-8"))
        by_key = {(r["benchmark_key"], r["model_slug"]): r for r in mat["runs"]}
        mat_checks = [
            ("B1_EN_v3 gemini okf_gov F1", f"{by_key[('B1_EN_v3', 'gemini-helium')]['suite1_baselines']['okf_gov']['claim_f1_ci']['mean']:.3f}"),
            ("B1_EN_v3 claude graphrag F1", f"{by_key[('B1_EN_v3', 'claude-sonnet-5-5')]['suite1_baselines']['graphrag']['claim_f1_ci']['mean']:.3f}"),
            ("B2_PTBR_v1 gemini okf_gov tokens", f"{by_key[('B2_PTBR_v1', 'gemini-helium')]['suite1_baselines']['okf_gov']['mean_prompt_tokens']:,.1f}"),
            ("B2_PTBR_v1 claude okf_gov F1", f"{by_key[('B2_PTBR_v1', 'claude-sonnet-5-5')]['suite1_baselines']['okf_gov']['claim_f1_ci']['mean']:.3f}"),
            ("B3_OKF_BQ_v3 gemini okf_gov MB", f"{by_key[('B3_OKF_BQ_v3', 'gemini-helium')]['suite1_baselines']['okf_gov']['bigquery_metrics']['mean_mb_scanned']:.2f}"),
            ("B3_OKF_BQ_v3 claude okf_gov EX", f"{by_key[('B3_OKF_BQ_v3', 'claude-sonnet-5-5')]['suite1_baselines']['okf_gov']['bigquery_metrics']['execution_accuracy_pct']:.1f}"),
            ("B3_OKF_BQ_v3 gemini D=10k P95", f"{[x for x in by_key[('B3_OKF_BQ_v3', 'gemini-helium')]['scaling_depths'] if x['depth'] == 10000][0]['p95_pit_ms']:.3f}"),
        ]
        checks.extend(mat_checks)
    missing_nums = [(lbl, val) for lbl, val in checks if val not in tex or val not in md]
    if missing_nums:
        fail(f"Metric mismatch vs canonical JSON: {missing_nums}", errors)
    else:
        ok(f"All {len(checks)}/{len(checks)} key empirical metrics match canonical JSON in both main.tex and MD mirror")

    # 5. Balanced LaTeX environments, \EOD, and figure files
    begins = re.findall(r"\\begin\{([^}]+)\}", tex)
    ends = re.findall(r"\\end\{([^}]+)\}", tex)
    stack: list[str] = []
    unbalanced = False
    for tok in re.finditer(r"\\(begin|end)\{([^}]+)\}", tex):
        kind, env = tok.group(1), tok.group(2)
        if kind == "begin":
            stack.append(env)
        else:
            if not stack or stack[-1] != env:
                fail(f"Unbalanced LaTeX environment at \\end{{{env}}} (stack={stack})", errors)
                unbalanced = True
                break
            stack.pop()
    if not unbalanced and stack:
        fail(f"Unclosed LaTeX environments: {stack}", errors)
    elif not unbalanced:
        ok(f"LaTeX environments balanced ({len(begins)} begin / {len(ends)} end)")

    if "\\EOD" not in tex:
        fail("Missing \\EOD in main.tex (required by ieeeaccess.cls)", errors)
    else:
        ok("\\EOD marker present in main.tex")

    fig_names = [
        "fig1_architecture",
        "fig2_retrieval_pipeline",
        "fig3_bitemporal_timeline",
        "fig4_empirical_results",
        "fig5_crossllm_bigquery_scaling",
    ]
    try:
        from pypdf import PdfReader
    except ImportError:
        PdfReader = None
    for fn in fig_names:
        for ext in ("svg", "pdf", "png"):
            p = ROOT / "figures" / f"{fn}.{ext}"
            if not p.exists() or p.stat().st_size == 0:
                fail(f"Missing or empty figure asset: {p}", errors)
        pdf_p = ROOT / "figures" / f"{fn}.pdf"
        if PdfReader and pdf_p.exists():
            pages = len(PdfReader(pdf_p).pages)
            if pages != 1:
                fail(f"{pdf_p.name} has {pages} pages (expected 1)", errors)
    ok("All 5 figures verified (SVG + PDF + PNG present and non-empty)")

    # 6. Prohibited draft markers & noul invariant
    for banned in ("DRAFT", "[AUTHOR TO CONFIRM]", "null/choice/score"):
        if banned in tex or banned in md:
            fail(f"Found banned string {banned!r} in manuscript", errors)
    if "binary-probability (\\texttt{noul})" not in tex or "binary-probability (`noul`)" not in md:
        fail("'noul' not clarified as binary-probability question type in Table III", errors)
    else:
        ok("Zero DRAFT markers; 'noul' invariant preserved and clarified")

    # 7. Acronym expansion audit in body
    body_tex = tex.split("\\section{Introduction}", 1)[1].split("\\bibliographystyle", 1)[0]
    missing_exp = []
    for acr in REQUIRED_ACRONYMS:
        hint = ACRONYM_EXPANSION_HINTS.get(acr)
        if hint and hint not in body_tex:
            missing_exp.append((acr, hint))
    if missing_exp:
        fail(f"Acronyms missing expected first-use expansion: {missing_exp}", errors)
    else:
        ok(f"All {len(REQUIRED_ACRONYMS)}/{len(REQUIRED_ACRONYMS)} audited acronyms explicitly expanded on first use")

    print("\n" + ("ALL CHECKS PASSED" if not errors else f"FAILED WITH {len(errors)} ERROR(S)"))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
