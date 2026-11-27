"""Push notifications (approval requests, reminders).

`LogPushSender` records what would be sent (dev/test). `FcmPushSender` uses the
FCM HTTP v1 API with a service account; FCM also delivers to iOS through APNs
once the APNs key is uploaded in the Firebase console.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Protocol

import httpx
import jwt

log = logging.getLogger(__name__)


@dataclass
class PushMessage:
    token: str
    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)


class PushSender(Protocol):
    def send(self, msg: PushMessage) -> bool: ...


class LogPushSender:
    def __init__(self) -> None:
        self.sent: list[PushMessage] = []

    def send(self, msg: PushMessage) -> bool:
        self.sent.append(msg)
        log.info("push -> %s…: %s", msg.token[:8], msg.title)
        return True


class FcmPushSender:
    SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

    def __init__(self, service_account_path: str, http: httpx.Client) -> None:
        with open(service_account_path) as f:
            self.sa = json.load(f)
        self.http = http
        self._token, self._exp = "", 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._exp - 60:
            return self._token
        now = int(time.time())
        assertion = jwt.encode({"iss": self.sa["client_email"], "scope": self.SCOPE, "aud": self.sa["token_uri"],
                                "iat": now, "exp": now + 3600}, self.sa["private_key"], algorithm="RS256")
        r = self.http.post(self.sa["token_uri"], data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}, timeout=10)
        r.raise_for_status()
        self._token, self._exp = r.json()["access_token"], now + r.json().get("expires_in", 3600)
        return self._token

    def send(self, msg: PushMessage) -> bool:
        url = f"https://fcm.googleapis.com/v1/projects/{self.sa['project_id']}/messages:send"
        try:
            r = self.http.post(url, headers={"Authorization": f"Bearer {self._access_token()}"}, timeout=10, json={
                "message": {"token": msg.token, "notification": {"title": msg.title, "body": msg.body},
                            "data": msg.data}})
        except httpx.HTTPError:
            log.exception("FCM send failed")
            return False
        return r.status_code == 200
