"""Tests for the OKF-Gov Engineering, Methodology & Onboarding Guide page (/guide)."""

from __future__ import annotations

import collections
import json
import re
import shutil
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from okf_gov.api.app import create_app

REPO_ROOT = Path(__file__).resolve().parents[1]


def _find_same_scope_duplicate_bindings(js_text: str) -> list[str]:
    """Detect duplicate const/let declarations in the same lexical brace scope."""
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


def test_guide_route_and_studio_navigation_link(tmp_path: Path) -> None:
    """Verify GET /guide serves the guide HTML and GET / links prominently to /guide."""
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    home_resp = client.get("/")
    assert home_resp.status_code == 200
    assert 'href="/guide"' in home_resp.text
    assert "System Guide" in home_resp.text

    guide_resp = client.get("/guide")
    assert guide_resp.status_code == 200
    assert "text/html" in guide_resp.headers.get("content-type", "")
    assert "OKF-Gov Engineering" in guide_resp.text


def test_guide_four_tabs_content_and_deep_links() -> None:
    """Verify /guide has all 4 required tabs, preprint/literature citations, technical details, and Studio deep-links."""
    guide_html = (REPO_ROOT / "ui" / "guide.html").read_text(encoding="utf-8")

    expected_tabs = [
        ("tab-guide-problem", "panel-guide-problem"),
        ("tab-guide-arch", "panel-guide-arch"),
        ("tab-guide-bench", "panel-guide-bench"),
        ("tab-guide-kb", "panel-guide-kb"),
    ]
    for tab_id, panel_id in expected_tabs:
        assert f'id="{tab_id}"' in guide_html
        assert f'id="{panel_id}"' in guide_html
        assert f'aria-labelledby="{tab_id}"' in guide_html

    required_terms = [
        "Ricardo Araujo de Almeida",
        "IPT",
        "PICO",
        "RQ1",
        "RQ2",
        "RQ3",
        "H1",
        "H2",
        "Borgeaud",
        "Chen",
        "Xu",
        "Peng",
        "Soman",
        "Yang",
        "McVeety",
        "J&oslash;rgensen",
        "RFC 8785",
        "Ed25519",
        "EphemeralTemporalIndex",
        "ThreeStageDeterministicRetriever",
        "Compartment A",
        "Compartment B",
        "Model Armor",
        "GovernanceGateway",
        "runtime: cel",
        "Suite 1",
        "Suite 2",
        "Suite 3",
        "Suite 4",
        "RAGAS",
        "incubating_evaluator",
        "statistically_valid",
        "okf-gov init",
        "okf-gov import-kbs",
        "benchmark-profile add-kb",
        "/?tab=live-eval",
        "/?tab=kb-studio&amp;step=1",
        "/?tab=ledger",
        "/?tab=benchmarks",
    ]
    for term in required_terms:
        assert term in guide_html, f"Missing expected guide term: {term}"


def test_guide_dom_invariants_and_javascript_syntax() -> None:
    """Verify zero duplicate DOM IDs, full ID parity with guide.js, and valid JS syntax."""
    guide_html = (REPO_ROOT / "ui" / "guide.html").read_text(encoding="utf-8")
    guide_js_path = REPO_ROOT / "ui" / "guide.js"
    guide_js = guide_js_path.read_text(encoding="utf-8")

    all_ids = re.findall(r'id="([^"]+)"', guide_html)
    dups = [k for k, v in collections.Counter(all_ids).items() if v > 1]
    assert not dups, f"Duplicate DOM IDs in guide.html: {dups}"

    used_ids = set(re.findall(r"getElementById\('([^']+)'\)", guide_js))
    missing = sorted(used_ids - set(all_ids))
    assert not missing, f"Missing DOM IDs referenced by guide.js: {missing}"

    lexical_dups = _find_same_scope_duplicate_bindings(guide_js)
    assert not lexical_dups, f"Duplicate lexical bindings in guide.js: {lexical_dups}"

    node_bin = shutil.which("node")
    if node_bin:
        chk = subprocess.run([node_bin, "--check", str(guide_js_path)], capture_output=True, text=True)
        assert chk.returncode == 0, f"node --check failed for guide.js: {chk.stderr}"

    osascript_bin = Path("/usr/bin/osascript")
    if osascript_bin.exists():
        parse_cmd = (
            'const g = $.NSString.alloc.initWithContentsOfFileEncodingError('
            f'{json.dumps(str(guide_js_path))}, $.NSUTF8StringEncoding, null).js;'
            'new Function("\\"use strict\\";\\n" + g);'
            '"PARSE_OK";'
        )
        p_res = subprocess.run(
            [str(osascript_bin), "-l", "JavaScript", "-e", parse_cmd],
            capture_output=True,
            text=True,
        )
        assert p_res.returncode == 0, f"JSC parse failed for guide.js: {p_res.stderr}"
        assert "PARSE_OK" in p_res.stdout
