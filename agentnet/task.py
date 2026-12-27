"""One quiz task done by three agents, using only signed messages."""
import json
import random
import secrets
from collections.abc import Callable
from dataclasses import dataclass

from .database import Database
from .discovery import find_partner
from .identity import Agent
from .quiz import check_questions, write_questions
from .registry import Registry, Stopped
from .reputation import NETWORK, Reputation


@dataclass
class TaskResult:
    accepted: bool
    questions: object    # whatever the writer sent; only trust it if accepted
    writer: str
    checker: str
    task: str = ""


class Tasks:
    """Every task, who worked on it and how it ended. Rows are never deleted.

    IN_PROGRESS becomes COMPLETED, REFUSED (bad work) or ENDED_EARLY.
    A human can turn IN_PROGRESS or COMPLETED into RECALLED.
    """

    def __init__(self, db: Database):
        self._db = db
        with db.transaction() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY,"
                " task_id TEXT UNIQUE, coordinator TEXT, writer TEXT,"
                " checker TEXT, count INTEGER, questions TEXT, status TEXT,"
                " recalled_by_agent TEXT, parent_task_id TEXT)")
            # As with reviews, tasks from earlier runs belong to old keys.
            self._earlier_runs = connection.execute(
                "SELECT COALESCE(MAX(id), 0) FROM tasks").fetchone()[0]

    def start(self, coordinator: str, count: int, parent: str | None) -> str:
        task = secrets.token_hex(8)
        with self._db.transaction() as db:
            db.execute(
                "INSERT INTO tasks (task_id, coordinator, count, status,"
                " parent_task_id) VALUES (?, ?, ?, 'IN_PROGRESS', ?)",
                (task, coordinator, count, parent))
        return task

    def set_writer(self, task: str, name: str) -> None:
        with self._db.transaction() as db:
            db.execute("UPDATE tasks SET writer = ? WHERE task_id = ?", (name, task))

    def set_checker(self, task: str, name: str) -> None:
        with self._db.transaction() as db:
            db.execute("UPDATE tasks SET checker = ? WHERE task_id = ?", (name, task))

    def finish(self, task: str, status: str, questions: object = None) -> bool:
        """False if the task is no longer in progress, so was recalled."""
        with self._db.transaction() as db:
            return db.execute(
                "UPDATE tasks SET status = ?, questions = ?"
                " WHERE task_id = ? AND status = 'IN_PROGRESS'",
                (status, json.dumps(questions), task)).rowcount == 1

    def newest(self, limit: int = -1) -> list[dict]:
        """This run's tasks, newest first."""
        with self._db.transaction() as db:
            rows = db.execute(
                "SELECT task_id, coordinator, writer, checker, count, questions,"
                " status, recalled_by_agent, parent_task_id FROM tasks"
                " WHERE id > ? ORDER BY id DESC LIMIT ?",
                (self._earlier_runs, limit)).fetchall()
        return [{**row, "questions": json.loads(row["questions"] or "null")}
                for row in map(dict, rows)]

    def get(self, task: str) -> dict:
        return next(row for row in self.newest() if row["task_id"] == task)

    def recall_tasks_by(self, agent_id: str) -> list[dict]:
        """Quarantine this agent's work. Returns what is needed to redo it.

        Finding and marking happen in one transaction, so no task is ever
        returned twice.
        """
        with self._db.transaction() as db:
            recalled = [dict(row) for row in db.execute(
                "SELECT task_id, coordinator, count FROM tasks"
                " WHERE ? IN (writer, checker) AND id > ?"
                " AND status IN ('COMPLETED', 'IN_PROGRESS') ORDER BY id",
                (agent_id, self._earlier_runs))]
            db.executemany(
                "UPDATE tasks SET status = 'RECALLED', recalled_by_agent = ?"
                " WHERE task_id = ?",
                [(agent_id, task["task_id"]) for task in recalled])
        return recalled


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
             pause: Callable[[], None] = lambda: None,
             tasks: Tasks | None = None,
             parent: str | None = None) -> TaskResult:
    """Run one task. What happens, and why, goes into the registry's log.

    pause runs before each step, so a person has time to watch and stop it.
    parent is the recalled task that this one replaces, if any.
    """
    tasks = tasks or Tasks(registry.log.db)
    task = tasks.start(coordinator, count, parent)
    try:
        return _do_quiz(registry, reputation, agents, coordinator, count,
                        rng or random.Random(), pause, tasks, task)
    except Exception:
        tasks.finish(task, "ENDED_EARLY")  # a recalled task stays RECALLED
        raise


def _do_quiz(registry: Registry, reputation: Reputation,
             agents: dict[str, Agent], coordinator: str, count: int,
             rng: random.Random, pause: Callable[[], None],
             tasks: Tasks, task: str) -> TaskResult:
    boss = agents[coordinator]
    log = registry.log

    def next_step() -> None:
        pause()
        if tasks.get(task)["status"] == "RECALLED":
            raise Stopped("the task was recalled by a human")

    def hire(skill: str) -> Agent:
        next_step()
        profile = find_partner(registry, boss.profile, skill, reputation.score)
        log.record(coordinator, f"chose {profile.name} for {skill}",
                   "best score with this skill "
                   f"({reputation.score(profile.name):.2f})")
        return agents[profile.name]

    def review(worker: str, good: bool, reason: str) -> None:
        next_step()
        reputation.add_review(boss.sign(NETWORK, "review", {
            "task": task, "worker": worker, "good": good, "reason": reason}))

    writer = hire("write_questions")
    writer_name = writer.profile.name
    tasks.set_writer(task, writer_name)
    checker = hire("check_answers")
    checker_name = checker.profile.name
    tasks.set_checker(task, checker_name)

    next_step()
    questions = ask(registry, reputation, boss, writer, "write_questions",
                    {"task": task, "count": count}, rng).get("questions")
    log.record(writer_name, "returned its work", f"{coordinator} asked for it")

    next_step()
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
    if not tasks.finish(task, "COMPLETED" if accepted else "REFUSED",
                        questions if accepted else None):
        raise Stopped("the task was recalled by a human")
    log.record(coordinator, f"{'delivered' if accepted else 'refused'} the quiz",
               "the checker and its own check agree" if accepted
               else "the checker or its own check found a problem")
    return TaskResult(accepted, questions, writer_name, checker_name, task)
