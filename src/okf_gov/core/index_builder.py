"""Progressive disclosure ``index.md`` hierarchy generator shared by builders and ingestion gates."""

from __future__ import annotations

from pathlib import Path

from okf_gov.core.models import ConceptNode


def write_progressive_indexes(
    bundle_dir: Path,
    nodes: dict[str, ConceptNode],
    *,
    domain: str = "enterprise.example.com",
) -> dict[str, str]:
    """Generate hierarchical ``index.md`` progressive disclosure summaries."""
    root_lines = [
        "# Enterprise OKF-Gov Knowledge Index (`index.md`)",
        "",
        f"Canonical progressive-disclosure index for `{domain}`.",
        "Agents route via segment summaries before reading full concept bodies.",
        "",
        "## Segments",
    ]
    segment_map: dict[str, list[ConceptNode]] = {}
    for path, node in sorted(nodes.items()):
        segment = Path(path).parts[0]
        segment_map.setdefault(segment, []).append(node)

    summaries: dict[str, str] = {}
    for seg, seg_nodes in sorted(segment_map.items()):
        titles = ", ".join(n.frontmatter.title or n.path for n in seg_nodes)
        tags = sorted({tag for n in seg_nodes for tag in n.frontmatter.tags})
        seg_summary = (
            f"Segment `{seg}/`: contains {titles}. "
            f"Topics: {', '.join(tags)}."
        )
        root_lines.append(f"- [{seg}/index.md]({seg}/index.md) — {seg_summary}")

        seg_lines = [
            f"# `{seg}/` Segment Index (`{seg}/index.md`)",
            "",
            f"Directory summary for `{seg}/` nodes (MeanPooling semantic anchor).",
            "",
            "## Concepts",
        ]
        for node in seg_nodes:
            tag_str = ", ".join(node.frontmatter.tags)
            desc = f"{node.frontmatter.title} ({node.frontmatter.type}) — tags: [{tag_str}]"
            rel_name = Path(node.path).name
            seg_lines.append(f"- [{node.frontmatter.title}]({rel_name}) — {desc}")
            summaries[node.path] = desc

        out_dir = bundle_dir / seg
        out_dir.mkdir(parents=True, exist_ok=True)
        seg_text = "\n".join(seg_lines) + "\n"
        (out_dir / "index.md").write_text(seg_text, encoding="utf-8")
        summaries[f"{seg}/index.md"] = seg_text

    root_text = "\n".join(root_lines) + "\n"
    (bundle_dir / "index.md").write_text(root_text, encoding="utf-8")
    summaries["index.md"] = root_text
    return summaries
