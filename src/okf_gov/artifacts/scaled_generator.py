"""Thin compatibility shim forwarding Alpha scaling helpers from ``okf_gov.artifacts.builder``."""

from __future__ import annotations

from okf_gov.artifacts.builder import (
    DEFAULT_ALPHA_CONCEPTS,
    DEFAULT_ALPHA_QUERIES,
    build_ledger_scaling_fixture,
    build_okf_wiki_alpha,
    build_stratified_alpha_queries,
)

__all__ = [
    "DEFAULT_ALPHA_CONCEPTS",
    "DEFAULT_ALPHA_QUERIES",
    "build_ledger_scaling_fixture",
    "build_okf_wiki_alpha",
    "build_stratified_alpha_queries",
]
