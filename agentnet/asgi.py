"""ASGI entrypoint for deployment (e.g. uvicorn agentnet.asgi:app)."""
from .activity import ActivityLog
from .network import Network
from .profiles import STANDBY
from .server import DATABASE, create_app

DATABASE.parent.mkdir(parents=True, exist_ok=True)
# Two seconds per step leaves time to read along and press stop.
network = Network(log=ActivityLog(str(DATABASE)), step_seconds=2)
for profile in STANDBY:
    network.join(profile)

app = create_app(network)
