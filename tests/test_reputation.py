import random
import sqlite3

import pytest

from agentnet.activity import ActivityLog
from agentnet.identity import Agent
from agentnet.profiles import AGENTS, AgentProfile
from agentnet.registry import Registry, Rejected
from agentnet.reputation import NETWORK, Reputation
from agentnet.task import run_quiz

ANYTHING = ("discover", "assign", "review", "submit_work")


def network(*extra, behaviours=None):
    registry = Registry()
    profiles = (*AGENTS, *(AgentProfile(n, o, (), ANYTHING) for n, o in extra))
    agents = {p.name: Agent(p, (behaviours or {}).get(p.name)) for p in profiles}
    for agent in agents.values():
        registry.register(agent.profile, agent.public_key)
    return registry, Reputation(registry, {"coordinator"}), agents


def receipt(reputation, worker, requester, task):
    reputation.add_receipt(worker.sign(
        NETWORK, "receipt", {"task": task, "requester": requester}))


def review(reputation, reviewer, worker, task, good=True):
    return reputation.add_review(reviewer.sign(NETWORK, "review", {
        "task": task, "worker": worker, "good": good, "reason": "test"}))


def do_task(reputation, reviewer, worker, task, good=True):
    receipt(reputation, worker, reviewer.profile.name, task)
    return review(reputation, reviewer, worker.profile.name, task, good)


def test_good_work_raises_both_scores():
    registry, reputation, agents = network()
    assert reputation.score("writer") == 0.5
    run_quiz(registry, reputation, agents, "coordinator", rng=random.Random(1))
    assert reputation.score("writer") == pytest.approx(2 / 3)
    assert reputation.score("checker") == pytest.approx(2 / 3)


def test_bad_writer_loses_and_honest_checker_gains():
    registry, reputation, agents = network(
        behaviours={"writer": lambda body, rng: {"questions": "done!"}})
    result = run_quiz(registry, reputation, agents, "coordinator")
    assert not result.accepted
    assert reputation.score("writer") == pytest.approx(1 / 3)
    assert reputation.score("checker") == pytest.approx(2 / 3)


def test_lying_checker_loses_and_bad_work_is_still_refused():
    registry, reputation, agents = network(behaviours={
        "writer": lambda body, rng: {"questions": []},
        "checker": lambda body, rng: {"problems": []}})
    result = run_quiz(registry, reputation, agents, "coordinator")
    assert not result.accepted
    assert reputation.score("checker") == pytest.approx(1 / 3)


def test_review_needs_a_receipt_from_that_requester():
    _, reputation, agents = network(("other", "owner-x"))
    with pytest.raises(Rejected, match="without a real task"):
        review(reputation, agents["coordinator"], "writer", "t1")
    receipt(reputation, agents["writer"], "coordinator", "t1")
    with pytest.raises(Rejected, match="without a real task"):
        review(reputation, agents["other"], "writer", "t1")


def test_one_review_per_task():
    _, reputation, agents = network()
    do_task(reputation, agents["coordinator"], agents["writer"], "t1")
    with pytest.raises(Rejected, match="already reviewed"):
        review(reputation, agents["coordinator"], "writer", "t1")
    with pytest.raises(Rejected, match="already exists"):
        receipt(reputation, agents["writer"], "coordinator", "t1")


def test_agents_without_review_permission_cannot_review():
    _, reputation, agents = network()
    receipt(reputation, agents["writer"], "checker", "t1")
    with pytest.raises(Rejected, match="not allowed"):
        review(reputation, agents["checker"], "writer", "t1")


def test_same_owner_and_new_accounts_change_nothing():
    _, reputation, agents = network(
        ("mine", "owner-ben"), ("new", "owner-x"), ("friend", "owner-asha"))
    for name in ("mine", "new"):
        assert do_task(reputation, agents[name], agents["writer"], name).weight == 0
    assert reputation.score("writer") == 0.5
    # A founder can't help its own owner's agents either.
    assert do_task(reputation, agents["coordinator"], agents["friend"], "t").weight == 0


def test_a_reviewer_counts_once_it_has_earned_trust():
    _, reputation, agents = network(("newer", "owner-x"))
    do_task(reputation, agents["coordinator"], agents["newer"], "t1")
    counted = do_task(reputation, agents["newer"], agents["writer"], "t2")
    assert counted.weight == pytest.approx(2 / 3)
    assert reputation.score("writer") > 0.5


def test_one_owner_can_only_lift_a_score_so_far():
    _, reputation, agents = network()
    boss, writer = agents["coordinator"], agents["writer"]
    for i in range(20):
        do_task(reputation, boss, writer, f"good{i}")
    assert reputation.score("writer") == pytest.approx(6 / 7)
    for i in range(5):  # a long good history doesn't hide new bad work
        do_task(reputation, boss, writer, f"bad{i}", good=False)
    assert reputation.score("writer") == pytest.approx(1 / 7)


def test_revoking_reviews_restores_scores_once():
    _, reputation, agents = network(("friend", "owner-x"))
    boss, friend, writer = (agents[n] for n in ("coordinator", "friend", "writer"))
    do_task(reputation, boss, friend, "t1")
    do_task(reputation, boss, writer, "t2", good=False)
    honest_score = reputation.score("writer")
    for i in range(3):
        do_task(reputation, friend, writer, f"praise{i}")
    lifted = reputation.score("writer")

    result = reputation.revoke_reviews_by("friend")
    assert result["reviews_revoked"] == 3
    assert result["reputation_adjustments"] == {
        "writer": pytest.approx(honest_score - lifted, abs=1e-4)}
    assert reputation.score("writer") == honest_score
    assert reputation.revoke_reviews_by("friend") == {
        "reviews_revoked": 0, "reputation_adjustments": {}}
    assert reputation.score("writer") == honest_score


def test_older_reviews_count_again_when_newer_ones_are_revoked():
    # Two agents of one owner share its limit of five reviews.
    _, reputation, agents = network(("a", "owner-x"), ("b", "owner-x"))
    for name in ("a", "b"):
        do_task(reputation, agents["coordinator"], agents[name], name)
    do_task(reputation, agents["a"], agents["writer"], "old")
    with_one = reputation.score("writer")
    for i in range(5):
        do_task(reputation, agents["b"], agents["writer"], f"new{i}")
    reputation.revoke_reviews_by("b")
    assert reputation.score("writer") == with_one


def test_reviews_table_from_before_the_revoked_column(tmp_path):
    path = str(tmp_path / "old.db")
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE reviews (id INTEGER PRIMARY KEY, reviewer TEXT,"
                   " reviewer_owner TEXT, worker TEXT, task TEXT, good INTEGER,"
                   " reason TEXT, weight REAL)")
        db.execute("INSERT INTO reviews (reviewer, reviewer_owner, worker, good,"
                   " weight) VALUES ('coordinator', 'owner-asha', 'writer', 1, 1)")
    reputation = Reputation(Registry(log=ActivityLog(path)), {"coordinator"})
    assert reputation.score("writer") == 0.5  # an earlier run: kept, not counted
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT revoked FROM reviews").fetchall() == [(0,)]
