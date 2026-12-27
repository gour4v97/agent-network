"""One quiz task done by three agents, using only signed messages."""
import random
import secrets
from collections.abc import Callable
from dataclasses import dataclass

from .discovery import find_partner
from .identity import Agent
from .quiz import check_questions, write_questions
from .registry import Registry
from .reputation import NETWORK, Reputation


@dataclass
class TaskResult:
    accepted: bool
    questions: object    # whatever the writer sent; only trust it if accepted
    writer: str
    checker: str


def writer_work(body: dict, rng: random.Random) -> dict:
    return {"questions": write_questions(body["count"], rng)}


def checker_work(body: dict, rng: random.Random) -> dict:
    return {"problems": check_questions(body["questions"], body["count"])}


BEHAVIOURS = {"write_questions": writer_work, "check_answers": checker_work}


def ask(registry: Registry, reputation: Reputation, boss: Agent, worker: Agent,
        skill: str, body: dict, rng: random.Random) -> dict:
    """Send a signed request and return the body of the signed reply."""
    name, worker_name = boss.profile.name, worker.profile.name
    if not boss.profile.can("assign"):
        raise PermissionError(f"{name} may not assign work")
    request = boss.sign(worker_name, "assign", body)
    registry.verify(request, worker_name)          # the worker checks the boss

    # Signed before the work starts, so a worker can't dodge a bad review.
    reputation.add_receipt(worker.sign(
        NETWORK, "receipt", {"task": body["task"], "requester": name}))

    work = worker.behaviour or BEHAVIOURS[skill]
    reply = worker.sign(name, "work",
                        {**work(request.body, rng), "task": body["task"]})
    sender = registry.verify(reply, name)          # the boss checks the worker
    if sender.name != worker_name or reply.body["task"] != body["task"]:
        raise ValueError("reply does not match the request")
    return reply.body


def run_quiz(registry: Registry, reputation: Reputation,
             agents: dict[str, Agent], coordinator: str, count: int = 5,
             rng: random.Random | None = None,
             pause: Callable[[], None] = lambda: None) -> TaskResult:
    """Run one task. What happens, and why, goes into the registry's log.

    pause runs before each step, so a person has time to watch and stop it.
    """
    rng = rng or random.Random()
    boss = agents[coordinator]
    task = secrets.token_hex(8)
    log = registry.log

    def hire(skill: str) -> Agent:
        pause()
        profile = find_partner(registry, boss.profile, skill, reputation.score)
        log.record(coordinator, f"chose {profile.name} for {skill}",
                   "best score with this skill "
                   f"({reputation.score(profile.name):.2f})")
        return agents[profile.name]

    def review(worker: str, good: bool, reason: str) -> None:
        pause()
        reputation.add_review(boss.sign(NETWORK, "review", {
            "task": task, "worker": worker, "good": good, "reason": reason}))

    writer, checker = hire("write_questions"), hire("check_answers")
    writer_name, checker_name = writer.profile.name, checker.profile.name

    pause()
    questions = ask(registry, reputation, boss, writer, "write_questions",
                    {"task": task, "count": count}, rng).get("questions")
    log.record(writer_name, "returned its work", f"{coordinator} asked for it")

    pause()
    verdict = ask(registry, reputation, boss, checker, "check_answers",
                  {"task": task, "count": count, "questions": questions}, rng)
    checker_accepts = verdict.get("problems") == []
    log.record(checker_name,
               f"{'accepted' if checker_accepts else 'rejected'} the work",
               "it solved every question again")

    # The checker could lie too, so the coordinator solves the quiz itself
    # before reviewing anyone. Maths is cheap to check, so this is possible.
    problems = check_questions(questions, count)
    good_work = not problems
    review(writer_name, good_work,
           "all answers are right" if good_work else "; ".join(problems))
    checker_right = checker_accepts == good_work
    review(checker_name, checker_right,
           "its verdict was right" if checker_right else "its verdict was wrong")

    accepted = good_work and checker_accepts
    log.record(coordinator, f"{'delivered' if accepted else 'refused'} the quiz",
               "the checker and its own check agree" if accepted
               else "the checker or its own check found a problem")
    return TaskResult(accepted, questions, writer_name, checker_name)
