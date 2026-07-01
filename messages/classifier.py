from __future__ import annotations

import re
from dataclasses import dataclass

from .config import OverrideRules
from .models import Category, ClassifiedMessage, Message

TRANSACTION_TERMS = (
    "invoice",
    "receipt",
    "payment",
    "paid",
    "billing",
    "bill",
    "order",
    "purchase",
    "refund",
    "shipping",
    "tracking",
    "delivery",
    "subscription",
    "booking",
    "reservation",
    "failed payment",
    "payment failed",
    "was unsuccessful",
    "счет",
    "чек",
    "оплата",
    "платеж",
    "заказ",
    "доставка",
)

UPDATE_TERMS = (
    "newsletter",
    "weekly",
    "digest",
    "changelog",
    "release",
    "release notes",
    "update",
    "notification",
    "new sign-in",
    "sign-in",
    "security alert",
    "verify",
    "verification",
    "confirm",
    "подтверд",
    "уведом",
    "новости",
    "дайджест",
    "обновлен",
    "обновите",
)

PROMOTION_TERMS = (
    "sale",
    "discount",
    "offer",
    "coupon",
    "deal",
    "special",
    "limited",
    "last chance",
    "win",
    "credits",
    "upgrade",
    "premium",
    "shop",
    "скид",
    "акци",
    "распрод",
    "купи",
    "шанс",
)

PRIMARY_TERMS = (
    "password",
    "security",
    "code",
    "otp",
    "verify",
    "verification",
    "sign-in",
    "login",
    "message",
    "reply",
    "action needed",
    "past due",
    "unpaid",
    "urgent",
    "deadline",
    "срочно",
    "парол",
    "код",
    "сообщение",
)

MODEL_CATEGORY_MAP = {
    0: Category.PRIMARY,
    1: Category.TRANSACTIONS,
    2: Category.UPDATES,
    3: Category.PROMOTIONS,
}

BUSINESS_CATEGORY_MAP = {
    0: Category.PRIMARY,
    1: Category.TRANSACTIONS,
    2: Category.UPDATES,
    3: Category.PROMOTIONS,
}


@dataclass(frozen=True)
class ClassificationOptions:
    use_model_category: bool = True
    primary_overlay: bool = True


class MailClassifier:
    def __init__(
        self,
        overrides: OverrideRules | None = None,
        options: ClassificationOptions | None = None,
    ) -> None:
        self.overrides = overrides or OverrideRules.empty()
        self.options = options or ClassificationOptions()

    def classify(self, message: Message) -> ClassifiedMessage:
        scores = {
            Category.PRIMARY: 0.0,
            Category.TRANSACTIONS: 0.0,
            Category.UPDATES: 0.0,
            Category.PROMOTIONS: 0.0,
            Category.UNCATEGORIZED: 0.0,
        }
        reasons: list[str] = []

        override = self._override(message)
        if override is not None:
            reasons.append(f"override:{override.value}")
            category = override
            primary = self._is_primary_overlay(message, category, scores, reasons)
            return ClassifiedMessage(message, category, primary, 1.0, tuple(reasons))

        if self.options.use_model_category:
            model_category = MODEL_CATEGORY_MAP.get(message.model_category)
            if model_category is not None:
                scores[model_category] += 2.0
                reasons.append(f"model_category:{message.model_category}->{model_category.value}")
            else:
                scores[Category.UNCATEGORIZED] += 0.5
                reasons.append("model_category:null")

        business_category = BUSINESS_CATEGORY_MAP.get(message.business_category)
        if business_category is not None:
            scores[business_category] += 3.0
            reasons.append(f"business_category:{message.business_category}->{business_category.value}")

        subject = normalize(message.subject)
        sender = normalize(message.sender)
        domain = sender_domain(message.sender)
        business = normalize(f"{message.business_name} {message.business_domain}")
        text = f"{sender} {domain} {business} {subject}"

        self._score_terms(text, TRANSACTION_TERMS, scores, Category.TRANSACTIONS, reasons)
        self._score_terms(text, UPDATE_TERMS, scores, Category.UPDATES, reasons)
        self._score_terms(text, PROMOTION_TERMS, scores, Category.PROMOTIONS, reasons)
        self._score_terms(text, PRIMARY_TERMS, scores, Category.PRIMARY, reasons, weight=0.45)

        reason_codes = message.model_analytics.get("reasonCodes") or []
        if "TSM" in reason_codes or message.model_high_impact or message.is_urgent:
            scores[Category.PRIMARY] += 0.7
            reasons.append("primary_signal:urgent_or_tsm")

        if message.model_category is None and max(scores.values()) < 0.9:
            category = Category.UNCATEGORIZED
        else:
            category = max(
                (Category.PRIMARY, Category.TRANSACTIONS, Category.UPDATES, Category.PROMOTIONS),
                key=lambda item: scores[item],
            )

        confidence = min(max(scores[category] / 3.0, 0.15), 1.0)
        primary = self._is_primary_overlay(message, category, scores, reasons)
        return ClassifiedMessage(message, category, primary, confidence, tuple(reasons))

    def _override(self, message: Message) -> Category | None:
        sender = message.sender.lower()
        if sender in self.overrides.senders:
            return self.overrides.senders[sender]

        domain = sender_domain(sender)
        parts = domain.split(".")
        candidates = [".".join(parts[index:]) for index in range(len(parts))]
        for candidate in candidates:
            if candidate in self.overrides.domains:
                return self.overrides.domains[candidate]

        subject = normalize(message.subject)
        for fragment, category in self.overrides.subject_contains.items():
            if fragment in subject:
                return category
        return None

    def _score_terms(
        self,
        text: str,
        terms: tuple[str, ...],
        scores: dict[Category, float],
        category: Category,
        reasons: list[str],
        *,
        weight: float = 0.7,
    ) -> None:
        matches = [term for term in terms if term in text]
        if not matches:
            return
        scores[category] += min(len(matches) * weight, 1.6)
        reasons.append(f"terms:{category.value}:{','.join(matches[:3])}")

    def _is_primary_overlay(
        self,
        message: Message,
        category: Category,
        scores: dict[Category, float],
        reasons: list[str],
    ) -> bool:
        if category == Category.PRIMARY:
            return True
        if not self.options.primary_overlay:
            return False

        subject = normalize(message.subject)
        reason_codes = message.model_analytics.get("reasonCodes") or []
        has_primary_terms = any(term in subject for term in PRIMARY_TERMS)
        is_high_impact = message.model_high_impact or message.is_urgent or "TSM" in reason_codes
        if has_primary_terms or is_high_impact:
            reasons.append("primary_overlay")
            return True
        return False


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def sender_domain(sender: str) -> str:
    if "@" not in sender:
        return sender.casefold()
    return sender.rsplit("@", 1)[1].casefold()
