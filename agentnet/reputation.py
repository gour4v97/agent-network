"""How agents gain and lose trust.

score = (good + 1) / (good + bad + 2), so everyone starts at 0.5.

What makes it hard to cheat:
- A review needs a receipt: the worker signs one when it accepts a task, and
  only the agent that gave the task can review it, once.
- Reviews of an agent with the same owner count for nothing.
- Reviews by agents that have not earned trust yet count for nothing. Trust
  starts from the founders, who are named when the network is set up.
- Only the last few reviews from one owner count, so one friend can't push a
  score up forever, and old good work can't hide new bad work.

A score is always worked out again from the saved reviews, so when a human
revokes an agent's reviews, the scores they changed go back by themselves.
"""
from collections import Counter
from dataclasses import dataclass

from .identity import Message
from .profiles import AgentProfile
from .registry import Registry

NETWORK = "network"      # the recipient of receipts and reviews
TRUSTED_SCORE = 0.6      # a reviewer needs this score before it counts
REVIEWS_PER_OWNER = 5


@dataclass(frozen=True)
class Review:
    reviewer: str
    worker: str
    task: str
    good: bool
    reason: str
    weight: float        # 0 means the review was recorded but changed nothing


class Reputation:
    def __init__(self, registry: Registry, founders: set[str]):
        self._registry = registry
        self._founders = frozenset(founders)
        # (task, requester, worker) -> has it been reviewed?
        self._receipts: dict[tuple[str, str, str], bool] = {}
        self._db = registry.log.db
        with self._db.transaction() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY,"
                " reviewer TEXT, reviewer_owner TEXT, worker TEXT, task TEXT,"
                " good INTEGER, reason TEXT, weight REAL,"
                " revoked INTEGER NOT NULL DEFAULT 0)")
            columns = [row["name"] for row in
                       db.execute("PRAGMA table_info(reviews)")]
            if "revoked" not in columns:  # a table from before this column
                db.execute("ALTER TABLE reviews"
                           " ADD COLUMN revoked INTEGER NOT NULL DEFAULT 0")
            # Agents get new keys on every run, so a name from an earlier run
            # is not the same agent. Its reviews are kept but not counted.
            self._earlier_runs = db.execute(
                "SELECT COALESCE(MAX(id), 0) FROM reviews").fetchone()[0]

    def score(self, name: str) -> float:
        with self._db.transaction() as db:
            newest_first = db.execute(
                "SELECT reviewer_owner, good, weight FROM reviews"
                " WHERE worker = ? AND revoked = 0 AND weight > 0 AND id > ?"
                " ORDER BY id DESC", (name, self._earlier_runs)).fetchall()
        good = bad = 0.0
        used = Counter()
        for owner, is_good, weight in newest_first:
            used[owner] += 1
            if used[owner] > REVIEWS_PER_OWNER:
                continue
            if is_good:
                good += weight
            else:
                bad += weight
        return (good + 1) / (good + bad + 2)

    def revoke_reviews_by(self, agent_id: str) -> dict:
        """Cancel every review this agent wrote. Doing it twice changes nothing."""
        mine = "reviewer = ? AND revoked = 0 AND id > ?"
        values = (agent_id, self._earlier_runs)
        with self._db.transaction() as db:
            workers = [row["worker"] for row in db.execute(
                f"SELECT DISTINCT worker FROM reviews WHERE {mine}", values)]
            before = {worker: self.score(worker) for worker in workers}
            revoked = db.execute(
                f"UPDATE reviews SET revoked = 1 WHERE {mine}", values).rowcount
            changes = {worker: round(self.score(worker) - before[worker], 4)
                       for worker in workers}
        return {"reviews_revoked": revoked,
                "reputation_adjustments": {w: c for w, c in changes.items() if c}}

    def add_receipt(self, message: Message) -> None:
        """The worker says: I accepted this task from this requester."""
        worker = self._registry.verify(message, NETWORK)
        task, requester = message.body.get("task"), message.body.get("requester")
        if (message.kind != "receipt" or not isinstance(task, str)
                or not isinstance(requester, str)):
            self._registry.reject(worker.name, "not a valid receipt")
        key = (task, requester, worker.name)
        if key in self._receipts:
            self._registry.reject(worker.name, "receipt already exists")
        self._receipts[key] = False

    def add_review(self, message: Message) -> Review:
        """The requester says: this work was good, or bad, and why."""
        reviewer = self._registry.verify(message, NETWORK)
        body = message.body
        task, worker_name = body.get("task"), body.get("worker")
        good, reason = body.get("good"), body.get("reason")
        if (message.kind != "review" or type(good) is not bool
                or not all(isinstance(x, str)
                           for x in (task, worker_name, reason))):
            self._registry.reject(reviewer.name, "not a valid review")
        if not reviewer.can("review"):
            self._registry.reject(reviewer.name, "not allowed to review")
        key = (task, reviewer.name, worker_name)
        if key not in self._receipts:
            self._registry.reject(reviewer.name, "review without a real task")
        if self._receipts[key]:
            self._registry.reject(reviewer.name, "task was already reviewed")
        self._receipts[key] = True

        worker = self._registry.profile(worker_name)
        review = Review(reviewer.name, worker_name, task, good, reason,
                        self._weight(reviewer, worker))
        with self._db.transaction() as db:
            before = self.score(worker_name)
            db.execute(
                "INSERT INTO reviews (reviewer, reviewer_owner, worker, task,"
                " good, reason, weight) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (reviewer.name, reviewer.owner, worker_name, task, good, reason,
                 review.weight))
            self._registry.log.record(
                reviewer.name,
                f"gave {worker_name} a {'good' if good else 'bad'} review",
                f"{reason} (score {before:.2f} -> {self.score(worker_name):.2f})")
        return review

    def _weight(self, reviewer: AgentProfile, worker: AgentProfile) -> float:
        if reviewer.owner == worker.owner:
            return 0.0
        if reviewer.name in self._founders:
            return 1.0
        score = self.score(reviewer.name)
        return score if score >= TRUSTED_SCORE else 0.0
