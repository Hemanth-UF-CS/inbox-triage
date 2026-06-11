"""Builds an authenticated Gmail service object.

Pulled out of backends.py so the backend stays testable without dragging
the whole Google auth stack into every import. This is the one piece that
needs real credentials on disk.
"""

import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from .backends import GmailBackend


def gmail_service(credentials_path="config/credentials.json", token_path="config/token.json"):
    """Run the OAuth flow (first time) or refresh a saved token.

    The first run pops a browser window for the org's inbox owner to grant
    access. After that the token is cached and refreshed silently.
    """
    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, GmailBackend.SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                credentials_path, GmailBackend.SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(token_path, "w", encoding="utf-8") as handle:
            handle.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)
