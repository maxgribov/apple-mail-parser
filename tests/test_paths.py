import tempfile
import unittest
from pathlib import Path

from messages.paths import resolve_database_path


class PathTests(unittest.TestCase):
    def test_resolves_mail_data_dir_to_envelope_index(self) -> None:
        mail_data_dir = Path("/tmp/MailData")

        result = resolve_database_path(mail_data_dir=mail_data_dir)

        self.assertEqual(result, mail_data_dir / "Envelope Index")

    def test_rejects_db_and_mail_data_dir_together(self) -> None:
        with self.assertRaises(ValueError):
            resolve_database_path(
                db_path=Path("/tmp/Envelope Index"),
                mail_data_dir=Path("/tmp/MailData"),
            )

    def test_resolves_explicit_db_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "Envelope Index"

            result = resolve_database_path(db_path=db_path)

            self.assertEqual(result, db_path)
