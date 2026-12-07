"""A plain container for one email as it moves through the pipeline."""

from dataclasses import dataclass, field
from typing import Optional

from .categories import Category


@dataclass
class Email:
    """An incoming message, before we've touched it."""

    id: str
    sender: str
    subject: str
    body: str
    thread_id: Optional[str] = None
    message_id: Optional[str] = None
    references: Optional[str] = None

    def short(self, limit=600):
        """Trim the body for prompting. Most of these emails are a
        paragraph or two; the long ones are usually a forwarded chain
        and the first 600 chars carry the actual ask."""
        body = self.body.strip()
        if len(body) <= limit:
            return body
        return body[:limit].rsplit(" ", 1)[0] + " [...]"


@dataclass
class Triaged:
    """An email after classification, with a draft reply attached."""

    email: Email
    category: Category
    reply: str
    reasoning: str = ""
    # Filled in once the draft has actually been filed somewhere.
    draft_location: Optional[str] = None
    notes: list = field(default_factory=list)
