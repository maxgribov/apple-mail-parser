from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .dates import mail_timestamp_to_datetime
from .models import Message


class MailDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path

    def connect(self) -> sqlite3.Connection:
        if not self.path.exists():
            raise FileNotFoundError(f"Mail database not found: {self.path}")

        uri = f"file:{self.path}?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        return connection

    def iter_messages(
        self,
        *,
        since_timestamp: int | None = None,
        until_timestamp: int | None = None,
        limit: int | None = None,
        include_deleted: bool = False,
        mailbox_scope: str = "inbox",
    ) -> Iterator[Message]:
        sql = """
            SELECT
                m.ROWID AS rowid,
                m.message_id,
                m.global_message_id,
                m.date_received,
                m.display_date,
                m.read,
                m.flagged,
                m.deleted,
                m.is_urgent,
                mg.model_category,
                mg.model_subcategory,
                mg.model_high_impact,
                mg.model_analytics,
                COALESCE(a.address, '') AS sender,
                COALESCE(a.comment, '') AS sender_name,
                COALESCE((
                    SELECT b.address_comment
                    FROM business_addresses ba
                    JOIN businesses b ON b.ROWID = ba.business
                    WHERE ba.address = m.sender
                    ORDER BY ba.category IS NULL, ba.last_bcs_sync DESC
                    LIMIT 1
                ), '') AS business_name,
                COALESCE((
                    SELECT b.domain
                    FROM business_addresses ba
                    JOIN businesses b ON b.ROWID = ba.business
                    WHERE ba.address = m.sender
                    ORDER BY ba.category IS NULL, ba.last_bcs_sync DESC
                    LIMIT 1
                ), '') AS business_domain,
                (
                    SELECT COALESCE(ba.category, bc.category)
                    FROM business_addresses ba
                    JOIN businesses b ON b.ROWID = ba.business
                    LEFT JOIN business_categories bc ON bc.business = b.ROWID
                    WHERE ba.address = m.sender
                    ORDER BY COALESCE(ba.category, bc.category) IS NULL, ba.last_bcs_sync DESC
                    LIMIT 1
                ) AS business_category,
                COALESCE(s.subject, '') AS subject,
                COALESCE(mb.url, '') AS mailbox_url
            FROM messages m
            JOIN message_global_data mg ON mg.ROWID = m.global_message_id
            LEFT JOIN addresses a ON a.ROWID = m.sender
            LEFT JOIN subjects s ON s.ROWID = m.subject
            LEFT JOIN mailboxes mb ON mb.ROWID = m.mailbox
            WHERE (:include_deleted OR m.deleted = 0)
              AND (:since_timestamp IS NULL OR COALESCE(m.display_date, m.date_received) >= :since_timestamp)
              AND (:until_timestamp IS NULL OR COALESCE(m.display_date, m.date_received) < :until_timestamp)
              AND (
                :mailbox_scope = 'all'
                OR lower(mb.url) LIKE '%/inbox'
                OR EXISTS (
                    SELECT 1
                    FROM labels inbox_labels
                    JOIN mailboxes inbox_mailboxes ON inbox_mailboxes.ROWID = inbox_labels.mailbox_id
                    WHERE inbox_labels.message_id = m.ROWID
                      AND lower(inbox_mailboxes.url) LIKE '%/inbox'
                )
              )
            ORDER BY COALESCE(m.display_date, m.date_received) DESC
        """
        params: dict[str, Any] = {
            "include_deleted": int(include_deleted),
            "since_timestamp": since_timestamp,
            "until_timestamp": until_timestamp,
            "mailbox_scope": mailbox_scope,
        }
        if limit is not None:
            sql += "\nLIMIT :limit"
            params["limit"] = limit

        with self.connect() as connection:
            for row in connection.execute(sql, params):
                yield _row_to_message(row)

    def category_counts(
        self,
        *,
        since_timestamp: int | None = None,
        until_timestamp: int | None = None,
        mailbox_scope: str = "inbox",
    ) -> list[sqlite3.Row]:
        sql = """
            SELECT
                mg.model_category,
                mg.model_subcategory,
                COUNT(*) AS count
            FROM messages m
            JOIN message_global_data mg ON mg.ROWID = m.global_message_id
            LEFT JOIN mailboxes mb ON mb.ROWID = m.mailbox
            WHERE (:since_timestamp IS NULL OR COALESCE(m.display_date, m.date_received) >= :since_timestamp)
              AND (:until_timestamp IS NULL OR COALESCE(m.display_date, m.date_received) < :until_timestamp)
              AND m.deleted = 0
              AND (
                :mailbox_scope = 'all'
                OR lower(mb.url) LIKE '%/inbox'
                OR EXISTS (
                    SELECT 1
                    FROM labels inbox_labels
                    JOIN mailboxes inbox_mailboxes ON inbox_mailboxes.ROWID = inbox_labels.mailbox_id
                    WHERE inbox_labels.message_id = m.ROWID
                      AND lower(inbox_mailboxes.url) LIKE '%/inbox'
                )
              )
            GROUP BY mg.model_category, mg.model_subcategory
            ORDER BY count DESC
        """
        with self.connect() as connection:
            return list(
                connection.execute(
                    sql,
                    {
                        "since_timestamp": since_timestamp,
                        "until_timestamp": until_timestamp,
                        "mailbox_scope": mailbox_scope,
                    },
                )
            )


def _row_to_message(row: sqlite3.Row) -> Message:
    return Message(
        rowid=row["rowid"],
        message_id=row["message_id"],
        global_message_id=row["global_message_id"],
        sender=row["sender"],
        sender_name=row["sender_name"],
        business_name=row["business_name"],
        business_domain=row["business_domain"],
        business_category=row["business_category"],
        subject=row["subject"],
        mailbox_url=row["mailbox_url"],
        received_at=mail_timestamp_to_datetime(row["date_received"]),
        display_at=mail_timestamp_to_datetime(row["display_date"]),
        read=bool(row["read"]),
        flagged=bool(row["flagged"]),
        deleted=bool(row["deleted"]),
        is_urgent=bool(row["is_urgent"]),
        model_category=row["model_category"],
        model_subcategory=row["model_subcategory"],
        model_high_impact=bool(row["model_high_impact"]),
        model_analytics=_parse_analytics(row["model_analytics"]),
    )


def _parse_analytics(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}
