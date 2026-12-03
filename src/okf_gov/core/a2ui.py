"""Deterministic Google A2UI (v0.9) compiler, structured Markdown/table AST parser, and catalog validator."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

A2UI_VERSION = "v0.9"
CATALOG_ID = "urn:okf-gov:a2ui:catalog:v0.9"
_DEFAULT_CATALOG_PATH = Path(__file__).resolve().parents[3] / "config" / "a2ui_catalog.json"

_TABLE_SEP_LINE_RE = re.compile(
    r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*(?::?-{2,}:?\s*)?\|?\s*$"
)
_SQUASHED_TABLE_SEP_RE = re.compile(r"\|\s*(?::?-{2,}:?\s*\|){2,}")
_FENCE_RE = re.compile(r"^```([a-zA-Z0-9_+-]*)\s*$")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_NUM_SECTION_HEADING_RE = re.compile(r"^(\d+\.)\s+([A-ZÀ-Ú][^\n]{3,96})$")
_BOLD_NUM_SECTION_RE = re.compile(r"^\*\*(\d+\.\s+[^*\n]{3,96})\*\*$")
_DIVIDER_RE = re.compile(r"^[-*_]{3,}$")
_COMPARTMENT_RE = re.compile(
    r"^\[(COMPARTMENT\s+[AB]|DISENTANGLED CONFLICTS|QUARANTINED PROMPT INJECTIONS)([^\]]*)\]$"
)
_BULLET_LINE_RE = re.compile(r"^(\s*)[-*•+]\s+(.+?)\s*$")
_ORDERED_LINE_RE = re.compile(r"^(\s*)\d+[.)]\s+(.+?)\s*$")
_KV_IN_BOLD_RE = re.compile(
    r"^\*\*((?:(?!\*\*).)+?):\*\*\s*(.+)$|^\*\*((?:(?!\*\*).)+?)\*\*\s*:\s*(.+)$"
)
_KV_PLAIN_RE = re.compile(r"^([A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9\s/()\-–—.*`]{1,72}?):\s+(.+)$")
_PROVENANCE_LINE_RE = re.compile(
    r"^\[([^|\]]+?)\s*\|\s*(delta-[^|\]]+?)\s*\|\s*([^|\]]+?)\s*\|\s*([^\]]+?)\]\s*(.*)$"
)
_SOURCE_PREFIX_ONLY_RE = re.compile(
    r"^\[(?:Concept|Aux|OKFv0\.2|OKF-Gov):[^\]]+\]\s*(.*)$"
)


@lru_cache(maxsize=4)
def load_a2ui_catalog(catalog_path: Path | None = None) -> dict[str, Any]:
    """Load the trusted A2UI v0.9 component catalog JSON."""
    path = catalog_path or _DEFAULT_CATALOG_PATH
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "version": A2UI_VERSION,
        "catalogId": CATALOG_ID,
        "components": {
            "Column": {"properties": ["children", "gap"]},
            "Row": {"properties": ["children", "wrap", "align"]},
            "Card": {"properties": ["title", "subtitle", "tone", "children", "collapsible", "defaultOpen"]},
            "Tabs": {"properties": ["tabs"]},
            "List": {"properties": ["ordered", "itemsPath"]},
            "Text": {"properties": ["text", "textPath", "variant"]},
            "Divider": {"properties": []},
            "Callout": {"properties": ["tone", "title", "text", "textPath"]},
            "DataTable": {"properties": ["caption", "columns", "rowsPath", "expandable"]},
            "KeyValueGroup": {"properties": ["itemsPath"]},
            "ProvenanceBanner": {"properties": ["domain", "deltaId", "effectiveFrom", "steward", "abstained"]},
            "MetricStrip": {"properties": ["pillsPath"]},
            "CodeSurface": {"properties": ["label", "codePath", "wrap"]},
        },
    }


def _split_pipe_row(row_text: str) -> list[str]:
    stripped = row_text.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator_cells(cells: list[str]) -> bool:
    non_empty = [c.replace(" ", "") for c in cells if c.strip()]
    if len(non_empty) < 2:
        return False
    return all(re.fullmatch(r":?-{2,}:?", c) is not None for c in non_empty)


def _normalize_squashed_table_line(line: str) -> tuple[str | None, list[dict[str, Any]]]:
    """Detect and split a single-line squashed GFM pipe table into prefix prose + table block(s)."""
    sep_match = _SQUASHED_TABLE_SEP_RE.search(line)
    if not sep_match:
        return None, []
    # Split along `| |` or `||` row boundaries inserted when newlines were stripped between pipe rows
    segments = [seg.strip() for seg in re.split(r"\|\s*\|", line.strip()) if seg.strip()]
    if len(segments) < 3:
        return None, []

    sep_idx = -1
    for idx, seg in enumerate(segments):
        cells = _split_pipe_row(seg)
        if _is_separator_cells(cells):
            sep_idx = idx
            break
    if sep_idx <= 0:
        return None, []

    header_seg = segments[sep_idx - 1]
    # Preserve any prose immediately before the opening pipe of the header row
    prefix_prose: str | None = None
    if not header_seg.lstrip().startswith("|") and "|" in header_seg and sep_idx == 1:
        first_pipe = header_seg.find("|")
        cand_prefix = header_seg[:first_pipe].strip()
        cand_header = header_seg[first_pipe:].strip()
        if cand_prefix and cand_header.count("|") >= 1:
            prefix_prose = cand_prefix
            header_seg = cand_header
    elif sep_idx > 1:
        prefix_prose = " ".join(segments[: sep_idx - 1]).strip() or None

    columns = _split_pipe_row(header_seg)
    sep_cells = _split_pipe_row(segments[sep_idx])
    col_count = len(sep_cells)
    if len(columns) != col_count:
        if len(columns) > col_count:
            columns = columns[-col_count:]
        else:
            columns = columns + [""] * (col_count - len(columns))

    rows: list[list[str]] = []
    for seg in segments[sep_idx + 1 :]:
        cells = _split_pipe_row(seg)
        if not any(cells):
            continue
        if len(cells) < col_count:
            cells = cells + [""] * (col_count - len(cells))
        elif len(cells) > col_count:
            # Chunk flat cell sequence if inner row delimiters lacked spaces
            for start in range(0, len(cells), col_count):
                sub = cells[start : start + col_count]
                if any(sub):
                    if len(sub) < col_count:
                        sub = sub + [""] * (col_count - len(sub))
                    rows.append(sub)
            continue
        rows.append(cells)

    if not columns:
        return None, []
    return prefix_prose, [{"kind": "table", "columns": columns, "rows": rows}]


def _split_bullet_kv(text: str) -> tuple[str, str] | None:
    m_bold = _KV_IN_BOLD_RE.match(text.strip())
    if m_bold:
        key = (m_bold.group(1) or m_bold.group(3) or "").strip()
        val = (m_bold.group(2) or m_bold.group(4) or "").strip()
        if key and val:
            return key, val
    return None


def _compartment_tone(label_upper: str) -> str:
    if "COMPARTMENT A" in label_upper:
        return "verified"
    if "COMPARTMENT B" in label_upper:
        return "auxiliary"
    if "DISENTANGLED" in label_upper or "CONFLICT" in label_upper:
        return "conflict"
    if "QUARANTINED" in label_upper:
        return "quarantined"
    return "info"


def parse_markdown_blocks(text: str) -> list[dict[str, Any]]:
    """Parse Markdown / LLM output (including GFM pipe tables & nested lists) into structured blocks."""
    raw = str(text or "").replace("\r\n", "\n")
    lines = raw.split("\n")
    blocks: list[dict[str, Any]] = []
    i = 0
    n = len(lines)

    while i < n:
        raw_line = lines[i]
        trimmed = raw_line.strip()
        if not trimmed:
            i += 1
            continue

        # 1. Fenced code block
        f_match = _FENCE_RE.match(trimmed)
        if f_match:
            lang = f_match.group(1).strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            blocks.append(
                {
                    "kind": "code",
                    "label": f"Code ({lang})" if lang else "Code Snippet",
                    "code": "\n".join(code_lines),
                }
            )
            continue

        # 2. Compartment structural headers
        comp_m = _COMPARTMENT_RE.match(trimmed)
        if comp_m:
            full_lbl = f"{comp_m.group(1)}{comp_m.group(2)}".strip()
            blocks.append(
                {
                    "kind": "compartment_banner",
                    "label": full_lbl,
                    "tone": _compartment_tone(comp_m.group(1).upper()),
                }
            )
            i += 1
            continue

        # 3. Single-line squashed GFM pipe table
        if _SQUASHED_TABLE_SEP_RE.search(trimmed) and not _TABLE_SEP_LINE_RE.match(trimmed):
            prefix, sq_tables = _normalize_squashed_table_line(trimmed)
            if sq_tables:
                if prefix:
                    blocks.append({"kind": "paragraph", "text": prefix, "variant": "body"})
                blocks.extend(sq_tables)
                i += 1
                continue

        # 4. Standard multi-line GFM pipe table
        if "|" in trimmed and i + 1 < n and _TABLE_SEP_LINE_RE.match(lines[i + 1].strip()):
            header_cells = _split_pipe_row(trimmed)
            sep_cells = _split_pipe_row(lines[i + 1].strip())
            col_count = max(len(header_cells), len(sep_cells))
            if len(header_cells) < col_count:
                header_cells = header_cells + [""] * (col_count - len(header_cells))
            i += 2
            rows: list[list[str]] = []
            while i < n:
                row_trim = lines[i].strip()
                if not row_trim or "|" not in row_trim:
                    break
                if _TABLE_SEP_LINE_RE.match(row_trim):
                    i += 1
                    continue
                r_cells = _split_pipe_row(row_trim)
                if len(r_cells) < col_count:
                    r_cells = r_cells + [""] * (col_count - len(r_cells))
                elif len(r_cells) > col_count:
                    r_cells = r_cells[: col_count - 1] + [" | ".join(r_cells[col_count - 1 :])]
                rows.append(r_cells)
                i += 1
            blocks.append({"kind": "table", "columns": header_cells, "rows": rows})
            continue

        # 5. Horizontal rule
        if _DIVIDER_RE.match(trimmed):
            blocks.append({"kind": "divider"})
            i += 1
            continue

        # 6. ATX Headings (# / ## / ### / ####) or standalone bold numbered headers
        h_m = _HEADING_RE.match(trimmed)
        if h_m:
            blocks.append(
                {"kind": "heading", "level": len(h_m.group(1)), "text": h_m.group(2).strip()}
            )
            i += 1
            continue

        bn_m = _BOLD_NUM_SECTION_RE.match(trimmed)
        if bn_m:
            blocks.append({"kind": "heading", "level": 3, "text": bn_m.group(1).strip()})
            i += 1
            continue

        # Standalone numbered section heading like "2. Fees & Tariffs (*Tarifas*) — Section 3"
        ns_m = _NUM_SECTION_HEADING_RE.match(trimmed)
        if ns_m and not any(
            j < n and _ORDERED_LINE_RE.match(lines[j].strip())
            for j in (i + 1, i + 2)
        ):
            blocks.append({"kind": "heading", "level": 3, "text": trimmed})
            i += 1
            continue

        # 7. Unordered bullet list (with 2-level nesting and Key-Value group promotion)
        b_m = _BULLET_LINE_RE.match(raw_line)
        if b_m:
            list_items: list[dict[str, Any]] = []
            kv_pairs: list[dict[str, str]] = []
            all_kv = True
            while i < n:
                cur_raw = lines[i]
                cur_b = _BULLET_LINE_RE.match(cur_raw)
                if not cur_b:
                    break
                indent = len(cur_b.group(1).expandtabs(2))
                item_txt = cur_b.group(2).strip()
                if indent >= 2 and list_items:
                    list_items[-1]["children"].append(item_txt)
                    all_kv = False
                else:
                    list_items.append({"text": item_txt, "children": []})
                    kv = _split_bullet_kv(item_txt)
                    if kv is not None:
                        kv_pairs.append({"key": kv[0], "value": kv[1]})
                    else:
                        all_kv = False
                i += 1

            if all_kv and len(kv_pairs) >= 2 and len(kv_pairs) == len(list_items):
                blocks.append({"kind": "kv_group", "items": kv_pairs})
            else:
                blocks.append({"kind": "list", "ordered": False, "items": list_items})
            continue

        # 8. Ordered list
        o_m = _ORDERED_LINE_RE.match(raw_line)
        if o_m:
            o_items: list[dict[str, Any]] = []
            while i < n:
                cur_o = _ORDERED_LINE_RE.match(lines[i])
                if not cur_o:
                    break
                o_items.append({"text": cur_o.group(2).strip(), "children": []})
                i += 1
            blocks.append({"kind": "list", "ordered": True, "items": o_items})
            continue

        # 9. Plain paragraph / italic note
        para_lines: list[str] = []
        while i < n:
            cur_raw = lines[i]
            cur_t = cur_raw.strip()
            if (
                not cur_t
                or cur_t.startswith("```")
                or _COMPARTMENT_RE.match(cur_t)
                or _DIVIDER_RE.match(cur_t)
                or _HEADING_RE.match(cur_t)
                or _BOLD_NUM_SECTION_RE.match(cur_t)
                or _BULLET_LINE_RE.match(cur_raw)
                or _ORDERED_LINE_RE.match(cur_raw)
                or _SQUASHED_TABLE_SEP_RE.search(cur_t)
                or ("|" in cur_t and i + 1 < n and _TABLE_SEP_LINE_RE.match(lines[i + 1].strip()))
            ):
                break
            para_lines.append(cur_t)
            i += 1

        para_text = " ".join(para_lines).strip()
        if para_text:
            is_note = para_text.startswith("*(") and para_text.endswith(")*")
            blocks.append(
                {
                    "kind": "paragraph",
                    "text": para_text,
                    "variant": "note" if is_note else "body",
                }
            )

    return blocks


def compile_blocks_to_a2ui(
    *,
    surface_id: str,
    blocks: list[dict[str, Any]],
    raw_char_length: int = 0,
    extra_top_components: list[dict[str, Any]] | None = None,
    extra_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile parsed structured blocks into a validated Google A2UI v0.9 message envelope."""
    components: list[dict[str, Any]] = []
    root_children: list[str] = []
    data_model: dict[str, Any] = {
        "tables": {},
        "kv_groups": {},
        "lists": {},
        "codes": {},
    }
    if extra_data:
        data_model.update(extra_data)

    for comp in extra_top_components or []:
        components.append(comp)
        root_children.append(comp["id"])

    counter = 0

    def _next_id(prefix: str) -> str:
        nonlocal counter
        counter += 1
        return f"{prefix}_{counter}"

    current_card: dict[str, Any] | None = None

    def _append_target(comp: dict[str, Any], *, allow_inside_card: bool = True) -> None:
        components.append(comp)
        if allow_inside_card and current_card is not None:
            current_card["children"].append(comp["id"])
        else:
            root_children.append(comp["id"])

    def _start_section_card(title: str, tone: str = "default") -> None:
        nonlocal current_card
        cid = _next_id("section")
        card = {
            "id": cid,
            "component": "Card",
            "title": title,
            "tone": tone,
            "children": [],
            "collapsible": False,
            "defaultOpen": True,
        }
        components.append(card)
        root_children.append(cid)
        current_card = card

    tables_count = 0
    kv_groups_count = 0

    for blk in blocks:
        kind = blk.get("kind")

        if kind == "compartment_banner":
            _start_section_card(blk["label"], tone=blk.get("tone", "info"))
            continue

        if kind == "heading":
            level = int(blk.get("level", 3))
            if level <= 3:
                _start_section_card(blk["text"], tone="default")
            else:
                _append_target(
                    {
                        "id": _next_id("subh"),
                        "component": "Text",
                        "text": blk["text"],
                        "variant": "subheading",
                    }
                )
            continue

        if kind == "divider":
            current_card = None
            _append_target({"id": _next_id("div"), "component": "Divider"}, allow_inside_card=False)
            continue

        if kind == "table":
            tables_count += 1
            t_key = f"t{tables_count}"
            data_model["tables"][t_key] = {"rows": blk.get("rows", [])}
            _append_target(
                {
                    "id": _next_id("tbl"),
                    "component": "DataTable",
                    "caption": blk.get("caption") or f"Structured Table ({len(blk.get('rows', []))} rows)",
                    "columns": blk.get("columns", []),
                    "rowsPath": f"/tables/{t_key}/rows",
                    "expandable": True,
                }
            )
            continue

        if kind == "kv_group":
            kv_groups_count += 1
            kv_key = f"kv{kv_groups_count}"
            data_model["kv_groups"][kv_key] = blk.get("items", [])
            _append_target(
                {
                    "id": _next_id("kv"),
                    "component": "KeyValueGroup",
                    "itemsPath": f"/kv_groups/{kv_key}",
                }
            )
            continue

        if kind == "list":
            l_idx = len(data_model["lists"]) + 1
            l_key = f"l{l_idx}"
            data_model["lists"][l_key] = blk.get("items", [])
            _append_target(
                {
                    "id": _next_id("list"),
                    "component": "List",
                    "ordered": bool(blk.get("ordered", False)),
                    "itemsPath": f"/lists/{l_key}",
                }
            )
            continue

        if kind == "code":
            c_idx = len(data_model["codes"]) + 1
            c_key = f"c{c_idx}"
            data_model["codes"][c_key] = blk.get("code", "")
            _append_target(
                {
                    "id": _next_id("code"),
                    "component": "CodeSurface",
                    "label": blk.get("label", "Code Snippet"),
                    "codePath": f"/codes/{c_key}",
                    "wrap": True,
                }
            )
            continue

        if kind == "callout":
            _append_target(
                {
                    "id": _next_id("callout"),
                    "component": "Callout",
                    "tone": blk.get("tone", "info"),
                    "title": blk.get("title", ""),
                    "text": blk.get("text", ""),
                }
            )
            continue

        _append_target(
            {
                "id": _next_id("txt"),
                "component": "Text",
                "text": blk.get("text", ""),
                "variant": blk.get("variant", "body"),
            }
        )

    # Prune completely empty section cards if a heading had no body beneath it
    final_components: list[dict[str, Any]] = [
        {"id": "root", "component": "Column", "gap": "md", "children": root_children}
    ]
    for comp in components:
        if comp["component"] == "Card" and not comp.get("children"):
            # Convert empty card into a standalone heading Text node so nothing vanishes
            final_components.append(
                {
                    "id": comp["id"],
                    "component": "Text",
                    "text": comp.get("title", ""),
                    "variant": "heading",
                }
            )
        else:
            final_components.append(comp)

    messages = [
        {
            "version": A2UI_VERSION,
            "createSurface": {"surfaceId": surface_id, "catalogId": CATALOG_ID},
        },
        {
            "version": A2UI_VERSION,
            "updateComponents": {"surfaceId": surface_id, "components": final_components},
        },
        {
            "version": A2UI_VERSION,
            "updateDataModel": {"surfaceId": surface_id, "path": "/", "value": data_model},
        },
    ]

    has_table = tables_count > 0
    return {
        "version": A2UI_VERSION,
        "surface_id": surface_id,
        "catalog_id": CATALOG_ID,
        "has_table": has_table,
        "tables_count": tables_count,
        "kv_groups_count": kv_groups_count,
        "char_length": raw_char_length,
        "recommend_spacious": bool(has_table or raw_char_length > 850 or kv_groups_count >= 2),
        "messages": messages,
    }


