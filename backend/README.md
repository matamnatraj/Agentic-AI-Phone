# Agentic Assistant — Backend

The server side of the Agentic AI Phone MVP (see the DPR): accounts, chat, the agent engine with approvals, memory, tasks and reminders, Google Calendar and Gmail, subscriptions, push notifications, data export and account deletion.

## Quick start

```bash
pip install -r requirements-dev.txt
pytest -q                          # 70 tests, SQLite in memory
python -m scripts.demo             # full walkthrough in one process (simulated Google, fixed clock)
```

Run the server locally (SQLite, dev auth, simulated Google, offline model):

```bash
cp .env.example .env
alembic upgrade head
uvicorn app.main:factory --factory --reload      # API docs: http://localhost:8000/docs
python -m app.worker                             # reminders, approval expiry, housekeeping
```

With PostgreSQL: `docker compose up --build` starts the database, runs migrations, then starts the API and the worker. The Dockerfile and compose file have **not** been built yet: the environment this was written in had no Docker daemon.

In dev mode, send `Authorization: Bearer dev:<any-id>[:<email>]`. The first request creates the account on the free plan. To test paid features, buy a plan with a dev token:

```bash
curl -X POST localhost:8000/v1/subscriptions/verify \
  -H "Authorization: Bearer dev:alice:alice@example.com" -H "Content-Type: application/json" \
  -d '{"platform":"google_play","product_id":"pro_monthly","token":"dev-purchase:1"}'
```

## What a user can do

| Ask in chat | What happens |
|---|---|
| "Prepare my day for tomorrow" | Reads the calendar (Starter+), tasks and unread email (Pro). Proposes a call for an urgent request inside the user's saved meeting hours, a confirmation reply and follow-up tasks. **Waits for approval**, executes, then checks each result with the provider |
| "Remind me to call mom tomorrow at 9am" / "in 10 minutes" | Proposes a reminder. The worker sends a push notification when it is due |
| "Remember that I prefer meetings between 11 and 5pm" | Proposes saving the preference. Later plans use it |
| Anything else | Ordinary chat with the configured model, in the user's language, with their saved preferences as context |

Any goal can also be started directly with `POST /v1/agents/runs`. It uses the configured planner (`PLANNER=rule|hybrid|llm`).

## Architecture

```
app/
  main.py              FastAPI app: errors {"error":{code,message,request_id}}, request ids, rate limit
  api/core.py          /v1 users, chat, conversations, agents/runs, approvals, tasks, reminders, memory, devices, audit, usage, plans
  api/other.py         integrations (Google OAuth), subscriptions + store webhooks, account export/deletion, health
  agent/orchestrator.py  bounded state machine: plan → validate → policy → approval → execute → verify → report
  agent/policy.py      risk level + plan → AUTO / REQUIRE_APPROVAL / BLOCK (the only place this is decided)
  agent/planner.py     RuleBasedPlanner (offline, deterministic), LLMPlanner, HybridPlanner
  agent/tools/         tool contract + tools: calendar.*, email.*, tasks.*, reminders.create, memory.save, payments.transfer (always blocked)
  agent/store.py       PostgreSQL persistence of runs/steps/approvals + per-user hash-chained audit log
  providers/google.py  Google Calendar v3 + Gmail v1 adapters (idempotent writes, refresh on 401, retry on 429/5xx)
  providers/mock.py    simulated Calendar/Gmail with fault injection (dev, demo, tests)
  providers/local.py   the app's own tasks, reminders, memory as tool backends
  integrations/google_oauth.py  OAuth code flow + PKCE, encrypted token storage, refresh, revoke
  llm/                 provider-neutral ChatModel: Anthropic (official SDK), OpenAI-compatible, fake
  services/            chat routing, usage/quotas, subscriptions (Play + App Store), push (FCM), account, integrations
  auth.py              Firebase ID-token verification (dev tokens only outside production)
  worker.py            reminders → push, approval expiry, lapsed subscriptions, cleanup
  models.py            19 tables (DPR §11); migrations/ holds the Alembic history
```

### Safety rules, enforced in code and covered by tests

