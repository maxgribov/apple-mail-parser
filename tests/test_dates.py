import unittest

from messages.dates import mail_timestamp_to_datetime


class DateTests(unittest.TestCase):
    def test_mail_timestamp_accepts_unix_timestamp(self) -> None:
        value = mail_timestamp_to_datetime(1782836553)

        self.assertIsNotNone(value)
        self.assertEqual(value.year, 2026)

    def test_mail_timestamp_accepts_apple_epoch_timestamp(self) -> None:
        value = mail_timestamp_to_datetime(804529353)

        self.assertIsNotNone(value)
        self.assertEqual(value.year, 2026)
