import unittest
from datetime import datetime

from messages.classifier import MailClassifier
from messages.config import OverrideRules
from messages.models import Category, Message


def make_message(
    *,
    sender: str = "newsletter@example.com",
    subject: str = "Weekly digest",
    model_category: int | None = None,
    analytics: dict | None = None,
) -> Message:
    return Message(
        rowid=1,
        message_id=1,
        global_message_id=1,
        sender=sender,
        sender_name="",
        business_name="",
        business_domain="",
        business_category=None,
        subject=subject,
        mailbox_url="imap://example/INBOX",
        received_at=datetime.now().astimezone(),
        display_at=datetime.now().astimezone(),
        read=False,
        flagged=False,
        deleted=False,
        is_urgent=False,
        model_category=model_category,
        model_subcategory=None,
        model_high_impact=False,
        model_analytics=analytics or {},
    )


class ClassifierTests(unittest.TestCase):
    def test_model_category_maps_transactions(self) -> None:
        item = MailClassifier().classify(
            make_message(sender="billing@example.com", subject="Plain subject", model_category=1)
        )

        self.assertEqual(item.category, Category.TRANSACTIONS)

    def test_subject_terms_can_promote_updates(self) -> None:
        item = MailClassifier().classify(
            make_message(sender="team@example.com", subject="Weekly release notes", model_category=None)
        )

        self.assertEqual(item.category, Category.UPDATES)

    def test_override_wins_over_model_category(self) -> None:
        overrides = OverrideRules(
            senders={"person@example.com": Category.PRIMARY},
            domains={},
            subject_contains={},
        )

        item = MailClassifier(overrides).classify(
            make_message(sender="person@example.com", subject="Huge discount", model_category=3)
        )

        self.assertEqual(item.category, Category.PRIMARY)

    def test_primary_overlay_for_tsm_reason(self) -> None:
        item = MailClassifier().classify(
            make_message(
                sender="noreply@example.com",
                subject="New sign-in",
                model_category=2,
                analytics={"reasonCodes": ["ENG", "TSM"]},
            )
        )

        self.assertEqual(item.category, Category.UPDATES)
        self.assertIn(Category.PRIMARY, item.categories)

    def test_business_category_beats_stale_model_category(self) -> None:
        message = make_message(
            sender="noreply@habr.com",
            subject="Самое интересное по вашим хабам",
            model_category=0,
        )
        message = Message(
            **{
                **message.__dict__,
                "business_name": "Habr",
                "business_domain": "habr",
                "business_category": 2,
            }
        )

        item = MailClassifier().classify(message)

        self.assertEqual(item.category, Category.UPDATES)