| Rule | Where | Test |
|---|---|---|
| The model never decides what needs approval | `agent/policy.py` | `test_safety.py::test_high_risk_cannot_be_auto_approved_by_user_policy` |
| Sending email always needs approval; money transfers are always blocked | policy | `test_critical_tool_is_blocked` |
| What the user approved is exactly what runs (args hashed) | orchestrator | `test_approval_is_bound_to_exact_arguments` |
| Plan limits are rechecked at execution time | orchestrator | `test_plan_lapse_between_approval_and_execution_blocks` |
| Text in emails can't trigger actions: external content is fenced as data, replies only go to real senders, sends still need approval | planner, tools | `test_injected_instructions_cannot_bypass_approval` |
| Success is verified with the provider; the action report comes from step records, not model text | tools, orchestrator | `test_provider_that_lies_is_caught_by_verification` |
| Retries never duplicate (idempotency keys; deterministic Calendar ids; Gmail thread check) | providers | `test_retries_never_duplicate`, `test_google_writes_are_idempotent_and_refresh_on_401` |
| Runs can't loop forever (round, step and attempt limits) | orchestrator | `test_round_and_step_limits` |
| Users can't see each other's data (every query scoped; missing and someone else's both return 404) | store, API | `test_users_cannot_see_or_approve_each_others_work` |
| OAuth tokens are encrypted at rest and revoked on disconnect or deletion | integrations, account | `test_oauth_connect_plan_gate_and_encrypted_tokens`, `test_account_deletion_revokes_google` |
| Purchases are verified server-side; one purchase can't unlock two accounts | subscriptions | `test_app_store_jws_verification`, `test_purchase_cannot_be_shared_between_accounts` |
| Production refuses dev auth, dev billing, simulated providers, the fake model and SQLite | config | `test_production_refuses_unsafe_config` |

## Plans and quotas (`app/plans.py`)

| Plan | ₹/month | Chat messages | Agent runs | Memory items | Unlocks |
|---|---|---|---|---|---|
| Free | 0 | 100 | 10 | 20 | tasks, reminders |
| Starter | 199 | 1,000 | 100 | 200 | + Google Calendar |
| Pro | 499 | 3,000 | 400 | 1,000 | + Gmail |
| Premium | 999 | 10,000 | 1,500 | 5,000 | + priority |

Store product ids: `starter_monthly`, `pro_monthly`, `premium_monthly` and the `_annual` variants. Create the same ids in Play Console and App Store Connect. Token usage per user is recorded in `usage_records` (`GET /v1/usage`). Tune the limits against measured AI cost.

## Going to production: what you must set up

| Item | Why | Setting |
|---|---|---|
| Firebase project (Google, Apple, email sign-in) | Real authentication | `AUTH_MODE=firebase`, `FIREBASE_PROJECT_ID` |
| Google Cloud OAuth client + consent screen | Calendar/Gmail. **Gmail scopes are "restricted"**: Google OAuth verification and an annual CASA security assessment are required before public launch (weeks, plus a fee) | `GOOGLE_CLIENT_ID/SECRET/REDIRECT_URI`, `DEMO_PROVIDERS=false` |
| Model provider key | Chat and LLM planning | `LLM_PROVIDER=anthropic` (default model `claude-opus-5-5`) or `openai`, `LLM_API_KEY` |
| Play Console service account with Play Developer API access; Pub/Sub topic pushing to `/webhooks/google-play?token=…` | Android subscriptions | `BILLING_MODE=live`, `GOOGLE_PLAY_PACKAGE`, `GOOGLE_SERVICE_ACCOUNT_JSON`, `WEBHOOK_SHARED_SECRET` |
| App Store Connect products; server notifications v2 → `/webhooks/app-store` | iOS subscriptions | `APPLE_BUNDLE_ID`, `APPLE_ROOT_CA_SHA256` (fingerprint of Apple Root CA – G3 from apple.com/certificateauthority) |
| FCM service account + APNs key in Firebase | Push for approvals and reminders | wire `FcmPushSender` in `context.py` |
| Managed PostgreSQL, secret manager, TLS | Data and secrets | `DATABASE_URL`, `TOKEN_ENCRYPTION_KEY` (KMS-backed) |

## Known limitations

- **Agent work runs inside the HTTP request.** The rule-based workflows finish in milliseconds. With an LLM planner, move `start_run`/`decide` to a job queue and return `202`.
- **Rate limiting is in-memory per process.** Use Redis when running several API instances.
- **Memory retrieval is "most recent 30 items"**, not semantic search. pgvector is the next step once memory grows.
- **Only the rule-based planner is tested end to end.** The LLM planner is tested only with scripted fake models. Measure it on an evaluation set (intent accuracy per language, task completion) before enabling `PLANNER=hybrid`.
- **No observability exporters yet.** Add Sentry and OpenTelemetry.
- **Not yet built:** travel research and expense tracking (DPR P1/P2), and the Flutter app.

## Testing

```bash
pytest -q                                                      # SQLite
TEST_DATABASE_URL=postgresql+psycopg://user:pass@host/db pytest -q   # PostgreSQL (drops and recreates tables!)
ruff check app tests
python -m scripts.export_openapi                               # docs/openapi.json for client generation
```

CI (`.github/workflows/backend.yml`) runs lint, both test suites and checks that migrations match the models.
