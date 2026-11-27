"""Google Calendar v3 and Gmail v1 adapters behind the same interface as the mocks.

* Writes are idempotent: Calendar events get a deterministic client-supplied id;
  Gmail replies carry an X-Assistant-Idempotency header that is checked in the
  thread before sending, so a retry after a lost response never sends twice.
* 401 -> one forced token refresh; 429/5xx/timeouts -> TransientToolError (retried
  by the orchestrator); everything else -> ToolError.
"""

from __future__ import annotations

import base64
import hashlib
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any

import httpx

from app.agent.tools.base import ToolError, TransientToolError
from app.integrations.google_oauth import TokenSource

CAL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
IDEM_HEADER = "X-Assistant-Idempotency"
REPLY_HEADER = "X-Assistant-Reply-To"
_B32HEX = "0123456789abcdefghijklmnopqrstuv"


def event_id_for(key: str) -> str:
    """Calendar ids must be base32hex (a-v, 0-9), 5-1024 chars."""
    digest = hashlib.sha256(key.encode()).digest()
    bits = int.from_bytes(digest, "big")
    return "".join(_B32HEX[(bits >> (5 * i)) & 31] for i in range(40))


class _GoogleApi:
    def __init__(self, tokens: TokenSource, http: httpx.Client) -> None:
        self.tokens, self.http = tokens, http

    def _call(self, method: str, url: str, **kw: Any) -> httpx.Response:
        for attempt in (0, 1):
            headers = {"Authorization": f"Bearer {self.tokens.access_token(force_refresh=attempt == 1)}"}
            try:
                r = self.http.request(method, url, headers=headers, timeout=20, **kw)
            except httpx.TimeoutException as e:
                raise TransientToolError(f"google timeout: {e}") from e
            except httpx.HTTPError as e:
                raise TransientToolError(f"google connection error: {e}") from e
            if r.status_code == 401 and attempt == 0:
                continue
            if r.status_code == 429 or r.status_code >= 500:
                raise TransientToolError(f"google {r.status_code}")
            return r
        raise ToolError("google authorization failed; reconnect the account")


def _dt(v: dict) -> datetime:
    if "dateTime" in v:
        return datetime.fromisoformat(v["dateTime"].replace("Z", "+00:00"))
    return datetime.fromisoformat(v["date"]).replace(tzinfo=UTC)   # all-day event


def _event(e: dict) -> dict:
    return {"id": e["id"], "title": e.get("summary", "(no title)"), "start": _dt(e["start"]), "end": _dt(e["end"]),
            "attendees": [a["email"] for a in e.get("attendees", []) if "email" in a]}


class GoogleCalendar(_GoogleApi):
    def list_events(self, user_id: str, start: datetime, end: datetime) -> list[dict]:
        out, page = [], None
        while True:
            params = {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
                      "orderBy": "startTime", "maxResults": "250"}
            if page:
                params["pageToken"] = page
            r = self._call("GET", CAL, params=params)
            if r.status_code != 200:
                raise ToolError(f"calendar list failed ({r.status_code})")
            body = r.json()
            out += [_event(e) for e in body.get("items", []) if e.get("status") != "cancelled"]
            page = body.get("nextPageToken")
            if not page or len(out) > 1000:
                return out

    def create_event(self, user_id: str, *, title: str, start: datetime, end: datetime, attendees: list[str],
                     idempotency_key: str) -> dict:
        eid = event_id_for(idempotency_key)
        body = {"id": eid, "summary": title, "start": {"dateTime": start.isoformat()},
                "end": {"dateTime": end.isoformat()}, "attendees": [{"email": a} for a in attendees]}
        r = self._call("POST", CAL, params={"sendUpdates": "all"}, json=body)
        if r.status_code == 409:              # already created by an earlier attempt
            existing = self.get_event(user_id, eid)
            if existing:
                return existing
        if r.status_code not in (200, 201):
            raise ToolError(f"calendar create failed ({r.status_code})")
        return _event(r.json())

    def get_event(self, user_id: str, event_id: str) -> dict | None:
        r = self._call("GET", f"{CAL}/{event_id}")
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise ToolError(f"calendar get failed ({r.status_code})")
        e = r.json()
        return None if e.get("status") == "cancelled" else _event(e)


