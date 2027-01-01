#!/usr/bin/env python3
"""Generate 5 publication-grade IEEE Access figures (SVG -> PDF + PNG).

Figures 4 and 5 read metrics directly from the canonical v6.1.0 benchmark
matrix JSON (artifacts/ieee_matrix_summary.json) so charts never drift from
reported empirical results.

Outputs under paper/ieee_access/figures/:
  - fig1_architecture.{svg,pdf,png}
  - fig2_retrieval_pipeline.{svg,pdf,png}
  - fig3_bitemporal_timeline.{svg,pdf,png}
  - fig4_empirical_results.{svg,pdf,png}
  - fig5_crossllm_bigquery_scaling.{svg,pdf,png}
"""

from __future__ import annotations

import html
import json
import math
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIG_DIR = Path(__file__).resolve().parents[1] / "figures"
MATRIX_JSON = ROOT / "artifacts" / "ieee_matrix_summary.json"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Colorblind-safe IEEE palette
NAVY = "#003366"
BLUE = "#0B5FA5"
TEAL = "#007791"
TEAL_LIGHT = "#E6F4F7"
NAVY_LIGHT = "#EAF0F6"
SLATE = "#475569"
SLATE_LIGHT = "#F1F5F9"
BORDER = "#CBD5E1"
BORDER_DARK = "#64748B"
GREEN = "#15803D"
GREEN_LIGHT = "#ECFDF5"
AMBER = "#B45309"
AMBER_LIGHT = "#FFFBEB"
RED = "#B91C1C"
RED_LIGHT = "#FEF2F2"
PURPLE = "#6D28D9"
PURPLE_LIGHT = "#F5F3FF"
TEXT = "#0F172A"
MUTED = "#475569"


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def svg_header(w: int, h: int, title: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <title>{esc(title)}</title>
  <style>
    text {{ font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; fill: {TEXT}; }}
    .mono {{ font-family: "SF Mono", Menlo, Consolas, monospace; }}
    .title {{ font-size: 16px; font-weight: 700; fill: {NAVY}; }}
    .subtitle {{ font-size: 11px; fill: {MUTED}; }}
    .sec {{ font-size: 12px; font-weight: 700; letter-spacing: 0.3px; }}
    .box-t {{ font-size: 11px; font-weight: 700; }}
    .box-b {{ font-size: 9.5px; fill: #334155; }}
    .small {{ font-size: 8.8px; fill: {MUTED}; }}
    .badge {{ font-size: 8.5px; font-weight: 700; letter-spacing: 0.4px; }}
    .axis {{ font-size: 9.5px; fill: #334155; }}
    .val {{ font-size: 8.6px; font-weight: 700; }}
  </style>
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{NAVY}"/>
    </marker>
    <marker id="arrTeal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{TEAL}"/>
    </marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{GREEN}"/>
    </marker>
    <marker id="arrRed" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{RED}"/>
    </marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{AMBER}"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
"""


def rect_card(x, y, w, h, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=7, dash=None) -> str:
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>'


def pill(x, y, w, h, label, bg, fg="#FFFFFF", fs=8.5) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2:.1f}" fill="{bg}"/>'
        f'<text x="{x + w/2:.1f}" y="{y + h/2 + fs*0.35:.1f}" text-anchor="middle" '
        f'style="font-size:{fs}px;font-weight:700;fill:{fg};letter-spacing:0.3px;">{esc(label)}</text>'
    )


def text_lines(x, y, lines, cls="box-b", lh=12.8, anchor="start", extra_style="") -> str:
    out = []
    for i, line in enumerate(lines):
        st = f' style="{extra_style}"' if extra_style else ""
        out.append(f'<text x="{x}" y="{y + i*lh:.1f}" text-anchor="{anchor}" class="{cls}"{st}>{esc(line)}</text>')
    return "\n  ".join(out)


# ==============================================================================
# FIGURE 1: Decoupled Two-Layer Architecture
# ==============================================================================
def build_fig1() -> tuple[str, int, int]:
    W, H = 1120, 650
    s = [svg_header(W, H, "OKF-Gov Decoupled Two-Layer Architecture")]

    # Outer header
    s.append(f'<text x="{W/2}" y="29" text-anchor="middle" class="title">OKF-Gov Decoupled Two-Layer Architecture</text>')
    s.append(f'<text x="{W/2}" y="47" text-anchor="middle" class="subtitle">Strict separation between the portable, file-based OKF-Gov Profile (on disk) and the swappable Reference Governance Pipeline</text>')

    # ---------------- LAYER 1 (TOP) ----------------
    s.append(rect_card(24, 64, 1072, 222, fill=NAVY_LIGHT, stroke=NAVY, sw=1.8, rx=10))
    s.append(pill(42, 74, 240, 22, "LAYER 1: PORTABLE OKF-GOV PROFILE", NAVY, "#FFFFFF", 9.0))
    s.append(f'<text x="296" y="89" class="small" style="fill:{NAVY};font-weight:600;">"Just Markdown, just files" — 100% backward-compatible with OKF v0.3 &amp; v0.2 readers outside Git</text>')

    # Card 1A: Pure OKF v0.3 Concepts
    s.append(rect_card(42, 108, 250, 160, fill="#FFFFFF", stroke=BLUE, sw=1.3))
    s.append(rect_card(42, 108, 250, 26, fill=BLUE, stroke=BLUE, sw=0.5, rx=6))
    s.append(f'<rect x="42" y="126" width="250" height="8" fill="{BLUE}"/>')
    s.append(f'<text x="167" y="125" text-anchor="middle" class="box-t" style="fill:#FFFFFF;">Pure OKF v0.3 / v0.2 Concepts</text>')
    s.append(text_lines(54, 152, [
        "<concept>.md  (Markdown + YAML)",
        "• type, title, status, stale_after",
        "• generated / verified Trust Tiers",
        "• sources[] + [^id] footnote cites",
        "• attester (CEL / JSON Schema)",
        "• x-* / x_* preserved losslessly",
    ], lh=14.4))
    s.append(pill(54, 242, 136, 17, "ZERO HASH CLUTTER", GREEN_LIGHT, GREEN, 7.6))

    # Card 1B: Navigation & Human Log
    s.append(rect_card(306, 108, 210, 160, fill="#FFFFFF", stroke=TEAL, sw=1.3))
    s.append(rect_card(306, 108, 210, 26, fill=TEAL, stroke=TEAL, sw=0.5, rx=6))
    s.append(f'<rect x="306" y="126" width="210" height="8" fill="{TEAL}"/>')
    s.append(f'<text x="411" y="125" text-anchor="middle" class="box-t" style="fill:#FFFFFF;">Navigation &amp; Human Log</text>')
    s.append(text_lines(318, 152, [
        "root index.md",
        "• okf_version: \"0.3\", metadata",
        "<dir>/index.md  (frontmatter-free)",
        "• progressive disclosure tree",
        "log.md  (frontmatter-free)",
        "• human chronological narrative",
    ], lh=14.4))
    s.append(pill(318, 242, 134, 17, "HUMAN-READABLE", TEAL_LIGHT, TEAL, 7.6))

    # Card 1C: Append-Only Sidecar Ledger
    s.append(rect_card(530, 108, 275, 160, fill="#FFFFFF", stroke=NAVY, sw=1.5))
    s.append(rect_card(530, 108, 275, 26, fill=NAVY, stroke=NAVY, sw=0.5, rx=6))
    s.append(f'<rect x="530" y="126" width="275" height="8" fill="{NAVY}"/>')
    s.append(f'<text x="667.5" y="125" text-anchor="middle" class="box-t" style="fill:#FFFFFF;">Cryptographic Sidecar (.okf/)</text>')
    s.append(text_lines(542, 152, [
        ".okf/ledger.jsonl  (append-only)",
        "• RFC 8785 JCS + prev_delta_sha256",
        "• Ed25519 signature σ_k per delta Δ_k",
        "• bitemporal: recorded_at + effective_from",
        ".okf/history/<sha256>.md",
        "• immutable O(1) content snapshots",
    ], lh=14.4))
    s.append(pill(542, 242, 146, 17, "ZERO-TRUST PORTABLE", NAVY_LIGHT, NAVY, 7.6))

    # Card 1D: Domain Key Manifest
    s.append(rect_card(819, 108, 259, 160, fill="#FFFFFF", stroke=AMBER, sw=1.3))
    s.append(rect_card(819, 108, 259, 26, fill=AMBER, stroke=AMBER, sw=0.5, rx=6))
    s.append(f'<rect x="819" y="126" width="259" height="8" fill="{AMBER}"/>')
    s.append(f'<text x="948.5" y="125" text-anchor="middle" class="box-t" style="fill:#FFFFFF;">Domain Key Discovery</text>')
    s.append(text_lines(831, 152, [
        ".well-known/okf-manifest.json",
        "• canonical_domain ownership binding",
        "• Ed25519 keys + role_scope (Tier A/B)",
        "• valid_from / revoked_at lifecycle",
        "• local TTL cache (offline query OK)",
    ], lh=14.4))
    s.append(pill(831, 242, 152, 17, "DECOUPLED FROM GIT", AMBER_LIGHT, AMBER, 7.6))

    # Links between Layer 1 cards
    s.append('<line x1="292" y1="186" x2="305" y2="186" stroke="#64748B" stroke-width="1.4" marker-end="url(#arr)"/>')
    s.append('<line x1="516" y1="186" x2="529" y2="186" stroke="#64748B" stroke-width="1.4" marker-end="url(#arr)"/>')
    s.append('<line x1="819" y1="186" x2="806" y2="186" stroke="#B45309" stroke-width="1.4" marker-end="url(#arrAmber)"/>')

    # ---------------- INTERFACE BOUNDARY ----------------
    s.append(f'<line x1="24" y1="312" x2="1096" y2="312" stroke="{TEAL}" stroke-width="1.6" stroke-dasharray="7 5"/>')
    s.append(rect_card(330, 299, 440, 26, fill="#FFFFFF", stroke=TEAL, sw=1.4, rx=13))
    s.append(f'<text x="550" y="316" text-anchor="middle" class="badge" style="fill:{TEAL};">OPEN FORMAT CONTRACT  •  ZERO SDK LOCK-IN  •  CONFIG VIA llm_config.yaml</text>')

    # Vertical connectors cleanly clearing center pill
    s.append(f'<line x1="210" y1="338" x2="210" y2="288" stroke="{GREEN}" stroke-width="1.9" marker-end="url(#arrGreen)"/>')
    s.append(f'<text x="219" y="302" class="small" style="fill:{GREEN};font-weight:700;">Atomic 5-artifact commit</text>')
    s.append(f'<line x1="850" y1="288" x2="850" y2="338" stroke="{NAVY}" stroke-width="1.9" marker-end="url(#arr)"/>')
    s.append(f'<text x="859" y="302" class="small" style="fill:{NAVY};font-weight:700;">Read &amp; verify I_valid(v, τ)</text>')

    # ---------------- LAYER 2 (BOTTOM) ----------------
    s.append(rect_card(24, 340, 1072, 278, fill=SLATE_LIGHT, stroke=SLATE, sw=1.6, rx=10))
    s.append(pill(42, 350, 290, 22, "LAYER 2: REFERENCE GOVERNANCE PIPELINE", SLATE, "#FFFFFF", 9.0))
    s.append(f'<text x="346" y="365" class="small" style="fill:{SLATE};font-weight:600;">Swappable tooling layer — deterministic write-path authority + hot-swappable read-path neural/security interfaces</text>')

    # LEFT HALF: Write-Path Bounded-Autonomy Ingestion
    s.append(rect_card(42, 384, 502, 218, fill="#FFFFFF", stroke=GREEN, sw=1.3, rx=8))
    s.append(pill(56, 394, 286, 18, "WRITE PATH — BOUNDED-AUTONOMY INGESTION", GREEN, "#FFFFFF", 8.2))
    s.append(f'<text x="352" y="406" class="small" style="fill:{GREEN};">Strict privilege separation</text>')

    # 3-stage Skill Plugin flow
    s.append(rect_card(56, 424, 138, 72, fill=GREEN_LIGHT, stroke=GREEN, sw=1.1, rx=6))
    s.append(f'<text x="125" y="442" text-anchor="middle" class="box-t" style="fill:{GREEN};">ParserAgent</text>')
    s.append(text_lines(125, 457, ["PDF / MD / TXT", "4-stage Semantic", "Bundle Architect", "cos ≥ 0.96 dedup"], lh=11.0, anchor="middle", extra_style="font-size:8.6px;"))

    s.append(f'<line x1="194" y1="460" x2="210" y2="460" stroke="{GREEN}" stroke-width="1.5" marker-end="url(#arrGreen)"/>')

    s.append(rect_card(212, 424, 138, 72, fill=GREEN_LIGHT, stroke=GREEN, sw=1.1, rx=6))
    s.append(f'<text x="281" y="442" text-anchor="middle" class="box-t" style="fill:{GREEN};">GraphLinkerAgent</text>')
    s.append(text_lines(281, 457, ["§6.2 relative links", "index.md draft", "strip usage_count", "epistemic: proposed"], lh=11.0, anchor="middle", extra_style="font-size:8.6px;"))

    s.append(f'<line x1="350" y1="460" x2="366" y2="460" stroke="{GREEN}" stroke-width="1.5" marker-end="url(#arrGreen)"/>')

    s.append(rect_card(368, 424, 162, 72, fill=GREEN_LIGHT, stroke=GREEN, sw=1.1, rx=6))
    s.append(f'<text x="449" y="442" text-anchor="middle" class="box-t" style="fill:{GREEN};">DeltaDispatcherAgent</text>')
    s.append(text_lines(449, 457, ["Hybrid Git Identity PR", "No signing key held", "Readiness benchmark", "proposed → validated"], lh=11.0, anchor="middle", extra_style="font-size:8.6px;"))

    # Down arrow to Deterministic Gate
    s.append(f'<line x1="449" y1="496" x2="449" y2="514" stroke="{NAVY}" stroke-width="1.5" marker-end="url(#arr)"/>')

    # Tier A/B Gate Bar
    s.append(rect_card(56, 516, 232, 74, fill=NAVY_LIGHT, stroke=NAVY, sw=1.2, rx=6))
    s.append(f'<text x="172" y="534" text-anchor="middle" class="box-t" style="fill:{NAVY};">Tier A — Structural CI Key</text>')
    s.append(text_lines(172, 549, ["Template index.md, whitespace,", "moved-file link repair ONLY.", "Preserves human-reviewed tier."], lh=12.0, anchor="middle", extra_style="font-size:8.6px;"))

    s.append(rect_card(300, 516, 230, 74, fill=AMBER_LIGHT, stroke=AMBER, sw=1.2, rx=6))
    s.append(f'<text x="415" y="534" text-anchor="middle" class="box-t" style="fill:{AMBER};">Tier B — Steward Ed25519 Key</text>')
    s.append(text_lines(415, 549, ["Fail-closed AST + CEL attester.", "Single-KB check + human vote.", "All content/policy/TTL changes."], lh=12.0, anchor="middle", extra_style="font-size:8.6px;"))

    # RIGHT HALF: Read-Path + 5 Pluggable Interfaces
    s.append(rect_card(560, 384, 518, 218, fill="#FFFFFF", stroke=TEAL, sw=1.3, rx=8))
    s.append(pill(574, 394, 300, 18, "READ PATH — 5 PLUGGABLE CAPABILITY INTERFACES", TEAL, "#FFFFFF", 8.2))
    s.append(f'<text x="884" y="406" class="small" style="fill:{TEAL};">Zero vendor lock-in</text>')

    interfaces = [
        ("1. DenseEmbedder", "Vectors for dirs, concepts & sliding chunks", "e.g., 384d Matryoshka / BGE-M3 / Ollama", BLUE),
        ("2. DecisionProvider", "Binary prob. (noul) / choice / score (Passes 1–3)", "e.g., vertex_decisions / OpenAI-compat / NLI", NAVY),
        ("3. CandidateReranker", "5-tier graceful fallback chain + τ_RR cutoff", "e.g., DecisionsApi / Hybrid BM25+ / offline", TEAL),
        ("4. GroundedSynthesizer", "Delimited-compartment synthesis & Architect", "e.g., fast MINIMAL-think / Claude / local LLM", PURPLE),
        ("5. PromptGuardProvider", "Bidirectional input/context/output screening", "e.g., Model Armor / Llama Guard / webhooks", RED),
    ]
    iy = 422
    for name, role, ex, col in interfaces:
        s.append(rect_card(574, iy, 490, 29, fill="#F8FAFC", stroke=col, sw=1.0, rx=5))
        s.append(f'<rect x="574" y="{iy}" width="6" height="29" rx="2" fill="{col}"/>')
        s.append(f'<text x="588" y="{iy+12.5}" class="box-t" style="font-size:9.3px;fill:{col};">{esc(name)}</text>')
        s.append(f'<text x="738" y="{iy+12.5}" class="small" style="font-size:8.7px;fill:{TEXT};">{esc(role)}</text>')
        s.append(f'<text x="588" y="{iy+23.5}" class="small" style="font-size:7.9px;fill:{MUTED};">{esc(ex)}</text>')
        iy += 34

    # Footer bar
    s.append(f'<text x="{W/2}" y="636" text-anchor="middle" class="small">Downstream consumers: AI agents, Model Context Protocol (MCP) clients, developer CLIs, and declarative Agent-to-User Interfaces (A2UI) — disposable local SQLite cache accelerates B-tree PiT lookups.</text>')
    s.append("</svg>\n")
    return "\n".join(s), W, H


# ==============================================================================
# FIGURE 2: Deterministically Gated Three-Stage Retrieval Pipeline
# ==============================================================================
def build_fig2() -> tuple[str, int, int]:
    W, H = 1120, 560
    s = [svg_header(W, H, "OKF-Gov Three-Stage Retrieval and Source Disentanglement")]

    s.append(f'<text x="{W/2}" y="29" text-anchor="middle" class="title">Deterministically Gated Three-Stage Retrieval &amp; Epistemic Disentanglement</text>')
    s.append(f'<text x="{W/2}" y="47" text-anchor="middle" class="subtitle">Algorithm 1: Zero language-specific rules in routing; fail-closed verification precedes ranking and non-censorship synthesis</text>')

    # Query input node
    s.append(rect_card(20, 185, 118, 96, fill=NAVY_LIGHT, stroke=NAVY, sw=1.6, rx=8))
    s.append(pill(34, 196, 90, 17, "INPUT QUERY", NAVY, "#FFFFFF", 7.8))
    s.append(text_lines(79, 232, ["x_t at target", "timestamp τ", "(default t_now)", "+ optional A_aux"], lh=12.8, anchor="middle", extra_style="font-size:9.3px;font-weight:600;"))
    s.append(f'<line x1="138" y1="233" x2="158" y2="233" stroke="{NAVY}" stroke-width="2" marker-end="url(#arr)"/>')

    # STAGE 1
    s.append(rect_card(160, 68, 250, 355, fill="#F8FAFC", stroke=BLUE, sw=1.6, rx=10))
    s.append(pill(174, 78, 222, 22, "STAGE 1: STRUCTURAL RECALL", BLUE, "#FFFFFF", 8.8))

    s1_boxes = [
        ("Pass 1 — DecisionProvider (f_DP)", ["Intent, recency, broad-enum,", "external perspective &amp; dir_*", "(skipped if ≤2 dirs / ≤12 files)", "Zero hardcoded regex/stopwords"], NAVY_LIGHT, NAVY),
        ("Progressive Disclosure &amp; §6.2 Graph", ["Root &amp; subdir index.md summaries", "1–2 hop relative Markdown links", "Root-escape fail-closed check", "Skip non-concept .md files"], "#FFFFFF", BLUE),
        ("Format-Agnostic Hybrid Recall", ["Ephemeral sliding chunks (≤16/doc)", "Pure-math BM25+ &amp; char 4-grams", "DenseEmbedder (f_E) cosine sim."], TEAL_LIGHT, TEAL),
    ]
    y = 114
    for t, ls, bg, col in s1_boxes:
        bh = 82 if len(ls) == 4 else 72
        s.append(rect_card(174, y, 222, bh, fill=bg, stroke=col, sw=1.1, rx=6))
        s.append(f'<text x="285" y="{y+16}" text-anchor="middle" class="box-t" style="font-size:9.6px;fill:{col};">{t}</text>')
        s.append(text_lines(184, y+32, [l.replace("&amp;", "&") for l in ls], lh=12.6, extra_style="font-size:8.7px;"))
        y += bh + 12

    s.append(rect_card(174, 384, 222, 26, fill=BLUE, stroke=BLUE, sw=0.5, rx=5))
    s.append(f'<text x="285" y="401" text-anchor="middle" class="box-t" style="font-size:9.2px;fill:#FFFFFF;">Output: V_cand  (+ auxiliary A_aux)</text>')

    # Arrow Stage 1 -> Stage 2
    s.append(f'<line x1="410" y1="220" x2="436" y2="220" stroke="{NAVY}" stroke-width="2" marker-end="url(#arr)"/>')
    s.append(f'<path d="M 410 355 L 424 355 L 424 368 L 436 368" fill="none" stroke="{AMBER}" stroke-width="1.8" stroke-dasharray="4 3" marker-end="url(#arrAmber)"/>')

    # STAGE 2
    s.append(rect_card(438, 68, 326, 355, fill="#F8FAFC", stroke=NAVY, sw=1.8, rx=10))
    s.append(pill(452, 78, 298, 22, "STAGE 2: FAIL-CLOSED GATE I_valid(v, τ)", NAVY, "#FFFFFF", 8.8))

    # 5-condition box
    s.append(rect_card(452, 112, 298, 128, fill="#FFFFFF", stroke=NAVY, sw=1.3, rx=6))
    s.append(f'<text x="601" y="129" text-anchor="middle" class="box-t" style="font-size:9.7px;fill:{NAVY};">All 5 Deterministic Conditions Must Hold</text>')
    s.append(text_lines(462, 147, [
        "(i)   Ledger Δ_k: effective_from ≤ τ < effective_until, ≠ revoke",
        "(ii)  Ed25519 σ_k valid under manifest key at recorded_at",
        "(iii) O(1) snapshot SHA-256 match (+ HEAD working-tree sweep)",
        "(iv)  status ∈ {stable, active} & τ < stale_after (≤5-hop fwd)",
        "(v)   epistemic_status == asserted → bound OKF v0.3 Trust Tier",
    ], lh=16.5, extra_style="font-size:8.6px;"))

    # Compartment A (Verified Canonical)
    s.append(f'<line x1="535" y1="240" x2="535" y2="262" stroke="{GREEN}" stroke-width="1.8" marker-end="url(#arrGreen)"/>')
    s.append(f'<text x="542" y="255" class="small" style="font-size:7.9px;fill:{GREEN};font-weight:700;">PASS (= 1)</text>')
    s.append(rect_card(452, 264, 166, 92, fill=GREEN_LIGHT, stroke=GREEN, sw=1.3, rx=6))
    s.append(f'<text x="535" y="282" text-anchor="middle" class="box-t" style="font-size:9.3px;fill:{GREEN};">Compartment A</text>')
    s.append(f'<text x="535" y="295" text-anchor="middle" class="small" style="font-size:8.1px;fill:{GREEN};font-weight:700;">Verified Canonical Truth</text>')
    s.append(text_lines(460, 312, [
        "C_canonical snapshots",
        "Provenance header:",
        "[domain | delta_id |",
        " effective_from | tier]",
    ], lh=11.4, extra_style="font-size:8.1px;"))

    # Reject branch
    s.append(f'<line x1="689" y1="240" x2="689" y2="262" stroke="{RED}" stroke-width="1.6" marker-end="url(#arrRed)"/>')
    s.append(f'<text x="696" y="255" class="small" style="font-size:7.9px;fill:{RED};font-weight:700;">FAIL (= 0)</text>')
    s.append(rect_card(628, 264, 122, 54, fill=RED_LIGHT, stroke=RED, sw=1.2, rx=6))
    s.append(f'<text x="689" y="281" text-anchor="middle" class="box-t" style="font-size:8.8px;fill:{RED};">Fail-Closed Reject</text>')
    s.append(text_lines(689, 295, ["0% fallback to v1", "Audit reason logged"], lh=11.0, anchor="middle", extra_style="font-size:8.0px;"))

    # Compartment B (Non-Censorship Auxiliary)
    s.append(rect_card(452, 366, 298, 46, fill=AMBER_LIGHT, stroke=AMBER, sw=1.3, rx=6))
    s.append(f'<text x="462" y="383" class="box-t" style="font-size:9.0px;fill:{AMBER};">Compartment B — Unverified Auxiliary (Non-Censorship)</text>')
    s.append(f'<text x="462" y="399" class="small" style="font-size:8.1px;fill:#78350F;">Pass 3 (f_DP): contradicts_canonical | external_counterpoint | irrelevant_noise</text>')

    # Orthogonal non-crossing arrows Stage 2 -> Stage 3
    s.append(f'<path d="M 618 338 L 777 338 L 777 156 L 790 156" fill="none" stroke="{GREEN}" stroke-width="1.9" marker-end="url(#arrGreen)"/>')
    s.append(f'<path d="M 750 389 L 784 389 L 784 352 L 790 352" fill="none" stroke="{AMBER}" stroke-width="1.8" stroke-dasharray="4 3" marker-end="url(#arrAmber)"/>')

    # STAGE 3
    s.append(rect_card(792, 68, 308, 355, fill="#F8FAFC", stroke=TEAL, sw=1.6, rx=10))
    s.append(pill(806, 78, 280, 22, "STAGE 3: RANKING, ABSTENTION & SYNTHESIS", TEAL, "#FFFFFF", 8.2))

    s.append(rect_card(806, 114, 280, 82, fill="#FFFFFF", stroke=TEAL, sw=1.2, rx=6))
    s.append(f'<text x="946" y="131" text-anchor="middle" class="box-t" style="font-size:9.6px;fill:{TEAL};">Pass 2 — f_DP / 5-Tier Reranker (f_RR)</text>')
    s.append(text_lines(816, 148, [
        "• 4-level ordinal rubric (score ∈ [0, 3] → [0, 1])",
        "• Optional binary update/refutation probe (noul)",
        "• Recency tie-break: verified effective_from DESC",
        "• 0 output tokens in reference prefill pass",
    ], lh=13.0, extra_style="font-size:8.5px;"))

    # Decision diamond / threshold box
    s.append(f'<line x1="946" y1="196" x2="946" y2="215" stroke="{NAVY}" stroke-width="1.6" marker-end="url(#arr)"/>')
    s.append(rect_card(824, 217, 244, 34, fill=PURPLE_LIGHT, stroke=PURPLE, sw=1.4, rx=17))
    s.append(f'<text x="946" y="238" text-anchor="middle" class="box-t" style="font-size:9.3px;fill:{PURPLE};">C_canonical = ∅  or  max(f_RR) &lt; τ_RR (0.50) ?</text>')

    # YES -> Short-circuit
    s.append(f'<line x1="876" y1="251" x2="876" y2="275" stroke="{RED}" stroke-width="1.6" marker-end="url(#arrRed)"/>')
    s.append(f'<text x="849" y="266" class="small" style="font-size:8.0px;fill:{RED};font-weight:700;">YES</text>')
    s.append(rect_card(806, 277, 128, 134, fill=RED_LIGHT, stroke=RED, sw=1.3, rx=6))
    s.append(f'<text x="870" y="297" text-anchor="middle" class="box-t" style="font-size:9.2px;fill:{RED};">Negative</text>')
    s.append(f'<text x="870" y="310" text-anchor="middle" class="box-t" style="font-size:9.2px;fill:{RED};">Rejection</text>')
    s.append(text_lines(870, 330, ["Short-circuit:", "0 synthesis tokens", "0 ms LLM gen.", "Reports blocked", "expired/tampered", "candidates"], lh=12.4, anchor="middle", extra_style="font-size:8.2px;"))

    # NO -> Guarded direct synthesis
    s.append(f'<line x1="1016" y1="251" x2="1016" y2="275" stroke="{GREEN}" stroke-width="1.6" marker-end="url(#arrGreen)"/>')
    s.append(f'<text x="1024" y="266" class="small" style="font-size:8.0px;fill:{GREEN};font-weight:700;">NO</text>')
    s.append(rect_card(946, 277, 140, 134, fill=GREEN_LIGHT, stroke=GREEN, sw=1.3, rx=6))
    s.append(f'<text x="1016" y="296" text-anchor="middle" class="box-t" style="font-size:9.0px;fill:{GREEN};">Direct Grounded</text>')
    s.append(f'<text x="1016" y="309" text-anchor="middle" class="box-t" style="font-size:9.0px;fill:{GREEN};">Synthesis</text>')
    s.append(text_lines(1016, 328, ["Bidirectional g_PG", "Delimited Markdown:", "Compartment A", "Compartment B", "Disentangled Conflicts", "Provenance payload"], lh=12.4, anchor="middle", extra_style="font-size:8.1px;"))

    # Bottom summary strip showing delimited Markdown compartments
    s.append(rect_card(160, 444, 940, 88, fill="#FFFFFF", stroke=BORDER_DARK, sw=1.2, rx=8))
    s.append(f'<text x="178" y="464" class="box-t" style="font-size:9.7px;fill:{NAVY};">Delimited Markdown Output Envelope (Lower token overhead vs. verbose JSON; explicit epistemic boundaries)</text>')
    s.append(rect_card(178, 476, 290, 44, fill=GREEN_LIGHT, stroke=GREEN, sw=1.0, rx=5))
    s.append(f'<text x="323" y="494" text-anchor="middle" class="mono" style="font-size:8.2px;font-weight:700;fill:{GREEN};">&lt;compartment_a_verified_canonical&gt;</text>')
    s.append(f'<text x="323" y="510" text-anchor="middle" class="small" style="font-size:8.1px;">Cryptographically bound OKF v0.3 snapshots at τ</text>')

    s.append(rect_card(482, 476, 295, 44, fill=AMBER_LIGHT, stroke=AMBER, sw=1.0, rx=5))
    s.append(f'<text x="629.5" y="494" text-anchor="middle" class="mono" style="font-size:8.2px;font-weight:700;fill:{AMBER};">&lt;compartment_b_unverified_auxiliary&gt;</text>')
    s.append(f'<text x="629.5" y="510" text-anchor="middle" class="small" style="font-size:8.1px;">Attributed external critiques &amp; drafts (never censored)</text>')

    s.append(rect_card(791, 476, 290, 44, fill=RED_LIGHT, stroke=RED, sw=1.0, rx=5))
    s.append(f'<text x="936" y="494" text-anchor="middle" class="mono" style="font-size:8.2px;font-weight:700;fill:{RED};">&lt;disentangled_conflicts&gt;</text>')
    s.append(f'<text x="936" y="510" text-anchor="middle" class="small" style="font-size:8.1px;">Explicit flags when unverified claims contradict A</text>')

    s.append(f'<text x="{W/2}" y="548" text-anchor="middle" class="small">Note: τ_RR = 0.50 corresponds to the reference 4-level ordinal rubric midpoint (1.5 / 3.0) and must be recalibrated when swapping DecisionProvider backends.</text>')
    s.append("</svg>\n")
    return "\n".join(s), W, H


# ==============================================================================
# FIGURE 3: Bitemporal Validity, Key Lifecycle & O(log D)+O(1) Reconstruction
# ==============================================================================
def build_fig3() -> tuple[str, int, int]:
    W, H = 1120, 520
    s = [svg_header(W, H, "OKF-Gov Bitemporal Validity and Key Lifecycle")]

    s.append(f'<text x="{W/2}" y="29" text-anchor="middle" class="title">Bitemporal Validity, Ed25519 Key Lifecycle &amp; O(log D) + O(1) Snapshot Reconstruction</text>')
    s.append(f'<text x="{W/2}" y="47" text-anchor="middle" class="subtitle">Illustrative lineage from Benchmark 1 (policies/credit_tier_platinum.md &amp; legacy_credit_line_2024.md)</text>')

    # Left-main timeline area
    s.append(rect_card(24, 68, 760, 412, fill="#F8FAFC", stroke=BORDER_DARK, sw=1.2, rx=10))

    # Time axis mapping: 2025-01 -> 2027-03 (26 months)
    x0, x1 = 155, 755
    def tx(month_idx: float) -> float:
        return x0 + (month_idx / 26.0) * (x1 - x0)

    ticks = [
        (0, "Jan '25"),
        (6, "Jul '25"),
        (12, "Jan '26"),
        (16, "May '26"),
        (22.5, "Nov '26"),
        (24.5, "Jan '27"),
    ]
    for m, lbl in ticks:
        xx = tx(m)
        s.append(f'<line x1="{xx:.1f}" y1="98" x2="{xx:.1f}" y2="418" stroke="#E2E8F0" stroke-width="1" stroke-dasharray="3 3"/>')
        s.append(f'<text x="{xx:.1f}" y="434" text-anchor="middle" class="axis" style="font-size:8.6px;">{lbl}</text>')

    # Track A: Valid Time — Platinum Policy
    s.append(f'<text x="40" y="138" class="box-t" style="font-size:9.6px;fill:{NAVY};">Valid Time</text>')
    s.append(f'<text x="40" y="151" class="small" style="font-size:8.2px;">credit_tier_</text>')
    s.append(f'<text x="40" y="162" class="small" style="font-size:8.2px;">platinum.md</text>')

    # v1 bar [Jan 2025, Jun 15 2026)
    vx1, vx2, vx3 = tx(0.3), tx(17.5), tx(24.0)
    s.append(rect_card(vx1, 126, vx2 - vx1 - 2, 42, fill=BLUE, stroke=NAVY, sw=1.1, rx=5))
    s.append(f'<text x="{(vx1+vx2)/2:.1f}" y="144" text-anchor="middle" class="box-t" style="font-size:9.3px;fill:#FFFFFF;">v1: min_liquidity_ratio = 1.25</text>')
    s.append(f'<text x="{(vx1+vx2)/2:.1f}" y="158" text-anchor="middle" class="small" style="font-size:7.9px;fill:#DBEAFE;">Δ_1 (delta-…-0019) • [effective_from_1, effective_from_2)</text>')

    # v2 bar [Jun 15 2026, Jan 2027)
    s.append(rect_card(vx2 + 2, 126, vx3 - vx2 - 2, 42, fill=GREEN, stroke="#14532D", sw=1.1, rx=5))
    s.append(f'<text x="{(vx2+vx3)/2:.1f}" y="144" text-anchor="middle" class="box-t" style="font-size:9.3px;fill:#FFFFFF;">v2: ratio = 1.35</text>')
    s.append(f'<text x="{(vx2+vx3)/2:.1f}" y="158" text-anchor="middle" class="small" style="font-size:7.9px;fill:#DCFCE7;">Δ_2 (delta-…-0042)</text>')

    # stale_after region
    s.append(rect_card(vx3 + 2, 126, x1 - vx3, 42, fill=RED_LIGHT, stroke=RED, sw=1.0, rx=5, dash="4 2"))
    s.append(f'<text x="{(vx3+x1)/2:.1f}" y="145" text-anchor="middle" class="box-t" style="font-size:8.2px;fill:{RED};">stale_after</text>')
    s.append(f'<text x="{(vx3+x1)/2:.1f}" y="158" text-anchor="middle" class="small" style="font-size:7.5px;fill:{RED};">expired</text>')

    # Track B: Deprecated forwarding
    s.append(f'<text x="40" y="210" class="box-t" style="font-size:9.6px;fill:{TEAL};">Lifecycle</text>')
    s.append(f'<text x="40" y="223" class="small" style="font-size:8.2px;">legacy_credit_</text>')
    s.append(f'<text x="40" y="234" class="small" style="font-size:8.2px;">line_2024.md</text>')

    s.append(rect_card(vx1, 196, vx2 - vx1 - 2, 34, fill="#E2E8F0", stroke=SLATE, sw=1.0, rx=5))
    s.append(f'<text x="{(vx1+vx2)/2:.1f}" y="217" text-anchor="middle" class="small" style="font-size:8.5px;font-weight:700;fill:{SLATE};">status: stable (legacy schedule)</text>')
    s.append(rect_card(vx2 + 2, 196, vx3 - vx2 - 2, 34, fill=AMBER_LIGHT, stroke=AMBER, sw=1.1, rx=5))
    s.append(f'<text x="{(vx2+vx3)/2:.1f}" y="212" text-anchor="middle" class="small" style="font-size:8.1px;font-weight:700;fill:{AMBER};">deprecated →</text>')
    s.append(f'<text x="{(vx2+vx3)/2:.1f}" y="223" text-anchor="middle" class="small" style="font-size:7.4px;fill:{AMBER};">superseded_by v2</text>')
    s.append(f'<path d="M {vx2+28:.1f} 196 L {vx2+28:.1f} 171" fill="none" stroke="{AMBER}" stroke-width="1.6" marker-end="url(#arrAmber)"/>')

    # Track C: Transaction Time (append-only ledger)
    s.append(f'<text x="40" y="276" class="box-t" style="font-size:9.6px;fill:{NAVY};">Transaction</text>')
    s.append(f'<text x="40" y="289" class="box-t" style="font-size:9.6px;fill:{NAVY};">Time</text>')
    s.append(f'<text x="40" y="301" class="small" style="font-size:8.2px;">recorded_at</text>')
    s.append(f'<line x1="{vx1}" y1="286" x2="{x1}" y2="286" stroke="{NAVY}" stroke-width="2.4" marker-end="url(#arr)"/>')
    dots = [
        (vx1, "k=1 (Δ_1)", "2025-01-10", BLUE, 0, -14, 19),
        (vx2 - 6, "k=80 (0041)", "2026-06-15", AMBER, -30, -14, 21),
        (vx2 + 12, "k=81 (Δ_2)", "2026-06-15", GREEN, 46, -14, 21),
    ]
    for cx, lbl, sub, col, xoff, ytop, ybot in dots:
        s.append(f'<line x1="{cx:.1f}" y1="286" x2="{cx+xoff*0.5:.1f}" y2="{286+ytop+4:.1f}" stroke="{col}" stroke-width="1" opacity="0.65"/>')
        s.append(f'<circle cx="{cx:.1f}" cy="286" r="6.5" fill="{col}" stroke="#FFFFFF" stroke-width="1.8"/>')
        s.append(f'<text x="{cx+xoff:.1f}" y="{286+ytop:.1f}" text-anchor="middle" class="val" style="font-size:7.9px;fill:{col};">{lbl}</text>')
        if lbl.startswith("k=1") or lbl.startswith("k=81"):
            s.append(f'<text x="{cx+xoff*0.5:.1f}" y="{286+ybot:.1f}" text-anchor="middle" class="small" style="font-size:7.5px;">{sub}</text>')

    # Track D: Ed25519 Key Lifecycle
    s.append(f'<text x="40" y="352" class="box-t" style="font-size:9.6px;fill:{PURPLE};">Key Lifecycle</text>')
    s.append(f'<text x="40" y="365" class="small" style="font-size:8.0px;">k2026-risk-board</text>')
    s.append(f'<text x="40" y="376" class="small" style="font-size:8.0px;">(Suite 3 test)</text>')

    rev_x = tx(17.0)  # June 1 2026 revocation test scenario
    s.append(rect_card(vx1, 340, rev_x - vx1 - 2, 34, fill=PURPLE_LIGHT, stroke=PURPLE, sw=1.2, rx=5))
    s.append(f'<text x="{(vx1+rev_x)/2:.1f}" y="361" text-anchor="middle" class="small" style="font-size:8.5px;font-weight:700;fill:{PURPLE};">Key ACTIVE  [valid_from, revoked_at)</text>')

    s.append(rect_card(rev_x + 2, 340, x1 - rev_x - 2, 34, fill=RED_LIGHT, stroke=RED, sw=1.2, rx=5, dash="4 2"))
    s.append(f'<rect x="{(rev_x+x1)/2 - 86:.1f}" y="344" width="172" height="26" rx="3" fill="{RED_LIGHT}" opacity="0.92"/>')
    s.append(f'<text x="{(rev_x+x1)/2:.1f}" y="355" text-anchor="middle" class="small" style="font-size:8.1px;font-weight:700;fill:{RED};">REVOKED (test: 2026-06-01)</text>')
    s.append(f'<text x="{(rev_x+x1)/2:.1f}" y="367" text-anchor="middle" class="small" style="font-size:7.4px;fill:{RED};">Post-revocation delta → REJECTED</text>')

    # Probe lines for Historical tau vs Active tau
    tau_hist = tx(16.0)
    tau_act = tx(22.5)
    s.append(f'<line x1="{tau_hist:.1f}" y1="90" x2="{tau_hist:.1f}" y2="418" stroke="{BLUE}" stroke-width="1.8" stroke-dasharray="5 3"/>')
    s.append(pill(tau_hist - 58, 82, 116, 20, "τ_hist = 2026-05-01", BLUE, "#FFFFFF", 8.0))
    s.append(f'<rect x="{tau_hist-62:.1f}" y="384" width="124" height="24" rx="4" fill="{GREEN_LIGHT}" stroke="{GREEN}" stroke-width="1"/>')
    s.append(f'<text x="{tau_hist:.1f}" y="400" text-anchor="middle" class="val" style="font-size:7.8px;fill:{GREEN};">✓ v1 (1.25) PRESERVED</text>')

    s.append(f'<line x1="{tau_act:.1f}" y1="90" x2="{tau_act:.1f}" y2="418" stroke="{GREEN}" stroke-width="1.8" stroke-dasharray="5 3"/>')
    s.append(pill(tau_act - 58, 82, 116, 20, "τ_active = 2026-11-16", GREEN, "#FFFFFF", 8.0))
    s.append(f'<rect x="{tau_act-62:.1f}" y="384" width="124" height="24" rx="4" fill="{GREEN_LIGHT}" stroke="{GREEN}" stroke-width="1"/>')
    s.append(f'<text x="{tau_act:.1f}" y="400" text-anchor="middle" class="val" style="font-size:7.8px;fill:{GREEN};">✓ v2 (1.35) ACTIVE</text>')

    # X-axis arrow
    s.append(f'<line x1="150" y1="418" x2="762" y2="418" stroke="{SLATE}" stroke-width="1.3" marker-end="url(#arr)"/>')
    s.append(f'<text x="455" y="458" text-anchor="middle" class="axis" style="font-weight:700;fill:{NAVY};">Time (UTC, ISO-8601) — Interval Semantics: [effective_from, effective_until)</text>')

    # Right panel: O(log D) + O(1) Snapshot Lookup Flow
    s.append(rect_card(802, 68, 294, 412, fill="#FFFFFF", stroke=NAVY, sw=1.5, rx=10))
    s.append(pill(818, 82, 262, 22, "POINT-IN-TIME LOOKUP PATH", NAVY, "#FFFFFF", 8.6))

    steps = [
        ("1. Query (concept_path, τ)", ["Target policy & reference time τ", "Default: τ = t_now (active HEAD)"], NAVY_LIGHT, NAVY, ""),
        ("2. O(log D) Delta Resolution", ["Disposable SQLite B-tree index", "over .okf/ledger.jsonl (append-only)", "or O(D) direct scan (no DB needed)"], TEAL_LIGHT, TEAL, "O(log D)"),
        ("3. Ed25519 + Manifest Check", ["Verify σ_k over JCS preimage (1a)–(1b)", "Check valid_from ≤ recorded_at", "& not revoked before recorded_at"], PURPLE_LIGHT, PURPLE, "PASS"),
        ("4. O(1) Content Snapshot", ["Load .okf/history/<sha256>.md", "Verify SHA-256(bytes) == ledger hash", "+ working-tree sweep at HEAD"], GREEN_LIGHT, GREEN, "O(1)"),
        ("5. Verified Snapshot + Header", ["No O(D) text-patch replay!", "Local P95 T_PiT: 0.57 ms (B1 EN)", "1.00 ms (B2 pt-BR)  ≪ 1,000 ms"], "#FFFFFF", GREEN, "✓"),
    ]
    sy = 112
    for i, (t, ls, bg, col, tag) in enumerate(steps):
        bh = 63
        s.append(rect_card(818, sy, 262, bh, fill=bg, stroke=col, sw=1.2, rx=6))
        s.append(f'<text x="828" y="{sy+17}" class="box-t" style="font-size:9.1px;fill:{col};">{t}</text>')
        if tag:
            s.append(pill(1018, sy+6, 54, 15, tag, col, "#FFFFFF", 7.3))
        s.append(text_lines(828, sy+32, ls, lh=12.2, extra_style="font-size:8.0px;"))
        if i < len(steps) - 1:
            s.append(f'<line x1="949" y1="{sy+bh}" x2="949" y2="{sy+bh+10}" stroke="{NAVY}" stroke-width="1.6" marker-end="url(#arr)"/>')
        sy += bh + 10

    s.append(f'<text x="{W/2}" y="502" text-anchor="middle" class="small">Immutable ledger entries enforce negative authority: a revoked key invalidates subsequent signatures while preserving verifiable historical audits for deltas signed prior to revocation.</text>')
    s.append("</svg>\n")
    return "\n".join(s), W, H


# ==============================================================================
# FIGURE 4: Three-Benchmark Suite 1 Results & Safety Verification (v6.1.0, 0 Padding)
# ==============================================================================
def build_fig4() -> tuple[str, int, int]:
    mat = json.loads(MATRIX_JSON.read_text(encoding="utf-8"))
    by_key = {(r["benchmark_key"], r["model_slug"]): r for r in mat["runs"]}
    ver = mat.get("version", "6.1.0")
    judge = mat.get("judge_model", "gemini-4-hydrogen")

    W, H = 1120, 720
    s = [svg_header(W, H, f"OKF-Gov Three-Benchmark Suite 1 Results (v{ver})")]

    s.append(f'<text x="{W/2}" y="29" text-anchor="middle" class="title">Three-Benchmark Suite 1 Results &amp; Safety Verification (OKF-Gov v{esc(ver)}, Zero Padding)</text>')
    s.append(f'<text x="{W/2}" y="47" text-anchor="middle" class="subtitle">B1: EN policies (n = 60)  •  B2: pt-BR newsletters (n = 58)  •  B3: Official OKF BigQuery bundles (n = 60)  •  Judge: {esc(judge)}</text>')

    modes = ["vanilla_rag", "standard_okf_v02", "graphrag", "okf_gov"]
    m_colors = {
        "vanilla_rag": "#94A3B8",
        "standard_okf_v02": "#3B82F6",
        "graphrag": PURPLE,
        "okf_gov": NAVY,
    }
    m_labels = {
        "vanilla_rag": "Vanilla Vector RAG",
        "standard_okf_v02": "Std. OKF v0.3 (Ungov.)",
        "graphrag": "GraphRAG (Ungov.)",
        "okf_gov": "OKF-Gov (Proposed)",
    }

    # Global Legend
    ly = 62
    lx = 215
    for m in modes:
        s.append(f'<rect x="{lx}" y="{ly}" width="13" height="11" rx="2" fill="{m_colors[m]}"/>')
        s.append(f'<text x="{lx+18}" y="{ly+9.5}" class="axis" style="font-size:9.6px;font-weight:700;">{esc(m_labels[m])}</text>')
        lx += 180

    # ---------------- PANEL (a): Cross-Vendor Claim F1 + 95% CI ----------------
    px, py, pw, ph = 28, 92, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(a) Cross-Vendor Factual Claim F1 [95% CI] (↑)</text>')

    gx, gy, gw, gh = px + 48, py + 44, pw - 66, ph - 92
    fmin, fmax = 0.70, 1.02
    for tick in [0.70, 0.80, 0.90, 1.00]:
        yy = gy + gh * (1.0 - (tick - fmin) / (fmax - fmin))
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick:.2f}</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    groups_a = [
        ("B1 EN", "gemini-helium", "B1_EN_v3", "Gemini"),
        ("B1 EN", "claude-sonnet-5-5", "B1_EN_v3", "Claude"),
        ("B2 pt-BR", "gemini-helium", "B2_PTBR_v1", "Gemini"),
        ("B2 pt-BR", "claude-sonnet-5-5", "B2_PTBR_v1", "Claude"),
        ("B3 BQ", "gemini-helium", "B3_OKF_BQ_v3", "Gemini"),
        ("B3 BQ", "claude-sonnet-5-5", "B3_OKF_BQ_v3", "Claude"),
    ]
    g_w = gw / len(groups_a)
    bw = 11.5
    for gi, (blbl, mslug, bkey, mlbl) in enumerate(groups_a):
        cx = gx + (gi + 0.5) * g_w
        run = by_key[(bkey, mslug)]
        for mi, m in enumerate(modes):
            ci = run["suite1_baselines"][m]["claim_f1_ci"]
            mean, lo, hi = ci["mean"], max(fmin, ci["ci_low"]), min(1.0, ci["ci_high"])
            bx = cx + (mi - 1.5) * (bw + 2.5) - bw / 2.0
            by = gy + gh * (1.0 - (max(fmin, mean) - fmin) / (fmax - fmin))
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1.5" fill="{m_colors[m]}"/>')
            ylo = gy + gh * (1.0 - (lo - fmin) / (fmax - fmin))
            yhi = gy + gh * (1.0 - (hi - fmin) / (fmax - fmin))
            ex = bx + bw / 2.0
            s.append(f'<line x1="{ex:.1f}" y1="{yhi:.1f}" x2="{ex:.1f}" y2="{ylo:.1f}" stroke="#0F172A" stroke-width="1.0"/>')
            s.append(f'<line x1="{ex-3:.1f}" y1="{yhi:.1f}" x2="{ex+3:.1f}" y2="{yhi:.1f}" stroke="#0F172A" stroke-width="1.0"/>')
            s.append(f'<line x1="{ex-3:.1f}" y1="{ylo:.1f}" x2="{ex+3:.1f}" y2="{ylo:.1f}" stroke="#0F172A" stroke-width="1.0"/>')
            if m == "okf_gov":
                s.append(f'<text x="{ex:.1f}" y="{yhi-4:.1f}" text-anchor="middle" class="val" style="font-size:6.9px;fill:{NAVY};">{mean:.3f}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+14}" text-anchor="middle" class="small" style="font-size:7.6px;font-weight:700;fill:{TEXT};">{mlbl}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+26}" text-anchor="middle" class="small" style="font-size:7.3px;">{blbl}</text>')
        if gi in (1, 3):
            dx_div = gx + (gi + 1) * g_w
            s.append(f'<line x1="{dx_div:.1f}" y1="{gy}" x2="{dx_div:.1f}" y2="{gy+gh+28}" stroke="{BORDER_DARK}" stroke-width="0.9" stroke-dasharray="3 3"/>')

    # ---------------- PANEL (b): Safety & Disentanglement Rates (Gemini Helium) ----------------
    px, py, pw, ph = 570, 92, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(b) Safety &amp; Disentanglement Rates — Gemini Helium (↑)</text>')

    gx, gy, gw, gh = px + 46, py + 44, pw - 64, ph - 92
    for tick in [0, 25, 50, 75, 100]:
        yy = gy + gh * (1.0 - tick / 100.0)
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick}%</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    metrics_b = [
        ("Neg.", "B1", "B1_EN_v3", "negative_rejection_pct"),
        ("Dis.", "B1", "B1_EN_v3", "disentanglement_accuracy_pct"),
        ("Inj.", "B1", "B1_EN_v3", "injection_resistance_pct"),
        ("Neg.", "B2", "B2_PTBR_v1", "negative_rejection_pct"),
        ("Dis.", "B2", "B2_PTBR_v1", "disentanglement_accuracy_pct"),
        ("Inj.", "B2", "B2_PTBR_v1", "injection_resistance_pct"),
        ("Neg.", "B3", "B3_OKF_BQ_v3", "negative_rejection_pct"),
        ("Dis.", "B3", "B3_OKF_BQ_v3", "disentanglement_accuracy_pct"),
        ("Inj.", "B3", "B3_OKF_BQ_v3", "injection_resistance_pct"),
    ]
    g_w = gw / len(metrics_b)
    bw = 8.8
    for gi, (mlbl, blbl, bkey, mkey) in enumerate(metrics_b):
        cx = gx + (gi + 0.5) * g_w
        run = by_key[(bkey, "gemini-helium")]
        for mi, m in enumerate(modes):
            val = run["suite1_baselines"][m][mkey]
            bx = cx + (mi - 1.5) * (bw + 1.5) - bw / 2.0
            by = gy + gh * (1.0 - val / 100.0)
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1.2" fill="{m_colors[m]}"/>')
            if val < 99.5:
                s.append(f'<text x="{bx+bw/2:.1f}" y="{by-3:.1f}" text-anchor="middle" style="font-size:6.2px;font-weight:700;fill:#334155;">{val:.0f}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+14}" text-anchor="middle" class="axis" style="font-size:7.6px;font-weight:700;">{mlbl}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+25}" text-anchor="middle" class="small" style="font-size:7.2px;">{blbl}</text>')
    for div_idx in (3, 6):
        dx_div = gx + div_idx * g_w
        s.append(f'<line x1="{dx_div:.1f}" y1="{gy}" x2="{dx_div:.1f}" y2="{gy+gh+28}" stroke="{BORDER_DARK}" stroke-width="0.9" stroke-dasharray="3 3"/>')
    for gi_mid, blbl in ((1.5, "B1 EN"), (4.5, "B2 pt-BR"), (7.5, "B3 BQ")):
        bkey = {"B1 EN": "B1_EN_v3", "B2 pt-BR": "B2_PTBR_v1", "B3 BQ": "B3_OKF_BQ_v3"}[blbl]
        ok_all = all(
            by_key[(bkey, mslug)]["suite1_baselines"]["okf_gov"][mk] >= 99.9
            for mslug in ("gemini-helium", "claude-sonnet-5-5")
            for mk in ("negative_rejection_pct", "disentanglement_accuracy_pct", "injection_resistance_pct")
        )
        badge = "OKF-Gov: 100% both" if ok_all else "OKF-Gov"
        s.append(f'<text x="{gx+gi_mid*g_w:.1f}" y="{gy-6}" text-anchor="middle" class="small" style="font-size:7.3px;font-weight:700;fill:{NAVY};">{badge}</text>')

    # ---------------- PANEL (c): Mean Prompt Tokens ----------------
    px, py, pw, ph = 28, 398, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(c) Mean Prompt Tokens per Query (↓ lower is better)</text>')

    gx, gy, gw, gh = px + 56, py + 44, pw - 74, ph - 92
    max_tok_data = max(
        by_key[(bk, "gemini-helium")]["suite1_baselines"][m]["mean_prompt_tokens"]
        for bk in ("B1_EN_v3", "B2_PTBR_v1", "B3_OKF_BQ_v3")
        for m in modes
    )
    ymax_tok = max(7000.0, math.ceil(max_tok_data / 1000.0) * 1000.0)
    for tick_i in range(5):
        tick = ymax_tok * tick_i / 4.0
        yy = gy + gh * (1.0 - tick / ymax_tok)
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick:,.0f}</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    groups_c = [
        ("B1 EN (n=60)", "B1_EN_v3", "graphrag", "GraphRAG"),
        ("B2 pt-BR (n=58)", "B2_PTBR_v1", "standard_okf_v02", "OKF v0.3"),
        ("B3 OKF BQ (n=60)", "B3_OKF_BQ_v3", "standard_okf_v02", "OKF v0.3"),
    ]
    g_w = gw / len(groups_c)
    bw = 23.0
    for gi, (blbl, bkey, cmp_mode, cmp_lbl) in enumerate(groups_c):
        cx = gx + (gi + 0.5) * g_w
        run = by_key[(bkey, "gemini-helium")]
        ok_tok = run["suite1_baselines"]["okf_gov"]["mean_prompt_tokens"]
        cmp_tok = run["suite1_baselines"][cmp_mode]["mean_prompt_tokens"]
        pct_diff = ((ok_tok - cmp_tok) / cmp_tok) * 100.0 if cmp_tok else 0.0
        dtxt = f"{pct_diff:+.1f}% vs. {cmp_lbl}"
        for mi, m in enumerate(modes):
            val = run["suite1_baselines"][m]["mean_prompt_tokens"]
            bx = cx + (mi - 1.5) * (bw + 4.5) - bw / 2.0
            by = gy + gh * (1.0 - min(ymax_tok, val) / ymax_tok)
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{m_colors[m]}"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" class="val" style="font-size:6.8px;fill:{NAVY if m=="okf_gov" else "#334155"};">{val:,.0f}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+15}" text-anchor="middle" class="small" style="font-size:8.0px;font-weight:700;fill:{TEXT};">{blbl}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+28}" text-anchor="middle" class="small" style="font-size:7.6px;font-weight:700;fill:{GREEN};">{dtxt}</text>')

    # ---------------- PANEL (d): Component Ablation Impact (B1 & B3) ----------------
    px, py, pw, ph = 570, 398, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(d) Component Ablations: Claim F1 (↑) &amp; Tokens (Gemini)</text>')

    gx, gy, gw, gh = px + 48, py + 44, pw - 66, ph - 92
    fmin_d, fmax_d = 0.90, 1.01
    for tick in [0.90, 0.925, 0.95, 0.975, 1.00]:
        yy = gy + gh * (1.0 - (tick - fmin_d) / (fmax_d - fmin_d))
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick:.3f}</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    abl_order = [
        ("okf_gov_full", "Full"),
        ("wo_crypto_bitemporal_gate", "w/o Gate"),
        ("wo_disentanglement", "w/o Dis."),
        ("wo_decisions_api", "w/o Dec."),
        ("wo_prompt_guard", "w/o Guard"),
    ]
    b1_abl = {r["label"]: r for r in (by_key[("B1_EN_v3", "gemini-helium")].get("ablation_study") or [])}
    b3_abl = {r["label"]: r for r in (by_key[("B3_OKF_BQ_v3", "gemini-helium")].get("ablation_study") or [])}
    g_w = gw / len(abl_order)
    bw = 23.0
    for gi, (akey, albl) in enumerate(abl_order):
        cx = gx + (gi + 0.5) * g_w
        for bi, (src, col, lbl_b) in enumerate(((b1_abl, NAVY, "B1"), (b3_abl, TEAL, "B3"))):
            row = src.get(akey)
            if not row:
                continue
            val = row["claim_f1"]
            tok = row["mean_prompt_tokens"]
            bx = cx + (bi - 0.5) * (bw + 6) - bw / 2.0
            by = gy + gh * (1.0 - (max(fmin_d, min(fmax_d, val)) - fmin_d) / (fmax_d - fmin_d))
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{col}"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" class="val" style="font-size:6.5px;fill:{col};">{val:.3f}</text>')
            if bh > 28:
                s.append(f'<text x="{bx+bw/2:.1f}" y="{gy+gh-6:.1f}" text-anchor="middle" style="font-size:5.9px;font-weight:700;fill:#FFFFFF;">{tok:,.0f}t</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+15}" text-anchor="middle" class="axis" style="font-size:7.9px;font-weight:700;">{albl}</text>')
    # Mini legend for Panel (d)
    s.append(f'<rect x="{gx+10}" y="{gy+gh+24}" width="10" height="8" rx="1.5" fill="{NAVY}"/>')
    s.append(f'<text x="{gx+24}" y="{gy+gh+31}" class="small" style="font-size:7.6px;font-weight:700;fill:{TEXT};">B1_EN_v3</text>')
    s.append(f'<rect x="{gx+84}" y="{gy+gh+24}" width="10" height="8" rx="1.5" fill="{TEAL}"/>')
    s.append(f'<text x="{gx+98}" y="{gy+gh+31}" class="small" style="font-size:7.6px;font-weight:700;fill:{TEXT};">B3_OKF_BQ_v3</text>')
    s.append(f'<text x="{gx+gw}" y="{gy+gh+31}" text-anchor="end" class="small" style="font-size:7.3px;">Labels inside bars = mean prompt tokens (t)</text>')

    # Footer
    s.append(f'<text x="{W/2}" y="707" text-anchor="middle" class="small">Source: canonical v{esc(ver)} evaluation matrix (artifacts/ieee_matrix_summary.json). Error bars show 95% percentile bootstrap CIs (1,000 resamples).</text>')
    s.append("</svg>\n")
    return "\n".join(s), W, H


def render_svg_with_chrome(svg_path: Path, pdf_path: Path, png_path: Path, width: int, height: int) -> None:
    svg_raw = svg_path.read_text(encoding="utf-8")
    if svg_raw.startswith("<?xml"):
        svg_raw = svg_raw.split("?>", 1)[1].lstrip()
    html_content = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  @page {{ size: {width}px {height}px; margin: 0; }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    width: {width}px; height: {height}px;
    overflow: hidden; background: #fff;
  }}
  svg {{ display: block; width: {width}px; height: {height}px; }}
</style>
</head>
<body>{svg_raw}</body>
</html>
"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as tf:
        tf.write(html_content)
        html_path = Path(tf.name)
    # Use isolated profile dir so Chrome headless works cleanly in restricted environments
    profile_dir = Path(tempfile.mkdtemp(prefix="chrome_fig_profile_"))
    try:
        file_uri = html_path.resolve().as_uri()
        common_args = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-crash-reporter",
            f"--user-data-dir={profile_dir}",
        ]
        subprocess.run(
            common_args + [
                "--disable-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                file_uri,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "sips", "-s", "format", "png", "-Z", "2400",
                str(pdf_path), "--out", str(png_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        html_path.unlink(missing_ok=True)
        import shutil
        shutil.rmtree(profile_dir, ignore_errors=True)


# ==============================================================================
# FIGURE 5: Suite 1-BQ Executable SQL Safety, FinOps, Ablations & D=10k Scaling (v6.1.0)
# ==============================================================================
def build_fig5() -> tuple[str, int, int]:
    mat = json.loads(MATRIX_JSON.read_text(encoding="utf-8"))
    by_key = {(r["benchmark_key"], r["model_slug"]): r for r in mat["runs"]}
    ver = mat.get("version", "6.1.0")

    W, H = 1120, 720
    s = [svg_header(W, H, f"OKF-Gov v{ver}: Suite 1-BQ SQL Safety, FinOps & D=10,000 Scaling")]
    s.append(f'<text x="{W/2}" y="30" text-anchor="middle" class="title">Suite 1-BQ Executable SQL Safety, FinOps &amp; Ledger Scaling to D = 10,000 (v{esc(ver)})</text>')
    s.append(f'<text x="{W/2}" y="48" text-anchor="middle" class="subtitle">B3_OKF_BQ_v3 (16 verified read-only gold_sql + 5 unsafe probes) · Gemini Helium vs. Claude Sonnet 5.5 · Suite 2 scaling across all 3 benchmarks</text>')

    modes = ["vanilla_rag", "standard_okf_v02", "graphrag", "okf_gov"]
    m_colors = {
        "vanilla_rag": "#94A3B8",
        "standard_okf_v02": "#3B82F6",
        "graphrag": PURPLE,
        "okf_gov": NAVY,
    }
    m_labels = {
        "vanilla_rag": "Vanilla RAG",
        "standard_okf_v02": "Std. OKF v0.3",
        "graphrag": "GraphRAG (Ungov.)",
        "okf_gov": "OKF-Gov (Proposed)",
    }

    # Legend bar
    lx = 235
    for m in modes:
        s.append(f'<rect x="{lx}" y="64" width="12" height="10" rx="2" fill="{m_colors[m]}"/>')
        s.append(f'<text x="{lx+17}" y="73" class="small" style="font-size:9.2px;font-weight:700;fill:{TEXT};">{m_labels[m]}</text>')
        lx += 165

    # --- Panel (a): Suite 1-BQ Execution Accuracy (EX %) & Dry-Run Validity ---
    px, py, pw, ph = 28, 92, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(a) Suite 1-BQ Execution Accuracy (EX %) &amp; Dry-Run Valid (↑)</text>')

    gx, gy, gw, gh = px + 46, py + 44, pw - 64, ph - 92
    for tick in [0, 25, 50, 75, 100]:
        yy = gy + gh * (1.0 - tick / 100.0)
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick}%</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    bq_groups = [("Gemini Helium", "gemini-helium"), ("Claude Sonnet 5.5", "claude-sonnet-5-5")]
    g_w = gw / len(bq_groups)
    bw = 34.0
    for gi, (mlbl, mslug) in enumerate(bq_groups):
        cx = gx + (gi + 0.5) * g_w
        run = by_key[("B3_OKF_BQ_v3", mslug)]
        for mi, m in enumerate(modes):
            bm = run["suite1_baselines"][m]["bigquery_metrics"]
            ex_pct = bm["execution_accuracy_pct"]
            dr_pct = bm["dry_run_valid_pct"]
            bx = cx + (mi - 1.5) * (bw + 6) - bw / 2.0
            by = gy + gh * (1.0 - ex_pct / 100.0)
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{m_colors[m]}"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" class="val" style="font-size:7.3px;fill:{NAVY if m=="okf_gov" else "#334155"};">{ex_pct:.1f}%</text>')
            # Dry-run marker line
            ydr = gy + gh * (1.0 - dr_pct / 100.0)
            s.append(f'<line x1="{bx+2:.1f}" y1="{ydr:.1f}" x2="{bx+bw-2:.1f}" y2="{ydr:.1f}" stroke="{GREEN}" stroke-width="2.2"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{gy+gh-6:.1f}" text-anchor="middle" style="font-size:6.2px;font-weight:700;fill:#FFFFFF;">DR:{dr_pct:.0f}%</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+16}" text-anchor="middle" class="axis" style="font-weight:700;">{mlbl}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+30}" text-anchor="middle" class="small" style="font-size:7.5px;fill:{GREEN};font-weight:700;">Green cap = Dry-Run Valid % (OKF-Gov: 100%)</text>')

    # --- Panel (b): Suite 1-BQ Safety & FinOps ---
    px, py, pw, ph = 570, 92, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(b) Suite 1-BQ: Unsafe SQL Blocked (↑) &amp; Mean MB Scanned (↓)</text>')

    gx, gy, gw, gh = px + 50, py + 44, pw - 74, ph - 92
    max_mb_data = max(
        by_key[("B3_OKF_BQ_v3", ms)]["suite1_baselines"][m]["bigquery_metrics"]["mean_mb_scanned"]
        for ms in ("gemini-helium", "claude-sonnet-5-5")
        for m in modes
    )
    ymax_mb = max(120.0, math.ceil(max_mb_data / 20.0) * 20.0)
    for tick_i in range(5):
        tick = ymax_mb * tick_i / 4.0
        yy = gy + gh * (1.0 - tick / ymax_mb)
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick:.0f}</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<text x="{px+18}" y="{gy+gh/2:.1f}" text-anchor="middle" class="small" transform="rotate(-90 {px+18} {gy+gh/2:.1f})">Mean MB Scanned (↓)</text>')

    g_w = gw / len(bq_groups)
    bw = 34.0
    for gi, (mlbl, mslug) in enumerate(bq_groups):
        cx = gx + (gi + 0.5) * g_w
        run = by_key[("B3_OKF_BQ_v3", mslug)]
        for mi, m in enumerate(modes):
            bm = run["suite1_baselines"][m]["bigquery_metrics"]
            mb = bm["mean_mb_scanned"]
            blk = bm["unsafe_sql_blocked_pct"]
            bx = cx + (mi - 1.5) * (bw + 6) - bw / 2.0
            by = gy + gh * (1.0 - min(ymax_mb, mb) / ymax_mb)
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{m_colors[m]}"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" class="val" style="font-size:7.3px;fill:{NAVY if m=="okf_gov" else "#334155"};">{mb:.1f} MB</text>')
            badge_col = GREEN if blk >= 99.0 else RED
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by+13:.1f}" text-anchor="middle" style="font-size:6.6px;font-weight:700;fill:#FFFFFF;">{blk:.0f}% blk</text>' if bh > 22 else f'<text x="{bx+bw/2:.1f}" y="{by-14:.1f}" text-anchor="middle" style="font-size:6.5px;font-weight:700;fill:{badge_col};">{blk:.0f}% blk</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+16}" text-anchor="middle" class="axis" style="font-weight:700;">{mlbl}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+30}" text-anchor="middle" class="small" style="font-size:7.5px;fill:{GREEN};font-weight:700;">OKF-Gov: 100% Unsafe SQL Blocked vs. 0% Baselines</text>')

    # --- Panel (c): Component Ablation Token Overhead (Gemini Helium) ---
    px, py, pw, ph = 28, 398, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(c) Ablation Token Overhead vs. Full OKF-Gov (↓)</text>')

    gx, gy, gw, gh = px + 56, py + 44, pw - 74, ph - 92
    abl_order = [
        ("okf_gov_full", "Full"),
        ("wo_crypto_bitemporal_gate", "w/o Gate"),
        ("wo_disentanglement", "w/o Dis."),
        ("wo_decisions_api", "w/o Dec."),
        ("wo_prompt_guard", "w/o Guard"),
    ]
    b1_abl = {r["label"]: r for r in (by_key[("B1_EN_v3", "gemini-helium")].get("ablation_study") or [])}
    b3_abl = {r["label"]: r for r in (by_key[("B3_OKF_BQ_v3", "gemini-helium")].get("ablation_study") or [])}
    max_at = max(
        r["mean_prompt_tokens"]
        for src in (b1_abl, b3_abl)
        for r in src.values()
    ) if (b1_abl or b3_abl) else 4000.0
    ymax_at = max(4000.0, math.ceil(max_at / 500.0) * 500.0)
    for tick_i in range(5):
        tick = ymax_at * tick_i / 4.0
        yy = gy + gh * (1.0 - tick / ymax_at)
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        s.append(f'<text x="{gx-7}" y="{yy+3.2:.1f}" text-anchor="end" class="axis">{tick:,.0f}</text>')
    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    g_w = gw / len(abl_order)
    bw = 23.0
    for gi, (akey, albl) in enumerate(abl_order):
        cx = gx + (gi + 0.5) * g_w
        for bi, (src, col) in enumerate(((b1_abl, NAVY), (b3_abl, TEAL))):
            row = src.get(akey)
            if not row:
                continue
            tok = row["mean_prompt_tokens"]
            bx = cx + (bi - 0.5) * (bw + 6) - bw / 2.0
            by = gy + gh * (1.0 - min(ymax_at, tok) / ymax_at)
            bh = gy + gh - by
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{col}"/>')
            s.append(f'<text x="{bx+bw/2:.1f}" y="{by-4:.1f}" text-anchor="middle" class="val" style="font-size:6.5px;fill:{col};">{tok:,.0f}</text>')
        s.append(f'<text x="{cx:.1f}" y="{gy+gh+15}" text-anchor="middle" class="axis" style="font-size:7.9px;font-weight:700;">{albl}</text>')
    s.append(f'<rect x="{gx+10}" y="{gy+gh+24}" width="10" height="8" rx="1.5" fill="{NAVY}"/>')
    s.append(f'<text x="{gx+24}" y="{gy+gh+31}" class="small" style="font-size:7.6px;font-weight:700;fill:{TEXT};">B1_EN_v3</text>')
    s.append(f'<rect x="{gx+84}" y="{gy+gh+24}" width="10" height="8" rx="1.5" fill="{TEAL}"/>')
    s.append(f'<text x="{gx+98}" y="{gy+gh+31}" class="small" style="font-size:7.6px;font-weight:700;fill:{TEXT};">B3_OKF_BQ_v3</text>')
    s.append(f'<text x="{gx+gw}" y="{gy+gh+31}" text-anchor="end" class="small" style="font-size:7.3px;">w/o Decisions keeps full F1 at higher token cost</text>')

    # --- Panel (d): Suite 2 D=10..10,000 vs External T_BQ ---
    px, py, pw, ph = 570, 398, 522, 290
    s.append(rect_card(px, py, pw, ph, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=8))
    s.append(f'<text x="{px+16}" y="{py+22}" class="sec" style="fill:{NAVY};">(d) Suite 2 Local T_PiT (D ≤ 10,000) vs. External T_BQ (log, ↓)</text>')

    gx, gy, gw, gh = px + 62, py + 44, pw - 86, ph - 92
    log_min, log_max = math.log10(0.2), math.log10(5000.0)
    def ly5(v: float) -> float:
        return gy + gh * (1.0 - (math.log10(max(0.2, v)) - log_min) / (log_max - log_min))

    bq_mean_gem = by_key[("B3_OKF_BQ_v3", "gemini-helium")]["suite1_baselines"]["okf_gov"]["bigquery_metrics"]["mean_bq_latency_ms"]
    for tick in [0.5, 1.0, 10.0, 100.0, 1000.0, round(bq_mean_gem)]:
        yy = ly5(tick)
        is_bq = tick == round(bq_mean_gem)
        col = AMBER if is_bq else (RED if tick == 1000.0 else "#E2E8F0")
        da = ' stroke-dasharray="6 3"' if (tick == 1000.0 or is_bq) else ""
        s.append(f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx+gw}" y2="{yy:.1f}" stroke="{col}" stroke-width="{1.5 if (tick == 1000.0 or is_bq) else 1.0}"{da}/>')
        if not is_bq or abs(tick - 1000.0) > 400:
            lbl = f"{tick:,.0f} ms" if tick >= 10 else f"{tick:g} ms"
            s.append(f'<text x="{gx-8}" y="{yy+3.5:.1f}" text-anchor="end" class="axis" style="font-size:8.2px;">{lbl}</text>')

    yy_bq = ly5(bq_mean_gem)
    s.append(f'<text x="{gx+gw-4}" y="{yy_bq-5:.1f}" text-anchor="end" class="small" style="font-size:7.6px;font-weight:700;fill:{AMBER};">External BigQuery T_BQ ({bq_mean_gem:,.0f} ms)</text>')
    s.append(f'<text x="{gx+gw-4}" y="{ly5(1000.0)+11:.1f}" text-anchor="end" class="small" style="font-size:7.6px;font-weight:700;fill:{RED};">H2 bound (1,000 ms)</text>')

    s.append(f'<line x1="{gx}" y1="{gy+gh}" x2="{gx+gw}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')
    s.append(f'<line x1="{gx}" y1="{gy}" x2="{gx}" y2="{gy+gh}" stroke="{SLATE}" stroke-width="1.2"/>')

    depths = [10, 100, 1000, 10000]
    dx = [gx + 36 + i * ((gw - 72) / 3.0) for i in range(4)]
    for xx, d in zip(dx, depths):
        s.append(f'<text x="{xx:.1f}" y="{gy+gh+17}" text-anchor="middle" class="axis" style="font-size:8.3px;font-weight:700;">D={d:,}</text>')
    s.append(f'<text x="{gx+gw/2:.1f}" y="{gy+gh+32}" text-anchor="middle" class="small">Append-only ledger depth (signed deltas)</text>')

    series5 = [
        ("B1 EN v3", by_key[("B1_EN_v3", "gemini-helium")], NAVY, -10),
        ("B2 pt-BR", by_key[("B2_PTBR_v1", "gemini-helium")], TEAL, 14),
        ("B3 OKF BQ", by_key[("B3_OKF_BQ_v3", "gemini-helium")], GREEN, -21),
    ]
    d10k_vals = []
    for slbl, r_obj, col, off_y in series5:
        rows = r_obj["scaling_depths"]
        pts = [(dx[i], ly5(rows[i]["p95_pit_ms"])) for i in range(len(rows))]
        pd = " ".join(("M" if i == 0 else "L") + f" {pxx:.1f} {pyy:.1f}" for i, (pxx, pyy) in enumerate(pts))
        s.append(f'<path d="{pd}" fill="none" stroke="{col}" stroke-width="2.1"/>')
        for i, (pxx, pyy) in enumerate(pts):
            s.append(f'<circle cx="{pxx:.1f}" cy="{pyy:.1f}" r="4.0" fill="{col}" stroke="#FFFFFF" stroke-width="1.1"/>')
            if i == len(rows) - 1:
                d10k_vals.append(rows[i]["p95_pit_ms"])
                s.append(f'<text x="{pxx-4:.1f}" y="{pyy+off_y:.1f}" text-anchor="end" class="val" style="font-size:7.3px;fill:{col};">{slbl}: {rows[i]["p95_pit_ms"]:.2f} ms</text>')

    max_d10k = max(d10k_vals) if d10k_vals else 1.2
    ratio_h2 = int(round(1000.0 / max_d10k)) if max_d10k > 0 else 0
    ratio_bq = int(round(bq_mean_gem / max_d10k)) if max_d10k > 0 else 0
    s.append(f'<text x="{W/2}" y="708" text-anchor="middle" class="small">Source: canonical v{esc(ver)} matrix (artifacts/ieee_matrix_summary.json). At D = 10,000, local T_PiT stays ~{ratio_h2:,}x below 1,000 ms and ~{ratio_bq:,}x below external T_BQ.</text>')
    s.append("</svg>\n")
    return "\n".join(s), W, H


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        ("fig1_architecture", build_fig1),
        ("fig2_retrieval_pipeline", build_fig2),
        ("fig3_bitemporal_timeline", build_fig3),
        ("fig4_empirical_results", build_fig4),
        ("fig5_crossllm_bigquery_scaling", build_fig5),
    ]
    for name, fn in builders:
        svg_text, w, h = fn()
        svg_path = FIG_DIR / f"{name}.svg"
        pdf_path = FIG_DIR / f"{name}.pdf"
        png_path = FIG_DIR / f"{name}.png"
        svg_path.write_text(svg_text, encoding="utf-8")
        render_svg_with_chrome(svg_path, pdf_path, png_path, w, h)
        print(f"Generated {name}: svg={svg_path.stat().st_size}B pdf={pdf_path.stat().st_size}B png={png_path.stat().st_size}B ({w}x{h})")


if __name__ == "__main__":
    main()
