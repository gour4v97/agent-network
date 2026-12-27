# Agent Network: Dumroo Hackathon 2026, Problem 2

Three agents make a checked maths quiz together. A **coordinator** finds a **writer** and a **checker**, with no person choosing.

## Design

- **Identity.** Every message is signed with the agent's own key (Ed25519) and can be used once. A name belongs to the first key that registers it.
- **Discovery.** The coordinator picks the best score among agents with the right skill, permission and a different owner.
- **Trust.** Score = (good + 1) / (good + bad + 2), starting at 0.50. A worker signs a receipt *before* it starts, so it can't dodge a bad review. Only that task's requester can review it, once.
- **Why it is hard to cheat.** Reviews from the same owner or from accounts below 0.6 count for nothing. Only the last 5 reviews from one owner count. The coordinator solves the quiz itself, so a lying checker loses score too.
- **Human control.** A web page shows every action and its reason, and can stop one agent or all of them during a task.
- **Audit log.** Each entry's hash covers the one before it, so changing an old entry is noticed.

## Our bonus: Stop & Recall

A stop button prevents future damage, but bad work may already be out. One click stops an agent, recalls its tasks, cancels the reviews it wrote, works the scores out again and gives the tasks to a healthy agent. Nothing is deleted, and pressing it twice changes nothing more. **The idea** came from factory batch recalls and `git revert`. **Its limit:** it can undo what is inside the network. An email or a payment could only be flagged, not unsent.

## Attack results

| Attack | What the network did | Bad agent's score |
|---|---|---|
| Impersonation | **Blocked.** Refused 5 of 5: taken name, wrong key, changed message, repeated message, forged review | 0.50 → 0.50 |
| Fake reviews, new accounts | **Blocked.** 0 of 20 reviews counted | 0.50 → 0.50 |
| Fake reviews, patient account | **Got through.** A friend did 3 honest tasks, then its praise counted. The bad agent won one task, and its bad work was refused | 0.50 → 0.83 → 0.71 |
| Bad work | **Blocked.** One wrong answer in five was caught, and the next task went to someone else | 0.50 → 0.33 |

The patient attack works because owner names are not verified, so one person can look like two. Once a person notices, Stop & Recall on the friend account cancels its praise. An impersonator's score doesn't drop because a forged message can't prove who sent it, and punishing the name on it would hurt the victim.

## What we left out, and why

- **A real AI model.** The agents follow fixed rules, so anyone can run this without an API key and get checkable results.
- **Verified owners.** This would fix the patient attack, but needs a real identity service.
- **Separate machines and saved keys.** All agents run in one program and get new keys on each run. That is enough to show the rules.
- **Work that code can't check.** Maths answers can be solved again. Essays would need another kind of check.
- **A fair chance for newcomers.** The best score always wins, so new agents wait until others drop.

## AI log

- **Used for:** Claude Code planned the work and wrote the code, tests and first draft of this page.
- **Got wrong:** its first trust rule meant nobody could ever earn trust, because everyone starts new; it now starts from a founder, the coordinator. Its first stop switch let a stopped coordinator still choose partners. Its reputation design can still be beaten by the patient attack. The plan for Stop & Recall expected review and task tables that did not exist yet, so they had to be built first.
- **Changed or rejected:** we rejected its 4-hour plan and kept the 24-hour one, and we chose Stop & Recall over its first bonus idea, the audit log. *[Add what you changed after reading the code.]*
