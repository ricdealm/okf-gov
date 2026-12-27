#!/usr/bin/env python3
"""Format Google Doc Tab `t.bq40njc82akr` into true IEEE Access double-column layout.

Strictly targets ONLY the specified `--tab` ID so Tab 0 (`v4 — OKF-Gov v5.2`) stays untouched.
Uses Google Docs API raw requests via `gdocs mutate batch`.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

DOC_ID = "1rR1L06VrsffIWWN-UzVMAV3D3-m2kJjWJLs3u-1_N-M"
TAB_ID = "t.bq40njc82akr"

# US Letter (612 x 792 pt) with IEEE Access-like margins -> 532 pt printable width
MARGIN_T = 48.0
MARGIN_B = 48.0
MARGIN_L = 40.0
MARGIN_R = 40.0
CONTENT_W = 612.0 - MARGIN_L - MARGIN_R  # 532 pt
COL_GAP = 16.0  # Two 258 pt columns + 16 pt gutter = 532 pt


def save_chunks(requests: list[dict], out_dir: Path, prefix: str, chunk_size: int = 80) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale files with same prefix
    for old in out_dir.glob(f"{prefix}_*.json"):
        old.unlink()
    paths: list[Path] = []
    for i in range(0, len(requests), chunk_size):
        chunk = [{"op": "raw", "raw_request": r} for r in requests[i : i + chunk_size]]
        p = out_dir / f"{prefix}_{i // chunk_size + 1:02d}.json"
        p.write_text(json.dumps(chunk), encoding="utf-8")
        paths.append(p)
        print(f"  Wrote {p} ({len(chunk)} requests)")
    return paths


def load_elems(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("content", [])


def para_text(el: dict) -> str:
    if "paragraph" not in el:
        return ""
    return "".join(r.get("textRun", {}).get("content", "") for r in el["paragraph"].get("elements", []))


def has_image(el: dict) -> bool:
    if "paragraph" not in el:
        return False
    return any("inlineObjectElement" in r for r in el["paragraph"].get("elements", []))


def rng(s: int, e: int) -> dict:
    return {"startIndex": s, "endIndex": e, "tabId": TAB_ID}


def rgb(hex_str: str) -> dict:
    h = hex_str.lstrip("#")
    return {
        "color": {
            "rgbColor": {
                "red": int(h[0:2], 16) / 255.0,
                "green": int(h[2:4], 16) / 255.0,
                "blue": int(h[4:6], 16) / 255.0,
            }
        }
    }


def apply_pass_a_doc_and_styles(elems: list[dict], out_dir: Path) -> None:
    print("Pass A: Applying IEEE Access page margins, fonts, spacing, alignment, and table styles...")
    reqs: list[dict] = []

    # 1. Document page setup (Tab 1 only)
    reqs.append({
        "updateDocumentStyle": {
            "documentStyle": {
                "documentFormat": {"documentMode": "PAGES"},
                "pageSize": {
                    "width": {"magnitude": 612.0, "unit": "PT"},
                    "height": {"magnitude": 792.0, "unit": "PT"},
                },
                "marginTop": {"magnitude": MARGIN_T, "unit": "PT"},
                "marginBottom": {"magnitude": MARGIN_B, "unit": "PT"},
                "marginLeft": {"magnitude": MARGIN_L, "unit": "PT"},
                "marginRight": {"magnitude": MARGIN_R, "unit": "PT"},
                "marginHeader": {"magnitude": 24.0, "unit": "PT"},
                "marginFooter": {"magnitude": 24.0, "unit": "PT"},
            },
            "fields": "documentFormat,pageSize,marginTop,marginBottom,marginLeft,marginRight,marginHeader,marginFooter",
            "tabId": TAB_ID,
        }
    })

    in_refs = False
    in_eq = False
    for i, el in enumerate(elems):
        si, ei = el.get("startIndex"), el.get("endIndex")
        if si is None or ei is None or ei <= si:
            continue
        if "table" in el:
            t = el["table"]
            nrows = t.get("rows", 0)
            for r_idx, row in enumerate(t.get("tableRows", [])):
                for cell in row.get("tableCells", []):
                    for cel in cell.get("content", []):
                        csi, cei = cel.get("startIndex"), cel.get("endIndex")
                        if csi is None or cei is None or cei <= csi:
                            continue
                        if cei - 1 > csi:
                            reqs.append({
                                "updateTextStyle": {
                                    "range": rng(csi, cei - 1),
                                    "textStyle": {
                                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700 if r_idx == 0 else 400},
                                        "fontSize": {"magnitude": 6.8 if nrows >= 12 else 7.2, "unit": "PT"},
                                        "foregroundColor": rgb("#FFFFFF") if r_idx == 0 else rgb("#111111"),
                                    },
                                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                                }
                            })
                        reqs.append({
                            "updateParagraphStyle": {
                                "range": rng(csi, cei),
                                "paragraphStyle": {
                                    "lineSpacing": 98,
                                    "spaceAbove": {"magnitude": 0.5, "unit": "PT"},
                                    "spaceBelow": {"magnitude": 0.5, "unit": "PT"},
                                },
                                "fields": "lineSpacing,spaceAbove,spaceBelow",
                            }
                        })
            # Compact padding + IEEE Navy header row styling
            reqs.append({
                "updateTableCellStyle": {
                    "tableRange": {
                        "tableCellLocation": {"tableStartLocation": {"index": si, "tabId": TAB_ID}, "rowIndex": 0, "columnIndex": 0},
                        "rowSpan": nrows,
                        "columnSpan": t.get("columns", 1),
                    },
                    "tableCellStyle": {
                        "paddingTop": {"magnitude": 2.0, "unit": "PT"},
                        "paddingBottom": {"magnitude": 2.0, "unit": "PT"},
                        "paddingLeft": {"magnitude": 3.0, "unit": "PT"},
                        "paddingRight": {"magnitude": 3.0, "unit": "PT"},
                    },
                    "fields": "paddingTop,paddingBottom,paddingLeft,paddingRight",
                }
            })
            if nrows > 0:
                reqs.append({
                    "updateTableCellStyle": {
                        "tableRange": {
                            "tableCellLocation": {"tableStartLocation": {"index": si, "tabId": TAB_ID}, "rowIndex": 0, "columnIndex": 0},
                            "rowSpan": 1,
                            "columnSpan": t.get("columns", 1),
                        },
                        "tableCellStyle": {
                            "backgroundColor": rgb("#003366"),
                        },
                        "fields": "backgroundColor",
                    }
                })
            continue

        if "paragraph" not in el:
            continue

        txt = para_text(el).strip()
        pstyle = el["paragraph"].get("paragraphStyle", {}).get("namedStyleType", "NORMAL_TEXT")
        if txt == "REFERENCES":
            in_refs = True
        elif txt == "AUTHOR BIOGRAPHY":
            in_refs = False

        if has_image(el):
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "CENTER",
                        "spaceAbove": {"magnitude": 4.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 2.0, "unit": "PT"},
                        "keepWithNext": True,
                    },
                    "fields": "alignment,spaceAbove,spaceBelow,keepWithNext",
                }
            })
            continue

        if not txt:
            continue

        text_end = max(si, ei - 1)
        is_eq = txt.startswith("H(Δ") or txt.startswith("delta_id,") or txt.startswith("governance_tier,") or txt.startswith("recorded_at,") or txt.startswith("σₖ") or txt.startswith("I_valid(v, τ) = I[")

        if pstyle == "HEADING_1":
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700},
                        "fontSize": {"magnitude": 16.5, "unit": "PT"},
                        "foregroundColor": rgb("#003366"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "CENTER",
                        "lineSpacing": 108,
                        "spaceAbove": {"magnitude": 0.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 5.0, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow",
                }
            })
        elif i in (2, 3, 4):
            # Author / Affiliation / Target Venue metadata
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700 if i == 2 else 400},
                        "fontSize": {"magnitude": 10.0 if i == 2 else 7.6, "unit": "PT"},
                        "italic": i == 3,
                        "foregroundColor": rgb("#111111" if i == 2 else "#333333"),
                    },
                    "fields": "weightedFontFamily,fontSize,italic,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "CENTER",
                        "lineSpacing": 104,
                        "spaceAbove": {"magnitude": 1.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 4.0 if i == 4 else 1.5, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow",
                }
            })
        elif pstyle == "HEADING_2":
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700},
                        "fontSize": {"magnitude": 9.5, "unit": "PT"},
                        "foregroundColor": rgb("#003366"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "START",
                        "lineSpacing": 105,
                        "spaceAbove": {"magnitude": 7.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 2.5, "unit": "PT"},
                        "keepWithNext": True,
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow,keepWithNext",
                }
            })
        elif pstyle == "HEADING_3":
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700},
                        "fontSize": {"magnitude": 8.6, "unit": "PT"},
                        "italic": True,
                        "foregroundColor": rgb("#003366"),
                    },
                    "fields": "weightedFontFamily,fontSize,italic,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "START",
                        "lineSpacing": 105,
                        "spaceAbove": {"magnitude": 5.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 1.5, "unit": "PT"},
                        "keepWithNext": True,
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow,keepWithNext",
                }
            })
        elif pstyle == "HEADING_4":
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 400},
                        "fontSize": {"magnitude": 8.4, "unit": "PT"},
                        "italic": True,
                        "foregroundColor": rgb("#111111"),
                    },
                    "fields": "weightedFontFamily,fontSize,italic,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "START",
                        "lineSpacing": 105,
                        "spaceAbove": {"magnitude": 3.5, "unit": "PT"},
                        "spaceBelow": {"magnitude": 1.0, "unit": "PT"},
                        "keepWithNext": True,
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow,keepWithNext",
                }
            })
        elif is_eq:
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Courier New", "weight": 400},
                        "fontSize": {"magnitude": 5.8 if "I_valid" in txt else 6.1, "unit": "PT"},
                        "foregroundColor": rgb("#111111"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "START",
                        "lineSpacing": 100,
                        "spaceAbove": {"magnitude": 0.5, "unit": "PT"},
                        "spaceBelow": {"magnitude": 0.5, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow",
                }
            })
        elif txt.startswith("TABLE "):
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 700},
                        "fontSize": {"magnitude": 7.6, "unit": "PT"},
                        "foregroundColor": rgb("#003366"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "CENTER",
                        "lineSpacing": 102,
                        "spaceAbove": {"magnitude": 4.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 2.0, "unit": "PT"},
                        "keepWithNext": True,
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow,keepWithNext",
                }
            })
        elif txt.startswith("Fig. "):
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 400},
                        "fontSize": {"magnitude": 7.4, "unit": "PT"},
                        "foregroundColor": rgb("#222222"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "JUSTIFIED",
                        "lineSpacing": 102,
                        "spaceAbove": {"magnitude": 1.5, "unit": "PT"},
                        "spaceBelow": {"magnitude": 4.0, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow",
                }
            })
        elif in_refs and txt.startswith("["):
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 400},
                        "fontSize": {"magnitude": 7.0, "unit": "PT"},
                        "foregroundColor": rgb("#111111"),
                    },
                    "fields": "weightedFontFamily,fontSize,foregroundColor",
                }
            })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "JUSTIFIED",
                        "lineSpacing": 100,
                        "spaceAbove": {"magnitude": 0.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 1.8, "unit": "PT"},
                        "indentStart": {"magnitude": 15.0, "unit": "PT"},
                        "indentFirstLine": {"magnitude": 0.0, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow,indentStart,indentFirstLine",
                }
            })
        else:
            # Standard IEEE body prose (keep existing bold/italic/code runs untouched!)
            reqs.append({
                "updateTextStyle": {
                    "range": rng(si, text_end),
                    "textStyle": {
                        "weightedFontFamily": {"fontFamily": "Times New Roman", "weight": 400},
                        "fontSize": {"magnitude": 8.4 if i in (8, 9) else 8.6, "unit": "PT"},
                        "foregroundColor": rgb("#111111"),
                    },
                    "fields": "fontSize,foregroundColor",
                }
            })
            # Set font family only on non-monospace runs (preserve Courier/Roboto Mono inline code!)
            for elem in el["paragraph"].get("elements", []):
                tr = elem.get("textRun")
                if not tr:
                    continue
                es, ee = elem.get("startIndex"), elem.get("endIndex")
                if es is None or ee is None or ee <= es:
                    continue
                ff = (tr.get("textStyle", {}).get("weightedFontFamily") or {}).get("fontFamily", "")
                if "mono" in ff.lower() or "courier" in ff.lower() or "consolas" in ff.lower():
                    reqs.append({
                        "updateTextStyle": {
                            "range": rng(es, min(ee, text_end)),
                            "textStyle": {"fontSize": {"magnitude": 7.6, "unit": "PT"}},
                            "fields": "fontSize",
                        }
                    })
                elif es < text_end:
                    reqs.append({
                        "updateTextStyle": {
                            "range": rng(es, min(ee, text_end)),
                            "textStyle": {"weightedFontFamily": {"fontFamily": "Times New Roman"}},
                            "fields": "weightedFontFamily.fontFamily",
                        }
                    })
            reqs.append({
                "updateParagraphStyle": {
                    "range": rng(si, ei),
                    "paragraphStyle": {
                        "alignment": "JUSTIFIED",
                        "lineSpacing": 103,
                        "spaceAbove": {"magnitude": 0.0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 3.0, "unit": "PT"},
                    },
                    "fields": "alignment,lineSpacing,spaceAbove,spaceBelow",
                }
            })

    save_chunks(reqs, out_dir, "pass_a", chunk_size=360)


def apply_pass_b_remove_blank_headings(elems: list[dict], out_dir: Path) -> None:
    print("Pass B: Removing stray blank divider paragraphs...")
    dels = []
    for i, el in enumerate(elems):
        if "paragraph" not in el:
            continue
        si, ei = el.get("startIndex"), el.get("endIndex")
        txt = para_text(el).strip()
        pstyle = el["paragraph"].get("paragraphStyle", {}).get("namedStyleType", "NORMAL_TEXT")
        if txt == "" and not has_image(el) and si is not None and ei is not None and ei > si:
            # Remove stray empty HEADING_2 / HEADING_4 lines and extra blank divider lines right before ABSTRACT / Introduction
            if pstyle in ("HEADING_2", "HEADING_4") or i in (5, 10):
                dels.append((si, ei))
    # Sort descending so indices never shift
    dels.sort(key=lambda x: x[0], reverse=True)
    reqs = [{"deleteContentRange": {"range": rng(s, e)}} for s, e in dels]
    save_chunks(reqs, out_dir, "pass_b", chunk_size=50)


def find_wide_bands(elems: list[dict]) -> list[tuple[int, int, str]]:
    """Return list of (startIndex, endIndex, label) for every 1-column band (Title + Figures + Tables)."""
    bands: list[tuple[int, int, str]] = []
    n = len(elems)

    def next_start(idx: int) -> int | None:
        if idx < n:
            return elems[idx].get("startIndex")
        return None

    # Band 0: Title + Author + Affiliation + Target Venue (up to ABSTRACT)
    for i, el in enumerate(elems):
        if para_text(el).strip() == "ABSTRACT":
            bands.append((1, el["startIndex"], "TITLE_BANNER"))
            break

    # Wide figure and table blocks (group adjacent figures/tables together!)
    i = 0
    while i < n:
        el = elems[i]
        txt = para_text(el).strip()
        is_wide_start = ("table" in el) or has_image(el) or txt.startswith("TABLE ")
        if is_wide_start:
            b_start = el["startIndex"]
            # Consume contiguous wide block: TABLE caption + optional blank + TABLE, or image + Fig. caption
            j = i
            while j < n:
                cej = elems[j]
                t_j = para_text(cej).strip()
                if ("table" in cej) or has_image(cej) or t_j.startswith("TABLE ") or t_j.startswith("Fig. "):
                    j += 1
                    # Also absorb single empty spacer right before a table
                    if j < n and para_text(elems[j]).strip() == "" and not has_image(elems[j]) and "table" not in elems[j]:
                        if j + 1 < n and "table" in elems[j + 1]:
                            j += 1
                    continue
                break
            b_end = next_start(j)
            lbl = txt[:24] if txt else ("IMAGE" if has_image(el) else "TABLE")
            if b_end is not None and b_end > b_start:
                bands.append((b_start, b_end, lbl))
            i = j
        else:
            i += 1
    return bands


def apply_pass_c_section_breaks(elems: list[dict], out_dir: Path) -> None:
    print("Pass C: Inserting CONTINUOUS section breaks around Title Banner and wide Tables/Figures...")
    bands = find_wide_bands(elems)
    print(f"  Identified {len(bands)} 1-column bands:")
    break_positions: set[int] = set()
    for s, e, lbl in bands:
        print(f"    [{s}..{e}] {lbl}")
        if s > 1:
            break_positions.add(s)
        if e < elems[-1]["endIndex"] - 1:
            break_positions.add(e)

    # Strictly descending insertion order!
    reqs = []
    for pos in sorted(break_positions, reverse=True):
        reqs.append({
            "insertSectionBreak": {
                "location": {"index": pos, "tabId": TAB_ID},
                "sectionType": "CONTINUOUS",
            }
        })
    save_chunks(reqs, out_dir, "pass_c", chunk_size=40)


def apply_pass_d_column_properties(elems: list[dict], out_dir: Path) -> None:
    print("Pass D: Applying true 2-column vs 1-column sectionStyle to every section...")
    # Group structural elements by the sectionBreak that starts each section
    sections: list[dict] = []
    cur: dict | None = None
    for el in elems:
        if "sectionBreak" in el:
            if cur is not None:
                sections.append(cur)
            cur = {"start": el.get("startIndex", 0) or 0, "end": el.get("endIndex", 1), "elems": []}
        else:
            if cur is not None:
                cur["elems"].append(el)
                if el.get("endIndex"):
                    cur["end"] = el["endIndex"]
    if cur is not None:
        sections.append(cur)

    reqs = []
    two_col_count = 0
    one_col_count = 0
    for idx, sec in enumerate(sections):
        inner = sec["elems"]
        texts = [para_text(e).strip() for e in inner if para_text(e).strip()]
        contains_table_or_img = any(("table" in e) or has_image(e) for e in inner)
        is_title = (idx == 0)
        is_wide = is_title or contains_table_or_img
        if is_wide:
            col_props = [{}]
            one_col_count += 1
            mode = "1-COL"
        else:
            col_props = [
                {"paddingEnd": {"magnitude": COL_GAP, "unit": "PT"}},
                {},
            ]
            two_col_count += 1
            mode = "2-COL"
        preview = texts[0][:40] if texts else ("TABLE/IMG" if contains_table_or_img else "EMPTY")
        print(f"  Section {idx:2d} [{sec['start']:5d}..{sec['end']:5d}] -> {mode}  ({preview!r})")
        r_start = max(1, sec["start"])
        reqs.append({
            "updateSectionStyle": {
                "range": rng(r_start, r_start + 1),
                "sectionStyle": {
                    "columnProperties": col_props,
                    "columnSeparatorStyle": "NONE",
                    "sectionType": "CONTINUOUS",
                },
                "fields": "columnProperties,columnSeparatorStyle",
            }
        })
    save_chunks(reqs, out_dir, "pass_d", chunk_size=40)
    print(f"  Configured {two_col_count} two-column sections and {one_col_count} full-width one-column sections.")


def main() -> None:
    import sys
    if len(sys.argv) < 4:
        print("Usage: format_gdoc_ieee_two_col.py <a|b|c|d> <dump.json> <out_dir>")
        sys.exit(2)
    phase = sys.argv[1].lower()
    in_path = Path(sys.argv[2])
    out_dir = Path(sys.argv[3])
    elems = load_elems(in_path)
    print(f"Loaded {len(elems)} elements from {in_path}")
    if phase == "a":
        apply_pass_a_doc_and_styles(elems, out_dir)
    elif phase == "b":
        apply_pass_b_remove_blank_headings(elems, out_dir)
    elif phase == "c":
        apply_pass_c_section_breaks(elems, out_dir)
    elif phase == "d":
        apply_pass_d_column_properties(elems, out_dir)
    else:
        raise ValueError(f"Unknown phase: {phase}")


if __name__ == "__main__":
    main()
