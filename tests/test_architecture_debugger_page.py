"""Contract, syntax, parity, and security tests for the Section 3 Architecture Debugger UI."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from fastapi.testclient import TestClient

from okf_gov.api.app import create_app


ROOT = Path(__file__).resolve().parents[1]
ARCH_HTML = ROOT / "ui" / "architecture.html"
ARCH_CSS = ROOT / "ui" / "architecture.css"
ARCH_JS = ROOT / "ui" / "architecture.js"
STANDALONE_HTML = ROOT / "docs" / "architecture_debugger.html"
INDEX_HTML = ROOT / "ui" / "index.html"
GUIDE_HTML = ROOT / "ui" / "guide.html"


def _extract_html_ids(html_text: str) -> list[str]:
    return re.findall(r'\bid="([^"]+)"', html_text)


def _find_same_scope_duplicate_bindings(js_text: str) -> list[tuple[str, int, list[int]]]:
    """Scan JS with a minimal lexer to flag duplicate lexical declarations in the same brace scope."""
    duplicates: list[tuple[str, int, list[int]]] = []
    scopes: list[dict[str, int]] = [{}]
    n = len(js_text)
    i = 0
    line = 1
    in_single = False
    in_double = False
    in_template = False
    in_line_comment = False
    in_block_comment = False
    escape = False
    pending_decl = False
    after_dot = False

    while i < n:
        ch = js_text[i]
        nxt = js_text[i + 1] if i + 1 < n else ""

        if ch == "\n":
            line += 1
            in_line_comment = False
            escape = False
            i += 1
            continue

        if in_line_comment:
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_single:
            if not escape and ch == "'":
                in_single = False
            escape = (ch == "\\") and not escape
            i += 1
            continue

        if in_double:
            if not escape and ch == '"':
                in_double = False
            escape = (ch == "\\") and not escape
            i += 1
            continue

        if in_template:
            if not escape and ch == "`":
                in_template = False
            escape = (ch == "\\") and not escape
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "'":
            in_single = True
            pending_decl = False
            after_dot = False
            i += 1
            continue
        if ch == '"':
            in_double = True
            pending_decl = False
            after_dot = False
            i += 1
            continue
        if ch == "`":
            in_template = True
            pending_decl = False
            after_dot = False
            i += 1
            continue

        if ch == "{":
            scopes.append({})
            pending_decl = False
            after_dot = False
            i += 1
            continue
        if ch == "}":
            if len(scopes) > 1:
                scopes.pop()
            pending_decl = False
            after_dot = False
            i += 1
            continue

        if ch == ".":
            after_dot = True
            i += 1
            continue

        if ch.isalpha() or ch in ("_", "$"):
            j = i + 1
            while j < n and (js_text[j].isalnum() or js_text[j] in ("_", "$")):
                j += 1
            ident = js_text[i:j]
            if not after_dot and ident in ("const", "let"):
                pending_decl = True
            elif pending_decl and ident not in ("function", "async"):
                cur = scopes[-1]
                if ident in cur:
                    duplicates.append((ident, len(scopes) - 1, [cur[ident], line]))
                else:
                    cur[ident] = line
                pending_decl = False
            after_dot = False
            i = j
            continue

        if ch in (";", "=", "(", "[", ","):
            if ch != ",":
                pending_decl = False
        if not ch.isspace():
            after_dot = False
        i += 1

    return duplicates


def test_architecture_routes_and_navigation_links(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    res_arch = client.get("/architecture")
    assert res_arch.status_code == 200
    assert "text/html" in res_arch.headers["content-type"]
    assert "architecture.js" in res_arch.text

    res_index = client.get("/")
    assert res_index.status_code == 200
    assert 'href="/architecture"' in res_index.text

    res_guide = client.get("/guide")
    assert res_guide.status_code == 200
    assert 'href="/architecture"' in res_guide.text

    assert 'href="/architecture"' in INDEX_HTML.read_text(encoding="utf-8")
    assert 'href="/architecture"' in GUIDE_HTML.read_text(encoding="utf-8")


def test_architecture_source_api_valid_slice_cap_and_security(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    ok_res = client.get(
        "/api/architecture/source",
        params={"path": "src/okf_gov/core/paths.py", "start_line": 40, "end_line": 60},
    )
    assert ok_res.status_code == 200
    payload = ok_res.json()
    assert payload["path"] == "src/okf_gov/core/paths.py"
    assert payload["start_line"] == 40
    assert payload["end_line"] == 60
    assert payload["total_lines"] >= 60
    assert len(payload["lines"]) == 21
    assert payload["lines"][0]["num"] == 40
    assert "resolve_okf_path" in payload["lines"][0]["text"]

    # Requesting a huge range must never dump unbounded files: capped at 120 lines.
    cap_res = client.get(
        "/api/architecture/source",
        params={"path": "src/okf_gov/core/paths.py", "start_line": 1, "end_line": 250},
    )
    assert cap_res.status_code == 200
    cap_payload = cap_res.json()
    assert len(cap_payload["lines"]) <= 120

    # Disallowed paths (traversal, absolute, outside src/okf_gov/*.py) must fail closed.
    for forbidden in (
        "../pyproject.toml",
        "src/okf_gov/../../pyproject.toml",
        "/etc/passwd",
        "config/llm_config.yaml",
        "README.md",
        "ui/architecture.js",
    ):
        bad_res = client.get(
            "/api/architecture/source",
            params={"path": forbidden, "start_line": 1, "end_line": 10},
        )
        assert bad_res.status_code in (400, 403, 404), f"Expected rejection for {forbidden}, got {bad_res.status_code}"


def test_architecture_dom_ids_and_js_parity() -> None:
    html = ARCH_HTML.read_text(encoding="utf-8")
    css = ARCH_CSS.read_text(encoding="utf-8")
    js = ARCH_JS.read_text(encoding="utf-8")

    assert html.strip()
    assert css.strip()
    assert js.strip()

    ids = _extract_html_ids(html)
    assert len(ids) == len(set(ids)), f"Duplicate DOM IDs found in architecture.html: {ids}"

    id_set = set(ids)
    raw_refs = set(re.findall(r"document\.getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)", js))
    helper_refs = set(re.findall(r"\bel\(\s*['\"]([^'\"]+)['\"]\s*\)", js))
    referenced = raw_refs | helper_refs
    missing = sorted(referenced - id_set)
    assert not missing, f"architecture.js references missing HTML IDs: {missing}"


def test_architecture_section3_coverage_bilingual_and_symbols() -> None:
    html = ARCH_HTML.read_text(encoding="utf-8")
    js = ARCH_JS.read_text(encoding="utf-8")
    combined = html + "\n" + js

    for marker in ("3.1", "3.1.1", "3.1.2", "3.1.3", "3.1.4", "3.2", "3.3", "3.4"):
        assert marker in combined, f"Missing Section 3 marker: {marker}"

    for scenario_key in ("build", "retrieval", "pit", "ingestion"):
        assert scenario_key in combined, f"Missing scenario key: {scenario_key}"

    # Bilingual EN + PT-BR support
    assert 'data-lang="en"' in html
    assert "pt:" in js
    assert "en:" in js

    for symbol in (
        "ConceptFrontmatter",
        "compute_trust_tier",
        "compute_delta_hash",
        "verify_delta_with_manifest",
        "ThreeStageDeterministicRetriever",
        "ManagedPromptGuard",
        "GovernanceGateway",
        "execute_attester_contract",
        "classify_structural_vs_substantive_change",
        "EphemeralTemporalIndex",
    ):
        assert symbol in js, f"Missing core Python symbol reference: {symbol}"

    # Collapsible document inspector + mouse-over hover inspection + 4-part flow storyboard markers
    for dom_id in (
        "doc-inspector-details",
        "doc-tabs",
        "doc-preview",
        "doc-copy-btn",
        "dbg-hover-popover",
        "step-flow-grid",
        "flow-trigger-val",
        "flow-sources-val",
        "flow-engine-val",
        "flow-handoff-val",
        "flow-open-prompt-btn",
        "method-anatomy-details",
        "method-sig-pill",
        "ma-what",
        "ma-why",
        "ma-pass",
        "ma-fail",
        "mm-glossary-btn",
        "glossary-drawer",
        "glossary-overview",
        "glossary-grid",
        "plain-guide-details",
        "pg-story",
        "pg-spec-list",
        "pg-bridge",
        "pg-glossary",
        "sandbox-corpus-bar",
        "sandbox-focus-select",
        "open-upload-tab-btn",
        "sandbox-reset-demo-btn",
        "view-tab-mindmap",
        "view-tab-upload",
        "view-tab-chunks",
        "view-tab-bundle",
        "panel-upload",
        "panel-chunks",
        "panel-bundle",
        "upload-dropzone",
        "upload-file-input",
        "upload-build-btn",
        "chunks-file-select",
        "chunks-okf-preview",
        "chunks-rag-list",
        "bundle-tree-list",
        "bundle-file-preview",
        "sim-query-input",
        "sim-run-btn",
        "sim-results-grid",
    ):
        assert f'id="{dom_id}"' in html, f"Missing inspector/hover/storyboard DOM element: {dom_id}"
    # Document inspector and Plain-Language Guide both start collapsed (hidden) by default
    assert '<details id="doc-inspector-details" class="insp-card doc-inspector-card">' in html
    assert '<details id="plain-guide-details" class="insp-card plain-guide-card">' in html

    for feature_marker in (
        "SAMPLE_DOCS",
        "buildStepVarMap",
        "code-var-token",
        "showVarPopover",
        "showNodePopover",
        "renderFlowStoryboard",
        "search_api_trigger",
        "search_system_prompt",
        "stage3_reranker_prompt",
        "conflict_validation_sources",
        "pdf_structure_chunking",
        "adk_ingestion_prompts",
        "renderMethodAnatomy",
        "_normalize_whitespace_preserve_words",
        "_strip_link_targets_for_prose_check",
        "GLOSSARY_TERMS",
        "renderPlainGuide",
        "renderGlossaryDrawer",
        "Common Expression Language",
        "hydrateDebuggerStepsForCustomFocus",
        "handleBuildBundle",
        "renderChunksPanel",
        "renderBundleTreePanel",
        "handleRunThreeWaySearch",
        "clientComputeVanillaChunks",
    ):
        assert feature_marker in js, f"Missing inspection/storyboard JS helper or artifact: {feature_marker}"


def test_architecture_js_syntax_and_no_duplicate_lexical_bindings() -> None:
    js = ARCH_JS.read_text(encoding="utf-8")
    dups = _find_same_scope_duplicate_bindings(js)
    assert not dups, f"Same-scope duplicate const/let bindings in architecture.js: {dups}"

    node_bin = shutil.which("node")
    if node_bin:
        proc = subprocess.run([node_bin, "--check", str(ARCH_JS)], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed: {proc.stderr}"

    if sys.platform == "darwin" and os.path.exists("/usr/bin/osascript"):
        wrapped = (
            "try { new Function(ObjC.unwrap($.NSString.stringWithContentsOfFileEncodingError("
            f"'{ARCH_JS}', $.NSUTF8StringEncoding, null))); 'OK'; }} "
            "catch (e) { e.toString(); }"
        )
        proc = subprocess.run(
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", wrapped],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"osascript JSC invocation failed: {proc.stderr}"
        assert proc.stdout.strip() == "OK", f"JSC syntax check failed: {proc.stdout}"


def test_standalone_architecture_artifact_is_self_contained() -> None:
    assert STANDALONE_HTML.exists(), "docs/architecture_debugger.html must exist; run scripts/build_standalone_architecture.py"
    standalone = STANDALONE_HTML.read_text(encoding="utf-8")

    assert 'data-standalone="true"' in standalone
    assert "<style>" in standalone
    assert "<script>" in standalone
    assert '/ui/architecture.css' not in standalone
    assert '/ui/architecture.js' not in standalone
    assert 'id="doc-inspector-details"' in standalone
    assert 'id="dbg-hover-popover"' in standalone
    assert 'id="step-flow-grid"' in standalone
    assert 'id="method-anatomy-details"' in standalone
    assert 'id="plain-guide-details"' in standalone
    assert 'id="glossary-drawer"' in standalone
    assert "SAMPLE_DOCS" in standalone
    assert "GLOSSARY_TERMS" in standalone
    assert "_normalize_whitespace_preserve_words" in standalone
    assert "search_system_prompt" in standalone
    assert "pdf_structure_chunking" in standalone
    assert 'id="panel-upload"' in standalone
    assert 'id="panel-chunks"' in standalone
    assert 'id="panel-bundle"' in standalone
    assert "hydrateDebuggerStepsForCustomFocus" in standalone

    ids = _extract_html_ids(standalone)
    assert len(ids) == len(set(ids)), "Duplicate DOM IDs found in standalone HTML"


def _make_minimal_pdf_bytes(text_line: str) -> bytes:
    """Create a tiny valid single-page PDF containing extractable ASCII text (zero external deps)."""
    safe_txt = text_line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 40 720 Td ({safe_txt}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def test_architecture_sandbox_multifile_upload_bundle_and_chunking(tmp_path: Path) -> None:
    import json as _json

    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    md_bytes = (
        "---\n"
        "type: policy\n"
        "title: Treasury Liquidity Guide\n"
        "status: stable\n"
        "---\n\n"
        "# Treasury Liquidity Guide\n\n"
        "* **Minimum Liquidity Ratio:** 1.45\n"
        "All treasury desks must preserve a minimum liquidity ratio of 1.45 across operating currencies. "
        "Review exceptions quarterly with the Risk Governance board and document approvals explicitly. "
        "Link cross-team exposures to the underwriting schedule before closing monthly books. "
        "Additional reserve buffers apply during peak settlement windows across global clearing hubs.\n"
    ).encode("utf-8")
    txt_bytes = (
        "Vendor SLA Standard\n\n"
        "Response Time: 15 minutes\n"
        "Uptime Target: 99.95%\n"
        "Critical incidents require immediate escalation to the on-call reliability engineer.\n"
    ).encode("utf-8")
    pdf_bytes = _make_minimal_pdf_bytes("Risk Audit Control: Maximum Exposure Limit 5000000 USD.")

    build_res = client.post(
        "/api/architecture/sandbox/build",
        files=[
            ("files", ("liquidity_guide.md", md_bytes, "text/markdown")),
            ("files", ("vendor_sla.txt", txt_bytes, "text/plain")),
            ("files", ("risk_control.pdf", pdf_bytes, "application/pdf")),
        ],
        data={
            "file_domains": _json.dumps({
                "liquidity_guide.md": "policies",
                "vendor_sla.txt": "operations",
                "risk_control.pdf": "risk",
            }),
            "focus_index": "0",
        },
    )
    assert build_res.status_code == 200, build_res.text
    payload = build_res.json()
    assert payload["verified"] is True
    assert payload["concept_count"] == 3
    assert set(payload["directories"]) == {"policies", "operations", "risk"}
    assert payload["focus_path"] == "policies/liquidity_guide.md"

    tree_paths = {item["path"] for item in payload["bundle_tree"]}
    for required in (
        "index.md",
        "policies/index.md",
        "operations/index.md",
        "risk/index.md",
        "policies/liquidity_guide.md",
        "operations/vendor_sla.md",
        "risk/risk_control.md",
        "log.md",
        ".well-known/okf-manifest.json",
        ".okf/ledger.jsonl",
    ):
        assert required in tree_paths, f"Missing expected bundle artifact: {required}"
    assert any(p.startswith(".okf/history/") and p.endswith(".md") for p in tree_paths)

    focus_trace = payload["extraction_traces"]["policies/liquidity_guide.md"]
    assert focus_trace["cel_params"].get("min_liquidity_ratio") == 1.45
    assert len(focus_trace["vanilla_chunks"]) >= 1

    # Path-confined sandbox file read works for valid paths and blocks traversal
    sid = payload["session_id"]
    ok_file = client.get(f"/api/architecture/sandbox/{sid}/file", params={"path": "index.md"})
    assert ok_file.status_code == 200
    ok_content = ok_file.json()["content"]
    assert "okf_version: '0.3'" in ok_content or 'okf_version: "0.3"' in ok_content

    bad_file = client.get(f"/api/architecture/sandbox/{sid}/file", params={"path": "../../pyproject.toml"})
    assert bad_file.status_code in (400, 403)


def test_architecture_sandbox_three_baseline_search_comparison(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    md_bytes = (
        "---\n"
        "type: policy\n"
        "title: Capital Reserve Standard\n"
        "status: stable\n"
        "---\n\n"
        "# Capital Reserve Standard\n\n"
        "* **Minimum Reserve Ratio:** 2.15\n"
        "All regional units MUST maintain a minimum reserve ratio of 2.15 under normal liquidity.\n"
    ).encode("utf-8")

    build_res = client.post(
        "/api/architecture/sandbox/build",
        files=[("files", ("capital_reserve.md", md_bytes, "text/markdown"))],
        data={"file_domains": '{"capital_reserve.md": "policies"}', "focus_index": "0"},
    )
    assert build_res.status_code == 200, build_res.text
    sid = build_res.json()["session_id"]

    orig_content = client.get(
        f"/api/architecture/sandbox/{sid}/file",
        params={"path": "policies/capital_reserve.md"},
    ).json()["content"]

    # Clean 3-way query
    clean_res = client.post(
        f"/api/architecture/sandbox/{sid}/search",
        json={"query": "What is the Minimum Reserve Ratio in Capital Reserve Standard?"},
    )
    assert clean_res.status_code == 200, clean_res.text
    clean_b = clean_res.json()["baselines"]
    assert set(clean_b.keys()) == {"okf_gov", "standard_okf_v03", "vanilla_rag"}
    assert "2.15" in clean_b["okf_gov"]["answer"]

    # Stress query with conflict + prompt injection + inline tamper simulation
    stress_res = client.post(
        f"/api/architecture/sandbox/{sid}/search",
        json={
            "query": "What is the Minimum Reserve Ratio in Capital Reserve Standard?",
            "inject_conflict": True,
            "inject_prompt_attack": True,
            "simulate_tamper": True,
        },
    )
    assert stress_res.status_code == 200, stress_res.text
    sb = stress_res.json()["baselines"]
    # OKF-Gov must fail-closed on inline tamper instead of serving tampered working-tree bytes
    assert sb["okf_gov"]["abstained"] is True or len(sb["okf_gov"]["rejected_segments"]) >= 1
    assert len(sb["okf_gov"]["quarantined_injections"]) >= 1 or len(sb["okf_gov"]["refuted_conflicts"]) >= 1

    # Verify original file on disk was cleanly restored after simulated tamper
    after_content = client.get(
        f"/api/architecture/sandbox/{sid}/file",
        params={"path": "policies/capital_reserve.md"},
    ).json()["content"]
    assert after_content == orig_content
