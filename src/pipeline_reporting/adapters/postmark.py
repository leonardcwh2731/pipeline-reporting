"""Postmark email adapter: sends the frozen report HTML through Postmark's REST API.

Never used by the demo or tests (they use `report.MockSender`). Reads settings from env only.
Postmark bills per email sent; nothing is charged for a request it rejects.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Optional

POSTMARK_URL = "https://api.postmarkapp.com/email"


class PostmarkSender:
    """`EmailSender` backed by Postmark. Token from POSTMARK_SERVER_TOKEN."""

    def __init__(self, token: Optional[str] = None, from_email: Optional[str] = None,
                 message_stream: str = "outbound") -> None:
        self.token = token or os.environ.get("POSTMARK_SERVER_TOKEN", "")
        self.from_email = from_email or os.environ.get("POSTMARK_FROM_EMAIL", "")
        self.message_stream = message_stream
        if not self.token or not self.from_email:
            raise RuntimeError("set POSTMARK_SERVER_TOKEN and POSTMARK_FROM_EMAIL")

    def payload(self, to: str, subject: str, html: str) -> dict:
        """The JSON body Postmark expects. The HTML is sent exactly as stored."""
        return {"From": self.from_email, "To": to, "Subject": subject, "HtmlBody": html,
                "MessageStream": self.message_stream, "TrackOpens": True,
                "Tag": "weekly-report"}

    def send(self, to: str, subject: str, html: str) -> str:
        """Send one email and return Postmark's MessageID."""
        req = urllib.request.Request(
            POSTMARK_URL, data=json.dumps(self.payload(to, subject, html)).encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json",
                     "X-Postmark-Server-Token": self.token}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (fixed https URL)
            body = json.loads(resp.read().decode("utf-8"))
        if body.get("ErrorCode"):
            raise RuntimeError(f"Postmark error {body['ErrorCode']}: {body.get('Message')}")
        return str(body["MessageID"])
