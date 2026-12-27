#!/usr/bin/env python3
"""Build a self-contained single-file portable HTML artifact for the Architecture Debugger.

Reads:
  - ui/architecture.html
  - ui/architecture.css
  - ui/architecture.js

Writes:
  - docs/architecture_debugger.html

Uses literal string replacement (never re.sub) so JavaScript regex backslashes
and replacement sequences are preserved byte-for-byte.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI_DIR = ROOT / "ui"
OUT_PATH = ROOT / "docs" / "architecture_debugger.html"

CSS_LINK_TAG = '<link rel="stylesheet" href="/ui/architecture.css?v=20261222v3">'
BODY_OPEN_TAG = '<body data-density="guided" data-lang="en">'
JS_SCRIPT_TAG = '<script src="/ui/architecture.js?v=20261222v3"></script>'


def build_standalone_html(
    html_text: str,
    css_text: str,
    js_text: str,
) -> str:
    """Inline CSS and JS into ui/architecture.html for offline file:// usage."""
    if CSS_LINK_TAG not in html_text:
        raise ValueError(f"Expected CSS link tag not found: {CSS_LINK_TAG}")
    if BODY_OPEN_TAG not in html_text:
        raise ValueError(f"Expected body open tag not found: {BODY_OPEN_TAG}")
    if JS_SCRIPT_TAG not in html_text:
        raise ValueError(f"Expected JS script tag not found: {JS_SCRIPT_TAG}")

    # Escape </script> inside inline <script> if any literal sequence ever appears.
    safe_js = js_text.replace("</script>", "<\\/script>")
    safe_css = css_text.replace("</style>", "<\\/style>")

    out = html_text.replace(
        CSS_LINK_TAG,
        f"<style>\n{safe_css}\n</style>",
        1,
    )
    out = out.replace(
        BODY_OPEN_TAG,
        '<body data-density="guided" data-lang="en" data-standalone="true">',
        1,
    )
    out = out.replace(
        JS_SCRIPT_TAG,
        f"<script>\n{safe_js}\n</script>",
        1,
    )
    return out


def main() -> int:
    html_text = (UI_DIR / "architecture.html").read_text(encoding="utf-8")
    css_text = (UI_DIR / "architecture.css").read_text(encoding="utf-8")
    js_text = (UI_DIR / "architecture.js").read_text(encoding="utf-8")

    standalone_html = build_standalone_html(html_text, css_text, js_text)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(standalone_html, encoding="utf-8")
    print(f"Wrote standalone architecture debugger: {OUT_PATH} ({len(standalone_html):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
