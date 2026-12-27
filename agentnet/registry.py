"""The list of known agents, and the check every message must pass."""
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .activity import ActivityLog
from .control import Control
from .identity import Message
from .profiles import AgentProfile

MAX_AGE_SECONDS = 60


class Rejected(Exception):
    """A registration or message the network refuses."""


class Stopped(Rejected):
    """Refused because a human stopped the agent."""


class Registry:
    def __init__(self, clock=time.time, log: ActivityLog | None = None):
        self._clock = clock
        self.log = log or ActivityLog()
        self.control = Control(self.log)
        self._agents: dict[str, tuple[AgentProfile, Ed25519PublicKey]] = {}
        self._used_nonces: set[tuple[str, str]] = set()

    def register(self, profile: AgentProfile, public_key: Ed25519PublicKey) -> None:
        # A name belongs to the first key that registers it.
        if profile.name.casefold() in (n.casefold() for n in self._agents):
            self.reject(profile.name, "name is already registered")
        self._agents[profile.name] = (profile, public_key)
        self.log.record(profile.name, "joined", f"owned by {profile.owner}")

    def profile(self, name: str) -> AgentProfile:
        return self._agents[name][0]

    def profiles(self) -> list[AgentProfile]:
        return [profile for profile, _ in self._agents.values()]

    def verify(self, message: Message, recipient: str) -> AgentProfile:
        """Return the sender's profile, or raise Rejected."""
        sender = message.sender
        if sender not in self._agents:
            self.reject(sender, "unknown sender")
        profile, public_key = self._agents[sender]
        try:
            public_key.verify(message.signature, message.signed_bytes())
        except InvalidSignature:
            self.reject(sender, "bad signature")
        if message.recipient != recipient:
            self.reject(sender, "message was meant for someone else")
        if not abs(self._clock() - message.timestamp) <= MAX_AGE_SECONDS:
            self.reject(sender, "message is too old or from the future")
        if (sender, message.nonce) in self._used_nonces:
            self.reject(sender, "message was already used")
        self._used_nonces.add((sender, message.nonce))
        # Every message passes here, so a stopped agent can't take part at all.
        for name in (sender, recipient):
            if self.control.is_stopped(name):
                self.reject(sender, f"{name} was stopped by a human", Stopped)
        return profile

    def reject(self, sender: str, reason: str, error=Rejected) -> None:
        # The sender is only what the message claims, so the log says so.
        self.log.record("network", f"refused a request in the name of {sender}",
                        reason)
        raise error(f"{sender}: {reason}")
