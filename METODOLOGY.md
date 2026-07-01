# Classification Methodology

This document describes how `mail-categories-parser` reads Apple Mail data and assigns approximate Mail-style categories.

Apple Mail categories are not exposed through a public API. The parser reconstructs them from local SQLite tables in `Envelope Index`. The result is an approximation based on observed Apple Mail database signals.

## Data Source

The primary database is:

```text
~/Library/Mail/V*/MailData/Envelope Index
```

The CLI accepts either:

- `--mail-data-dir /path/to/MailData`
- `--db /path/to/Envelope Index`

If neither is provided, the parser searches `~/Library/Mail/V*/MailData` and uses the newest version directory containing `Envelope Index`.

## Core Tables

### `messages`

Main per-message table.

Fields used:

- `ROWID` - internal message row id.
- `message_id` - message id used by Mail.
- `global_message_id` - joins to `message_global_data.ROWID`.
- `sender` - joins to `addresses.ROWID`.
- `subject` - joins to `subjects.ROWID`.
- `mailbox` - joins to `mailboxes.ROWID`.
- `display_date` / `date_received` - timestamps used for sorting and period filtering.
- `read`, `flagged`, `deleted`, `is_urgent` - message state signals.

### `message_global_data`

Apple Mail ML/category metadata.

Join:

```sql
message_global_data.ROWID = messages.global_message_id
```

Fields used:

- `model_category` - per-message ML category.
- `model_subcategory` - internal ML subtype.
- `category_model_version` - stored category model version.
- `category_is_temporary` - whether the classification appears temporary.
- `model_high_impact` - importance signal.
- `model_analytics` - JSON payload with values such as `score`, `senderScore`, `reasonCodes`, `modelVersion`, `finalRuleVersion`.

Observed `model_category` mapping:

| `model_category` | Meaning used by parser |
|---:|---|
| `0` | `primary` signal |
| `1` | `transactions` signal |
| `2` | `updates` signal |
| `3` | `promotions` signal |
| `NULL` | `uncategorized` signal |

Important caveat: `model_category` alone does not fully match Apple Mail UI tabs. It is a useful signal, but not the final answer.

### `addresses`

Sender identity table.

Join:

```sql
addresses.ROWID = messages.sender
```

Fields used:

- `address` - sender email address.
- `comment` - display name/comment known to Mail.

### `subjects`

Subject lookup table.

Join:

```sql
subjects.ROWID = messages.subject
```

Fields used:

- `subject` - normalized subject text.

### `mailboxes`

Mailbox metadata.

Join:

```sql
mailboxes.ROWID = messages.mailbox
```

Fields used:

- `url` - account mailbox URL.

The parser uses mailbox URLs to filter `INBOX` messages.

### `.emlx` message files

`Envelope Index` contains message metadata, not the full body.

When `include_body` / `--include-body` is enabled, the parser reads `.emlx` files from the Apple Mail version root:

```text
~/Library/Mail/V*/.../Messages/<messages.ROWID>.emlx
```

The observed link is:

```text
messages.ROWID == .emlx filename stem
```

The `.emlx` file starts with a byte-count line followed by the RFC822/MIME message. The parser removes the byte-count line, parses the MIME payload with Python's standard `email` package, skips attachments, and extracts:

- `body_text` from `text/plain` parts.
- `body_html` from `text/html` parts.
- text fallback generated from HTML when no plain text part exists.
- `emlx_path` for traceability.

### `labels`

Many-to-many labels for messages.

Fields used:

- `message_id` - references `messages.ROWID`.
- `mailbox_id` - references `mailboxes.ROWID`.

This table is essential for Gmail. In Apple Mail, a Gmail message may have its primary `messages.mailbox` set to `[Gmail]/All Mail`, while the actual Inbox membership is represented by an `INBOX` label.

### `businesses`

Apple Business Classification entity table.

Fields used:

- `ROWID` - business id.
- `address_comment` - normalized business/display name.
- `domain` - normalized domain/business identifier.
- `localized_brand_name` - optional brand name.

### `business_addresses`

Maps sender addresses to business entities.

Joins:

```sql
business_addresses.address = addresses.ROWID
business_addresses.business = businesses.ROWID
```

Fields used:

- `category` - sender/business category when available.
- `last_modified`
- `last_bcs_sync`

This is the strongest signal for many Apple Mail UI categories.

### `business_categories`

Fallback category for a business entity.

Join:

```sql
business_categories.business = businesses.ROWID
```

