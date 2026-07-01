import tempfile
import unittest
from pathlib import Path

from messages.body import EmlxBodyStore, read_emlx_message_bytes


class BodyTests(unittest.TestCase):
    def test_reads_declared_emlx_message_bytes(self) -> None:
        message = b"Subject: Test\n\nHello"
        raw = str(len(message)).encode() + b"\n" + message + b"\n<?xml version='1.0'?>"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "1.emlx"
            path.write_bytes(raw)

            result = read_emlx_message_bytes(path)

            self.assertEqual(result, message)

    def test_loads_text_body_by_rowid(self) -> None:
        message = b"Subject: Test\nContent-Type: text/plain; charset=utf-8\n\nHello body"
        raw = str(len(message)).encode() + b"\n" + message
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "42.emlx"
            path.write_bytes(raw)

            body = EmlxBodyStore(Path(tmp)).load(42)

            self.assertIsNotNone(body)
            self.assertEqual(body.text, "Hello body")
