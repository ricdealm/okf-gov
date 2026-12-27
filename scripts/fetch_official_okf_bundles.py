#!/usr/bin/env python3
"""Fetch official Open Knowledge Format (OKF) sample bundles via sparse git clone.

Clones ONLY the ``bundles/`` subdirectory from
``https://github.com/open-knowledge-format/open-knowledge-format.git`` into
``data/external/open-knowledge-format/``, removes the nested ``.git`` directory
so the parent repository remains clean, runs ``lint_okf_bundle`` on each
discovered bundle, and records an immutable ``UPSTREAM_PIN.json`` manifest with
the exact upstream commit SHA.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from okf_gov.core.conformance import is_concept_markdown, lint_okf_bundle

DEFAULT_REPO_URL = "https://github.com/open-knowledge-format/open-knowledge-format.git"
DEFAULT_BRANCH = "main"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST_DIR = PROJECT_ROOT / "data" / "external" / "open-knowledge-format"


def _run_git(args: list[str], *, cwd: Path | None = None) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def fetch_official_okf_bundles(
    dest_dir: Path = DEFAULT_DEST_DIR,
    *,
    repo_url: str = DEFAULT_REPO_URL,
    branch: str = DEFAULT_BRANCH,
) -> dict[str, Any]:
    """Sparse-clone ``bundles/`` and write ``UPSTREAM_PIN.json``."""
    with tempfile.TemporaryDirectory(prefix="okf_upstream_") as tmp:
        clone_dir = Path(tmp) / "upstream"
        _run_git(
            [
                "clone",
                "--depth",
                "1",
                "--filter=blob:none",
                "--sparse",
                "--branch",
                branch,
                repo_url,
                str(clone_dir),
            ]
        )
        _run_git(["sparse-checkout", "set", "bundles"], cwd=clone_dir)
        commit_sha = _run_git(["rev-parse", "HEAD"], cwd=clone_dir)

        src_bundles = clone_dir / "bundles"
        if not src_bundles.is_dir():
            raise RuntimeError(
                f"Upstream repository {repo_url}@{commit_sha} does not contain a bundles/ directory."
            )

        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_bundles = dest_dir / "bundles"
        if dest_bundles.exists():
            shutil.rmtree(dest_bundles)
        shutil.copytree(src_bundles, dest_bundles)

        # Ensure no nested .git directory lingers inside dest_dir
        nested_git = dest_dir / ".git"
        if nested_git.exists():
            shutil.rmtree(nested_git)

    bundles_summary: dict[str, dict[str, Any]] = {}
    for entry in sorted(dest_bundles.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        all_files = [p for p in entry.rglob("*") if p.is_file() and not p.name.startswith(".")]
        md_files = [p for p in all_files if p.suffix.lower() == ".md"]
        concept_count = 0
        for mp in md_files:
            if mp.name in ("index.md", "log.md"):
                continue
            try:
                if is_concept_markdown(mp.read_text(encoding="utf-8", errors="ignore")):
                    concept_count += 1
            except OSError:
                continue

        lint_rep = lint_okf_bundle(entry, strict_v03=False)
        lint_v03 = lint_okf_bundle(entry, strict_v03=True)
        errs = [f"{i.path}: [{i.code}] {i.message}" for i in lint_rep.issues if i.severity == "error"]
        warns = [f"{i.path}: [{i.code}] {i.message}" for i in lint_rep.issues if i.severity == "warning"]
        bundles_summary[entry.name] = {
            "files_count": len(all_files),
            "markdown_count": len(md_files),
            "concept_count": concept_count,
            "okf_version": lint_rep.okf_version,
            "conformant": bool(lint_rep.conformant),
            "conformant_strict_v03": bool(lint_v03.conformant),
            "v03_conformance_pct": lint_v03.v03_conformance_pct,
            "warnings_count": lint_rep.warning_count,
            "errors_count": lint_rep.error_count,
            "errors_sample": errs[:5],
            "warnings_sample": warns[:5],
        }

    pin: dict[str, Any] = {
        "repo_url": repo_url,
        "branch": branch,
        "commit_sha": commit_sha,
        "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundles_count": len(bundles_summary),
        "bundles": bundles_summary,
    }
    pin_path = dest_dir / "UPSTREAM_PIN.json"
    pin_path.write_text(json.dumps(pin, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return pin


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Clone official OKF bundles/ into data/external/open-knowledge-format/."
    )
    parser.add_argument("--repo-url", default=DEFAULT_REPO_URL)
    parser.add_argument("--branch", default=DEFAULT_BRANCH)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST_DIR)
    args = parser.parse_args()

    pin = fetch_official_okf_bundles(args.dest, repo_url=args.repo_url, branch=args.branch)
    print(json.dumps(pin, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
