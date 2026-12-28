import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from agentnet.activity import ActivityLog
from agentnet.attacks import bad_profile, fake_review
from agentnet.network import Network
from agentnet.profiles import STANDBY
from agentnet.registry import Stopped
from agentnet.server import create_app


def actions(network):
    return [str(entry) for entry in network.log.entries()]


def test_log_says_what_happened_and_why():
    network = Network(seed=1)
    network.quiz()
    log = "\n".join(actions(network))
    assert "coordinator chose writer for write_questions: best score" in log
    assert "gave writer a good review: all answers are right" in log


def test_editing_the_log_is_noticed(tmp_path):
    path = str(tmp_path / "log.db")
    log = ActivityLog(path)
    for action in ("one", "two", "three"):
        log.record("writer", action)
    assert log.is_intact()
    with sqlite3.connect(path) as db:
        db.execute("UPDATE log SET action = 'nothing' WHERE id = 2")
    assert not log.is_intact()


def test_stopped_agent_is_not_chosen():
    network = Network(seed=1)
    network.control.stop("writer", "looks odd")
    with pytest.raises(LookupError):
        network.quiz()
    assert "human stopped writer: looks odd" in actions(network)
    network.control.resume("writer")
    assert network.quiz().accepted


def test_stopping_everyone_blocks_every_message():
    network = Network(seed=1)
    network.control.stop_all()
    message = network.agents["writer"].sign("coordinator", "work", {})
    with pytest.raises(Stopped):
        network.registry.verify(message, "coordinator")


def test_stopped_coordinator_cannot_choose_partners():
    network = Network(seed=1)
    network.control.stop("coordinator")
    with pytest.raises(Stopped):
        network.quiz()
    assert not any("chose" in action for action in actions(network))


def test_stop_in_the_middle_of_the_work():
    network = Network(seed=1)

    def stopped_while_working(body, rng):
        network.control.stop("writer")
        return {"questions": []}

    network.agents["writer"].behaviour = stopped_while_working
    with pytest.raises(Stopped):
        network.quiz()
    # Its work was never used, and being stopped is not a bad review.
    assert network.reputation.score("writer") == 0.5
    assert "ended the task early" in actions(network)[-1]


def wait_until_done(client):
    for _ in range(200):
        state = client.get("/api/state").json()
        if not state["running"]:
            return state
        time.sleep(0.02)
    raise AssertionError("the task did not end")


def test_page_and_a_full_task():
    client = TestClient(create_app(Network(seed=1)))
    assert "Agent Network" in client.get("/").text
    client.post("/api/start")
    state = wait_until_done(client)
    assert len(state["quiz"]) == 5
    assert state["log_intact"]


def test_stop_button_ends_a_running_task():
    client = TestClient(create_app(Network(seed=1, step_seconds=0.1)))
    client.post("/api/start")
    assert client.post("/api/start").status_code == 409
    client.post("/api/stop", json={"why": "test"})
    state = wait_until_done(client)
    assert state["quiz"] is None
    assert state["all_stopped"]


def test_unknown_agent_cannot_be_stopped():
    client = TestClient(create_app(Network(seed=1)))
    assert client.post("/api/stop", json={"agent": "nobody"}).status_code == 404


def network_with_standby(**options):
    network = Network(seed=1, **options)
    for profile in STANDBY:
        network.join(profile)
    return network


def scores(network):
    return {name: network.reputation.score(name) for name in network.agents}


def recall_events(network):
    return [json.loads(e.why) for e in network.log.entries()
            if e.action == "AGENT_RECALLED"]


def patient_attack():
    """aaa-friend earns trust with three real tasks, then praises mallory."""
    network = network_with_standby()
    mallory = network.join(bad_profile())
    friend = network.join(bad_profile("aaa-friend", "owner-friend"))
    for _ in range(3):
        assert network.quiz().writer == "aaa-friend"
    for _ in range(5):
        fake_review(network, friend, mallory)
    return network


