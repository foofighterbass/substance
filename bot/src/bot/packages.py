"""
Package definitions for Telegram Stars purchases — bot-side copy.
Keep in sync with backend/src/shared/packages.py.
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
