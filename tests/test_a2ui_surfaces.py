"""Tests for Google A2UI (v0.9) deterministic compiler, catalog validation, API surfaces, and UI invariants."""

from __future__ import annotations

import collections
import json
import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from okf_gov.api.app import create_app
from okf_gov.core.a2ui import (
    CATALOG_ID,
    compile_kb_document_a2ui_surface,
    compile_response_a2ui_surface,
    parse_markdown_blocks,
    validate_a2ui_messages,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_parse_squashed_and_multiline_tables_plus_nested_key_values() -> None:
    """Verify A2UI compiler cleanly extracts squashed pipe tables and nested bold+italic contract clauses."""
    squashed_contract = (
        "### Official Contract Parameters\n\n"
        "* **Annuity Fee (*Tarifa de Anuidade* — Section 3.1):** Every `12 meses`.\n"
        "* **Service-Specific Tariffs (Section 3.2) *(see tariff schedule)*:** Charged per usage.\n\n"
        "Prazos e valores numéricos\n"
        "| Parâmetro | Valor oficial | Cláusula | |---|---|---| "
        "| Devolução proporcional da anuidade, após cancelamento | até **60 dias** da solicitação | 3.1 | | "
        "Periodicidade da Tarifa de Anuidade | a cada **12 meses**, no início do período ou parcelada | 3.1 |"
    )

    blocks = parse_markdown_blocks(squashed_contract)
    kv_blocks = [b for b in blocks if b["kind"] == "kv_group"]
    tbl_blocks = [b for b in blocks if b["kind"] == "table"]
    assert len(kv_blocks) == 1
    assert len(kv_blocks[0]["items"]) == 2
    assert "*Tarifa de Anuidade*" in kv_blocks[0]["items"][0]["key"]
    assert len(tbl_blocks) == 1
    assert tbl_blocks[0]["columns"] == ["Parâmetro", "Valor oficial", "Cláusula"]
    assert len(tbl_blocks[0]["rows"]) == 2
    assert tbl_blocks[0]["rows"][0][2] == "3.1"

    surface = compile_response_a2ui_surface(
        surface_id="test-contract-surface",
        mode_label="okf_gov",
        answer=squashed_contract,
        abstained=False,
        compartment_a_canonical=["[tenant.example.org | delta-2026-12-03-0001 | 2026-12-03T10:00:00Z | steward@tenant.example.org]\nBody"],
    )
    assert surface["version"] == "v0.9"
    assert surface["catalog_id"] == CATALOG_ID
    assert surface["has_table"] is True
    assert surface["tables_count"] == 1
    assert surface["recommend_spacious"] is True

    ok, errs = validate_a2ui_messages(surface["messages"])
    assert ok is True, errs
    uc = next(m["updateComponents"] for m in surface["messages"] if "updateComponents" in m)
    comp_types = {c["component"] for c in uc["components"]}
    assert "DataTable" in comp_types
    assert "KeyValueGroup" in comp_types
    assert "ProvenanceBanner" in comp_types

    # Also test standard multi-line pipe table
    multiline_md = (
        "| Metric | Value | Note |\n"
        "| :--- | ---: | :--- |\n"
        "| Liquidity Ratio | `1.35` | Verified |\n"
        "| Cap | USD 2,000,000 | Active |\n"
    )
    ml_blocks = parse_markdown_blocks(multiline_md)
    assert len(ml_blocks) == 1 and ml_blocks[0]["kind"] == "table"
    assert len(ml_blocks[0]["rows"]) == 2


def test_fastapi_endpoints_emit_valid_a2ui_without_altering_preprint_metrics(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify A2UI catalog + surfaces across live-query, validate-create, ledger, concepts, Single-KB bench, and walkthrough."""
    caplog.set_level(logging.WARNING)
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    cat_resp = client.get("/api/a2ui/catalog")
    assert cat_resp.status_code == 200
    cat = cat_resp.json()
    assert cat["version"] == "v0.9"
    assert "DataTable" in cat["components"]
    assert "KeyValueGroup" in cat["components"]

    # 1. /api/evaluate/live-query emits valid A2UI v0.9 + unchanged scores
    ev_resp = client.post(
        "/api/evaluate/live-query",
        json={
            "query": "What is the minimum liquidity ratio for the Platinum Corporate Credit Line?",
            "tau": "2026-11-16T12:00:00Z",
            "category": "canonical_direct_multihop",
            "expected_facts": ["1.35"],
            "prefer_live": False,
        },
    )
    assert ev_resp.status_code == 200
    ev = ev_resp.json()["evaluation"]
    for m_key in ("vanilla_rag", "standard_okf_v02", "okf_gov"):
        a2ui_env = ev["results"][m_key]["a2ui"]
        ok, errs = validate_a2ui_messages(a2ui_env["messages"], catalog=cat)
        assert ok is True, f"{m_key}: {errs}"
    assert ev["results"]["okf_gov"]["scores"]["exact_match"] == 1.0
    assert ev["results"]["okf_gov"]["scores"]["claim_f1"] == 1.0

    # 2. /api/kb/concepts?path=... returns valid A2UI document surface
    concepts = client.get("/api/kb/concepts").json()["concepts"]
    c_detail = client.get("/api/kb/concepts", params={"path": concepts[0]["path"]}).json()
    ok_c, errs_c = validate_a2ui_messages(c_detail["a2ui"]["messages"], catalog=cat)
    assert ok_c is True, errs_c

    # 3. /api/kb/validate-create + /api/kb/benchmark-candidate emit valid A2UI
    val_resp = client.post(
        "/api/kb/validate-create",
        json={
            "concept_path": "policies/a2ui_fee_schedule.md",
            "title": "Commercial Card Schedule",
            "concept_type": "Enterprise Product Policy",
            "rationale": "Validate A2UI table surface generation",
            "author": "QA Reviewer",
            "raw_collateral": (
                "| Item | Limit | Clause |\n"
                "| --- | --- | --- |\n"
                "| Grace Period | 15 days | 4.1 |\n"
            ),
            "prefer_live": False,
        },
    )
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    ok_v, errs_v = validate_a2ui_messages(val_data["a2ui"]["messages"], catalog=cat)
    assert ok_v is True, errs_v

    # 3b. /api/ledger pending_proposals include valid A2UI surfaces
    ledger_data = client.get("/api/ledger").json()
    assert len(ledger_data["pending_proposals"]) >= 1
    pending_prop = ledger_data["pending_proposals"][0]
    ok_p, errs_p = validate_a2ui_messages(pending_prop["a2ui"]["messages"], catalog=cat)
    assert ok_p is True, errs_p

    bench = client.post(
        "/api/kb/benchmark-candidate",
        json={"proposal_id": val_data["proposal_id"], "prefer_live": False},
    ).json()
    gov_probe = bench["slot_a"]["probes"][0]["results"]["okf_gov"]
    ok_b, errs_b = validate_a2ui_messages(gov_probe["a2ui"]["messages"], catalog=cat)
    assert ok_b is True, errs_b

    # 4. /api/benchmarks/walkthrough Step 4 includes valid A2UI
    wt = client.get("/api/benchmarks/walkthrough").json()
    wt_gov = wt["scenarios"][0]["step4_responses"]["okf_gov"]
    ok_w, errs_w = validate_a2ui_messages(wt_gov["a2ui"]["messages"], catalog=cat)
    assert ok_w is True, errs_w

    assert not any(
        "Skipping missing token usage metadata" in rec.getMessage()
        for rec in caplog.records
    )


def test_ui_a2ui_renderer_and_dom_invariants() -> None:
    """Verify ui/a2ui_renderer.js is wired cleanly, zero duplicate inline formatters exist, and DOM IDs match."""
    html = (REPO_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    app_js = (REPO_ROOT / "ui" / "app.js").read_text(encoding="utf-8")
    a2ui_js = (REPO_ROOT / "ui" / "a2ui_renderer.js").read_text(encoding="utf-8")

    assert "/ui/a2ui_renderer.js" in html
    assert html.index("/ui/a2ui_renderer.js") < html.index("/ui/app.js")

    # Ensure the old duplicate appendInlineFormatted bug never returns
    decl_count = len(re.findall(r"\bfunction\s+appendInlineFormatted\s*\(", app_js))
    decl_count += len(re.findall(r"\bfunction\s+appendInlineFormatted\s*\(", a2ui_js))
    assert decl_count == 1
    assert re.search(r"\bfunction\s+appendInlineFormatted\s*\(", app_js) is None

    # Enforce DOM ID parity & zero duplicate IDs
    all_ids = re.findall(r'id="([^"]+)"', html)
    dups = [k for k, v in collections.Counter(all_ids).items() if v > 1]
    assert not dups, f"Duplicate DOM IDs: {dups}"
    used_ids = set(re.findall(r"getElementById\('([^']+)'\)", app_js + "\n" + a2ui_js))
    missing = sorted(used_ids - set(all_ids))
    assert not missing, f"Missing DOM IDs: {missing}"

    # Verify compile_kb_document_a2ui_surface standalone helper
    kb_a2ui = compile_kb_document_a2ui_surface(
        surface_id="doc-check",
        title="Policy Check",
        path="policies/check.md",
        frontmatter={"type": "Policy", "status": "active"},
        body_markdown="* **Threshold:** `1.50`",
    )
    ok_kb, errs_kb = validate_a2ui_messages(kb_a2ui["messages"])
    assert ok_kb is True, errs_kb


def _find_same_scope_duplicate_bindings(js_text: str) -> list[str]:
    """Detect duplicate const/let declarations in the same lexical brace scope."""
    # Strip comments and string literals while keeping newlines and braces intact
    cleaned_chars: list[str] = []
    i = 0
    n = len(js_text)
    while i < n:
        ch = js_text[i]
        nxt = js_text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            while i < n and js_text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (js_text[i] == "*" and js_text[i + 1] == "/"):
                if js_text[i] == "\n":
                    cleaned_chars.append("\n")
                i += 1
            i += 2
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            cleaned_chars.append(" ")
            i += 1
            while i < n:
                c = js_text[i]
                if c == "\\":
                    i += 2
                    continue
                if c == "\n":
                    cleaned_chars.append("\n")
                if c == quote:
                    i += 1
                    break
                i += 1
            continue
        cleaned_chars.append(ch)
        i += 1

    stripped = "".join(cleaned_chars)
    scope_stack: list[set[str]] = [set()]
    duplicates: list[str] = []
    decl_re = re.compile(r"^\s*(?:const|let)\s+([A-Za-z_$][A-Za-z0-9_$]*)\b")
    for lineno, line in enumerate(stripped.splitlines(), start=1):
        m = decl_re.match(line)
        if m:
            ident = m.group(1)
            if ident in scope_stack[-1]:
                duplicates.append(f"line {lineno}: {ident}")
            else:
                scope_stack[-1].add(ident)
        for ch in line:
            if ch == "{":
                scope_stack.append(set())
            elif ch == "}" and len(scope_stack) > 1:
                scope_stack.pop()
    return duplicates


def test_ui_javascript_syntax_and_bootstrap_execution(tmp_path: Path) -> None:
    """Verify UI JS files have zero duplicate lexical bindings, parse cleanly, and run bootstrap() without errors."""
    html_text = (REPO_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    a2ui_path = REPO_ROOT / "ui" / "a2ui_renderer.js"
    app_path = REPO_ROOT / "ui" / "app.js"
    a2ui_js = a2ui_path.read_text(encoding="utf-8")
    app_js = app_path.read_text(encoding="utf-8")

    # 1. Pure-Python same-scope const/let duplicate check
    for js_path, js_body in ((a2ui_path, a2ui_js), (app_path, app_js)):
        dups = _find_same_scope_duplicate_bindings(js_body)
        assert not dups, f"Duplicate lexical declarations in {js_path.name}: {dups}"

    # 2. Strict JS parser check via node (if available) and/or macOS JavaScriptCore
    node_bin = shutil.which("node")
    if node_bin:
        for js_path in (a2ui_path, app_path):
            chk = subprocess.run([node_bin, "--check", str(js_path)], capture_output=True, text=True)
            assert chk.returncode == 0, f"node --check failed for {js_path.name}: {chk.stderr}"

    osascript_bin = Path("/usr/bin/osascript")
    if osascript_bin.exists():
        parse_cmd = (
            'const a2 = $.NSString.alloc.initWithContentsOfFileEncodingError('
            f'{json.dumps(str(a2ui_path))}, $.NSUTF8StringEncoding, null).js;'
            'const ap = $.NSString.alloc.initWithContentsOfFileEncodingError('
            f'{json.dumps(str(app_path))}, $.NSUTF8StringEncoding, null).js;'
            'new Function("\\"use strict\\";\\n" + a2);'
            'new Function("\\"use strict\\";\\n" + ap);'
            '"PARSE_OK";'
        )
        p_res = subprocess.run(
            [str(osascript_bin), "-l", "JavaScript", "-e", parse_cmd],
            capture_output=True,
            text=True,
        )
        assert p_res.returncode == 0, f"JSC parse failed: {p_res.stderr}"
        assert "PARSE_OK" in p_res.stdout

        # 3. Execute bootstrap() + buildDocumentPreviewWidget(with & without a2ui) in a mock-DOM JXA harness
        app = create_app(artifacts_dir=tmp_path / "artifacts")
        client = TestClient(app)
        concepts = client.get("/api/kb/concepts").json()
        concept_detail = client.get("/api/kb/concepts", params={"path": concepts["concepts"][0]["path"]}).json()
        mock_routes = {
            "/api/health": client.get("/api/health").json(),
            "/api/evaluate/presets": client.get("/api/evaluate/presets").json(),
            "/api/kb/presets": client.get("/api/kb/presets").json(),
            "/api/ledger": client.get("/api/ledger").json(),
            "/api/kb/concepts": concepts,
            "/api/evaluate/session": client.get("/api/evaluate/session").json(),
            "/api/benchmarks": client.get("/api/benchmarks").json(),
            "/api/benchmarks/profiles": client.get("/api/benchmarks/profiles").json(),
            "/api/benchmarks/walkthrough": client.get("/api/benchmarks/walkthrough").json(),
            "__concept_detail__": concept_detail,
        }
        all_ids = sorted(set(re.findall(r'id="([^"]+)"', html_text)))
        harness = f"""
ObjC.import('Foundation');
const ALL_IDS = {json.dumps(all_ids)};
const MOCK_DATA = {json.dumps(mock_routes)};
const ERRORS = [];

function makeNode(tag) {{
  const listeners = {{}};
  const classSet = new Set();
  const node = {{
    tagName: String(tag || 'div').toUpperCase(),
    id: '', type: '', name: '', value: '', checked: false, disabled: false,
    hidden: false, open: false, textContent: '', innerHTML: '', placeholder: '',
    title: '', href: '', download: '', dataset: {{}}, style: {{}}, files: [],
    options: [], selectedIndex: 0, childNodes: [], children: [],
    classList: {{
      add: (...c) => c.forEach((x) => x && classSet.add(x)),
      remove: (...c) => c.forEach((x) => classSet.delete(x)),
      toggle: (x, force) => {{
        const add = force === undefined ? !classSet.has(x) : Boolean(force);
        if (add) classSet.add(x); else classSet.delete(x);
        return add;
      }},
      contains: (x) => classSet.has(x),
    }},
    append: (...items) => {{
      for (const it of items) {{
        if (it && it.__isFragment) {{
          node.childNodes.push(...it.childNodes);
        }} else if (it !== null && it !== undefined) {{
          const child = typeof it === 'string' ? {{ nodeType: 3, textContent: it }} : it;
          node.childNodes.push(child);
          if (child.tagName === 'OPTION') node.options.push(child);
        }}
      }}
    }},
    appendChild: (it) => {{ node.append(it); return it; }},
    replaceChildren: (...items) => {{ node.childNodes = []; node.options = []; node.append(...items); }},
    addEventListener: (ev, fn) => {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    querySelectorAll: () => [],
    querySelector: () => makeNode('div'),
    closest: () => null,
    scrollIntoView: () => {{}},
    click: () => {{ (listeners.click || []).forEach((fn) => fn({{ preventDefault: () => {{}}, target: node }})); }},
    setAttribute: (k, v) => {{ node[k] = v; }},
    getAttribute: (k) => node[k] || null,
    remove: () => {{}},
  }};
  Object.defineProperty(node, 'className', {{
    get: () => Array.from(classSet).join(' '),
    set: (v) => {{ classSet.clear(); String(v || '').split(/\\s+/).filter(Boolean).forEach((x) => classSet.add(x)); }},
  }});
  return node;
}}

const ELEMENTS = {{}};
for (const id of ALL_IDS) ELEMENTS[id] = makeNode('div');

const document = {{
  body: makeNode('body'),
  createElement: (tag) => makeNode(tag),
  createTextNode: (txt) => ({{ nodeType: 3, textContent: String(txt ?? '') }}),
  createDocumentFragment: () => {{ const f = makeNode('frag'); f.__isFragment = true; return f; }},
  getElementById: (id) => ELEMENTS[id] || null,
  querySelectorAll: () => [],
  querySelector: () => makeNode('div'),
  addEventListener: () => {{}},
}};

const window = {{
  document,
  location: {{ origin: 'http://127.0.0.1:8000' }},
  localStorage: {{ getItem: () => 'guided', setItem: () => {{}} }},
  navigator: {{ clipboard: {{ writeText: () => Promise.resolve() }} }},
  URL: {{ createObjectURL: () => 'blob:mock', revokeObjectURL: () => {{}} }},
  setTimeout: () => 0,
  clearTimeout: () => {{}},
  addEventListener: () => {{}},
  confirm: () => true,
  alert: () => {{}},
}};
const localStorage = window.localStorage;
const navigator = window.navigator;
const URL = window.URL;
const AbortSignal = {{ timeout: () => ({{}}) }};
const console = {{
  log: () => {{}},
  warn: (...a) => ERRORS.push('WARN:' + a.join(' ')),
  error: (...a) => ERRORS.push('ERR:' + a.join(' ')),
}};

function fetch(url) {{
  const cleanUrl = String(url).split('?')[0];
  let payload = MOCK_DATA[cleanUrl];
  if (String(url).includes('/api/kb/concepts?path=')) payload = MOCK_DATA.__concept_detail__;
  if (!payload) payload = {{}};
  return Promise.resolve({{
    ok: true,
    status: 200,
    headers: {{ get: () => 'application/json' }},
    json: () => Promise.resolve(payload),
    text: () => Promise.resolve(JSON.stringify(payload)),
  }});
}}
window.fetch = fetch;

{a2ui_js}
{app_js}

const previewNoA2ui = buildDocumentPreviewWidget({{
  body: null,
  rawMarkdown: '---\\ntitle: Smoke\\n---\\n\\n## Clause\\n\\n* **Limit:** 100',
  frontmatter: {{ title: 'Smoke' }},
  previousMarkdown: null,
  a2ui: null,
}});
const previewWithA2ui = buildDocumentPreviewWidget({{
  body: null,
  rawMarkdown: MOCK_DATA.__concept_detail__.markdown,
  frontmatter: {{ title: MOCK_DATA.__concept_detail__.title }},
  previousMarkdown: null,
  a2ui: MOCK_DATA.__concept_detail__.a2ui,
}});

(async function reportAfterBootstrap() {{
  for (let tick = 0; tick < 30; tick += 1) {{
    await Promise.resolve();
  }}
  const payload = JSON.stringify({{
    errors: ERRORS,
    curatedChips: ELEMENTS['curated-presets-row'].childNodes.length,
    llmOptions: ELEMENTS['search-llm-model'].childNodes.length,
    embOptions: ELEMENTS['search-embedding-model'].childNodes.length,
    summaryPills: ELEMENTS['search-settings-summary'].childNodes.length,
    previewNoA2uiChildren: previewNoA2ui.childNodes.length,
    previewWithA2uiChildren: previewWithA2ui.childNodes.length,
  }});
  $.NSFileHandle.fileHandleWithStandardOutput.writeData(
    $.NSString.stringWithString('RESULT_JSON:' + payload + '\\n').dataUsingEncoding($.NSUTF8StringEncoding)
  );
}})();
'DONE';
"""
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as jf:
            jf.write(harness)
            jf.flush()
            run_res = subprocess.run(
                [str(osascript_bin), "-l", "JavaScript", jf.name],
                capture_output=True,
                text=True,
            )
        assert run_res.returncode == 0, f"JSC bootstrap execution failed: {run_res.stderr}"
        json_line = next(
            (ln[len("RESULT_JSON:") :] for ln in run_res.stdout.splitlines() if ln.startswith("RESULT_JSON:")),
            "",
        )
        assert json_line, f"Missing RESULT_JSON in stdout: {run_res.stdout!r}"
        out = json.loads(json_line)
        assert out["errors"] == [], f"JS runtime errors/warnings: {out['errors']}"
        assert out["curatedChips"] > 1
        assert out["llmOptions"] >= 1
        assert out["embOptions"] >= 1
        assert out["summaryPills"] >= 3
        assert out["previewNoA2uiChildren"] >= 2
        assert out["previewWithA2uiChildren"] >= 1
