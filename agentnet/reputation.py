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
"""
from collections import defaultdict, deque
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
        # worker -> reviewer's owner -> that owner's latest counted reviews
        self._counted: dict[str, dict[str, deque[Review]]] = defaultdict(
            lambda: defaultdict(lambda: deque(maxlen=REVIEWS_PER_OWNER)))

    def score(self, name: str) -> float:
        by_owner = self._counted.get(name, {})
        reviews = [r for latest in by_owner.values() for r in latest]
        good = sum(r.weight for r in reviews if r.good)
        bad = sum(r.weight for r in reviews if not r.good)
        return (good + 1) / (good + bad + 2)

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
        before = self.score(worker_name)
        if review.weight > 0:
            self._counted[worker_name][reviewer.owner].append(review)
        self._registry.log.record(
            reviewer.name, f"gave {worker_name} a {'good' if good else 'bad'} review",
            f"{reason} (score {before:.2f} -> {self.score(worker_name):.2f})")
        return review

    def _weight(self, reviewer: AgentProfile, worker: AgentProfile) -> float:
        if reviewer.owner == worker.owner:
            return 0.0
        if reviewer.name in self._founders:
            return 1.0
        score = self.score(reviewer.name)
        return score if score >= TRUSTED_SCORE else 0.0
