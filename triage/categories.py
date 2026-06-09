"""The buckets we sort incoming mail into.

Kept deliberately small. A volunteer coordinator does not need fifteen
labels, they need four that map to who actually handles the email.
"""

from enum import Enum


class Category(str, Enum):
    VOLUNTEER = "volunteer"
    DONATION = "donation"
    EVENT = "event"
    OTHER = "other"

    @classmethod
    def from_text(cls, raw):
        """Coerce whatever the model handed back into a known category.

        We never want a typo or some creative answer from the model to
        crash the run, so anything we don't recognise falls through to
        OTHER and a human looks at it.
        """
        cleaned = (raw or "").strip().lower()
        for member in cls:
            if member.value == cleaned:
                return member
        return cls.OTHER


# Where each bucket should end up. The triage tool doesn't send anything,
# it just files the draft and tags it so the right person can find it.
ROUTING = {
    Category.VOLUNTEER: "Volunteers",
    Category.DONATION: "Donations",
    Category.EVENT: "Events",
    Category.OTHER: "Needs-Review",
}
