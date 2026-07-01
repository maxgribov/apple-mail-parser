from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from typing import Iterable

from .models import Category, ClassifiedMessage


def print_table(items: Iterable[ClassifiedMessage]) -> None:
    rows = list(items)
    if not rows:
        print("No messages.")
        return

    print(f"{'received':19}  {'category':20}  {'sender':34}  subject")
    print(f"{'-' * 19}  {'-' * 20}  {'-' * 34}  {'-' * 60}")
    for item in rows:
        message = item.message
        received = format_dt(message.display_at or message.received_at)
        category = ",".join(category.value for category in item.categories)
        sender = truncate(message.sender, 34)
        subject = truncate(message.subject, 100)
        print(f"{received:19}  {category:20}  {sender:34}  {subject}")


def print_json(items: Iterable[ClassifiedMessage]) -> None:
    payload = []
    for item in items:
        message = item.message
        payload.append(
            {
                "rowid": message.rowid,
                "message_id": message.message_id,
                "received_at": iso(message.received_at),
                "display_at": iso(message.display_at),
                "sender": message.sender,
                "sender_name": message.sender_name,
                "business_name": message.business_name,
                "business_domain": message.business_domain,
                "business_category": message.business_category,
                "subject": message.subject,
                "mailbox_url": message.mailbox_url,
                "body_text": message.body_text,
                "body_html": message.body_html,
                "emlx_path": message.emlx_path,
                "category": item.category.value,
                "categories": [category.value for category in item.categories],
                "primary": item.primary,
                "confidence": round(item.confidence, 3),
                "model_category": message.model_category,
                "model_subcategory": message.model_subcategory,
                "reasons": list(item.reasons),
            }
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def print_summary(items: Iterable[ClassifiedMessage]) -> None:
    counter: Counter[str] = Counter()
    model_counter: Counter[str] = Counter()
    for item in items:
        for category in item.categories:
            counter[category.value] += 1
        model_key = f"{item.message.model_category}/{item.message.model_subcategory}"
        model_counter[model_key] += 1

    print("Computed categories")
    for category in Category:
        print(f"  {category.value:14} {counter[category.value]}")

    print()
    print("Raw model_category/model_subcategory")
    for key, count in model_counter.most_common():
        print(f"  {key:8} {count}")


def format_dt(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.strftime("%Y-%m-%d %H:%M:%S")


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def truncate(value: str, length: int) -> str:
    if len(value) <= length:
        return value
    return value[: max(length - 1, 0)] + "…"
