from __future__ import annotations

from dataclasses import dataclass
from email import policy
from email.message import EmailMessage, Message as EmailBaseMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path


@dataclass(frozen=True)
class MessageBody:
    text: str | None
    html: str | None
    emlx_path: Path


class EmlxBodyStore:
    def __init__(self, mail_root: Path | None) -> None:
        self.mail_root = mail_root
        self._index: dict[int, Path] | None = None

    def load(self, rowid: int) -> MessageBody | None:
        if self.mail_root is None or not self.mail_root.exists():
            return None

        path = self._paths_by_rowid().get(rowid)
        if path is None:
            return None

        raw_message = read_emlx_message_bytes(path)
        message = BytesParser(policy=policy.default).parsebytes(raw_message)
        text, html = extract_message_bodies(message)
        if text is None and html is not None:
            text = html_to_text(html)
        return MessageBody(text=text, html=html, emlx_path=path)

    def _paths_by_rowid(self) -> dict[int, Path]:
        if self._index is not None:
            return self._index

        index: dict[int, Path] = {}
        for path in self.mail_root.rglob("*.emlx"):
            stem = path.name.split(".", 1)[0]
            if stem.isdigit():
                index[int(stem)] = path
        self._index = index
        return index


def read_emlx_message_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    first_newline = raw.find(b"\n")
    if first_newline == -1:
        return raw

    first_line = raw[:first_newline].strip()
    if not first_line.isdigit():
        return raw

    declared_length = int(first_line)
    start = first_newline + 1
    message_bytes = raw[start : start + declared_length]
    return message_bytes or raw[start:]


def extract_message_bodies(message: EmailBaseMessage) -> tuple[str | None, str | None]:
    text_parts: list[str] = []
    html_parts: list[str] = []

    if isinstance(message, EmailMessage):
        for part in message.walk():
            if part.is_multipart():
                continue
            if part.get_content_disposition() == "attachment":
                continue

            content_type = part.get_content_type()
            if content_type not in {"text/plain", "text/html"}:
                continue

            try:
                content = part.get_content()
            except LookupError:
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                content = payload.decode(part.get_content_charset() or "utf-8", errors="replace")

            if not isinstance(content, str):
                continue
            if content_type == "text/plain":
                text_parts.append(content)
            elif content_type == "text/html":
                html_parts.append(content)

    text = "\n\n".join(part.strip() for part in text_parts if part.strip()) or None
    html = "\n\n".join(part.strip() for part in html_parts if part.strip()) or None
    return text, html


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._ignored_depth = 0

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        text = data.strip()
        if text:
            self.parts.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"head", "style", "script", "noscript"}:
            self._ignored_depth += 1
            return
        if tag in {"br", "p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"head", "style", "script", "noscript"} and self._ignored_depth:
            self._ignored_depth -= 1


def html_to_text(html: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(html)
    text = " ".join(parser.parts)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())
