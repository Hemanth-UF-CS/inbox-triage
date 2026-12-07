"""Where emails come from and where drafts go.

Two backends:
  - GmailBackend hits the real Gmail API and saves drafts to the Drafts
    folder. Nothing is ever sent. A human opens the draft and clicks send.
  - LocalBackend reads .eml-ish files from a folder and writes drafts to
    another folder. Handy for trying the thing out before you trust it
    with a real inbox, and for the test suite.

Both expose the same two methods: fetch() and save_draft().
"""

import base64
import email
import os
import re
from email.message import EmailMessage
from email.policy import SMTP

from .categories import ROUTING
from .models import Email


class LocalBackend:
    """Reads .txt/.eml files from inbox_dir, writes drafts to drafts_dir."""

    def __init__(self, inbox_dir, drafts_dir):
        self.inbox_dir = inbox_dir
        self.drafts_dir = drafts_dir
        os.makedirs(drafts_dir, exist_ok=True)

    def fetch(self, limit=20):
        out = []
        names = sorted(os.listdir(self.inbox_dir))[:limit]
        for name in names:
            path = os.path.join(self.inbox_dir, name)
            if not os.path.isfile(path):
                continue
            with open(path, "r", encoding="utf-8") as handle:
                msg = email.message_from_string(handle.read())
            out.append(
                Email(
                    id=name,
                    sender=msg.get("From", "unknown"),
                    subject=msg.get("Subject", "(no subject)"),
                    body=_body_of(msg),
                )
            )
        return out

    def save_draft(self, triaged):
        folder = os.path.join(self.drafts_dir, ROUTING[triaged.category])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"reply-{triaged.email.id}")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(f"To: {triaged.email.sender}\n")
            handle.write(f"Subject: Re: {triaged.email.subject}\n")
            handle.write(f"X-Category: {triaged.category.value}\n")
            handle.write(f"X-Reason: {triaged.reasoning}\n\n")
            handle.write(triaged.reply)
        triaged.draft_location = path
        return path


class GmailBackend:
    """Real Gmail. Reads unread mail, files a draft, never sends.

    The gmail.modify token can send mail. This backend only creates drafts
    and labels messages. Review and sending happen in Gmail.
    """

    SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

    def __init__(self, service, label_prefix="Triage"):
        self.service = service
        self.label_prefix = label_prefix
        self._label_cache = {}

    def fetch(self, limit=20, query="is:unread in:inbox"):
        listing = (
            self.service.users()
            .messages()
            .list(userId="me", q=query, maxResults=limit)
            .execute()
        )
        out = []
        for ref in listing.get("messages", []):
            full = (
                self.service.users()
                .messages()
                .get(userId="me", id=ref["id"], format="full")
                .execute()
            )
            out.append(_from_gmail(full))
        return out

    def save_draft(self, triaged):
        source = triaged.email
        mime = EmailMessage(policy=SMTP)
        mime["To"] = source.sender
        mime["Subject"] = (
            source.subject if source.subject.lower().startswith("re:") else f"Re: {source.subject}"
        )
        mime.set_content(triaged.reply)

        parent_ids = _message_ids(source.message_id)
        if source.thread_id and len(parent_ids) == 1:
            parent = parent_ids[0]
            references = [ref for ref in _message_ids(source.references) if ref != parent]
            mime["In-Reply-To"] = parent
            mime["References"] = " ".join([*references, parent])

        raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
        body = {"message": {"raw": raw}}
        if mime["In-Reply-To"]:
            body["message"]["threadId"] = source.thread_id

        draft = (
            self.service.users()
            .drafts()
            .create(userId="me", body=body)
            .execute()
        )
        self._apply_label(triaged.email.id, triaged.category)
        triaged.draft_location = f"gmail-draft:{draft['id']}"
        return draft["id"]

    def _apply_label(self, message_id, category):
        name = f"{self.label_prefix}/{ROUTING[category]}"
        label_id = self._ensure_label(name)
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"addLabelIds": [label_id]},
        ).execute()

    def _ensure_label(self, name):
        if name in self._label_cache:
            return self._label_cache[name]
        existing = self.service.users().labels().list(userId="me").execute()
        for label in existing.get("labels", []):
            if label["name"] == name:
                self._label_cache[name] = label["id"]
                return label["id"]
        created = (
            self.service.users()
            .labels()
            .create(userId="me", body={"name": name})
            .execute()
        )
        self._label_cache[name] = created["id"]
        return created["id"]


def _message_ids(value):
    return re.findall(r"<[^<>@\s]+@[^<>@\s]+>", value or "")


def _from_gmail(message):
    headers = {h["name"].lower(): h["value"] for h in message["payload"]["headers"]}
    return Email(
        id=message["id"],
        thread_id=message.get("threadId"),
        sender=headers.get("from", "unknown"),
        subject=headers.get("subject", "(no subject)"),
        body=_gmail_body(message["payload"]) or message.get("snippet", ""),
        message_id=headers.get("message-id"),
        references=headers.get("references"),
    )


def _gmail_body(payload):
    """Walk the MIME tree for the first text/plain part."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data")
        if data:
            return _decode(data)
    for part in payload.get("parts", []) or []:
        found = _gmail_body(part)
        if found:
            return found
    return ""


def _decode(data):
    return base64.urlsafe_b64decode(data.ljust(len(data) + (-len(data) % 4), "=")).decode("utf-8", "replace")


def _body_of(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode("utf-8", "replace")
        return ""
    payload = msg.get_payload(decode=True)
    if payload is None:
        return msg.get_payload()
    return payload.decode("utf-8", "replace")