Fields used:

- `category`

The parser uses:

```sql
COALESCE(business_addresses.category, business_categories.category)
```

## Business Category Mapping

Observed mapping:

| Business category | Parser category |
|---:|---|
| `0` | `primary` |
| `1` | `transactions` |
| `2` | `updates` |
| `3` | `promotions` |

The business category is weighted more strongly than `message_global_data.model_category` because it better explains cases where the stored per-message ML category does not match the Mail UI category.

## Mailbox Filtering

Default mailbox scope is:

```text
inbox
```

This approximates Apple Mail's "All Inboxes" view.

A message is considered part of inbox scope if either:

1. Its primary mailbox URL ends with `/INBOX`.
2. It has a label whose mailbox URL ends with `/INBOX`.

The second rule handles Gmail-style storage, where the base row may live in `[Gmail]/All Mail` but the message has an `INBOX` label.

To scan every mailbox, use:

```bash
--mailbox-scope all
```

Deleted messages are excluded by default:

```sql
messages.deleted = 0
```

Use `--include-deleted` to disable that exclusion.

## Period Filtering

The parser filters by:

```sql
COALESCE(messages.display_date, messages.date_received)
```

Supported CLI options:

- `--today`
- `--days N`
- `--from YYYY-MM-DD`
- `--to YYYY-MM-DD`
- ISO-like datetime strings for `--from` / `--to`

Filtering semantics:

- `--from` is inclusive.
- `--to` is exclusive internally.
- Date-only `--to YYYY-MM-DD` includes the entire specified day by converting it to the next local midnight.

Example:

```bash
--from 2026-06-01 --to 2026-06-30
```

means:

```text
2026-06-01 00:00:00 <= message_date < 2026-07-01 00:00:00
```

## Timestamp Handling

Recent Mail V10 databases may store `display_date` and `date_received` as Unix timestamps. Older Mail data can use Apple's epoch, starting at `2001-01-01`.

The parser detects timestamp range and converts both formats to local datetimes.

## Classification Pipeline

For each message:

1. Read raw message metadata from SQLite.
2. Read sender and subject lookup values.
3. Read business classification for sender.
4. Parse `model_analytics` JSON.
5. Apply optional manual overrides.
6. Score category signals.
7. Pick the highest-scoring base category.
8. Compute whether the message should also appear in `primary` as an overlay.
9. Optionally read `.emlx` message bodies after category filtering and result limiting.

## Signal Priority

### 1. Manual Overrides

Overrides are optional and live in:

```text
config/overrides.json
```

Supported override types:

- exact sender email
- sender domain
- subject substring

Overrides win over all computed signals. The default file is empty.

### 2. Business Category

`business_addresses.category` / `business_categories.category` is the strongest database-derived category signal.

Current weight:

```text
3.0
```

### 3. Model Category

`message_global_data.model_category` is the next signal.

Current weight:

```text
2.0
```

### 4. Keyword Signals

The parser scores sender, business identity, domain, and subject text against keyword groups:

- transaction terms
- update terms
- promotion terms
- primary terms

These terms are intentionally weaker than database signals and are mainly used when category metadata is missing or ambiguous.

### 5. Primary Overlay

`primary` is treated as both:

1. A base category.
2. An overlay for important messages from other categories.

A non-primary message can also appear in `primary` when it has explicit importance signals, for example:

- `message_global_data.model_high_impact`
- `messages.is_urgent`
- `model_analytics.reasonCodes` containing `TSM`
- subject terms such as verification, sign-in, security, action needed, past due, unpaid

The parser does not treat stale `model_category=0` alone as sufficient for a primary overlay if business classification points to another category.

## Output Categories

A classified item has:

- `category` - the base category.
- `categories` - all categories where it should appear, including `primary` overlay.
- `primary` - boolean overlay flag.
- `confidence` - simple score-derived confidence.
- `reasons` - debug strings explaining which signals fired.

JSON output includes raw model/business fields so callers can inspect classification decisions.

When body loading is enabled, JSON output also includes:

- `body_text`
- `body_html`
- `emlx_path`

## Known Limitations

- Apple does not document these tables or category values.
- Category behavior can change across macOS/Mail versions.
- `model_category` is not a stable one-to-one UI tab mapping.
- Business classification appears to be local and may differ between machines or accounts.
- The parser does not read message bodies; it uses metadata only.
- The parser approximates Apple Mail UI behavior and should not be treated as an official Apple Mail API.
