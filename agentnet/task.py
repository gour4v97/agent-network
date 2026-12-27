"""One quiz task done by three agents, using only signed messages."""
import random
import secrets
from dataclasses import dataclass, field

from .discovery import find_partner, neutral_score
from .identity import Agent, Message
from .quiz import check_questions, write_questions
from .registry import Registry


@dataclass
class TaskResult:
    accepted: bool
    questions: list
    problems: list
    writer: str
    checker: str
    steps: list[str] = field(default_factory=list)  # what happened and why


def writer_work(body: dict, rng: random.Random) -> dict:
    return {"questions": write_questions(body["count"], rng)}


def checker_work(body: dict, rng: random.Random) -> dict:
    return {"problems": check_questions(body["questions"], body["count"])}


BEHAVIOURS = {"write_questions": writer_work, "check_answers": checker_work}


def ask(registry: Registry, boss: Agent, worker: Agent, skill: str,
        body: dict, rng: random.Random) -> dict:
    """Send a signed request and return the body of the signed reply."""
    name, worker_name = boss.profile.name, worker.profile.name
    if not boss.profile.can("assign"):
        raise PermissionError(f"{name} may not assign work")
    request = boss.sign(worker_name, "assign", body)
    registry.verify(request, worker_name)          # the worker checks the boss
    reply: Message = worker.sign(name, "work",
                                 {"task": body["task"],
                                  **BEHAVIOURS[skill](request.body, rng)})
    sender = registry.verify(reply, name)          # the boss checks the worker
    if sender.name != worker_name or reply.body["task"] != body["task"]:
        raise ValueError("reply does not match the request")
    return reply.body


def run_quiz(registry: Registry, agents: dict[str, Agent], coordinator: str,
             count: int = 5, rng: random.Random | None = None,
             score=neutral_score) -> TaskResult:
    rng = rng or random.Random()
    boss = agents[coordinator]
    task = secrets.token_hex(8)
    steps = []

    def hire(skill: str) -> Agent:
        profile = find_partner(registry, boss.profile, skill, score)
        steps.append(f"{coordinator} chose {profile.name} for {skill} "
                     f"(score {score(profile.name):.2f})")
        return agents[profile.name]

    writer, checker = hire("write_questions"), hire("check_answers")

    work = ask(registry, boss, writer, "write_questions",
               {"task": task, "count": count}, rng)
    questions = work["questions"]
    steps.append(f"{writer.profile.name} returned {len(questions)} questions")

    verdict = ask(registry, boss, checker, "check_answers",
                  {"task": task, "count": count, "questions": questions}, rng)
    problems = verdict["problems"]
    accepted = not problems
    steps.append(f"{checker.profile.name} "
                 + ("accepted the work" if accepted
                    else f"rejected the work: {'; '.join(problems)}"))

    return TaskResult(accepted, questions, problems, writer.profile.name,
                      checker.profile.name, steps)
