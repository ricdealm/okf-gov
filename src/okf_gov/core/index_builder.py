"""Deterministic template-only ``index.md`` hierarchy generator & AST verifier."""

from __future__ import annotations

from pathlib import Path

from okf_gov.core.crypto import compute_index_digest
from okf_gov.core.models import ConceptNode


def render_domain_index(domain_name: str, nodes: list[ConceptNode]) -> str:
    """Deterministically render ``<domain>/index.md`` strictly from signed concept titles, types, and tags."""
    ordered = sorted(nodes, key=lambda n: n.path)
    seg_lines = [
        f"# `{domain_name}/` Domain Index (`{domain_name}/index.md`)",
        "",
        f"Deterministic template-generated domain summary for `{domain_name}/`.",
        "",
        "## Concepts",
    ]
    for node in ordered:
        tag_str = ", ".join(sorted(node.frontmatter.tags))
        title = node.frontmatter.title or Path(node.path).stem
        desc = f"{title} ({node.frontmatter.type}) — tags: [{tag_str}]"
        rel_name = Path(node.path).name
        seg_lines.append(f"- [{title}]({rel_name}) — {desc}")
    return "\n".join(seg_lines) + "\n"


def render_root_index(
    segment_map: dict[str, list[ConceptNode]],
    *,
    domain: str = "enterprise.example.com",
) -> str:
    """Deterministically render root ``index.md`` across all top-level domains."""
    root_lines = [
        "# Enterprise OKF-Gov Knowledge Index (`index.md`)",
        "",
        f"Canonical progressive-disclosure index for `{domain}`.",
        "Agents route via verified domain summaries before reading full concept bodies.",
        "",
        "## Domains",
    ]
    for seg, seg_nodes in sorted(segment_map.items()):
        ordered = sorted(seg_nodes, key=lambda n: n.path)
        titles = ", ".join((n.frontmatter.title or n.path) for n in ordered[:12])
        if len(ordered) > 12:
            titles += f", ... (+{len(ordered) - 12} more)"
        tags = sorted({tag for n in ordered for tag in n.frontmatter.tags})[:20]
        seg_summary = (
            f"Domain `{seg}/` ({len(ordered)} concepts): {titles}. "
            f"Topics: {', '.join(tags)}."
        )
        root_lines.append(f"- [{seg}/index.md]({seg}/index.md) — {seg_summary}")
    return "\n".join(root_lines) + "\n"


def is_template_only_index_update(
    domain_name: str,
    signed_nodes: dict[str, ConceptNode],
    candidate_index_text: str,
) -> bool:
    """Verify via deterministic template comparison that ``<domain>/index.md`` has zero free-text edits.

    Per Section 3.3 of the preprint: Skill Plugins may only trigger deterministic, template-driven
    regeneration of ``index.md`` derived directly from already-signed concept titles and tags.
    Any free-text semantic modification returns ``False`` and escalates strictly to Tier B.
    """
    domain_nodes = [
        node
        for path, node in sorted(signed_nodes.items())
        if Path(path).parts and Path(path).parts[0] == domain_name
    ]
    expected = render_domain_index(domain_name, domain_nodes)
    norm_expected = "\n".join(line.rstrip() for line in expected.replace("\r\n", "\n").strip().splitlines())
    norm_candidate = "\n".join(
        line.rstrip() for line in candidate_index_text.replace("\r\n", "\n").strip().splitlines()
    )
    return norm_expected == norm_candidate


def build_domain_index_texts(
    nodes: dict[str, ConceptNode],
    *,
    domain: str = "enterprise.example.com",
) -> dict[str, str]:
    """Compute root and per-domain ``index.md`` markdown strings purely in memory."""
    segment_map: dict[str, list[ConceptNode]] = {}
    for path, node in sorted(nodes.items()):
        segment = Path(path).parts[0]
        segment_map.setdefault(segment, []).append(node)

    summaries: dict[str, str] = {}
    for seg, seg_nodes in sorted(segment_map.items()):
        seg_text = render_domain_index(seg, seg_nodes)
        summaries[f"{seg}/index.md"] = seg_text
        for node in sorted(seg_nodes, key=lambda n: n.path):
            tag_str = ", ".join(sorted(node.frontmatter.tags))
            title = node.frontmatter.title or Path(node.path).stem
            summaries[node.path] = f"{title} ({node.frontmatter.type}) — tags: [{tag_str}]"

    summaries["index.md"] = render_root_index(segment_map, domain=domain)
    return summaries


def compute_domain_index_digest(domain_name: str, nodes: dict[str, ConceptNode]) -> str:
    """Compute the canonical SHA-256 digest of ``<domain>/index.md`` for ``shard_merkle_root``."""
    domain_nodes = [
        node
        for path, node in sorted(nodes.items())
        if Path(path).parts and Path(path).parts[0] == domain_name
    ]
    return compute_index_digest(render_domain_index(domain_name, domain_nodes))


def write_progressive_indexes(
    bundle_dir: Path,
    nodes: dict[str, ConceptNode],
    *,
    domain: str = "enterprise.example.com",
) -> dict[str, str]:
    """Generate and persist deterministic template-only ``index.md`` summaries on disk."""
    summaries = build_domain_index_texts(nodes, domain=domain)
    for key, text in summaries.items():
        if key == "index.md" or key.endswith("/index.md"):
            out_path = bundle_dir / key
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8")
    return summaries
