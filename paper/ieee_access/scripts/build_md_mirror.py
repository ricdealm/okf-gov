#!/usr/bin/env python3
"""Build a 1:1 Unicode-math, IEEE-numbered Markdown mirror from main.tex + references.bib."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse_bib(text: str) -> dict[str, dict[str, str]]:
    entries: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"@(\w+)\{([^,\s]+),", text):
        etype, key = m.group(1).lower(), m.group(2)
        start = m.end()
        depth = 1
        i = start
        while i < len(text) and depth > 0:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[start : i - 1]
        fields: dict[str, str] = {"_type": etype}
        pos = 0
        while pos < len(body):
            fm = re.search(r"(\w+)\s*=\s*", body[pos:])
            if not fm:
                break
            fname = fm.group(1).lower()
            vstart = pos + fm.end()
            if body[vstart] == "{":
                d = 1
                j = vstart + 1
                while j < len(body) and d > 0:
                    if body[j] == "{":
                        d += 1
                    elif body[j] == "}":
                        d -= 1
                    j += 1
                val = body[vstart + 1 : j - 1]
                pos = j
            elif body[vstart] == '"':
                j = body.find('"', vstart + 1)
                val = body[vstart + 1 : j]
                pos = j + 1
            else:
                jm = re.match(r"([^,\s}]+)", body[vstart:])
                val = jm.group(1) if jm else ""
                pos = vstart + len(val)
            val = (
                val.replace('{\\"u}', "ü")
                .replace('{\\"a}', "ä")
                .replace("{\\o}", "ø")
                .replace("\\~{a}", "ã")
                .replace("\\~a", "ã")
                .replace("{\\c{c}}", "ç")
            )
            val = re.sub(r"\{([^}]*)\}", r"\1", val)
            val = re.sub(r"\s+", " ", val).strip()
            fields[fname] = val
        entries[key] = fields
    return entries


MONTH_MAP = {
    "jan": "Jan.", "feb": "Feb.", "mar": "Mar.", "apr": "Apr.",
    "may": "May", "jun": "Jun.", "jul": "Jul.", "aug": "Aug.",
    "sep": "Sep.", "oct": "Oct.", "nov": "Nov.", "dec": "Dec.",
}


def format_authors(raw: str) -> str:
    parts = [p.strip() for p in raw.split(" and ") if p.strip()]
    if parts and parts[-1].lower() == "others":
        parts[-1] = "et al."
        if len(parts) > 2:
            return ", ".join(parts[:-1]) + ", " + parts[-1]
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"


def format_ieee_ref(idx: int, key: str, bib: dict[str, dict[str, str]]) -> str:
    e = bib[key]
    et = e["_type"]
    auth = format_authors(e.get("author", ""))
    title = e.get("title", "")
    yr = e.get("year", "")
    mo = MONTH_MAP.get(e.get("month", "").lower()[:3], e.get("month", ""))
    date = f"{mo} {yr}".strip()
    pages = e.get("pages", "").replace("--", "–")
    doi = e.get("doi", "")
    url = e.get("url", "")
    tail = f" doi: {doi}." if doi else (f" [Online]. Available: {url}" if url else "")

    title_punct = "" if title.endswith(("?", "!")) else ","
    if et == "article":
        j = e.get("journal", "")
        parts = [f'{auth}, "{title}{title_punct}" *{j}*']
        if e.get("volume"):
            parts.append(f"vol. {e['volume']}")
        if e.get("number"):
            parts.append(f"no. {e['number']}")
        if pages:
            parts.append(f"pp. {pages}" if "–" in pages else f"Art. no. {pages}")
        parts.append(date + ".")
        return f"[{idx}] " + ", ".join(parts) + tail
    if et == "inproceedings":
        bt = e.get("booktitle", "")
        parts = [f'{auth}, "{title}{title_punct}" in *{bt}*']
        if e.get("volume"):
            parts.append(f"vol. {e['volume']}")
        if e.get("number"):
            parts.append(f"no. {e['number']}")
        if pages:
            parts.append(f"pp. {pages}")
        parts.append(date + ".")
        return f"[{idx}] " + ", ".join(parts) + tail
    if et == "techreport":
        inst = e.get("institution", "")
        rtype = e.get("type", "")
        rnum = e.get("number", "")
        spec = f"{inst} {rtype} {rnum}".strip() if rnum else f"{inst} {rtype}".strip()
        return f'[{idx}] {auth}, "{title}{title_punct}" {spec}, {date}.{tail}'
    hp = e.get("howpublished", "")
    return f'[{idx}] {auth}, "{title}{title_punct}" {hp}, {date}.{tail}'


REF_MAP = {
    "fig:arch": "Fig. 1",
    "fig:bitemporal": "Fig. 2",
    "fig:pipeline": "Fig. 3",
    "fig:results": "Fig. 4",
    "fig:matrix": "Fig. 5",
    "tab:lit_synthesis": "Table I",
    "tab:git_vs_sidecar": "Table II",
    "tab:interfaces": "Table III",
    "tab:suites": "Table IV",
    "tab:profiles": "Table V",
    "tab:suite1": "Table VI",
    "tab:suite2": "Table VII",
    "tab:suite3": "Table VIII",
    "tab:matrix": "Table IX",
    "tab:bq_abl": "Table X",
    "tab:milestones": "Table A-I",
    "tab:longitudinal": "Table A-II",
    "sec:interfaces": "Section III-D",
    "sec:env": "Section V-A",
    "sec:ieee_matrix": "Section V-E",
    "sec:threats": "Section VI-B",
    "sec:future": "Section VI-C",
    "app:longitudinal": "Appendix A",
    "alg:retrieval": "Algorithm 1",
    "eq:gate": "(2)",
}

MATH_MAP = {
    r"$[\text{effective\_from}_k, \text{effective\_until}_k)$": "[effective_fromₖ, effective_untilₖ)",
    r"$\text{delta\_type} \in \{\text{upsert}, \text{revoke}\}$": "delta_type ∈ {upsert, revoke}",
    r"$\text{content\_sha256} = \text{SHA-256}(\text{bytes})$": "content_sha256 = SHA-256(bytes)",
    r"$\text{effective\_from}_k \le \tau < \text{effective\_until}_k$": "effective_fromₖ ≤ τ < effective_untilₖ",
    r"$\text{delta\_type}_k \neq \text{revoke}$": "delta_typeₖ ≠ revoke",
    r"$\text{valid\_from} \le \text{recorded\_at}$": "valid_from ≤ recorded_at",
    r"$\text{valid\_from} \le \text{recorded\_at} < \text{revoked\_at}$": "valid_from ≤ recorded_at < revoked_at",
    r"$\text{recorded\_at} \ge \text{revoked\_at}$": "recorded_at ≥ revoked_at",
    r"$\text{effective\_until}_k$": "effective_untilₖ",
    r"$\text{SHA-256}(\text{bytes}) = h_k$": "SHA-256(bytes) = hₖ",
    r"$\text{status} \in \{\text{stable}, \text{active}\}$": "status ∈ {stable, active}",
    r"$\text{epistemic\_status} = \text{asserted}$": "epistemic_status = asserted",
    r"$G = (V, E, \{x_v\}, \{e_{i,j}\})$": "G = (V, E, {xᵥ}, {eᵢ,ⱼ})",
    r"$I_{\text{valid}}(v, \tau) \in \{0, 1\}$": "I_valid(v, τ) ∈ {0, 1}",
    r"$I_{\text{valid}}(v, \tau) = 1$": "I_valid(v, τ) = 1",
    r"$I_{\text{valid}}(v, \tau)$": "I_valid(v, τ)",
    r"$D \in \{10, 100, 1{,}000\}$": "D ∈ {10, 100, 1,000}",
    r"$V = \{v_1, \dots, v_N\}$": "V = {v₁, …, vₙ}",
    r"$E \subseteq V \times V$": "E ⊆ V × V",
    r"$O(\log D) + O(1)$": "O(log D) + O(1)",
    r"$O(\log D)$": "O(log D)",
    r"$O(1)$": "O(1)",
    r"$O(D)$": "O(D)",
    r"$T_{\text{E2E}} = T_{\text{Stage1}} + T_{\text{PiT}} + T_{\text{Stage3}} + T_{\text{Guard}} + T_{\text{Synth}} + T_{\text{BQ}}$": "T_E2E = T_Stage1 + T_PiT + T_Stage3 + T_Guard + T_Synth + T_BQ",
    r"$T_{\text{BQ}}$": "T_BQ",
    r"$T_{\text{PiT}} \ll 1{,}000$": "T_PiT ≪ 1,000",
    r"$T_{\text{PiT}}$": "T_PiT",
    r"$\downarrow < 1{,}000$": "↓ < 1,000",
    r"$\ll 1{,}000$": "≪ 1,000",
    r"$\ll 1$": "≪ 1",
    r"$\tau_{\text{RR}} = 0.50$": "τ_RR = 0.50",
    r"$\tau_{\text{RR}}$": "τ_RR",
    r"$\tau_{\text{hist}}$": "τ_hist",
    r"$\tau < \text{stale\_after}$": "τ < stale_after",
    r"$\tau \ge \text{stale\_after}$": "τ ≥ stale_after",
    r"$\mathbb{I}[\cdot] \in \{0, 1\}$": "I[·] ∈ {0, 1}",
    r"$+\infty$": "+∞",
    r"$\Delta$": "Δ",
    r"$D = 10$": "D = 10",
    r"$D = 100$": "D = 100",
    r"$D = 1{,}000$": "D = 1,000",
    r"$D = 10{,}000$": "D = 10,000",
    r"$v_1 \!\rightarrow\! v_2/v_3/v_4$": "v₁ → v₂/v₃/v₄",
    r"$v_1 \!\rightarrow\! v_2$": "v₁ → v₂",
    r"$v_1 \!\rightarrow\! v_N$": "v₁ → vₙ",
    r"$1.25 \!\rightarrow\! 1.35$": "1.25 → 1.35",
    r"$0.814 \!\rightarrow\! 0.945$": "0.814 → 0.945",
    r"$0.876 \!\rightarrow\! 0.994$": "0.876 → 0.994",
    r"$0.932 \!\rightarrow\! 0.994$": "0.932 → 0.994",
    r"$0.997 \!\rightarrow\! 0.963$": "0.997 → 0.963",
    r"$1.000 \!\rightarrow\! 0.978$": "1.000 → 0.978",
    r"$98.3\% \!\rightarrow\! 95.0\%$": "98.3% → 95.0%",
    r"$100.0\% \!\rightarrow\! 91.7\%$": "100.0% → 91.7%",
    r"$399.4 \!\rightarrow\! 507.9$": "399.4 → 507.9",
    r"$587.6 \!\rightarrow\! 587.6$": "587.6 → 587.6",
    r"$818.0 \!\rightarrow\! 816.8$": "818.0 → 816.8",
    r"$170.3 \!\rightarrow\! 461.8$": "170.3 → 461.8",
    r"$-0.117 \!\rightarrow\! -0.050$": "−0.117 → −0.050",
    r"$t_{\text{now}}$": "t_now",
    r"$\Delta_k$": "Δₖ",
    r"$\sigma_k$": "σₖ",
    r"$h_k$": "hₖ",
    r"$x_v$": "xᵥ",
    r"$e_{i,j}$": "eᵢ,ⱼ",
    r"$v_i$": "vᵢ",
    r"$v_j$": "vⱼ",
    r"$x_t$": "xₜ",
    r"$v_1$": "v₁",
    r"$v_4$": "v₄",
    r"$v$": "v",
    r"$N$": "N",
    r"$E$": "E",
    r"$k$": "k",
    r"$D$": "D",
    r"$p$": "p",
    r"$n$": "n",
    r"$n=80$": "n = 80",
    r"$n=58$": "n = 58",
    r"$n = 80$": "n = 80",
    r"$n = 58$": "n = 58",
    r"$p = 0.0005$": "p = 0.0005",
    r"$p=0.0005$": "p = 0.0005",
    r"$p = 0.0105$": "p = 0.0105",
    r"$p = 0.0295$": "p = 0.0295",
    r"$p = 0.0145$": "p = 0.0145",
    r"$p = 0.0015$": "p = 0.0015",
    r"$p \le 0.0295$": "p ≤ 0.0295",
    r"$p \ge 0.75$": "p ≥ 0.75",
    r"$p \ge 0.13$": "p ≥ 0.13",
    r"$p \ge 0.49$": "p ≥ 0.49",
    r"$p = 0.5117$": "p = 0.5117",
    r"$p=0.5117$": "p = 0.5117",
    r"$p = 0.1014$": "p = 0.1014",
    r"$p=0.1014$": "p = 0.1014",
    r"$\alpha = 0.05$": "α = 0.05",
    r"$\tau$": "τ",
    r"$\cos \ge 0.96$": "cos ≥ 0.96",
    r"$\le 2$": "≤ 2",
    r"$\le 12$": "≤ 12",
    r"$<5$": "< 5",
    r"$<2$": "< 2",
    r"$<30$": "< 30",
    r"$\ge 5$": "≥ 5",
    r"$\ge 2$": "≥ 2",
    r"$\ge 1$": "≥ 1",
    r"$\ge 30$": "≥ 30",
    r"$\ge 4$": "≥ 4",
    r"$\ge 8$": "≥ 8",
    r"$\ge 50$": "≥ 50",
    r"$\ge 3$": "≥ 3",
    r"$>$50\%": ">50%",
    r"$>$": ">",
    r"$\uparrow$": "↑",
    r"$\downarrow$": "↓",
    r"$\!\rightarrow\!$": "→",
    r"$\rightarrow$": "→",
    r"$100\times$": "100×",
    r"$1{,}000\times$": "1,000×",
    r"$\times$": "×",
    r"$\approx$": "≈",
    r"$\sim$": "~",
    r"$+73.3$": "+73.3",
    r"$+10.0$": "+10.0",
    r"$+0.153$": "+0.153",
    r"$+0.313$": "+0.313",
    r"$+0.130$": "+0.130",
    r"$+0.117$": "+0.117",
    r"$+0.063$": "+0.063",
    r"$+$": "+",
    r"$-$": "−",
    r"$[0, 1]$": "[0, 1]",
    r"$\mathcal{M}$": "M",
    r"$C_1$": "C₁", r"$C_2$": "C₂", r"$C_3$": "C₃", r"$C_4$": "C₄", r"$C_5$": "C₅",
}


def main() -> None:
    tex = (ROOT / "main.tex").read_text(encoding="utf-8")
    bib = parse_bib((ROOT / "references.bib").read_text(encoding="utf-8"))

    cite_order: list[str] = []
    for cm in re.finditer(r"\\cite\{([^}]+)\}", tex):
        for k in [x.strip() for x in cm.group(1).split(",")]:
            if k not in cite_order:
                cite_order.append(k)
    cite_idx = {k: i + 1 for i, k in enumerate(cite_order)}

    def fmt_cite_nums(keys_str: str) -> str:
        nums = sorted(cite_idx[k.strip()] for k in keys_str.split(",") if k.strip() in cite_idx)
        out = []
        i = 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            if j - i >= 2:
                out.append(f"[{nums[i]}]–[{nums[j]}]")
            else:
                out.extend(f"[{n}]" for n in nums[i : j + 1])
            i = j + 1
        return ", ".join(out)

    def clean_tex(s: str) -> str:
        s = s.replace("\\PARSTART{L}{arge}", "Large")
        s = s.replace("``", '"').replace("''", '"')
        s = s.replace("S\\~ao", "São").replace("J{\\o}rgensen", "Jørgensen").replace("{\\o}", "ø")
        s = re.sub(r"\\cite\{([^}]+)\}", lambda m: fmt_cite_nums(m.group(1)), s)
        s = re.sub(r"\\eqref\{([^}]+)\}", lambda m: REF_MAP.get(m.group(1), m.group(1)), s)
        for prefix in ("Fig.~", "Table~", "Section~", "Appendix~", "Algorithm~", ""):
            s = re.sub(re.escape(prefix) + r"\\ref\{([^}]+)\}", lambda m: REF_MAP.get(m.group(1), m.group(1)), s)
        s = re.sub(r"\\url\{([^}]+)\}", r"\1", s)
        for k in sorted(MATH_MAP, key=len, reverse=True):
            s = s.replace(k, MATH_MAP[k])
        s = re.sub(
            r"\\texttt\{([^}]*)\}",
            lambda m: "`" + m.group(1).replace("\\_", "_").replace("\\^{}", "^").replace("\\{", "{").replace("\\}", "}") + "`",
            s,
        )
        # Apply bold/emph twice to handle simple nesting
        for _ in range(2):
            s = re.sub(r"\\textbf\{([^}]*)\}", r"**\1**", s)
            s = re.sub(r"\\emph\{([^}]*)\}", r"*\1*", s)
        s = s.replace("---", "—").replace("--", "–").replace("~", " ")
        s = s.replace("\\%", "%").replace("\\&", "&").replace("\\_", "_").replace("\\ ", " ")
        s = s.replace("\\,", "").replace("\\!", "")
        s = re.sub(r"\s+", " ", s)
        return s.strip()

    abstract = clean_tex(re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S).group(1))
    keywords = clean_tex(re.search(r"\\begin\{keywords\}(.*?)\\end\{keywords\}", tex, re.S).group(1))

    body_tex = tex.split("\\maketitle", 1)[1].split("\\bibliographystyle", 1)[0]

    body_tex = re.sub(
        r"\\begin\{subequations\}.*?\\end\{subequations\}",
        "\n\n```\n"
        "H(Δₖ) = SHA-256(JCS({approved_by, author, concept_path, content_sha256,\n"
        "         delta_id, delta_type, effective_from, epistemic_status,\n"
        "         governance_tier, prev_delta_sha256, proposed_by, rationale,\n"
        "         recorded_at, signing_key_id, supersedes_delta_id}))          (1a)\n\n"
        "σₖ    = Sign_sk(H(Δₖ))                                                (1b)\n"
        "```\n\n",
        body_tex,
        flags=re.S,
    )

    body_tex = re.sub(
        r"\\begin\{equation\}.*?\\end\{equation\}",
        "\n\n```\n"
        "I_valid(v, τ) = I[ C₁(Δₖ, τ) ∧ C₂(σₖ, M) ∧ C₃(v, hₖ) ∧ C₄(v, τ) ∧ C₅(Δₖ) ]   (2)\n"
        "```\n\n",
        body_tex,
        flags=re.S,
    )

    fig_counter = [0]
    def repl_fig(m: re.Match[str]) -> str:
        block = m.group(0)
        inc = re.search(r"\\includegraphics\[.*?\]\{([^}]+)\}", block).group(1)
        cap = re.search(r"\\caption\{(.*?)\}\s*\\label", block, re.S).group(1)
        fig_counter[0] += 1
        png = inc.replace(".pdf", ".png")
        return f"\n\n![Fig. {fig_counter[0]}]({png})\n\n**Fig. {fig_counter[0]}.** {clean_tex(cap)}\n\n"

    body_tex = re.sub(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", repl_fig, body_tex, flags=re.S)

    def repl_alg(_: re.Match[str]) -> str:
        return (
            "\n\n**Algorithm 1.** OKF-Gov Deterministically Gated Three-Stage Retrieval and Source Disentanglement\n\n"
            "- **Input:** Query xₜ, target timestamp τ (default t_now), bundle G = (V, E) with `index.md`, `.okf/ledger.jsonl`, `.okf/history/`, cached manifest M, optional auxiliary corpus A_aux, pluggable `DenseEmbedder` f_E, `DecisionProvider` f_DP, `CandidateReranker` f_RR, threshold τ_RR, optional `PromptGuardProvider` g_PG.\n"
            "- **Output:** Grounded, temporally exact, provenance-attributed response without censorship.\n"
            "1. **Stage 1 (Structural Recall):** Run Pass 1 via f_DP to classify intent, recency/broadness flags, and candidate directories (zero hardcoded lexical rules); combine `index.md` summaries, ephemeral sliding chunks with f_E, and pure-math BM25+/4-gram recall to select V_seed (skipping non-concept `.md` files); expand 1–2 hop OKF v0.3 Section 6.2 links to form V_cand.\n"
            "2. **Stage 2 (Fail-Closed Gate):** Initialize C_canonical ← ∅. For each v ∈ V_cand: evaluate I_valid(v, τ) via (2) using O(log D) delta lookup, Ed25519 verification against M, O(1) snapshot SHA-256 check (+ HEAD working-tree sweep), cycle-safe `superseded_by` forwarding, and `stale_after`/`asserted` checks. If I_valid(v, τ) = 1, append snapshot with header `[domain | delta_id | effective_from | verified | trust_tier]` to C_canonical; else reject fail-closed (log audit reason; 0% fallback).\n"
            "3. **Stage 3 (Re-Ranking & Synthesis):** Score C_canonical via Pass 2 (f_DP / f_RR fallback chain) with `effective_from` descending tie-breaking when recency-sensitive; classify relevant passages from A_aux via Pass 3 (f_DP) into contradictions, counterpoints, or noise. If C_canonical = ∅ or max f_RR < τ_RR, return Deterministic Negative Rejection (0 synthesis tokens; list blocked expired/tampered candidates). Otherwise screen untrusted inputs/outputs via g_PG if enabled, assemble delimited Markdown Compartments A and B (plus conflict flags), and return the grounded provenance-attributed payload.\n\n"
        )

    body_tex = re.sub(r"\\begin\{algorithm\}.*?\\end\{algorithm\}", repl_alg, body_tex, flags=re.S)

    ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]
    tab_counter = [0]
    def repl_tab(m: re.Match[str]) -> str:
        block = m.group(0)
        lbl = re.search(r"\\label\{([^}]+)\}", block).group(1)
        cap = re.search(r"\\caption\{(.*?)\}\s*\\label", block, re.S).group(1)
        if lbl == "tab:milestones":
            tnum = "TABLE A-I"
        elif lbl == "tab:longitudinal":
            tnum = "TABLE A-II"
        else:
            tab_counter[0] += 1
            tnum = f"TABLE {ROMAN[tab_counter[0] - 1]}"
        tab_body = re.search(r"\\toprule(.*?)\\bottomrule", block, re.S).group(1)
        tab_body = re.sub(r"\\cmidrule(?:\([^)]*\))?\{[^}]*\}", "", tab_body)
        lines = [l.strip() for l in tab_body.replace("\\midrule", "").split("\\\\") if l.strip()]
        rows = []
        ncols = 0
        for ln in lines:
            mc = re.match(r"\\multicolumn\{(\d+)\}\{(?:\{[^}]*\}|[^}])*\}\{(.*)\}$", ln, re.S)
            if mc:
                span = int(mc.group(1))
                rows.append([clean_tex(mc.group(2))] + [""] * (span - 1))
                ncols = max(ncols, span)
            else:
                cells = [clean_tex(c) for c in re.split(r"(?<!\\)&", ln)]
                ncols = max(ncols, len(cells))
                rows.append(cells)
        md = [f"\n\n**{tnum}. {clean_tex(cap)}**\n"]
        for ri, r in enumerate(rows):
            r = r + [""] * (ncols - len(r))
            md.append("| " + " | ".join(r) + " |")
            if ri == 0:
                md.append("| " + " | ".join(["---"] * ncols) + " |")
        return "\n".join(md) + "\n\n"

    body_tex = re.sub(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", repl_tab, body_tex, flags=re.S)

    # Preserve fenced code blocks while cleaning remaining LaTeX
    body_tex = re.sub(r"(?m)^%.*$", "", body_tex)
    body_tex = re.sub(r"\\label\{[^}]+\}", "", body_tex)
    body_tex = body_tex.replace("\\appendices", "\n---\n")

    sec_num = [0]
    sub_num = [0]
    ssub_num = [0]
    def repl_sec(m: re.Match[str]) -> str:
        kind, star, title = m.group(1), m.group(2), clean_tex(m.group(3))
        if star == "*":
            return f"\n## {title.upper()}\n"
        if kind == "section":
            if "Longitudinal Evolution" in title:
                return f"\n## APPENDIX A: {title.upper()}\n"
            sec_num[0] += 1
            sub_num[0] = 0
            ssub_num[0] = 0
            return f"\n## {sec_num[0]}. {title.upper()}\n"
        if kind == "subsection":
            sub_num[0] += 1
            ssub_num[0] = 0
            return f"\n### {sec_num[0]}.{sub_num[0]} {title}\n"
        ssub_num[0] += 1
        return f"\n#### {sec_num[0]}.{sub_num[0]}.{ssub_num[0]} {title}\n"

    body_tex = re.sub(r"\\(section|subsection|subsubsection)(\*?)\{((?:\{[^{}]*\}|[^{}])*)\}", repl_sec, body_tex)

    out_lines: list[str] = []
    list_stack: list[str] = []
    enum_counters: list[int] = []
    in_code = False
    for raw in body_tex.splitlines():
        if raw.strip().startswith("```"):
            in_code = not in_code
            out_lines.append(raw.strip())
            continue
        if in_code:
            out_lines.append(raw)
            continue
        ln = raw.strip()
        if not ln:
            out_lines.append("")
            continue
        if ln.startswith("\\begin{itemize}"):
            list_stack.append("ul")
            continue
        if ln.startswith("\\end{itemize}"):
            list_stack.pop()
            continue
        if ln.startswith("\\begin{enumerate}"):
            list_stack.append("ol")
            enum_counters.append(0)
            continue
        if ln.startswith("\\end{enumerate}"):
            list_stack.pop()
            enum_counters.pop()
            continue
        if ln.startswith("#") or ln.startswith("![") or ln.startswith("|") or ln == "---":
            out_lines.append(ln)
            continue
        im = re.match(r"\\item(?:\[([^\]]+)\])?\s*(.*)", ln)
        if im:
            indent = "  " * max(0, len(list_stack) - 1)
            lbl, rest = im.group(1), clean_tex(im.group(2))
            if lbl:
                out_lines.append(f"{indent}- **{clean_tex(lbl)}** {rest}")
            elif list_stack and list_stack[-1] == "ol":
                enum_counters[-1] += 1
                out_lines.append(f"{indent}{enum_counters[-1]}. {rest}")
            else:
                out_lines.append(f"{indent}- {rest}")
        else:
            out_lines.append(clean_tex(ln))

    body_md = re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()
    refs_md = "\n\n".join(format_ieee_ref(i + 1, k, bib) for i, k in enumerate(cite_order))

    doc = f"""# An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth

