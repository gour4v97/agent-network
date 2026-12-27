"""One quiz task done by three agents, using only signed messages."""
import random
import secrets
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
    steps: list[str]     # what happened and why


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
             rng: random.Random | None = None) -> TaskResult:
    rng = rng or random.Random()
    boss = agents[coordinator]
    task = secrets.token_hex(8)
    steps = []

    def hire(skill: str) -> Agent:
        profile = find_partner(registry, boss.profile, skill, reputation.score)
        steps.append(f"{coordinator} chose {profile.name} for {skill} "
                     f"(score {reputation.score(profile.name):.2f})")
        return agents[profile.name]

    def review(worker: str, good: bool, reason: str) -> None:
        before = reputation.score(worker)
        reputation.add_review(boss.sign(NETWORK, "review", {
            "task": task, "worker": worker, "good": good, "reason": reason}))
        steps.append(f"{coordinator} gave {worker} a "
                     f"{'good' if good else 'bad'} review: {reason} "
                     f"(score {before:.2f} -> {reputation.score(worker):.2f})")

    writer, checker = hire("write_questions"), hire("check_answers")
    writer_name, checker_name = writer.profile.name, checker.profile.name

    questions = ask(registry, reputation, boss, writer, "write_questions",
                    {"task": task, "count": count}, rng).get("questions")
    steps.append(f"{writer_name} returned its work")

    verdict = ask(registry, reputation, boss, checker, "check_answers",
                  {"task": task, "count": count, "questions": questions}, rng)
    checker_accepts = verdict.get("problems") == []
    steps.append(f"{checker_name} "
                 f"{'accepted' if checker_accepts else 'rejected'} the work")

    # The checker could lie too, so the coordinator solves the quiz itself
    # before reviewing anyone. Maths is cheap to check, so this is possible.
    problems = check_questions(questions, count)
    good_work = not problems
    review(writer_name, good_work,
           "all answers are right" if good_work else "; ".join(problems))
    checker_right = checker_accepts == good_work
    review(checker_name, checker_right,
           "its verdict was right" if checker_right else "its verdict was wrong")

    return TaskResult(good_work and checker_accepts, questions, writer_name,
                      checker_name, steps)