def _strip_internal_provenance_prefixes(text: str) -> str:
    cleaned_lines: list[str] = []
    for ln in str(text or "").replace("\r\n", "\n").split("\n"):
        s = ln.strip()
        m_prov = _PROVENANCE_LINE_RE.match(s)
        if m_prov:
            rest = m_prov.group(5).strip()
            if rest:
                cleaned_lines.append(rest)
            continue
        m_src = _SOURCE_PREFIX_ONLY_RE.match(s)
        if m_src:
            rest = m_src.group(1).strip()
            if rest:
                cleaned_lines.append(rest)
            continue
        cleaned_lines.append(ln)
    return "\n".join(cleaned_lines)


def _extract_provenance_from_canonical(blocks: list[str] | None) -> dict[str, str] | None:
    for item in blocks or []:
        first_line = str(item or "").splitlines()[0].strip() if item else ""
        m = _PROVENANCE_LINE_RE.match(first_line)
        if m:
            return {
                "domain": m.group(1).strip(),
                "deltaId": m.group(2).strip(),
                "effectiveFrom": m.group(3).strip(),
                "steward": m.group(4).strip(),
            }
    return None


def compile_response_a2ui_surface(
    *,
    surface_id: str,
    mode_label: str,
    answer: str,
    abstained: bool = False,
    compartment_a_canonical: list[str] | None = None,
) -> dict[str, Any]:
    """Compile a baseline search/benchmark response into a declarative A2UI v0.9 surface."""
    extra_top: list[dict[str, Any]] = []
    prov = _extract_provenance_from_canonical(compartment_a_canonical)
    if mode_label == "okf_gov":
        if abstained:
            extra_top.append(
                {
                    "id": "gov_status_callout",
                    "component": "Callout",
                    "tone": "warn",
                    "title": "Fail-Closed Negative Rejection Triggered",
                    "text": "No cryptographically verified canonical evidence satisfied the query at the active timestamp.",
                }
            )
        elif prov is not None:
            extra_top.append(
                {
                    "id": "gov_provenance",
                    "component": "ProvenanceBanner",
                    "domain": prov["domain"],
                    "deltaId": prov["deltaId"],
                    "effectiveFrom": prov["effectiveFrom"],
                    "steward": prov["steward"],
                    "abstained": False,
                }
            )

    clean_text = _strip_internal_provenance_prefixes(answer)
    blocks = parse_markdown_blocks(clean_text)
    return compile_blocks_to_a2ui(
        surface_id=surface_id,
        blocks=blocks,
        raw_char_length=len(str(answer or "")),
        extra_top_components=extra_top,
    )