def _headers(msg: dict) -> dict[str, str]:
    return {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}


def _text_body(payload: dict) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"] + "==").decode("utf-8", "replace")
    for part in payload.get("parts", []) or []:
        text = _text_body(part)
        if text:
            return text
    return ""


class Gmail(_GoogleApi):
    def _get(self, message_id: str) -> dict | None:
        r = self._call("GET", f"{GMAIL}/messages/{message_id}", params={"format": "full"})
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise ToolError(f"gmail get failed ({r.status_code})")
        return r.json()

    def _inbox_dict(self, msg: dict) -> dict:
        h = _headers(msg)
        labels = msg.get("labelIds", [])
        return {"id": msg["id"], "thread_id": msg.get("threadId"), "from_addr": parseaddr(h.get("from", ""))[1],
                "reply_to": parseaddr(h.get("reply-to", ""))[1] or None, "subject": h.get("subject", ""),
                "message_id_header": h.get("message-id"), "body": _text_body(msg.get("payload", {})),
                "received_at": datetime.fromtimestamp(int(msg.get("internalDate", "0")) / 1000, UTC),
                "unread": "UNREAD" in labels, "important": "IMPORTANT" in labels}

    def search(self, user_id: str, *, since: datetime, unread_only: bool, limit: int) -> list[dict]:
        q = f"in:inbox after:{int(since.timestamp())}" + (" is:unread" if unread_only else "")
        r = self._call("GET", f"{GMAIL}/messages", params={"q": q, "maxResults": str(limit)})
        if r.status_code != 200:
            raise ToolError(f"gmail search failed ({r.status_code})")
        out = []
        for ref in r.json().get("messages", []):
            msg = self._get(ref["id"])
            if msg:
                out.append(self._inbox_dict(msg))
        return out

    def get_message(self, user_id: str, message_id: str) -> dict | None:
        msg = self._get(message_id)
        if msg is None or "SENT" in msg.get("labelIds", []) and "INBOX" not in msg.get("labelIds", []):
            return None
        return self._inbox_dict(msg)

    def _already_sent(self, thread_id: str, key: str) -> dict | None:
        r = self._call("GET", f"{GMAIL}/threads/{thread_id}",
                       params={"format": "metadata", "metadataHeaders": [IDEM_HEADER]})
        if r.status_code != 200:
            return None
        for msg in r.json().get("messages", []):
            if _headers(msg).get(IDEM_HEADER.lower()) == key:
                return msg
        return None

    def send_reply(self, user_id: str, *, in_reply_to: str, body: str, idempotency_key: str) -> dict:
        original = self.get_message(user_id, in_reply_to)
        if original is None:
            raise ToolError("original message not found")
        to = original["reply_to"] or original["from_addr"]
        subject = original["subject"] if original["subject"].lower().startswith("re:") else "Re: " + original["subject"]
        if original["thread_id"]:
            prior = self._already_sent(original["thread_id"], idempotency_key)
            if prior:
                return {"id": prior["id"], "to": to, "subject": subject}
        mime = EmailMessage()
        mime["To"], mime["Subject"] = to, subject
        if original["message_id_header"]:
            mime["In-Reply-To"] = mime["References"] = original["message_id_header"]
        mime[IDEM_HEADER], mime[REPLY_HEADER] = idempotency_key, in_reply_to
        mime.set_content(body)
        raw = base64.urlsafe_b64encode(mime.as_bytes()).decode()
        r = self._call("POST", f"{GMAIL}/messages/send", json={"raw": raw, "threadId": original["thread_id"]})
        if r.status_code != 200:
            raise ToolError(f"gmail send failed ({r.status_code})")
        return {"id": r.json()["id"], "to": to, "subject": subject}

    def get_sent(self, user_id: str, message_id: str) -> dict | None:
        msg = self._get(message_id)
        if msg is None or "SENT" not in msg.get("labelIds", []):
            return None
        h = _headers(msg)
        return {"id": msg["id"], "body": _text_body(msg.get("payload", {})).rstrip("\n"),
                "in_reply_to": h.get(REPLY_HEADER.lower())}
