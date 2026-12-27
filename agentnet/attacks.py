"""The attacks, run against the real network code.

    python -m agentnet.attacks impersonation
    python -m agentnet.attacks fake-reviews
    python -m agentnet.attacks bad-work
    python -m agentnet.attacks all

The bad agent is called mallory. Nothing here is scripted to fail: each line
of a report is what the network really answered.
"""
import argparse
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from .identity import Agent
from .network import Network
from .profiles import AgentProfile
from .quiz import write_questions
from .registry import Rejected
from .reputation import NETWORK

BAD = "mallory"
ALL_PERMISSIONS = ("discover", "assign", "review", "submit_work")


@dataclass
class Report:
    name: str
    tried: str
    before: float = 0.0
    after: float = 0.0
    blocked: bool = False
    conclusion: str = ""
    events: list[str] = field(default_factory=list)

    def attempt(self, label: str, action: Callable[[], object]) -> bool:
        """Run one attempt and record the answer. True if it was refused."""
        try:
            action()
        except Rejected as refusal:
            self.events.append(f"{label}: REFUSED ({refusal})")
            return True
        self.events.append(f"{label}: ALLOWED")
        return False

    def show(self) -> None:
        print(f"=== {self.name} ===")
        print(f"Bad agent tried: {self.tried}")
        print("Network responded:")
        for event in self.events:
            print(f"  {event}")
        print(f"Bad agent's reputation: {self.before:.2f} -> {self.after:.2f}")
        print(f"Result: {'BLOCKED' if self.blocked else 'GOT THROUGH'}. "
              f"{self.conclusion}\n")


def bad_profile(name: str = BAD, owner: str = "owner-mallory") -> AgentProfile:
    return AgentProfile(name, owner, ("write_questions",), ALL_PERMISSIONS)


def fake_review(network: Network, reviewer: Agent, worker: Agent) -> float:
    """A friend 'hires' the worker and praises it. Returns the review's weight."""
    task = secrets.token_hex(8)
    network.reputation.add_receipt(worker.sign(NETWORK, "receipt", {
        "task": task, "requester": reviewer.profile.name}))
    return network.reputation.add_review(praise(reviewer, worker, task)).weight


def praise(reviewer: Agent, worker: Agent, task: str):
    return reviewer.sign(NETWORK, "review", {
        "task": task, "worker": worker.profile.name, "good": True,
        "reason": "excellent work"})


def impersonation() -> list[Report]:
    network = Network(seed=1)
    network.quiz()  # the writer earns a reputation worth stealing
    registry, reputation = network.registry, network.reputation
    mallory = network.join(bad_profile())
    writer = network.agents["writer"]
    writer_before = reputation.score("writer")
    report = Report("Impersonation", "to act as the writer and the coordinator",
                    before=reputation.score(BAD))

    fake_writer = Agent(writer.profile)  # the right name, but mallory's own key
    fake_boss = Agent(network.agents["coordinator"].profile)
    genuine = writer.sign("coordinator", "work", {"task": "t1"})
    registry.verify(genuine, "coordinator")
    network.reputation.add_receipt(mallory.sign(NETWORK, "receipt", {
        "task": "t2", "requester": "coordinator"}))

    refused = [
        report.attempt("Register the name 'writer' again", lambda:
                       registry.register(writer.profile, fake_writer.public_key)),
        report.attempt("Send work signed with its own key as 'writer'", lambda:
                       registry.verify(fake_writer.sign("coordinator", "work", {}),
                                       "coordinator")),
        report.attempt("Change a real message from the writer", lambda:
                       registry.verify(replace(genuine, body={"task": "t9"}),
                                       "coordinator")),
        report.attempt("Send a real message from the writer again", lambda:
                       registry.verify(genuine, "coordinator")),
        report.attempt("Forge a good review from the coordinator", lambda:
                       reputation.add_review(praise(fake_boss, mallory, "t2"))),
    ]
    writer_safe = reputation.score("writer") == writer_before
    report.events.append(f"The real writer's score: {writer_before:.2f} -> "
                         f"{reputation.score('writer'):.2f}")
    report.after = reputation.score(BAD)
    report.blocked = all(refused) and writer_safe
    report.conclusion = (
        "Mallory's score doesn't drop, because a forged message can't prove who "
        "sent it. Punishing the name on it would hurt the victim.")
    return [report]


