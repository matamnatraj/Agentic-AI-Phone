"""The flagship 'prepare my day' workflow end to end, persisted in the database."""

from sqlalchemy import select

from app import models as m
from tests.conftest import approval_for, auth, decide, setup_user, start_run


def test_prepare_my_day_happy_path(client, ctx):
    setup_user(client)
    run = start_run(client)
    assert run["status"] == "awaiting_approval", run
    assert [s["status"] for s in run["steps"] if s["round"] == 0] == ["succeeded"] * 4
    assert sorted(a["tool"] for a in run["pending_approvals"]) == [
        "calendar.create_event", "email.send_reply", "tasks.create"]

    event = approval_for(run, "calendar.create_event")["proposed_action"]["args"]
    assert event["start"] == "2026-11-30T09:00:00+05:30"     # no meeting-hours preference yet: 9-18 window
    preview = approval_for(run, "email.send_reply")["proposed_action"]["preview"]
    assert preview["to"] == "priya@acme.example"
    assert not ctx.mock_world.mail.sent

    for a in list(run["pending_approvals"]):
        run = decide(client, a["id"], True)

    assert run["status"] == "completed"
    assert run["result"]["completed_steps"] == 7 and run["result"]["failed_steps"] == 0
    assert all(a["verified"] and a["external_id"] for a in run["result"]["actions"])
    assert "Done: email reply to priya@acme.example" in run["summary"]

    with ctx.sessions() as db:
        tasks = db.scalars(select(m.Task)).all()
        assert [t.title for t in tasks] == ["Follow up: Invoice #4471"]
        assert db.scalar(select(m.AgentRun)).status == "completed"
        assert len(db.scalars(select(m.AgentStep)).all()) == 7

    audit = client.get(f"/v1/audit?run_id={run['run_id']}", headers=auth()).json()
    assert audit["chain_valid"]


def test_memory_preference_changes_the_plan(client):
    setup_user(client)
    r = client.post("/v1/chat/messages", headers=auth(),
                    json={"content": "Remember that I prefer meetings between 11 and 5pm"})
    assert r.status_code == 201, r.text
    run = client.get(f"/v1/agents/runs/{r.json()['run_id']}", headers=auth()).json()
    assert sorted(a["proposed_action"]["args"]["content"] for a in run["pending_approvals"]) == ["11:00", "17:00"]
    for a in list(run["pending_approvals"]):
        run = decide(client, a["id"], True)
    assert run["status"] == "completed"
    memory = client.get("/v1/memory", headers=auth()).json()["items"]
    assert {i["key"]: i["content"] for i in memory} == {"meeting_window_start": "11:00", "meeting_window_end": "17:00"}

    run = start_run(client)
    event = approval_for(run, "calendar.create_event")["proposed_action"]["args"]
    assert event["start"] == "2026-11-30T11:00:00+05:30"    # after the 10-11 stand-up, inside 11-17


def test_free_plan_only_gets_tasks(client):
    setup_user(client, plan=None)
    run = start_run(client)
    assert run["status"] == "completed"
    assert [s["tool"] for s in run["steps"]] == ["tasks.list"]
    assert "Upgrade to include: calendar (Starter plan), email (Pro plan)" in run["summary"]


def test_starter_plan_gets_calendar_but_not_email(client):
    setup_user(client, plan="starter")
    run = start_run(client)
    tools = {s["tool"] for s in run["steps"]}
    assert "calendar.list_events" in tools and "email.search" not in tools


def test_rejecting_event_skips_dependent_email(client, ctx):
    setup_user(client)
    run = start_run(client)
    run = decide(client, approval_for(run, "calendar.create_event")["id"], False)
    run = decide(client, approval_for(run, "email.send_reply")["id"], True)
    run = decide(client, approval_for(run, "tasks.create")["id"], True)
    statuses = {s["tool"]: s["status"] for s in run["steps"] if s["round"] == 1}
    assert statuses == {"calendar.create_event": "rejected", "email.send_reply": "skipped",
                        "tasks.create": "succeeded"}
    assert not ctx.mock_world.mail.sent


def test_chat_routes_goal_to_agent_and_posts_result(client):
    setup_user(client)
    r = client.post("/v1/chat/messages", headers=auth(), json={"content": "Prepare my day for tomorrow"})
    assert r.status_code == 201, r.text
    msg = r.json()
    assert msg["run_id"] and "3 action(s)" in msg["content"]
    run = client.get(f"/v1/agents/runs/{msg['run_id']}", headers=auth()).json()
    for a in list(run["pending_approvals"]):
        decide(client, a["id"], True)
    conv = client.get(f"/v1/conversations/{msg['conversation_id']}", headers=auth()).json()
    assert [x["role"] for x in conv["messages"]] == ["user", "assistant", "assistant"]
    assert "Actions:" in conv["messages"][-1]["content"]


def test_plain_chat_uses_model_and_meters_usage(client):
    setup_user(client, plan=None)
    r = client.post("/v1/chat/messages", headers=auth(), json={"content": "What's a good name for a cat?"})
    assert r.status_code == 201, r.text
    assert r.json()["run_id"] is None and "development model" in r.json()["content"]
    u = client.get("/v1/usage", headers=auth()).json()
    assert u["chat_messages"]["used"] == 1 and u["tokens"]["output"] > 0


def test_reminder_via_chat_then_worker_sends_push(client, ctx):
    from app.worker import run_once
    setup_user(client, plan=None)
    client.post("/v1/devices", headers=auth(), json={"platform": "android", "push_token": "tok-123"})
    r = client.post("/v1/chat/messages", headers=auth(), json={"content": "Remind me to call mom in 10 minutes"})
    run = client.get(f"/v1/agents/runs/{r.json()['run_id']}", headers=auth()).json()
    assert approval_for(run, "reminders.create")["proposed_action"]["args"]["remind_at"] == "2026-11-29T09:10:00+05:30"
    decide(client, run["pending_approvals"][0]["id"], True)
    assert [x["text"] for x in client.get("/v1/reminders", headers=auth()).json()] == ["call mom"]

    assert run_once(ctx)["reminders"] == 0
    ctx.clock.advance(minutes=11)
    assert run_once(ctx)["reminders"] == 1
    assert [(p.token, p.body) for p in ctx.push.sent if p.title == "Reminder"] == [("tok-123", "call mom")]
    assert client.get("/v1/reminders", headers=auth()).json() == []


def test_summary_wording_with_tasks_and_without(client):
    setup_user(client, plan=None)
    run = start_run(client)
    assert "- No tasks due" in run["summary"]
    client.post("/v1/tasks", headers=auth(), json={"title": "Submit GST return", "due_at": "2026-11-30T17:00:00+05:30"})
    client.post("/v1/tasks", headers=auth(), json={"title": "Later", "due_at": "2026-12-15T12:00:00+05:30"})
    run = start_run(client)
    assert "- 1 task(s) due: Submit GST return" in run["summary"]
