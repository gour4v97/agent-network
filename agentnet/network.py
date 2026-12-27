"""Puts the parts together: one registry, one reputation ledger, the agents."""
import json
import random
import time
from collections.abc import Callable

from .activity import ActivityLog
from .identity import Agent
from .profiles import AGENTS, AgentProfile
from .registry import Registry, Rejected
from .reputation import Reputation
from .task import Tasks, TaskResult, run_quiz


class Network:
    """Starts with the three honest agents. Others can join later."""

    def __init__(self, seed: int | None = None, log: ActivityLog | None = None,
                 step_seconds: float = 0):
        self.registry = Registry(log=log)
        self.log = self.registry.log
        self.control = self.registry.control
        self._step_seconds = step_seconds
        self.reputation = Reputation(self.registry, founders={"coordinator"})
        self.tasks = Tasks(self.log.db)
        self.agents: dict[str, Agent] = {}
        self._rng = random.Random(seed)
        for profile in AGENTS:
            self.join(profile)

    def join(self, profile: AgentProfile,
             behaviour: Callable | None = None) -> Agent:
        agent = Agent(profile, behaviour)
        self.registry.register(profile, agent.public_key)
        self.agents[profile.name] = agent
        return agent

    def quiz(self, count: int = 5, parent: str | None = None,
             step_seconds: float | None = None) -> TaskResult:
        wait = self._step_seconds if step_seconds is None else step_seconds
        try:
            return run_quiz(self.registry, self.reputation, self.agents,
                            "coordinator", count, self._rng,
                            pause=lambda: time.sleep(wait),
                            tasks=self.tasks, parent=parent)
        except (Rejected, LookupError) as problem:
            self.log.record("network", "ended the task early", str(problem))
            raise

    def stop_and_recall(self, agent_id: str, reason: str,
                        requeue: bool = True) -> dict:
        """Stop an agent and undo what it already did: tasks and reviews.

        Safe to repeat: what was recalled once is not found again.
        """
        if agent_id not in self.agents:
            raise LookupError(f"no agent called {agent_id}")
        self.control.stop(agent_id, reason)  # first, so it can't do more
        with self.log.db.transaction():      # both, or neither
            recalled = self.tasks.recall_tasks_by(agent_id)
            reviews = self.reputation.revoke_reviews_by(agent_id)
        replacements = [self._replace(task) for task in recalled] if requeue else []

        self.log.record("human", "AGENT_RECALLED", json.dumps({
            "agent_id": agent_id, "reason": reason,
            "tasks_recalled": len(recalled),
            "reviews_revoked": reviews["reviews_revoked"],
            "tasks_requeued": len(replacements)}))
        return {"agent_id": agent_id, "status": "STOPPED_AND_RECALLED",
                "reason": reason,
                "tasks_recalled": [task["task_id"] for task in recalled],
                **reviews, "tasks_requeued": replacements}

    def _replace(self, recalled: dict) -> dict:
        """Do a recalled task again. Discovery skips the stopped agent."""
        parent = recalled["task_id"]
        try:
            self.quiz(recalled["count"], parent, step_seconds=0)
        except Exception:
            pass  # its row says ENDED_EARLY; the other tasks still get a turn
        task = next(t for t in self.tasks.newest() if t["parent_task_id"] == parent)
        return {key: task[key] for key in
                ("task_id", "parent_task_id", "status", "writer", "checker")}
