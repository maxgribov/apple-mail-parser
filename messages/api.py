from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .body import EmlxBodyStore
from .classifier import ClassificationOptions, MailClassifier
from .config import OverrideRules, load_overrides
from .db import MailDatabase
from .models import Category, ClassifiedMessage
from .paths import resolve_database_path, resolve_mail_root_path


@dataclass(frozen=True)
class QueryOptions:
    db_path: Path | None = None
    mail_data_dir: Path | None = None
    categories: tuple[Category, ...] = ()
    since_timestamp: int | None = None
    until_timestamp: int | None = None
    mailbox_scope: str = "inbox"
    include_deleted: bool = False
    limit: int | None = None
    max_results: int | None = None
    overrides_path: Path | None = None
    overrides: OverrideRules | None = None
    use_model_category: bool = True
    primary_overlay: bool = True
    include_body: bool = False
    mail_root: Path | None = None


def query_messages(options: QueryOptions) -> list[ClassifiedMessage]:
    db_path = resolve_database_path(
        db_path=options.db_path,
        mail_data_dir=options.mail_data_dir,
    )
    mail_root = resolve_mail_root_path(
        db_path=options.db_path,
        mail_data_dir=options.mail_data_dir,
        mail_root=options.mail_root,
    )
    overrides = options.overrides
    if overrides is None:
        overrides = load_overrides(options.overrides_path)

    classifier = MailClassifier(
        overrides,
        ClassificationOptions(
            use_model_category=options.use_model_category,
            primary_overlay=options.primary_overlay,
        ),
    )
    db = MailDatabase(db_path)
    messages = db.iter_messages(
        since_timestamp=options.since_timestamp,
        until_timestamp=options.until_timestamp,
        limit=options.limit,
        include_deleted=options.include_deleted,
        mailbox_scope=options.mailbox_scope,
    )
    classified = [classifier.classify(message) for message in messages]

    if options.categories:
        category_set = set(options.categories)
        classified = [
            item
            for item in classified
            if any(category in category_set for category in item.categories)
        ]

    if options.max_results is not None:
        classified = classified[: options.max_results]
    if options.include_body:
        body_store = EmlxBodyStore(mail_root)
        classified = [_attach_body(item, body_store) for item in classified]
    return classified


def _attach_body(item: ClassifiedMessage, body_store: EmlxBodyStore) -> ClassifiedMessage:
    message = item.message
    body = body_store.load(message.rowid)
    if body is None:
        return item
    message_with_body = replace(
        message,
        body_text=body.text,
        body_html=body.html,
        emlx_path=str(body.emlx_path),
    )
    return replace(item, message=message_with_body)
