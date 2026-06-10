"""Talks to Claude. One call classifies, one call drafts a reply.

I split these into two calls on purpose. Classification wants a tight,
cheap, deterministic answer; drafting wants room to actually write. Doing
them separately also means a bad draft never poisons the routing label.
"""

import json
import os

from anthropic import Anthropic

from .categories import Category
from .models import Email, Triaged


MODEL = "claude-sonnet-4-6"


# Keep the classifier blunt. We ask for JSON and nothing else so we can
# parse it without guessing. The reason field is for the human reviewer,
# not for us.
_CLASSIFY_PROMPT = """You sort incoming email for a small nonprofit's shared inbox.

Pick exactly one category:
- volunteer: someone wants to volunteer, asks about signing up, hours, or roles
- donation: questions about giving money, tax receipts, recurring gifts, refunds
- event: questions about an event, RSVPs, schedule, location, tickets
- other: anything else, including spam, press, vendors, or unclear messages

Reply with JSON only, no prose, in this exact shape:
{{"category": "<one of the four>", "reason": "<one short sentence>"}}

Email
From: {sender}
Subject: {subject}
Body:
{body}"""


_DRAFT_PROMPT = """You are drafting a reply on behalf of {org_name}.

Write it the way the organization would: {voice}. This is a draft a
staff member will read and approve before it goes out, so don't promise
anything you can't back up and don't invent specifics. If you genuinely
need information the org hasn't given you, leave a clearly marked
placeholder in [SQUARE BRACKETS] for the staffer to fill in.

Things you can rely on as true:
{facts}

{never_say_block}

Sign off as:
{signoff}

Write only the body of the reply. No subject line, no "here's a draft"
preamble. Reply to this message:

From: {sender}
Subject: {subject}
Body:
{body}"""


class Triager:
    def __init__(self, client=None, model=MODEL, org=None):
        # Falls back to the ANTHROPIC_API_KEY env var, which is how the
        # free-tier credits get wired in.
        self.client = client or Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
        self.model = model
        self.org = org

    def classify(self, email: Email):
        prompt = _CLASSIFY_PROMPT.format(
            sender=email.sender,
            subject=email.subject,
            body=email.short(),
        )
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        text = resp.content[0].text.strip()
        category, reason = _parse_classification(text)
        return category, reason

    def draft(self, email: Email, category: Category):
        org = self.org
        never = ""
        if org and org.dont:
            bullets = "\n".join(f"- {item}" for item in org.dont)
            never = "Never say or imply any of the following:\n" + bullets

        prompt = _DRAFT_PROMPT.format(
            org_name=org.name if org else "the organization",
            voice=org.voice if org else "warm and brief",
            facts=org.facts_block() if org else "(none)",
            never_say_block=never,
            signoff=org.signoff if org else "Thanks,\nThe Team",
            sender=email.sender,
            subject=email.subject,
            body=email.short(900),
        )
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.content[0].text.strip()

    def run(self, email: Email):
        category, reason = self.classify(email)
        reply = self.draft(email, category)
        triaged = Triaged(
            email=email,
            category=category,
            reply=reply,
            reasoning=reason,
        )
        if "[" in reply and "]" in reply:
            triaged.notes.append("Draft contains placeholders to fill in.")
        return triaged


def _parse_classification(text):
    """Pull category + reason out of the model's JSON.

    The model is well-behaved here, but I've seen it occasionally wrap the
    JSON in a code fence or add a stray line, so we strip fences and grab
    the first balanced object rather than trusting json.loads on the raw
    string.
    """
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        # drop a leading "json" language tag if present
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    try:
        data = json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        return Category.OTHER, "Could not parse classifier output; routed for review."
    return Category.from_text(data.get("category")), data.get("reason", "")
