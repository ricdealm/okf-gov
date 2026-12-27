#!/usr/bin/env python3
"""Render a true IEEE Access double-column preview PDF from manuscript_ieee_access.md + vector SVGs.

Uses Chrome headless CSS Paged Media + Multi-Column Layout so every page, column,
equation, table*, figure*, and reference can be inspected visually offline.
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "manuscript_ieee_access.md"
OUT_PDF = ROOT / "OKF-Gov_IEEE_Access_DoubleColumn.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def inline_md(text: str) -> str:
    # Escape HTML first
    t = html.escape(text, quote=False)
    # Code spans first (protect from bold/italic)
    codes: list[str] = []
    def save_code(m: re.Match[str]) -> str:
        codes.append(f'<code>{m.group(1)}</code>')
        return f"\x00CODE{len(codes)-1}\x00"
    t = re.sub(r"`([^`]+)`", save_code, t)
    # URLs
    t = re.sub(r"(https?://[^\s,);<>]+)", r'<a href="\1">\1</a>', t)
    # Bold + italic
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
    # Restore code spans
    for i, c in enumerate(codes):
        t = t.replace(f"\x00CODE{i}\x00", c)
    return t


def md_to_html_blocks(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []

    # Extract header block (Title, Author, Affiliation, Venue, Abstract, Index Terms)
    idx = 0
    title = ""
    author = ""
    affil = ""
    meta = ""
    while idx < len(lines) and lines[idx].strip() != "## ABSTRACT":
        ln = lines[idx].strip()
        if ln.startswith("# "):
            title = ln[2:].strip()
        elif ln.startswith("**Ricardo"):
            author = ln.strip("*")
        elif ln.startswith("¹"):
            affil = ln
        elif ln.startswith("*Target Venue:*"):
            meta = ln
        idx += 1

    # Grab abstract and index terms
    idx += 1  # skip ## ABSTRACT
    abs_lines = []
    kw_line = ""
    while idx < len(lines) and lines[idx].strip() != "---":
        ln = lines[idx].strip()
        if ln.startswith("**Index Terms—**"):
            kw_line = ln
        elif ln:
            abs_lines.append(ln)
        idx += 1
    if idx < len(lines) and lines[idx].strip() == "---":
        idx += 1

    out.append(f"""
    <div class="title-banner">
      <div class="access-kicker">IEEE Access &nbsp;|&nbsp; Research Article &nbsp;|&nbsp; Double-Column Submission Preview</div>
      <h1 class="paper-title">{inline_md(title)}</h1>
      <div class="paper-author">{inline_md(author)}</div>
      <div class="paper-affil">{inline_md(affil)}</div>
      <div class="paper-meta">{inline_md(meta)}</div>
    </div>
    <div class="two-col-body">
      <div class="abstract-box">
        <span class="abs-label">ABSTRACT</span> {inline_md(' '.join(abs_lines))}
      </div>
      <div class="keywords-box">{inline_md(kw_line)}</div>
    """)

    in_code = False
    code_buf: list[str] = []
    in_ul = False
    in_ol = False
    in_refs = False
    i = idx

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < len(lines):
        raw = lines[i]
        ln = raw.strip()

        if ln.startswith("```"):
            close_lists()
            if not in_code:
                in_code = True
                code_buf = []
            else:
                in_code = False
                out.append('<pre class="eq-block">' + html.escape("\n".join(code_buf)) + "</pre>")
            i += 1
            continue
        if in_code:
            code_buf.append(raw)
            i += 1
            continue

        if not ln or ln == "---":
            close_lists()
            i += 1
            continue

        # Image + following Fig. caption -> full-width figure*
        if ln.startswith("!["):
            close_lists()
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", ln)
            if m:
                rel = m.group(2)
                svg_p = ROOT / rel.replace(".png", ".svg")
                if svg_p.exists():
                    svg_raw = svg_p.read_text(encoding="utf-8")
                    if svg_raw.startswith("<?xml"):
                        svg_raw = svg_raw.split("?>", 1)[1].lstrip()
                    fig_media = f'<div class="svg-wrap">{svg_raw}</div>'
                else:
                    fig_media = f'<img src="{(ROOT / rel).resolve().as_uri()}" alt="{html.escape(m.group(1))}"/>'
                cap_html = ""
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and lines[j].strip().startswith("**Fig."):
                    cap_html = f'<div class="fig-cap">{inline_md(lines[j].strip())}</div>'
                    i = j
                out.append(f'<figure class="wide-float">{fig_media}{cap_html}</figure>')
            i += 1
            continue

        # Table caption + markdown table -> full-width table*
        if ln.startswith("**TABLE "):
            close_lists()
            t_cap = ln
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            t_rows: list[str] = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                t_rows.append(lines[j].strip())
                j += 1
            if t_rows:
                table_html = ['<div class="wide-float table-float">', f'<div class="tab-cap">{inline_md(t_cap)}</div>', '<table>']
                for ri, rline in enumerate(t_rows):
                    if re.match(r"^\|[\s:\-|]+\|$", rline):
                        continue
                    cells = [c.strip() for c in rline.strip("|").split("|")]
                    if ri == 0:
                        table_html.append("<thead><tr>" + "".join(f"<th>{inline_md(c)}</th>" for c in cells) + "</tr></thead><tbody>")
                    else:
                        is_panel = len(cells) > 2 and all(c == "" for c in cells[1:])
                        if is_panel:
                            table_html.append(f'<tr class="panel-row"><td colspan="{len(cells)}">{inline_md(cells[0])}</td></tr>')
                        else:
                            table_html.append("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in cells) + "</tr>")
                table_html.append("</tbody></table></div>")
                out.append("\n".join(table_html))
                i = j
                continue

        # Headings
        if ln.startswith("## "):
            close_lists()
            htxt = ln[3:].strip()
            in_refs = (htxt == "REFERENCES")
            out.append(f'<h2 class="sec-h">{inline_md(htxt)}</h2>')
            i += 1
            continue
        if ln.startswith("### "):
            close_lists()
            out.append(f'<h3 class="sub-h">{inline_md(ln[4:].strip())}</h3>')
            i += 1
            continue
        if ln.startswith("#### "):
            close_lists()
            out.append(f'<h4 class="ssub-h">{inline_md(ln[5:].strip())}</h4>')
            i += 1
            continue

        # Lists
        if ln.startswith("- ") or ln.startswith("* "):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline_md(ln[2:].strip())}</li>")
            i += 1
            continue
        if re.match(r"^\d+\.\s+", ln):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline_md(re.sub(r'^\d+\.\s+', '', ln))}</li>")
            i += 1
            continue

        close_lists()
        if in_refs and re.match(r"^\[\d+\]\s+", ln):
            out.append(f'<p class="ref-item">{inline_md(ln)}</p>')
        elif ln.startswith("**Algorithm 1.**"):
            out.append(f'<div class="alg-title">{inline_md(ln)}</div>')
        else:
            out.append(f"<p>{inline_md(ln)}</p>")
        i += 1

    close_lists()
    out.append("</div>")  # close two-col-body
    return "\n".join(out)


def build_html(body_html: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>OKF-Gov — IEEE Access Double-Column Preview</title>
<style>
  @page {{
    size: letter;
    margin: 0.56in 0.46in 0.58in 0.46in;
    background: #FFFFFF;
    @top-left {{
      content: "R. A. DE ALMEIDA: OPEN KNOWLEDGE ARCHITECTURE FOR DETERMINISTIC LLM GROUNDING";
      font-family: "Times New Roman", Times, serif;
      font-size: 6.5pt;
      color: #475569;
      letter-spacing: 0.3pt;
    }}
    @top-right {{
      content: "IEEE ACCESS SUBMISSION PREVIEW";
      font-family: "Times New Roman", Times, serif;
      font-size: 6.5pt;
      font-weight: 700;
      color: #003366;
    }}
    @bottom-center {{
      content: counter(page);
      font-family: "Times New Roman", Times, serif;
      font-size: 8pt;
      color: #111;
    }}
  }}
  @page :first {{
    @top-left {{ content: ""; }}
    @top-right {{ content: ""; }}
  }}

  * {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  html, body {{
    background: #FFFFFF !important;
    font-family: "Times New Roman", Times, Georgia, serif;
    font-size: 8.6pt;
    line-height: 1.24;
    color: #111111;
    margin: 0;
    padding: 0;
  }}

  .title-banner {{
    border-top: 3px solid #003366;
    border-bottom: 1.5px solid #003366;
    padding: 8pt 12pt 8pt 12pt;
    margin-bottom: 10pt;
    text-align: center;
    background: #F8FAFC;
  }}
  .access-kicker {{
    font-family: Helvetica, Arial, sans-serif;
    font-size: 6.8pt;
    font-weight: 700;
    letter-spacing: 0.9pt;
    text-transform: uppercase;
    color: #007791;
    margin-bottom: 4pt;
  }}
  .paper-title {{
    font-size: 16.5pt;
    line-height: 1.15;
    font-weight: 700;
    color: #003366;
    margin: 2pt 0 5pt 0;
  }}
  .paper-author {{
    font-size: 10pt;
    font-weight: 700;
    color: #0F172A;
    margin-bottom: 2pt;
  }}
  .paper-affil {{
    font-size: 7.4pt;
    font-style: italic;
    color: #334155;
    margin-bottom: 2pt;
  }}
  .paper-meta {{
    font-size: 6.8pt;
    color: #475569;
  }}

  .two-col-body {{
    column-count: 2;
    column-gap: 0.22in;
    column-fill: balance;
    text-align: justify;
    hyphens: auto;
  }}

  .abstract-box {{
    font-size: 7.8pt;
    line-height: 1.24;
    margin-bottom: 5pt;
    padding: 6pt 7pt;
    border-left: 2.5pt solid #003366;
    background: #F1F5F9;
    break-inside: avoid;
  }}
  .abs-label {{
    font-weight: 700;
    color: #003366;
    letter-spacing: 0.3pt;
  }}
  .keywords-box {{
    font-size: 7.5pt;
    line-height: 1.22;
    margin-bottom: 8pt;
    color: #1E293B;
    break-inside: avoid;
  }}

  .sec-h {{
    font-family: Helvetica, Arial, sans-serif;
    font-size: 8.8pt;
    font-weight: 700;
    color: #003366;
    border-bottom: 0.75pt solid #003366;
    padding-bottom: 1.5pt;
    margin: 9pt 0 4pt 0;
    letter-spacing: 0.2pt;
    break-after: avoid;
    text-align: left;
  }}
  .sub-h {{
    font-size: 8.4pt;
    font-weight: 700;
    font-style: italic;
    color: #003366;
    margin: 6pt 0 2.5pt 0;
    break-after: avoid;
    text-align: left;
  }}
  .ssub-h {{
    font-size: 8.1pt;
    font-weight: 700;
    color: #1E293B;
    margin: 4.5pt 0 2pt 0;
    break-after: avoid;
    text-align: left;
  }}

  p {{
    margin: 0 0 3.8pt 0;
    orphans: 3;
    widows: 3;
  }}
  ul, ol {{
    margin: 2pt 0 4pt 0;
    padding-left: 14pt;
  }}
  li {{
    margin-bottom: 2pt;
    text-align: left;
  }}
  code {{
    font-family: "SF Mono", Menlo, Consolas, monospace;
    font-size: 6.9pt;
    background: #F1F5F9;
    padding: 0 1.5pt;
    border-radius: 1.5pt;
    word-break: break-word;
    overflow-wrap: anywhere;
  }}
  a {{
    color: #0B5FA5;
    text-decoration: none;
    word-break: break-all;
  }}

  .eq-block {{
    font-family: "SF Mono", Menlo, Consolas, monospace;
    font-size: 5.45pt;
    line-height: 1.32;
    background: #F8FAFC;
    border: 0.5pt solid #CBD5E1;
    padding: 4pt 5pt;
    margin: 4pt 0 5pt 0;
    white-space: pre-wrap;
    text-align: left;
    break-inside: avoid;
  }}

  .alg-title {{
    font-family: Helvetica, Arial, sans-serif;
    font-size: 7.7pt;
    font-weight: 700;
    color: #003366;
    border-top: 1.2pt solid #003366;
    border-bottom: 0.6pt solid #003366;
    padding: 2.5pt 3pt;
    margin: 6pt 0 3pt 0;
    break-after: avoid;
    text-align: left;
  }}

  .wide-float {{
    column-span: all;
    margin: 7pt 0 8pt 0;
    padding: 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .svg-wrap svg {{
    display: block;
    width: 100%;
    height: auto;
    border: 0.5pt solid #E2E8F0;
  }}
  .fig-cap {{
    font-size: 7.2pt;
    line-height: 1.2;
    color: #1E293B;
    margin-top: 3pt;
    text-align: justify;
  }}
  .tab-cap {{
    font-family: Helvetica, Arial, sans-serif;
    font-size: 7.1pt;
    font-weight: 700;
    color: #003366;
    text-align: center;
    margin-bottom: 2.5pt;
    text-transform: none;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 6.45pt;
    line-height: 1.18;
    text-align: left;
  }}
  thead th {{
    background: #003366;
    color: #FFFFFF;
    font-weight: 700;
    padding: 3pt 3.5pt;
    border: 0.4pt solid #003366;
    vertical-align: bottom;
  }}
  thead th code {{
    background: transparent !important;
    color: #E0F2FE !important;
    padding: 0;
  }}
  tbody td {{
    padding: 2.2pt 3.5pt;
    border-bottom: 0.4pt solid #CBD5E1;
    vertical-align: top;
  }}
  tbody tr:nth-child(even) td {{
    background: #F8FAFC;
  }}
  .panel-row td {{
    background: #E6F4F7 !important;
    color: #003366;
    font-weight: 700;
    padding: 2.5pt 3.5pt;
  }}

  .ref-item {{
    font-size: 6.6pt;
    line-height: 1.18;
    padding-left: 14pt;
    text-indent: -14pt;
    margin: 0 0 2.3pt 0;
    text-align: left;
    break-inside: avoid;
  }}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def main() -> None:
    md = MD_PATH.read_text(encoding="utf-8")
    body_html = md_to_html_blocks(md)
    full_html = build_html(body_html)

    html_path = ROOT / "_preview_ieee_access.html"
    html_path.write_text(full_html, encoding="utf-8")
    profile_dir = Path(tempfile.mkdtemp(prefix="chrome_ieee_pdf_"))
    try:
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-crash-reporter",
                f"--user-data-dir={profile_dir}",
                "--disable-pdf-header-footer",
                f"--print-to-pdf={OUT_PDF}",
                html_path.resolve().as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"Wrote {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")
    finally:
        html_path.unlink(missing_ok=True)
        shutil.rmtree(profile_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
