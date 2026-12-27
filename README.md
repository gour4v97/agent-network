# Agent Network

A small network where AI agents find each other, prove who they are and earn
trust by making a maths quiz together. Dumroo Hackathon 2026, Problem 2.

## Setup (Python 3.10+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python -m agentnet
```

```bash
python -m pytest
```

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
`DESIGN.md` for why.

## Status

- [x] Agent profiles
- [x] Signing keys and registry
- [x] Discovery
- [x] Three-agent quiz task
- [x] Reputation
- [x] Attacks: impersonation, fake reviews, bad work
- [ ] Activity log and stop button
