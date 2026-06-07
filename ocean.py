from __future__ import annotations

from ..http import JsonHttpClient
from ..models import EmailDraft, SendResult


class BrevoClient:
    def __init__(
        self,
        api_key: str,
        sender_email: str,
        sender_name: str,
        reply_to: str,
        base_url: str = "https://api.brevo.com",
        http: JsonHttpClient | None = None,
    ):
        self.api_key = api_key
        self.sender_email = sender_email
        self.sender_name = sender_name
        self.reply_to = reply_to
        self.base_url = base_url.rstrip("/")
        self.http = http or JsonHttpClient()

    def send(self, draft: EmailDraft) -> SendResult:
        payload = {
            "sender": {"email": self.sender_email, "name": self.sender_name},
            "replyTo": {"email": self.reply_to, "name": self.sender_name},
            "to": [{"email": draft.lead.email, "name": draft.lead.contact.full_name}],
            "subject": draft.subject,
            "htmlContent": draft.html,
            "textContent": draft.text,
            "tags": ["automated-outreach-pipeline"],
        }
        response = self.http.post_json(
            f"{self.base_url}/v3/smtp/email",
            headers={"api-key": self.api_key},
            payload=payload,
        )
        message_id = response.get("messageId") or ",".join(response.get("messageIds", []))
        return SendResult(email=draft.lead.email, status="sent", message_id=message_id)