def compile_kb_document_a2ui_surface(
    *,
    surface_id: str,
    title: str,
    path: str,
    frontmatter: dict[str, Any],
    body_markdown: str,
    latest_delta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile a KB ConceptNode (metadata + Markdown body) into a declarative A2UI v0.9 surface."""
    meta_items: list[dict[str, str]] = [
        {"key": "Concept Path", "value": f"`{path}`"},
        {"key": "Title", "value": str(title or frontmatter.get("title") or path)},
    ]
    for label, key in (
        ("Type", "type"),
        ("Status", "status"),
        ("Verified Timestamp", "verified"),
        ("Stale After", "stale_after"),
        ("Source Format", "x_source_format"),
        ("Source Filename", "x_source_filename"),
    ):
        val = frontmatter.get(key)
        if val is not None and val != "":
            meta_items.append({"key": label, "value": f"`{val}`" if " " not in str(val) else str(val)})

    if isinstance(latest_delta, dict) and latest_delta.get("delta_id"):
        meta_items.append(
            {
                "key": "Latest Ledger Delta",
                "value": f"`{latest_delta.get('delta_id')}` ({latest_delta.get('governance_tier', '')} · {latest_delta.get('signing_key_id', '')})",
            }
        )

    blocks = [{"kind": "kv_group", "items": meta_items}] + parse_markdown_blocks(body_markdown)
    return compile_blocks_to_a2ui(
        surface_id=surface_id,
        blocks=blocks,
        raw_char_length=len(str(body_markdown or "")),
    )


def validate_a2ui_messages(
    messages: list[dict[str, Any]],
    catalog: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Validate an A2UI v0.9 message sequence against the trusted OKF-Gov catalog."""
    cat = catalog or load_a2ui_catalog()
    allowed = set((cat.get("components") or {}).keys())
    errors: list[str] = []

    if not isinstance(messages, list) or not messages:
        return False, ["messages must be a non-empty list"]

    has_create = False
    has_components = False
    seen_surface_ids: set[str] = set()

    for idx, msg in enumerate(messages):
        if not isinstance(msg, dict):
            errors.append(f"message[{idx}] is not a dict")
            continue
        if msg.get("version") != A2UI_VERSION:
            errors.append(f"message[{idx}] invalid version={msg.get('version')!r}")

        actions = [k for k in ("createSurface", "updateComponents", "updateDataModel", "deleteSurface") if k in msg]
        if len(actions) != 1:
            errors.append(f"message[{idx}] must contain exactly 1 primary action, got {actions}")
            continue

        if "createSurface" in msg:
            has_create = True
            cs = msg["createSurface"]
            sid = str(cs.get("surfaceId") or "").strip()
            if not sid:
                errors.append(f"message[{idx}].createSurface missing surfaceId")
            else:
                seen_surface_ids.add(sid)
            if not cs.get("catalogId"):
                errors.append(f"message[{idx}].createSurface missing catalogId")

        elif "updateComponents" in msg:
            has_components = True
            uc = msg["updateComponents"]
            sid = str(uc.get("surfaceId") or "").strip()
            if not sid:
                errors.append(f"message[{idx}].updateComponents missing surfaceId")
            comps = uc.get("components")
            if not isinstance(comps, list) or not comps:
                errors.append(f"message[{idx}].updateComponents requires non-empty components list")
                continue
            by_id: dict[str, dict[str, Any]] = {}
            for c_idx, comp in enumerate(comps):
                if not isinstance(comp, dict):
                    errors.append(f"component[{c_idx}] is not a dict")
                    continue
                cid = comp.get("id")
                ctype = comp.get("component")
                if not cid:
                    errors.append(f"component[{c_idx}] missing id")
                    continue
                if ctype not in allowed:
                    errors.append(f"component {cid!r} uses disallowed type {ctype!r}")
                by_id[str(cid)] = comp
            if "root" not in by_id:
                errors.append(f"message[{idx}].updateComponents missing 'root' component")
            for cid, comp in by_id.items():
                for child_id in comp.get("children") or []:
                    if child_id not in by_id:
                        errors.append(f"component {cid!r} references missing child {child_id!r}")
                for tab in comp.get("tabs") or []:
                    if isinstance(tab, dict) and tab.get("childId") not in by_id:
                        errors.append(f"Tabs {cid!r} references missing childId {tab.get('childId')!r}")

        elif "updateDataModel" in msg:
            ud = msg["updateDataModel"]
            path = str(ud.get("path") or "")
            if not path.startswith("/"):
                errors.append(f"message[{idx}].updateDataModel path must start with '/' (got {path!r})")

    if not has_create:
        errors.append("missing createSurface message")
    if not has_components:
        errors.append("missing updateComponents message")

    return len(errors) == 0, errors
