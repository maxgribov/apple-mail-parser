from __future__ import annotations

from pathlib import Path


ENVELOPE_INDEX_NAME = "Envelope Index"


def resolve_database_path(
    *,
    db_path: Path | None = None,
    mail_data_dir: Path | None = None,
) -> Path:
    if db_path is not None and mail_data_dir is not None:
        raise ValueError("--db and --mail-data-dir cannot be used together")

    if db_path is not None:
        return db_path.expanduser()

    if mail_data_dir is not None:
        return mail_data_dir.expanduser() / ENVELOPE_INDEX_NAME

    default_mail_data = find_default_mail_data_dir()
    if default_mail_data is None:
        raise FileNotFoundError(
            "Could not find Apple MailData automatically. Pass --mail-data-dir or --db."
        )
    return default_mail_data / ENVELOPE_INDEX_NAME


def resolve_mail_root_path(
    *,
    db_path: Path | None = None,
    mail_data_dir: Path | None = None,
    mail_root: Path | None = None,
) -> Path | None:
    if mail_root is not None:
        return mail_root.expanduser()

    if mail_data_dir is not None:
        return mail_data_dir.expanduser().parent

    if db_path is not None:
        expanded_db_path = db_path.expanduser()
        if expanded_db_path.parent.name == "MailData":
            return expanded_db_path.parent.parent
        return None

    default_mail_data = find_default_mail_data_dir()
    return default_mail_data.parent if default_mail_data is not None else None


def find_default_mail_data_dir() -> Path | None:
    mail_root = Path.home() / "Library" / "Mail"
    if not mail_root.exists():
        return None

    candidates = []
    for version_dir in mail_root.glob("V*"):
        mail_data_dir = version_dir / "MailData"
        envelope_index = mail_data_dir / ENVELOPE_INDEX_NAME
        if envelope_index.exists():
            candidates.append(mail_data_dir)

    return max(candidates, key=_mail_version_key) if candidates else None


def _mail_version_key(path: Path) -> int:
    version = path.parent.name
    if version.startswith("V") and version[1:].isdigit():
        return int(version[1:])
    return -1
