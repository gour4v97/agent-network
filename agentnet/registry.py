"""The list of known agents, and the check every message must pass."""
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .identity import Message
from .profiles import AgentProfile

MAX_AGE_SECONDS = 60


class Rejected(Exception):
    """A registration or message the network refuses."""


class Registry:
    def __init__(self, clock=time.time):
        self._clock = clock
        self._agents: dict[str, tuple[AgentProfile, Ed25519PublicKey]] = {}
        self._used_nonces: set[tuple[str, str]] = set()
        self.rejections: list[tuple[str, str]] = []  # (claimed sender, reason)

    def register(self, profile: AgentProfile, public_key: Ed25519PublicKey) -> None:
        # A name belongs to the first key that registers it.
        if profile.name.casefold() in (n.casefold() for n in self._agents):
            self._reject(profile.name, "name is already registered")
        self._agents[profile.name] = (profile, public_key)

    def profile(self, name: str) -> AgentProfile:
        return self._agents[name][0]

    def profiles(self) -> list[AgentProfile]:
        return [profile for profile, _ in self._agents.values()]

    def verify(self, message: Message, recipient: str) -> AgentProfile:
        """Return the sender's profile, or raise Rejected."""
        sender = message.sender
        if sender not in self._agents:
            self._reject(sender, "unknown sender")
        profile, public_key = self._agents[sender]
        try:
            public_key.verify(message.signature, message.signed_bytes())
        except InvalidSignature:
            self._reject(sender, "bad signature")
        if message.recipient != recipient:
            self._reject(sender, "message was meant for someone else")
        if not abs(self._clock() - message.timestamp) <= MAX_AGE_SECONDS:
            self._reject(sender, "message is too old or from the future")
        if (sender, message.nonce) in self._used_nonces:
            self._reject(sender, "message was already used")
        self._used_nonces.add((sender, message.nonce))
        return profile

    def _reject(self, sender: str, reason: str) -> None:
        self.rejections.append((sender, reason))
        raise Rejected(f"{sender}: {reason}")
