import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from agentnet.activity import ActivityLog
from agentnet.network import Network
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