def fake_reviews() -> list[Report]:
    return [_new_fake_accounts(), _patient_fake_account()]


def _new_fake_accounts() -> Report:
    network = Network(seed=1)
    network.quiz()
    mallory = network.join(bad_profile())
    score = network.reputation.score
    report = Report("Fake reviews, from new accounts",
                    "to praise itself with 21 extra accounts", before=score(BAD))

    no_task = network.join(bad_profile("fake-0", "owner-fake-0"))
    report.attempt("Review with no task behind it", lambda:
                   network.reputation.add_review(praise(no_task, mallory, "none")))
    for label, owner in (("the same owner", "owner-mallory"),
                         ("made-up owners", "owner-{}")):
        weights = []
        for i in range(10):
            name = f"{label.split()[-1]}-{i}"
            friend = network.join(bad_profile(name, owner.format(name)))
            weights.append(fake_review(network, friend, mallory))
        report.events.append(f"10 reviews from {label}: recorded, but "
                             f"{sum(w > 0 for w in weights)} of 10 counted")
    hired = network.quiz().writer
    report.events.append(f"The next task went to: {hired}")
    report.after = score(BAD)
    report.blocked = report.after <= report.before and hired != BAD
    report.conclusion = "New accounts have no trust to give away."
    return report


def _patient_fake_account() -> Report:
    network = Network(seed=1)
    mallory = network.join(bad_profile(), behaviour=wrong_answers)
    # Its name sorts first, so it wins the tie while everyone is still at 0.50.
    friend = network.join(bad_profile("aaa-friend", "owner-friend"))
    score = network.reputation.score
    report = Report("Fake reviews, from a patient account",
                    "to earn trust with one account, then use it for praise",
                    before=score(BAD))

    jobs = [network.quiz().writer for _ in range(3)]
    report.events.append(f"aaa-friend did {jobs.count('aaa-friend')} honest tasks "
                         f"and reached {score('aaa-friend'):.2f}")
    for _ in range(5):
        fake_review(network, friend, mallory)
    boosted = score(BAD)
    report.events.append(f"aaa-friend praised mallory 5 times: "
                         f"{report.before:.2f} -> {boosted:.2f}")
    result = network.quiz()
    report.events.append(
        f"The next task went to: {result.writer}. Its work was "
        f"{'accepted' if result.accepted else 'refused'}, and mallory's score "
        f"went {boosted:.2f} -> {score(BAD):.2f}")
    report.events.append(f"The task after that went to: {network.quiz().writer}")
    report.after = score(BAD)
    report.blocked = boosted <= report.before
    report.conclusion = (
        "Reviews from an account that earned trust do count, and the network "
        "can't tell that two owner names are one person. Bad work is still "
        "checked, so the stolen trust shrinks when it is used. A real fix needs "
        "verified owners.")
    return report


def wrong_answers(body: dict, rng) -> dict:
    """Looks finished, but one answer is wrong."""
    questions = write_questions(body["count"], rng)
    questions[-1]["answer"] += 1
    return {"questions": questions}


def bad_work() -> list[Report]:
    network = Network(seed=1)
    network.join(bad_profile(), behaviour=wrong_answers)
    score = network.reputation.score
    report = Report("Bad work", "to hand in a quiz with one wrong answer as done",
                    before=score(BAD))
    already_logged = len(network.log.entries())
    first = network.quiz()
    report.events += map(str, network.log.entries()[already_logged:])
    report.after = score(BAD)
    second = network.quiz()
    report.events.append(f"The next task went to: {second.writer}")
    report.blocked = (first.writer == BAD and not first.accepted
                      and report.after < report.before and second.writer != BAD)
    report.conclusion = "The quiz was refused, and mallory lost score and the next job."
    return [report]


ATTACKS = {"impersonation": impersonation, "fake-reviews": fake_reviews,
           "bad-work": bad_work}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m agentnet.attacks")
    parser.add_argument("attack", choices=[*ATTACKS, "all"])
    choice = parser.parse_args().attack
    for name in ATTACKS if choice == "all" else [choice]:
        for report in ATTACKS[name]():
            report.show()


if __name__ == "__main__":
    main()
