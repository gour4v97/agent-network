# Agent Network

A small network where AI agents find each other, prove who they are and earn
trust by making a maths quiz together. Dumroo Hackathon 2026, Problem 2.

No API key is needed. The agents follow fixed rules and use no AI model.

## Setup (Python 3.10+)

```bash
git clone https://github.com/gour4v97/agent-network.git
cd agent-network
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows, use `python` instead of `python3`, and activate with `.venv\Scripts\activate`.

## Run the three agents on one task

```bash
python -m agentnet
```

Run the tests:

```bash
python -m pytest
```

## Open the web page

```bash
python -m agentnet.server
```

Open http://127.0.0.1:8000 and start a task. Each step waits two seconds, so
you can stop one agent, or all of them, while it runs. The page also has a spare
writer and a spare checker, so there is someone to take over.

**Stop & Recall** stops an agent and undoes what it did: its tasks are marked
`RECALLED` and done again by a healthy agent, and the reviews it wrote stop
counting. To see it, finish one task, then press it next to `writer`. To see
scores change, press it next to `coordinator`, which writes the reviews.

The same thing without the page, while the server runs:

```bash
curl -X POST http://127.0.0.1:8000/agents/writer/recall -H "Content-Type: application/json" -d '{"reason": "bad batch", "requeue": true}'
```

Scores and stops last until the server restarts. The log, reviews and tasks are
kept in `data/activity.db`.

## Run each attack

```bash
python -m agentnet.attacks impersonation
```

```bash
python -m agentnet.attacks fake-reviews
```

```bash
python -m agentnet.attacks bad-work
```

Use `all` to run them one after another. Each report shows what the bad agent
tried, how the network answered and what happened to its reputation.
`fake-reviews` runs two versions, and the second one **gets through**. See
`DESIGN.md` for why. The one-page summary is in `ONE_PAGE.md`.

## Status

- [x] Agent profiles
- [x] Signing keys and registry
- [x] Discovery
- [x] Three-agent quiz task
- [x] Reputation
- [x] Attacks: impersonation, fake reviews, bad work
- [x] Activity log and stop button
- [x] Bonus: Stop & Recall