def test_recall_undoes_what_the_agent_did():
    network = patient_attack()
    lifted = network.reputation.score("mallory")
    assert lifted == pytest.approx(5 / 6)

    receipt = network.stop_and_recall("aaa-friend", "fake praise", requeue=False)

    assert network.control.is_stopped("aaa-friend")
    assert receipt["status"] == "STOPPED_AND_RECALLED"
    assert len(receipt["tasks_recalled"]) == 3
    for task in receipt["tasks_recalled"]:
        assert network.tasks.get(task)["status"] == "RECALLED"
        assert network.tasks.get(task)["recalled_by_agent"] == "aaa-friend"
    assert receipt["reviews_revoked"] == 5
    assert receipt["reputation_adjustments"] == {
        "mallory": pytest.approx(0.5 - lifted, abs=1e-4)}
    assert network.reputation.score("mallory") == 0.5
    assert receipt["tasks_requeued"] == []
    assert recall_events(network) == [{
        "agent_id": "aaa-friend", "reason": "fake praise", "tasks_recalled": 3,
        "reviews_revoked": 5, "tasks_requeued": 0}]
    assert network.log.is_intact()


def test_recalling_twice_changes_nothing_more():
    network = patient_attack()
    network.stop_and_recall("aaa-friend", "first")
    scores_before, tasks_before = scores(network), network.tasks.newest()

    again = network.stop_and_recall("aaa-friend", "second")

    assert (again["tasks_recalled"], again["reviews_revoked"],
            again["reputation_adjustments"], again["tasks_requeued"]) == ([], 0, {}, [])
    assert scores(network) == scores_before
    assert network.tasks.newest() == tasks_before


def test_recalled_work_is_redone_by_a_healthy_agent():
    network = network_with_standby()
    original = network.quiz()
    assert original.writer == "writer"

    (new,) = network.stop_and_recall("writer", "bad batch")["tasks_requeued"]

    assert new["writer"] == "writer-two"
    assert new["status"] == "COMPLETED"
    assert new["parent_task_id"] == original.task
    assert len(network.tasks.get(new["task_id"])["questions"]) == 5


def test_recall_without_a_spare_agent_says_so():
    network = Network(seed=1)
    network.quiz()
    (new,) = network.stop_and_recall("writer", "no spare")["tasks_requeued"]
    assert (new["status"], new["writer"]) == ("ENDED_EARLY", None)
    assert len(recall_events(network)) == 1


def test_a_failed_recall_saves_nothing(monkeypatch):
    network = network_with_standby()
    network.quiz()

    def broken(agent_id):
        raise RuntimeError("disk full")

    monkeypatch.setattr(network.reputation, "revoke_reviews_by", broken)
    with pytest.raises(RuntimeError):
        network.stop_and_recall("writer", "test")
    assert network.tasks.newest()[0]["status"] == "COMPLETED"
    assert network.control.is_stopped("writer")


def test_recall_endpoint_returns_the_receipt():
    client = TestClient(create_app(network_with_standby()))
    client.post("/api/start")
    original = wait_until_done(client)["tasks"][0]["task_id"]

    receipt = client.post("/agents/checker/recall", json={"reason": "test"}).json()

    assert receipt["tasks_recalled"] == [original]
    assert receipt["tasks_requeued"][0]["checker"] == "checker-two"
    state = client.get("/api/state").json()
    assert [t["status"] for t in state["tasks"]] == ["COMPLETED", "RECALLED"]
    assert len(state["quiz"]) == 5  # the replacement, not the recalled one
    assert client.post("/agents/nobody/recall",
                       json={"reason": "test"}).status_code == 404


def test_recall_while_the_task_is_running():
    client = TestClient(create_app(network_with_standby(step_seconds=0.1)))
    client.post("/api/start")
    for _ in range(200):  # wait until a writer has been chosen
        tasks = client.get("/api/state").json()["tasks"]
        if tasks and tasks[0]["writer"]:
            break
        time.sleep(0.01)
    receipt = client.post("/agents/writer/recall", json={"reason": "test"}).json()
    assert receipt["tasks_requeued"][0]["status"] == "COMPLETED"
    tasks = wait_until_done(client)["tasks"]
    assert [(t["status"], t["writer"]) for t in tasks] == [
        ("COMPLETED", "writer-two"), ("RECALLED", "writer")]


def test_attack_endpoint_runs_real_attack_reports():
    client = TestClient(create_app(Network(seed=1)))
    res = client.post("/api/attacks/impersonation")
    assert res.status_code == 200
    (report,) = res.json()["reports"]
    assert report["name"] == "Impersonation"
    assert report["blocked"] is True
    assert client.post("/api/attacks/all").status_code == 200
    assert len(client.post("/api/attacks/all").json()["reports"]) == 4
    assert client.post("/api/attacks/unknown").status_code == 404
