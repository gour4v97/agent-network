"""The work itself: writing maths questions and checking them.

No AI model is used. The writer follows simple rules, and the checker solves
every question again without trusting the writer's answer.
"""
import operator
import random
import re

OPERATORS = {"+": operator.add, "-": operator.sub, "*": operator.mul}
QUESTION = re.compile(r"What is (\d{1,6}) ([+*-]) (\d{1,6})\?")


def write_questions(count: int, rng: random.Random) -> list[dict]:
    questions: dict[str, int] = {}  # keyed by text, so there are no repeats
    while len(questions) < count:
        a, b = rng.randint(2, 20), rng.randint(2, 20)
        symbol = rng.choice(sorted(OPERATORS))
        questions[f"What is {a} {symbol} {b}?"] = OPERATORS[symbol](a, b)
    return [{"question": q, "answer": a} for q, a in questions.items()]


def check_questions(questions: object, count: int) -> list[str]:
    """Return the problems found. An empty list means the work is good.

    The input comes from another agent, so nothing about it is assumed.
    """
    if not isinstance(questions, list) or len(questions) != count:
        return [f"expected a list of {count} questions"]
    problems, seen = [], set()
    for number, item in enumerate(questions, start=1):
        text = item.get("question") if isinstance(item, dict) else None
        match = QUESTION.fullmatch(text) if isinstance(text, str) else None
        if not match:
            problems.append(f"question {number}: not a valid question")
            continue
        a, symbol, b = match.groups()
        correct = OPERATORS[symbol](int(a), int(b))
        answer = item.get("answer")
        if type(answer) is not int or answer != correct:
            problems.append(f"question {number}: wrong answer")
        if text in seen:
            problems.append(f"question {number}: repeated")
        seen.add(text)
    return problems
