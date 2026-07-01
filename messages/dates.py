from __future__ import annotations

from datetime import datetime, timezone

APPLE_EPOCH_OFFSET = 978_307_200
MIN_REASONABLE_UNIX = 946_684_800
MAX_REASONABLE_UNIX = 4_102_444_800


def mail_timestamp_to_datetime(value: int | float | None) -> datetime | None:
    if value is None:
        return None

    timestamp = float(value)
    if timestamp <= 0:
        return None

    # Current V10 samples store Unix timestamps directly. Older Mail stores
    # seconds from 2001-01-01; detect those by range instead of hardcoding.
    if MIN_REASONABLE_UNIX <= timestamp <= MAX_REASONABLE_UNIX:
        unix_timestamp = timestamp
    else:
        unix_timestamp = timestamp + APPLE_EPOCH_OFFSET

    return datetime.fromtimestamp(unix_timestamp, tz=timezone.utc).astimezone()
