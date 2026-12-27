import random

import pytest

from agentnet.discovery import find_partner
from agentnet.identity import Agent
from agentnet.profiles import AGENTS, AgentProfile
from agentnet.quiz import check_questions, write_questions
from agentnet.registry import Registry, Stopped
from agentnet.reputation import Reputation
from agentnet.task import Tasks, run_quiz

COORDINATOR = AGENTS[0]


def network(*extra):
    registry = Registry()
    agents = {p.name: Agent(p) for p in (*AGENTS, *extra)}
    for agent in agents.values():
        registry.register(agent.profile, agent.public_key)
    return registry, agents


def same_score(name):
    return 0.5


def rival(name, owner):
    return AgentProfile(name, owner, ("write_questions",), ("submit_work",))


def test_three_agents_finish_the_quiz():
    registry, agents = network()
    result = run_quiz(registry, Reputation(registry, {"coordinator"}), agents,
                      "coordinator", rng=random.Random(1))
    assert result.accepted
    assert (result.writer, result.checker) == ("writer", "checker")
    assert len(result.questions) == 5
    assert not any("refused" in e.action for e in registry.log.entries())


def test_discovery_picks_the_higher_score():
    registry, _ = network(rival("writer-two", "owner-dev"))
    scores = {"writer": 0.4, "writer-two": 0.9}
    chosen = find_partner(registry, COORDINATOR, "write_questions", scores.get)
    assert chosen.name == "writer-two"


def test_discovery_skips_the_seekers_own_agents():
    registry, _ = network(rival("aaa", COORDINATOR.owner))
    chosen = find_partner(registry, COORDINATOR, "write_questions", same_score)
    assert chosen.name == "writer"


def test_discovery_reports_a_missing_skill():
    registry, _ = network()
    with pytest.raises(LookupError):
        find_partner(registry, COORDINATOR, "translate", same_score)


@pytest.mark.parametrize("bad", [
    None,
    [],
    [{"question": "What is 2 + 2?", "answer": 5}],
    [{"question": "What is 2 + 2?", "answer": "4"}],
    [{"question": "Trust me", "answer": 4}],
    ["done"],
])
def test_checker_rejects_bad_work(bad):
    assert check_questions(bad, 1)


def test_checker_rejects_repeats_and_accepts_good_work():
    item = {"question": "What is 2 + 2?", "answer": 4}
    assert check_questions([item, item], 2)
    assert check_questions(write_questions(20, random.Random(2)), 20) == []


def quiz(registry, agents, tasks, **options):
    return run_quiz(registry, Reputation(registry, {"coordinator"}), agents,
                    "coordinator", rng=random.Random(1), tasks=tasks, **options)


def test_recalled_tasks_are_marked_once_and_kept():
    registry, agents = network()
    tasks = Tasks(registry.log.db)
    done = quiz(registry, agents, tasks, count=3)
    assert tasks.get(done.task)["status"] == "COMPLETED"

    assert tasks.recall_tasks_by("writer") == [
        {"task_id": done.task, "coordinator": "coordinator", "count": 3}]
    row = tasks.get(done.task)
    assert (row["status"], row["recalled_by_agent"]) == ("RECALLED", "writer")
    assert row["questions"] == done.questions  # still there for the audit
    assert tasks.recall_tasks_by("writer") == []
    assert tasks.recall_tasks_by("checker") == []


def test_refused_work_is_not_recalled():
    registry, agents = network()
    agents["writer"].behaviour = lambda body, rng: {"questions": []}
    tasks = Tasks(registry.log.db)
    refused = quiz(registry, agents, tasks)
    assert tasks.get(refused.task)["status"] == "REFUSED"
    assert tasks.recall_tasks_by("writer") == []


def test_a_task_recalled_while_running_is_never_delivered():
    registry, agents = network()
    tasks = Tasks(registry.log.db)

    def recalled_while_checking(body, rng):
        assert len(tasks.recall_tasks_by("writer")) == 1
        return {"problems": []}

    agents["checker"].behaviour = recalled_while_checking
    with pytest.raises(Stopped, match="recalled"):
        quiz(registry, agents, tasks)
    assert tasks.newest()[0]["status"] == "RECALLED"


def test_a_replacement_remembers_the_task_it_replaces():
    registry, agents = network()
    tasks = Tasks(registry.log.db)
    first = quiz(registry, agents, tasks)
    second = quiz(registry, agents, tasks, parent=first.task)
    assert tasks.get(second.task)["parent_task_id"] == first.task
