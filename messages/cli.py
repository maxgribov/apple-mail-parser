from __future__ import annotations

import argparse
from datetime import datetime, time, timedelta
from pathlib import Path

from .api import QueryOptions, query_messages
from .models import Category
from .output import print_json, print_summary, print_table

DEFAULT_OVERRIDES = Path(__file__).resolve().parents[1] / "config" / "overrides.json"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    since_timestamp, until_timestamp = resolve_period(args)
    categories = tuple(Category(value) for value in (args.category or ()))

    filtered = query_messages(
        QueryOptions(
            db_path=args.db,
            mail_data_dir=args.mail_data_dir,
            categories=categories,
            since_timestamp=since_timestamp,
            until_timestamp=until_timestamp,
            mailbox_scope=args.mailbox_scope,
            include_deleted=args.include_deleted,
            limit=args.limit,
            max_results=args.max_results,
            overrides_path=args.overrides,
            use_model_category=not args.no_model_category,
            primary_overlay=not args.no_primary_overlay,
            include_body=args.include_body,
            mail_root=args.mail_root,
        )
    )

    if args.summary:
        print_summary(filtered)
    elif args.format == "json":
        print_json(filtered)
    else:
        print_table(filtered)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mail-messages",
        description="Parse Apple Mail Envelope Index and approximate Mail categories.",
    )
    parser.add_argument("--db", type=Path, help="Path to Envelope Index SQLite DB.")
    parser.add_argument("--mail-root", type=Path, help="Path to Apple Mail V* directory. Needed for bodies when --db is outside MailData.")
    parser.add_argument(
        "--mail-data-dir",
        type=Path,
        help="Path to Apple Mail MailData directory containing Envelope Index. Auto-detected if omitted.",
    )
    parser.add_argument("--overrides", type=Path, default=DEFAULT_OVERRIDES, help="JSON override rules.")
    parser.add_argument(
        "--category",
        choices=[category.value for category in Category],
        action="append",
        help="Return only one computed category. Primary includes overlay matches.",
    )
    parser.add_argument("--today", action="store_true", help="Only messages from local midnight.")
    parser.add_argument("--days", type=int, help="Only messages from the last N days.")
    parser.add_argument("--from", dest="date_from", help="Start date/time, inclusive. Example: 2026-06-01")
    parser.add_argument("--to", dest="date_to", help="End date/time. Date-only values include the whole day.")
    parser.add_argument("--limit", type=int, help="Maximum messages to read before classification.")
    parser.add_argument("--max-results", type=int, help="Maximum rows to print after filtering.")
    parser.add_argument("--include-deleted", action="store_true", help="Include deleted messages.")
    parser.add_argument("--include-body", action="store_true", help="Load message body from .emlx files. Best used with --format json.")
    parser.add_argument(
        "--mailbox-scope",
        choices=("inbox", "all"),
        default="inbox",
        help="Read only account INBOX mailboxes or every mailbox. Default: inbox.",
    )
    parser.add_argument("--no-model-category", action="store_true", help="Ignore model_category signal.")
    parser.add_argument("--no-primary-overlay", action="store_true", help="Do not show important non-primary messages in primary.")
    parser.add_argument("--summary", action="store_true", help="Print aggregate counts.")
    parser.add_argument("--format", choices=("table", "json"), default="table")
    return parser


def resolve_period(args: argparse.Namespace) -> tuple[int | None, int | None]:
    relative_filters = [args.today, args.days is not None]
    absolute_filters = [args.date_from is not None, args.date_to is not None]
    if any(relative_filters) and any(absolute_filters):
        raise SystemExit("--today/--days cannot be combined with --from/--to")
    if args.today and args.days is not None:
        raise SystemExit("--today and --days cannot be used together")

    if args.today:
        midnight = datetime.combine(datetime.now().date(), time.min).astimezone()
        return int(midnight.timestamp()), None
    if args.days is not None:
        if args.days < 1:
            raise SystemExit("--days must be >= 1")
        return int((datetime.now().astimezone() - timedelta(days=args.days)).timestamp()), None

    since = parse_datetime_bound(args.date_from, is_end=False) if args.date_from else None
    until = parse_datetime_bound(args.date_to, is_end=True) if args.date_to else None
    if since is not None and until is not None and since >= until:
        raise SystemExit("--from must be earlier than --to")
    return since, until


def parse_datetime_bound(value: str, *, is_end: bool) -> int:
    if "T" in value:
        dt = datetime.fromisoformat(value).astimezone()
        return int(dt.timestamp())

    if len(value) == 10:
        day = datetime.fromisoformat(value).date()
        dt = datetime.combine(day, time.min).astimezone()
        if is_end:
            dt += timedelta(days=1)
        return int(dt.timestamp())

    dt = datetime.fromisoformat(value).astimezone()
    return int(dt.timestamp())
