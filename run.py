"""Command-line entry point.

Run it against the sample inbox to see what it does:

    python run.py --local examples/inbox examples/drafts

Or against real Gmail once you've dropped credentials.json in config/:

    python run.py --gmail

Either way it classifies, drafts, and files. It never sends. Drafts land
in the Drafts folder (Gmail) or a drafts directory (local) for a human to
review and send.
"""

import argparse
import sys

from triage import load_org
from triage.backends import GmailBackend, LocalBackend
from triage.triager import Triager


def build_backend(args):
    if args.gmail:
        # Imported lazily so the local path doesn't need google libs.
        from triage.gmail_auth import gmail_service

        return GmailBackend(gmail_service())
    return LocalBackend(args.local[0], args.local[1])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Triage a nonprofit inbox with Claude.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--gmail", action="store_true", help="use the real Gmail inbox")
    source.add_argument(
        "--local",
        nargs=2,
        metavar=("INBOX_DIR", "DRAFTS_DIR"),
        help="read emails from INBOX_DIR, write drafts to DRAFTS_DIR",
    )
    parser.add_argument("--limit", type=int, default=20, help="max emails to process")
    parser.add_argument("--config", default=None, help="path to org.yaml")
    args = parser.parse_args(argv)

    org = load_org(args.config)
    backend = build_backend(args)
    triager = Triager(org=org)

    emails = backend.fetch(limit=args.limit)
    if not emails:
        print("Nothing to triage. Inbox is clear.")
        return 0

    print(f"Triaging {len(emails)} email(s) for {org.name}...\n")
    for mail in emails:
        triaged = triager.run(mail)
        location = backend.save_draft(triaged)
        flag = "  <-- review flags: " + "; ".join(triaged.notes) if triaged.notes else ""
        print(f"[{triaged.category.value:<9}] {mail.subject[:50]}")
        print(f"            from {mail.sender}")
        print(f"            why: {triaged.reasoning}")
        print(f"            draft: {location}{flag}\n")

    print("Done. All drafts are waiting for a human to approve and send.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
