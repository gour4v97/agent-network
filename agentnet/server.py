"""The web page where a person watches the agents and stops them.

    python -m agentnet.server      then open http://127.0.0.1:8000

It has no login, so it only listens on this computer.
"""
import threading
from dataclasses import asdict
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .activity import ActivityLog
from .attacks import ATTACKS
from .network import Network
from .profiles import STANDBY
from .registry import Rejected

PAGE = Path(__file__).with_name("page.html")
DATABASE = Path("data/activity.db")


class Order(BaseModel):
    agent: str | None = None  # None means every agent
    why: str = ""


class Recall(BaseModel):
    reason: str
    requeue: bool = True


def create_app(network: Network) -> FastAPI:
    app = FastAPI(title="Agent Network")
    running = threading.Lock()

    def run_task() -> None:
        try:
            network.quiz()
        except (Rejected, LookupError):
            pass  # already in the log, which the page shows
        finally:
            running.release()

    def check_agent(name: str) -> None:
        if name not in network.agents:
            raise HTTPException(404, f"no agent called {name}")

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(PAGE)

    @app.get("/api/state")
    def state() -> dict:
        tasks = network.tasks.newest(limit=20)
        done = tasks and tasks[0]["status"] == "COMPLETED" and not running.locked()
        return {
            "agents": [{**asdict(p),
                        "score": round(network.reputation.score(p.name), 2),
                        "stopped": network.control.is_stopped(p.name)}
                       for p in network.registry.profiles()],
            "all_stopped": network.control.all_stopped,
            "running": running.locked(),
            "quiz": tasks[0]["questions"] if done else None,
            "tasks": tasks,
            "log": [asdict(e) for e in network.log.entries(newest=100)],
            "log_intact": network.log.is_intact(),
        }

    @app.post("/api/start")
    def start() -> dict:
        if not running.acquire(blocking=False):
            raise HTTPException(409, "a task is already running")
        threading.Thread(target=run_task, daemon=True).start()
        return {"started": True}

    @app.post("/api/stop")
    def stop(order: Order) -> dict:
        if order.agent is None:
            network.control.stop_all(order.why)
        else:
            check_agent(order.agent)
            network.control.stop(order.agent, order.why)
        return {"stopped": order.agent or "everyone"}

    @app.post("/api/resume")
    def resume(order: Order) -> dict:
        if order.agent is None:
            network.control.resume_all(order.why)
        else:
            check_agent(order.agent)
            network.control.resume(order.agent, order.why)
        return {"resumed": order.agent or "everyone"}

    @app.post("/agents/{agent_id}/recall")
    def recall(agent_id: str, order: Recall) -> dict:
        check_agent(agent_id)
        return network.stop_and_recall(agent_id, order.reason, order.requeue)

    @app.post("/api/attacks/{attack_name}")
    def run_attack(attack_name: str) -> dict:
        if attack_name == "all":
            names = list(ATTACKS)
        elif attack_name in ATTACKS:
            names = [attack_name]
        else:
            raise HTTPException(404, f"no attack called {attack_name}")
        reports = [asdict(report) for name in names for report in ATTACKS[name]()]
        return {"attack": attack_name, "reports": reports}

    return app


if __name__ == "__main__":
    DATABASE.parent.mkdir(exist_ok=True)
    # Two seconds per step leaves time to read along and press stop.
    network = Network(log=ActivityLog(str(DATABASE)), step_seconds=2)
    for profile in STANDBY:
        network.join(profile)
    uvicorn.run(create_app(network), host="127.0.0.1", port=8000)
