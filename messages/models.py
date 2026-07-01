from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class Category(StrEnum):
    PRIMARY = "primary"
    TRANSACTIONS = "transactions"
    UPDATES = "updates"
    PROMOTIONS = "promotions"
    UNCATEGORIZED = "uncategorized"


@dataclass(frozen=True)
class Message:
    rowid: int
    message_id: int | None
    global_message_id: int | None
    sender: str
    sender_name: str
    business_name: str
    business_domain: str
    business_category: int | None
    subject: str
    mailbox_url: str
    received_at: datetime | None
    display_at: datetime | None
    read: bool
    flagged: bool
    deleted: bool
    is_urgent: bool
    model_category: int | None
    model_subcategory: int | None
    model_high_impact: bool
    model_analytics: dict[str, Any] = field(default_factory=dict)
    body_text: str | None = None
    body_html: str | None = None
    emlx_path: str | None = None


@dataclass(frozen=True)
class ClassifiedMessage:
    message: Message
    category: Category
    primary: bool
    confidence: float
    reasons: tuple[str, ...]

    @property
    def categories(self) -> tuple[Category, ...]:
        if self.primary and self.category != Category.PRIMARY:
            return (Category.PRIMARY, self.category)
        return (self.category,)
