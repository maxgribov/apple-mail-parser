# Apple Mail Messages Parser

Local Python parser for the Apple Mail `Envelope Index` SQLite database.

It reads message metadata from Apple Mail and returns approximate Mail-style categories:

- `primary`
- `transactions`
- `updates`
- `promotions`
- `uncategorized`

Apple Mail does not expose a stable public API for the UI category tabs. This project uses local database signals that Apple Mail stores on disk, especially per-message ML output and Apple Business Classification records. The result is intended for local automation and analysis, not as a documented Apple API.

## Requirements

- macOS with Apple Mail data present locally.
- Python 3.11+.
- Full Disk Access may be required when reading `~/Library/Mail/...` directly from Terminal or another host app.

## Locating Mail Data

Apple Mail usually stores the database here:

```text
~/Library/Mail/V*/MailData/Envelope Index
```

The CLI can auto-detect the newest `V*/MailData` directory. You can also pass the MailData directory explicitly:

```bash
python -m messages --mail-data-dir "$HOME/Library/Mail/V10/MailData"
```

Or pass the SQLite database directly:

```bash
python -m messages --db "$HOME/Library/Mail/V10/MailData/Envelope Index"
```

## CLI Examples

From this project directory:

```bash
python -m messages --category updates --from 2026-06-01 --to 2026-06-30
```

Last 20 `updates` messages from all inboxes:

```bash
python -m messages --category updates --max-results 20
```

Multiple categories:

```bash
python -m messages --category updates --category promotions --days 7
```

JSON output:

```bash
python -m messages --category transactions --from 2026-06-01 --format json
```

Include full message bodies from `.emlx` files:

```bash
python -m messages \
  --mail-data-dir "$HOME/Library/Mail/V10/MailData" \
  --category updates \
  --from 2026-06-01 \
  --to 2026-06-30 \
  --include-body \
  --format json
```

When using a copied `Envelope Index`, pass the Mail version root if `.emlx` files still live in Apple Mail's original directory:

```bash
python -m messages \
  --db ./Envelope\ Index \
  --mail-root "$HOME/Library/Mail/V10" \
  --include-body \
  --format json
```

Summary:

```bash
python -m messages --summary --days 30
```

By default, the CLI reads messages that are in account inboxes, including Gmail messages whose primary row is in `[Gmail]/All Mail` but has an `INBOX` label. To scan every mailbox, use:

```bash
python -m messages --mailbox-scope all
```

## Python API

```python
from pathlib import Path

from messages.api import QueryOptions, query_messages
from messages.models import Category

messages = query_messages(
    QueryOptions(
        mail_data_dir=Path.home() / "Library/Mail/V10/MailData",
        categories=(Category.UPDATES,),
        max_results=20,
        include_body=True,
    )
)

for item in messages:
    print(item.message.sender, item.message.subject, item.message.body_text)
```

## Database Signals

Main signals used by the classifier:

- `message_global_data.model_category` and `model_subcategory`: per-message local ML output.
- `message_global_data.model_analytics`: JSON metadata such as `score`, `senderScore`, and `reasonCodes`.
- `business_addresses.category`: per-sender/business classification.
- `business_categories.category`: fallback business-level classification.
- `businesses.address_comment` and `businesses.domain`: normalized sender/business identity.

Observed `business_* .category` mapping:

- `0` -> `primary`
- `1` -> `transactions`
- `2` -> `updates`
- `3` -> `promotions`

`message_global_data.model_category` is still used, but business classification is a stronger signal when present.

## Manual Overrides

`config/overrides.json` can pin categories by sender, domain, or subject fragment. The default file is intentionally empty; the parser should work from local Mail database signals first.

## Tests

```bash
python -m unittest discover -s tests
```
