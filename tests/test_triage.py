"""Tests that run without an API key or a Gmail account.

The trick is a fake Anthropic client that returns whatever we tell it to.
That lets us test parsing, routing, and the local backend end to end
without spending a token or touching the network.
"""

import os
import tempfile

import pytest

from triage.categories import Category, ROUTING
from triage.backends import LocalBackend
from triage.models import Email
from triage.org import OrgProfile
from triage.triager import Triager, _parse_classification


class FakeBlock:
    def __init__(self, text):
        self.text = text


class FakeMessage:
    def __init__(self, text):
        self.content = [FakeBlock(text)]


class FakeMessages:
    """Returns canned responses in order. First call -> classify,
    second -> draft, and so on."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeMessage(self._responses.pop(0))


class FakeClient:
    def __init__(self, responses):
        self.messages = FakeMessages(responses)


def sample_org():
    return OrgProfile(
        {
            "name": "Test Pantry",
            "signoff": "Thanks,\nTest Pantry",
            "voice": "warm and brief",
            "facts": {"hours": "9 to 5"},
            "never_say": ["never quote a dollar amount"],
        }
    )


# --- classification parsing -------------------------------------------------

def test_parse_clean_json():
    cat, reason = _parse_classification('{"category": "donation", "reason": "asks about giving"}')
    assert cat is Category.DONATION
    assert reason == "asks about giving"


def test_parse_code_fenced_json():
    raw = '```json\n{"category": "event", "reason": "asks about a drive"}\n```'
    cat, _ = _parse_classification(raw)
    assert cat is Category.EVENT


def test_parse_garbage_falls_back_to_other():
    cat, reason = _parse_classification("I think this is a volunteer email!")
    assert cat is Category.OTHER
    assert "review" in reason.lower()


def test_unknown_category_coerces_to_other():
    cat, _ = _parse_classification('{"category": "newsletter", "reason": "x"}')
    assert cat is Category.OTHER


# --- the full run -----------------------------------------------------------

def test_run_classifies_and_drafts():
    client = FakeClient(
        [
            '{"category": "volunteer", "reason": "wants to help on weekends"}',
            "Hi Dana,\n\nCome by any Saturday at 10am.\n\nThanks,\nTest Pantry",
        ]
    )
    triager = Triager(client=client, org=sample_org())
    email = Email(id="1", sender="dana@x.com", subject="help out", body="can I volunteer?")
    result = triager.run(email)

    assert result.category is Category.VOLUNTEER
    assert "Saturday" in result.reply
    assert result.reasoning == "wants to help on weekends"
    # Two API calls: one to classify, one to draft.
    assert len(client.messages.calls) == 2


def test_placeholder_in_draft_raises_review_flag():
    client = FakeClient(
        [
            '{"category": "event", "reason": "asks about date"}',
            "Hi! The drive is on [DATE - please confirm]. See you there.",
        ]
    )
    triager = Triager(client=client, org=sample_org())
    email = Email(id="2", sender="p@x.com", subject="drive?", body="when is it?")
    result = triager.run(email)
    assert any("placeholder" in note.lower() for note in result.notes)


# --- local backend round trip ----------------------------------------------

def test_local_backend_reads_and_writes():
    with tempfile.TemporaryDirectory() as root:
        inbox = os.path.join(root, "in")
        drafts = os.path.join(root, "out")
        os.makedirs(inbox)
        with open(os.path.join(inbox, "msg.eml"), "w") as handle:
            handle.write("From: a@b.com\nSubject: hi\n\nbody text here")

        backend = LocalBackend(inbox, drafts)
        emails = backend.fetch()
        assert len(emails) == 1
        assert emails[0].sender == "a@b.com"
        assert emails[0].body.strip() == "body text here"

        client = FakeClient(
            [
                '{"category": "other", "reason": "unclear"}',
                "Thanks for reaching out!",
            ]
        )
        triager = Triager(client=client, org=sample_org())
        triaged = triager.run(emails[0])
        path = backend.save_draft(triaged)

        assert os.path.exists(path)
        assert ROUTING[Category.OTHER] in path
        with open(path) as handle:
            content = handle.read()
        assert "Thanks for reaching out!" in content
        assert "X-Category: other" in content


def test_org_facts_block_formats_nicely():
    org = sample_org()
    block = org.facts_block()
    assert "hours: 9 to 5" in block


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
