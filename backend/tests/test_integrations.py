"""External integrations against simulated HTTP endpoints: Firebase, Google OAuth/Calendar/Gmail,
App Store and Google Play verification, store webhooks, and the LLM adapters."""

from __future__ import annotations

import base64
import json
import re
import time
from datetime import UTC, datetime, timedelta
from email import message_from_bytes
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import models as m
from app.auth import FirebaseTokenVerifier
from app.errors import Unauthorized
from app.integrations.google_oauth import FEATURE_SCOPES
from app.providers.google import Gmail, GoogleCalendar
from app.services.subscriptions import AppStoreVerifier, GooglePlayVerifier, InvalidPurchase
from tests.conftest import DEMO_NOW, auth, make_ctx, setup_user


def _name(cn: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def _cert(subject_key, issuer_key, subject: str, issuer: str, ca: bool, hash_alg=None) -> x509.Certificate:
    now = datetime.now(UTC)
    return (x509.CertificateBuilder().subject_name(_name(subject)).issuer_name(_name(issuer))
            .public_key(subject_key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
            .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
            .sign(issuer_key, hash_alg or hashes.SHA256()))


# ----------------------------------------------------------------------------- Firebase

class TestFirebase:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert = _cert(key, key, "firebase", "firebase", ca=False)
    pem = cert.public_bytes(serialization.Encoding.PEM).decode()

    def verifier(self, calls: list | None = None):
        def handler(req: httpx.Request) -> httpx.Response:
            if calls is not None:
                calls.append(req)
            return httpx.Response(200, json={"kid1": self.pem}, headers={"cache-control": "public, max-age=3600"})
        return FirebaseTokenVerifier("my-project", httpx.Client(transport=httpx.MockTransport(handler)))

    def token(self, **over) -> str:
        now = int(time.time())
        claims = {"iss": "https://securetoken.google.com/my-project", "aud": "my-project", "sub": "uid-1",
                  "iat": now, "exp": now + 3600, "auth_time": now, "email": "a@b.com", "email_verified": True,
                  "firebase": {"sign_in_provider": "google.com"}, **over}
        return jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": over.pop("kid", "kid1")})

    def test_valid_token(self):
        calls: list = []
        v = self.verifier(calls)
        ident = v.verify(self.token())
        assert (ident.uid, ident.email, ident.sign_in_provider) == ("uid-1", "a@b.com", "google.com")
        v.verify(self.token())
        assert len(calls) == 1      # signing keys cached

    @pytest.mark.parametrize("over", [{"aud": "other-project"}, {"iss": "https://evil"},
                                      {"exp": int(time.time()) - 600}, {"sub": ""}])
    def test_rejects_bad_claims(self, over):
        with pytest.raises(Unauthorized):
            self.verifier().verify(self.token(**over))

    def test_rejects_other_key_and_alg(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        forged = jwt.encode({"sub": "x"}, other, algorithm="RS256", headers={"kid": "kid1"})
        with pytest.raises(Unauthorized):
            self.verifier().verify(forged)
        with pytest.raises(Unauthorized):
            self.verifier().verify(jwt.encode({"sub": "x"}, "secret", algorithm="HS256", headers={"kid": "kid1"}))


# ----------------------------------------------------------------------------- Google

class FakeGoogle:
    """Simulates Google's token, Calendar and Gmail endpoints."""

    def __init__(self) -> None:
        self.events: dict[str, dict] = {}
        self.inbox = {"m1": {"id": "m1", "threadId": "t1", "labelIds": ["INBOX", "UNREAD", "IMPORTANT"],
                             "internalDate": str(int((DEMO_NOW - timedelta(hours=1)).timestamp() * 1000)),
                             "payload": {"mimeType": "text/plain", "headers": [
                                 {"name": "From", "value": "Priya <priya@acme.example>"},
                                 {"name": "Subject", "value": "URGENT: redlines"},
                                 {"name": "Message-ID", "value": "<abc@acme>"}],
                                 "body": {"data": base64.urlsafe_b64encode(b"Can we get on a call?").decode()}}}}
        self.sent: dict[str, dict] = {}
        self.access_tokens = {"at1"}
        self.fail_next_401 = False
        self.revoked: list[str] = []
        self.refresh_ok = True
        self.calls: list[str] = []

    def handler(self, req: httpx.Request) -> httpx.Response:
        url, path = str(req.url), req.url.path
        self.calls.append(f"{req.method} {path}")
        if url.startswith("https://oauth2.googleapis.com/token"):
            form = parse_qs(req.content.decode())
            if form["grant_type"] == ["authorization_code"]:
                assert form["code"] == ["good-code"] and form["code_verifier"]
                idt = jwt.encode({"email": "alice@gmail.com"}, "x", algorithm="HS256")
                return httpx.Response(200, json={"access_token": "at1", "refresh_token": "rt1", "expires_in": 3600,
                                                 "scope": " ".join(["openid", "email", *FEATURE_SCOPES["calendar"],
                                                                    *FEATURE_SCOPES["email"]]), "id_token": idt})
            if not self.refresh_ok:
                return httpx.Response(400, json={"error": "invalid_grant"})
            assert form["refresh_token"] == ["rt1"]
            self.access_tokens.add("at2")
            return httpx.Response(200, json={"access_token": "at2", "expires_in": 3600})
        if url.startswith("https://oauth2.googleapis.com/revoke"):
            self.revoked.append(parse_qs(req.content.decode())["token"][0])
            return httpx.Response(200)
        token = req.headers.get("authorization", "").removeprefix("Bearer ")
        if self.fail_next_401 or token not in self.access_tokens:
            self.fail_next_401 = False
            return httpx.Response(401)
        if "calendar/v3" in url:
            return self._calendar(req)
        return self._gmail(req)

    def _calendar(self, req):
        parts = req.url.path.rstrip("/").split("/")
        if req.method == "POST":
            body = json.loads(req.content)
            if body["id"] in self.events:
                return httpx.Response(409)
            self.events[body["id"]] = {**body, "status": "confirmed"}
            return httpx.Response(200, json=self.events[body["id"]])
        if parts[-1] == "events":
            return httpx.Response(200, json={"items": list(self.events.values())})
        e = self.events.get(parts[-1])
        return httpx.Response(200, json=e) if e else httpx.Response(404)

    def _gmail(self, req):
        path = req.url.path
        if path.endswith("/messages") and req.method == "GET":
            return httpx.Response(200, json={"messages": [{"id": k} for k in self.inbox]})
        if path.endswith("/messages/send"):
            body = json.loads(req.content)
            mime = message_from_bytes(base64.urlsafe_b64decode(body["raw"]))
            mid = f"s{len(self.sent) + 1}"
            self.sent[mid] = {"id": mid, "threadId": body["threadId"], "labelIds": ["SENT"], "mime": mime,
                              "payload": {"mimeType": "text/plain",
                                          "headers": [{"name": k, "value": v} for k, v in mime.items()],
                                          "body": {"data": base64.urlsafe_b64encode(
                                              mime.get_payload(decode=True)).decode()}}}
            return httpx.Response(200, json={"id": mid})
        if "/threads/" in path:
            msgs = [self.inbox["m1"]] + [s for s in self.sent.values() if s["threadId"] == "t1"]
            return httpx.Response(200, json={"messages": [{k: v for k, v in x.items() if k != "mime"} for x in msgs]})
        mid = path.split("/")[-1]
        msg = self.inbox.get(mid) or self.sent.get(mid)
        return httpx.Response(200, json={k: v for k, v in msg.items() if k != "mime"}) if msg else httpx.Response(404)


@pytest.fixture
def google():
    fake = FakeGoogle()
    ctx = make_ctx(http=httpx.Client(transport=httpx.MockTransport(fake.handler)), settings={
        "google_client_id": "cid", "google_client_secret": "csecret",
        "google_redirect_uri": "http://localhost:8000/v1/integrations/google/callback"})
    from app.main import create_app
    return fake, ctx, TestClient(create_app(ctx))


def _connect(client, feature: str) -> None:
    r = client.post(f"/v1/integrations/google/connect?feature={feature}", headers=auth())
    assert r.status_code == 200, r.text
    q = parse_qs(urlparse(r.json()["authorization_url"]).query)
    assert q["code_challenge_method"] == ["S256"] and q["access_type"] == ["offline"]
    assert set(FEATURE_SCOPES[feature]) <= set(q["scope"][0].split())
    page = client.get(f"/v1/integrations/google/callback?state={q['state'][0]}&code=good-code")
    assert page.status_code == 200 and "Connected" in page.text
    again = client.get(f"/v1/integrations/google/callback?state={q['state'][0]}&code=good-code")
    assert again.status_code == 400      # state is single-use


def test_oauth_connect_plan_gate_and_encrypted_tokens(google):
    fake, ctx, client = google
    setup_user(client, plan=None)
    r = client.post("/v1/integrations/google/connect?feature=calendar", headers=auth())
    assert r.status_code == 402 and r.json()["error"]["code"] == "plan_upgrade_required"
    setup_user(client, plan="pro")
    _connect(client, "email")
    cards = {c["id"]: c for c in client.get("/v1/integrations", headers=auth()).json()}
    assert cards["google_email"]["status"] == "connected"
    assert cards["google_email"]["account_email"] == "alice@gmail.com"
    with ctx.sessions() as db:
        tok = db.scalar(select(m.OAuthToken))
        assert "at1" not in tok.encrypted_access_token and "rt1" not in tok.encrypted_refresh_token
        assert ctx.cipher.decrypt(tok.encrypted_refresh_token) == "rt1"


def test_google_calendar_and_gmail_through_the_agent(google):
    fake, ctx, client = google
    setup_user(client, plan="pro")
    _connect(client, "email")
    r = client.post("/v1/agents/runs", headers=auth(), json={"goal": "Prepare my day for tomorrow"})
    run = r.json()
    assert run["status"] == "awaiting_approval", run
    send = next(a for a in run["pending_approvals"] if a["tool"] == "email.send_reply")
    assert send["proposed_action"]["preview"]["to"] == "priya@acme.example"
    for a in list(run["pending_approvals"]):
        run = client.post(f"/v1/approvals/{a['id']}/approve", headers=auth()).json()
    assert run["status"] == "completed", run
    assert all(a["verified"] for a in run["result"]["actions"]), run["result"]
    assert len(fake.events) == 1 and len(fake.sent) == 1
    mime = fake.sent["s1"]["mime"]
    assert mime["To"] == "priya@acme.example" and mime["In-Reply-To"] == "<abc@acme>"
    assert mime["Subject"] == "Re: URGENT: redlines"


def _providers(ctx, db):
    uid = db.scalar(select(m.User)).id
    return uid, ctx.providers(db)(uid)


def test_google_writes_are_idempotent_and_refresh_on_401(google):
    fake, ctx, client = google
    setup_user(client, plan="pro")
    _connect(client, "email")
    with ctx.sessions() as db:
        uid, p = _providers(ctx, db)
        assert isinstance(p.calendar, GoogleCalendar) and isinstance(p.mail, Gmail)
        start = datetime(2026, 11, 30, 6, tzinfo=UTC)
        fake.fail_next_401 = True
        a = p.calendar.create_event(uid, title="Sync", start=start, end=start + timedelta(minutes=30),
                                    attendees=[], idempotency_key="run:step")
        b = p.calendar.create_event(uid, title="Sync", start=start, end=start + timedelta(minutes=30),
                                    attendees=[], idempotency_key="run:step")
        assert a["id"] == b["id"] and len(fake.events) == 1
        assert "at2" in fake.access_tokens          # forced refresh after the 401
        s1 = p.mail.send_reply(uid, in_reply_to="m1", body="hello", idempotency_key="run:step2")
        s2 = p.mail.send_reply(uid, in_reply_to="m1", body="hello", idempotency_key="run:step2")
        assert s1["id"] == s2["id"] and len(fake.sent) == 1
        assert p.mail.get_sent(uid, s1["id"]) == {"id": "s1", "body": "hello", "in_reply_to": "m1"}
        db.commit()


def test_expired_token_refreshes_and_revoked_grant_marks_error(google):
    fake, ctx, client = google
    setup_user(client, plan="pro")
    _connect(client, "calendar")
    with ctx.sessions() as db:
        db.scalar(select(m.OAuthToken)).expires_at = DEMO_NOW - timedelta(minutes=1)
        db.commit()
    with ctx.sessions() as db:
        uid, p = _providers(ctx, db)
        p.calendar.list_events(uid, DEMO_NOW, DEMO_NOW + timedelta(days=1))
        assert fake.calls.count("POST /token") == 2      # code exchange + refresh
        db.scalar(select(m.OAuthToken)).expires_at = DEMO_NOW - timedelta(minutes=1)
        fake.refresh_ok = False
        from app.integrations.google_oauth import InvalidGrant
        with pytest.raises(InvalidGrant):
            p.calendar.list_events(uid, DEMO_NOW, DEMO_NOW + timedelta(days=1))
        assert db.scalar(select(m.Integration)).status == "error"


def test_disconnect_revokes_token(google):
    fake, ctx, client = google
    setup_user(client, plan="pro")
    _connect(client, "calendar")
    r = client.delete("/v1/integrations/google", headers=auth())
    assert r.json() == {"disconnected": True, "tokens_revoked": 1}
    assert fake.revoked == ["rt1"]
    with ctx.sessions() as db:
        assert db.scalar(select(m.OAuthToken)) is None


def test_account_deletion_revokes_google(google):
    fake, ctx, client = google
    setup_user(client, plan="pro")
    _connect(client, "calendar")
    r = client.post("/v1/account/deletion", headers=auth(), json={"confirm": "DELETE"})
    assert r.json()["tokens_revoked"] == 1 and fake.revoked == ["rt1"]


# ----------------------------------------------------------------------------- App Store

class AppleChain:
    def __init__(self) -> None:
        self.root_key = ec.generate_private_key(ec.SECP256R1())
        self.int_key = ec.generate_private_key(ec.SECP256R1())
        self.leaf_key = ec.generate_private_key(ec.SECP256R1())
        self.root = _cert(self.root_key, self.root_key, "Test Root", "Test Root", ca=True)
        self.inter = _cert(self.int_key, self.root_key, "Test Intermediate", "Test Root", ca=True)
        self.leaf = _cert(self.leaf_key, self.int_key, "Test Leaf", "Test Intermediate", ca=False)
        self.pin = self.root.fingerprint(hashes.SHA256()).hex()

    def sign(self, payload: dict, key=None) -> str:
        x5c = [base64.b64encode(c.public_bytes(serialization.Encoding.DER)).decode()
               for c in (self.leaf, self.inter, self.root)]
        return jwt.encode(payload, key or self.leaf_key, algorithm="ES256", headers={"x5c": x5c})


def _txn(**over) -> dict:
    return {"bundleId": "com.example.assistant", "productId": "pro_annual", "originalTransactionId": "1000001",
            "expiresDate": int((DEMO_NOW + timedelta(days=365)).timestamp() * 1000), **over}


def test_app_store_jws_verification():
    chain = AppleChain()
    v = AppStoreVerifier("com.example.assistant", [chain.pin], lambda: DEMO_NOW)
    p = v.verify("app_store", "pro_annual", chain.sign(_txn()))
    assert (p.plan, p.status, p.external_id) == ("pro", "active", "1000001")
    assert v.verify("app_store", "", chain.sign(_txn(revocationDate=1))).status == "revoked"
    with pytest.raises(InvalidPurchase, match="different app"):
        v.verify("app_store", "", chain.sign(_txn(bundleId="com.other")))
    with pytest.raises(InvalidPurchase, match="pinned"):
        AppStoreVerifier("com.example.assistant", ["00" * 32], lambda: DEMO_NOW).verify("app_store", "",
                                                                                         chain.sign(_txn()))
    with pytest.raises(InvalidPurchase, match="signature"):   # signed by a key that isn't the leaf
        v.verify("app_store", "", chain.sign(_txn(), key=ec.generate_private_key(ec.SECP256R1())))
    token = chain.sign(_txn())
    h, payload, s = token.split(".")
    forged = base64.urlsafe_b64encode(json.dumps(_txn(productId="premium_annual")).encode()).rstrip(b"=").decode()
    with pytest.raises(InvalidPurchase):
        v.verify("app_store", "", f"{h}.{forged}.{s}")


def test_app_store_purchase_and_webhook_end_to_end():
    chain = AppleChain()
    ctx = make_ctx(settings={"billing_mode": "live", "apple_bundle_id": "com.example.assistant",
                             "apple_root_ca_sha256": [chain.pin]})
    from app.main import create_app
    client = TestClient(create_app(ctx))
    r = client.post("/v1/subscriptions/verify", headers=auth(), json={
        "platform": "app_store", "product_id": "pro_annual", "token": chain.sign(_txn())})
    assert r.status_code == 200 and r.json()["plan"] == "pro"
    # Apple notifies an expiry/refund: payload is itself a signed JWS wrapping the signed transaction.
    note = chain.sign({"notificationType": "REFUND",
                       "data": {"signedTransactionInfo": chain.sign(_txn(revocationDate=123))}})
    assert client.post("/webhooks/app-store", json={"signedPayload": note}).status_code == 200
    sub = client.get("/v1/subscriptions", headers=auth()).json()
    assert sub["plan"] == "free" and sub["status"] == "revoked"
    bad = client.post("/webhooks/app-store", json={"signedPayload": "x.y.z"})
    assert bad.status_code == 400


# ----------------------------------------------------------------------------- Google Play

def test_google_play_verify_acknowledge_and_rtdn(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    sa = tmp_path / "sa.json"
    sa.write_text(json.dumps({"client_email": "svc@x.iam.gserviceaccount.com", "token_uri": "https://oauth2.googleapis.com/token",
                              "private_key": key.private_bytes(serialization.Encoding.PEM,
                                                               serialization.PrivateFormat.PKCS8,
                                                               serialization.NoEncryption()).decode()}))
    state = {"sub": "SUBSCRIPTION_STATE_ACTIVE"}
    acks: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/token":
            assertion = parse_qs(req.content.decode())["assertion"][0]
            claims = jwt.decode(assertion, key.public_key(), algorithms=["RS256"],
                                audience="https://oauth2.googleapis.com/token")
            assert claims["scope"].endswith("androidpublisher")
            return httpx.Response(200, json={"access_token": "play-at", "expires_in": 3600})
        assert req.headers["authorization"] == "Bearer play-at"
        if req.url.path.endswith(":acknowledge"):
            acks.append(req.url.path)
            return httpx.Response(200, json={})
        assert re.search(r"/applications/com\.example\.assistant/purchases/subscriptionsv2/tokens/ptok$", req.url.path)
        return httpx.Response(200, json={
            "subscriptionState": state["sub"], "acknowledgementState": "ACKNOWLEDGEMENT_STATE_PENDING",
            "lineItems": [{"productId": "starter_monthly", "expiryTime": "2026-12-29T00:00:00Z",
                           "autoRenewingPlan": {"autoRenewEnabled": True}}]})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    v = GooglePlayVerifier("com.example.assistant", str(sa), http, lambda: DEMO_NOW)
    p = v.verify("google_play", "starter_monthly", "ptok")
    assert (p.plan, p.status, p.auto_renew) == ("starter", "active", True) and len(acks) == 1

    ctx = make_ctx(http=http, settings={"billing_mode": "live", "google_play_package": "com.example.assistant",
                                        "google_service_account_json": str(sa), "webhook_shared_secret": "s3cret"})
    from app.main import create_app
    client = TestClient(create_app(ctx))
    assert client.post("/v1/subscriptions/verify", headers=auth(), json={
        "platform": "google_play", "product_id": "starter_monthly", "token": "ptok"}).json()["plan"] == "starter"
    state["sub"] = "SUBSCRIPTION_STATE_EXPIRED"
    data = base64.b64encode(json.dumps({"subscriptionNotification": {
        "purchaseToken": "ptok", "subscriptionId": "starter_monthly", "notificationType": 13}}).encode()).decode()
    assert client.post("/webhooks/google-play?token=wrong", json={"message": {"data": data}}).status_code == 403
    assert client.post("/webhooks/google-play?token=s3cret", json={"message": {"data": data}}).status_code == 200
    assert client.get("/v1/subscriptions", headers=auth()).json()["plan"] == "free"


# ----------------------------------------------------------------------------- LLM adapters

def test_openai_compatible_adapter():
    from app.llm.openai_compat import OpenAICompatModel

    def handler(req):
        body = json.loads(req.content)
        assert body["messages"][0] == {"role": "system", "content": "sys"} and body["model"] == "gpt-x"
        return httpx.Response(200, json={"model": "gpt-x", "choices": [{"message": {"content": "hi"}}],
                                         "usage": {"prompt_tokens": 7, "completion_tokens": 2}})
    model = OpenAICompatModel("k", "gpt-x", http=httpx.Client(transport=httpx.MockTransport(handler)))
    r = model.chat("sys", [{"role": "user", "content": "hello"}])
    assert (r.text, r.input_tokens, r.output_tokens) == ("hi", 7, 2)


def test_anthropic_adapter_request_shape_and_refusal():
    import httpx2

    from app.llm.anthropic_model import AnthropicModel
    seen = {}
    replies = iter([("end_turn", "Hello!"), ("refusal", "")])

    def handler(req):
        seen["body"], seen["headers"] = json.loads(req.content), req.headers
        stop, text = next(replies)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": text}] if text else [], "stop_reason": stop,
            "stop_sequence": None, "usage": {"input_tokens": 12, "output_tokens": 3}})
    model = AnthropicModel(api_key="test-key", http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    r = model.chat("be brief", [{"role": "user", "content": "hi"}], effort="low")
    assert (r.text, r.model, r.input_tokens, r.output_tokens, r.refused) == ("Hello!", "claude-opus-5-5", 12, 3, False)
    body = seen["body"]
    assert body["model"] == "claude-opus-5-5" and body["system"] == "be brief"
    assert body["output_config"] == {"effort": "low"} and body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in seen["headers"]["anthropic-beta"]
    assert model.chat("s", [{"role": "user", "content": "x"}]).refused is True
