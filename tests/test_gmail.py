import base64
from email import policy
from email.parser import BytesParser
from unittest.mock import Mock

from triage.backends import GmailBackend, _from_gmail
from triage.categories import Category
from triage.models import Triaged


def test_gmail_draft_preserves_thread_headers_and_only_creates_drafts():
    source = _from_gmail({
        "id": "original",
        "threadId": "thread-1",
        "payload": {
            "mimeType": "text/plain",
            "body": {"data": "SGk"},
            "headers": [
                {"name": "From", "value": "Sender <sender@example.invalid>"},
                {"name": "Subject", "value": "Re: Bonjour"},
                {"name": "Message-ID", "value": "<parent@example.invalid>"},
                {"name": "References", "value": "<first@example.invalid>"},
            ],
        },
    })
    assert source.body == "Hi"
    service = Mock()
    users = service.users.return_value
    drafts = users.drafts.return_value
    drafts.create.return_value.execute.return_value = {"id": "new-draft"}
    backend = GmailBackend(service)
    backend._apply_label = Mock()

    assert backend.save_draft(Triaged(source, Category.OTHER, "Merci, à bientôt.")) == "new-draft"
    message = drafts.create.call_args.kwargs["body"]["message"]
    mime = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(message["raw"]))
    assert message["threadId"] == "thread-1"
    assert mime["In-Reply-To"] == "<parent@example.invalid>"
    assert mime["References"] == "<first@example.invalid> <parent@example.invalid>"
    assert mime["Subject"] == "Re: Bonjour"
    assert mime.get_content().strip() == "Merci, à bientôt."
    assert [name for name, _, _ in users.mock_calls] == [
        "drafts", "drafts().create", "drafts().create().execute"
    ]


def test_gmail_draft_without_parent_message_id_uses_standalone_draft():
    source = _from_gmail({
        "id": "original",
        "threadId": "thread-1",
        "snippet": "HTML-only preview",
        "payload": {"mimeType": "text/html", "headers": []},
    })
    assert source.body == "HTML-only preview"
    service = Mock()
    drafts = service.users.return_value.drafts.return_value
    drafts.create.return_value.execute.return_value = {"id": "new-draft"}
    backend = GmailBackend(service)
    backend._apply_label = Mock()

    backend.save_draft(Triaged(source, Category.OTHER, "Thank you."))
    message = drafts.create.call_args.kwargs["body"]["message"]
    assert "threadId" not in message
