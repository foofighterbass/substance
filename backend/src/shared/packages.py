"""
Package definitions for Telegram Stars purchases.
This is the single source of truth for package metadata.
Used by: bot (invoice generation), backend (credit grant on payment).
"""

from __future__ import annotations

from typing import TypedDict


class PackageDef(TypedDict):
    stars: int
    credits: int
    title: str


PACKAGES: dict[str, PackageDef] = {
    "try": {"stars": 50, "credits": 1, "title": "Попробовать"},
    "standard": {"stars": 200, "credits": 5, "title": "5 генераций"},
    "pro": {"stars": 400, "credits": 12, "title": "12 генераций"},
}