**Ricardo Araujo de Almeida¹**

¹ Professional Master's Program in Applied Computing, Institute for Technological Research of the State of São Paulo (IPT), São Paulo 05508-901, Brazil (e-mail: ricardo.araujo@ipt.br)

*Target Venue:* IEEE Access (Research Article) | *ORCID:* 0009-0008-4973-0027 | *Funding:* This work received no external funding. [AUTHOR: confirm or add grant numbers.]

---

## ABSTRACT

{abstract}

**Index Terms—** {keywords}

---

{body_md}

---

## REFERENCES

{refs_md}

---

## AUTHOR BIOGRAPHY

**Ricardo Araujo de Almeida** is a graduate researcher in the Professional Master's Program in Applied Computing at the Institute for Technological Research of the State of São Paulo (IPT), São Paulo, Brazil. [AUTHOR: replace with final biography (max 100 words), degrees, institutions, years, current role, and research interests; attach 1 × 1.25 in passport-style headshot in the ScholarOne / Overleaf submission package.]
"""

    out_path = ROOT / "manuscript_ieee_access.md"
    out_path.write_text(doc, encoding="utf-8")
    print(f"Wrote {out_path} ({len(doc.split())} words, {len(cite_order)} numbered refs, {fig_counter[0]} figs, {tab_counter[0]} main tables)")
    dollar_hits = [ln for ln in doc.splitlines() if "$" in ln]
    print("RAW DOLLAR LINES:", len(dollar_hits))
    for dh in dollar_hits[:5]:
        print("  >", dh[:120])
    tex_hits = [ln for ln in doc.splitlines() if "\\textbf" in ln or "\\emph" in ln or "\\cite" in ln or "\\ref" in ln or "\\texttt" in ln]
    print("LEFTOVER LATEX LINES:", len(tex_hits))
    for th in tex_hits[:5]:
        print("  >", th[:140])


if __name__ == "__main__":
    main()
