"""The human's stop switch, for one agent or for everyone."""
from .activity import ActivityLog


class Control:
    def __init__(self, log: ActivityLog):
        self._log = log
        self._stopped: set[str] = set()
        self.all_stopped = False

    def is_stopped(self, name: str) -> bool:
        return self.all_stopped or name in self._stopped

    def stop(self, name: str, why: str = "") -> None:
        self._stopped.add(name)
        self._log.record("human", f"stopped {name}", why)

    def resume(self, name: str, why: str = "") -> None:
        self._stopped.discard(name)
        self._log.record("human", f"resumed {name}", why)

    def stop_all(self, why: str = "") -> None:
        self.all_stopped = True
        self._log.record("human", "stopped every agent", why)

    def resume_all(self, why: str = "") -> None:
        """Lift the stop for everyone. Agents stopped by name stay stopped."""
        self.all_stopped = False
        self._log.record("human", "lifted the stop for every agent", why)
