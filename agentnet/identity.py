"""Keys and signed messages: how an agent proves who it is.

Each agent holds an Ed25519 private key that never leaves the Agent object.
Everyone else only sees the public key.
"""
import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from .profiles import AgentProfile


@dataclass(frozen=True)
class Message:
    sender: str
    recipient: str
    kind: str
    body: dict
    nonce: str          # used once, so a copied message is refused
    timestamp: float    # old messages are refused
    signature: bytes = b""

    def signed_bytes(self) -> bytes:
        """Every field except the signature, always in the same order."""
        fields = [self.sender, self.recipient, self.kind, self.body,
                  self.nonce, self.timestamp]
        return json.dumps(fields, sort_keys=True).encode()


class Agent:
    def __init__(self, profile: AgentProfile, behaviour: Callable | None = None):
        self.profile = profile
        self.behaviour = behaviour  # None means the normal work for its skill
        self._private_key = Ed25519PrivateKey.generate()

    @property
    def public_key(self) -> Ed25519PublicKey:
        return self._private_key.public_key()

    def sign(self, recipient: str, kind: str, body: dict) -> Message:
        fields = dict(sender=self.profile.name, recipient=recipient, kind=kind,
                      body=body, nonce=secrets.token_hex(16),
                      timestamp=time.time())
        signature = self._private_key.sign(Message(**fields).signed_bytes())
        return Message(**fields, signature=signature)
