from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .models import Category


@dataclass(frozen=True)
class OverrideRules:
    senders: dict[str, Category]
    domains: dict[str, Category]
    subject_contains: dict[str, Category]

    @classmethod
    def empty(cls) -> "OverrideRules":
        return cls(senders={}, domains={}, subject_contains={})


def load_overrides(path: Path | None) -> OverrideRules:
    if path is None or not path.exists():
        return OverrideRules.empty()

    raw = json.loads(path.read_text(encoding="utf-8"))
    return OverrideRules(
        senders=_load_category_map(raw.get("senders", {})),
        domains=_load_category_map(raw.get("domains", {})),
        subject_contains=_load_category_map(raw.get("subject_contains", {})),
    )


def _load_category_map(raw: dict[str, str]) -> dict[str, Category]:
    result: dict[str, Category] = {}
    for key, value in raw.items():
        result[key.lower()] = Category(value)
    return result
