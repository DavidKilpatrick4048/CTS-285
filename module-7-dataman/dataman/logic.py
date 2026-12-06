"""Arithmetic, the ten-slot Memory Bank, two-try practice, and scorekeeping."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re

MAX_ATTEMPTS = 2
MAX_SET_SIZE = 10
STARTER = "7 × 8"
EQUATION = re.compile(r"([0-9]+)\s*([+\-−xX*×/÷])\s*([0-9]+)\s*=?")


@dataclass(frozen=True)
class Problem:
    id: str
    prompt: str
    answer: int
    remainder: int = 0

    @property
    def solution(self):
        if self.remainder:
            return f"{self.answer} remainder {self.remainder}"
        return str(self.answer)

    @classmethod
    def from_equation(cls, problem_id, text):
        match = EQUATION.fullmatch(text.strip()) if len(text) <= 40 else None
        if not match:
            raise ValueError("Use two whole numbers and one operation, like 7 x 8.")
        left, sign, right = match.groups()
        a, b = int(left), int(right)
        remainder = 0
        if sign == "+":
            answer = a + b
        elif sign in ("-", "−"):
            sign, answer = "−", a - b
        elif sign in ("x", "X", "*", "×"):
            sign, answer = "×", a * b
        else:
            if b == 0:
                raise ValueError("Choose a divisor greater than zero.")
            sign = "÷"
            answer, remainder = divmod(a, b)
        return cls(problem_id, f"{a} {sign} {b}", answer, remainder)


@dataclass(frozen=True)
class Outcome:
    status: str
    try_number: int
    revealed_answer: int | None


class SetFull(ValueError):
    """A set may hold at most ten problems."""


class AttemptsExhausted(Exception):
    """This problem has already been resolved."""


class PracticeSession:
    """The original single-problem, two-try rule, shared by every round."""

    def __init__(self, store, session_id, problem):
        self.store = store
        self.session_id = session_id
        self.problem = problem

    def attempts(self):
        return self.store.attempts_for(self.session_id, self.problem.id)

    def is_finished(self):
        rows = self.attempts()
        return bool(rows) and (rows[-1]["correct"] or len(rows) >= MAX_ATTEMPTS)

    def next_try(self):
        return len(self.attempts()) + 1

    def submit(self, answer):
        with self.store.lock:
            if self.is_finished():
                raise AttemptsExhausted(self.problem.id)
            number = self.next_try()
            correct = answer == self.problem.answer
            self.store.save_attempt(self.session_id, self.problem.id, number, answer, correct)
            if correct:
                return Outcome("correct", number, None)
            if number == MAX_ATTEMPTS:
                return Outcome("reveal", number, self.problem.answer)
            return Outcome("retry", number, None)


def result_label(attempts):
    if not attempts:
        return "not attempted"
    if attempts[0]["correct"]:
        return "first-try success"
    if len(attempts) == 1:
        return "in progress"
    return "second-try success" if attempts[1]["correct"] else "two misses"


def curator_report(store, session_id, problem_id):
    rows = store.attempts_for(session_id, problem_id)
    return {"label": result_label(rows), "attempts": rows}


def fingerprint(values):
    return sha256(json.dumps(values, ensure_ascii=True).encode()).hexdigest()[:20]


class MemoryBank:
    def __init__(self, store, set_id="set-1"):
        self.store = store
        self.set_id = set_id

    def members(self):
        return self.store.members(self.set_id)

    def add_problem(self, problem_id):
        """Also support the original station's ID-based menu."""
        with self.store.lock:
            current = self.members()
            if problem_id in current:
                return
            if len(current) >= MAX_SET_SIZE:
                raise SetFull(f"A bank holds up to {MAX_SET_SIZE} problems.")
            self.store.add_member(self.set_id, problem_id)

    def editor(self):
        """Read old ID-only saves. Only P1 had an equation in the original program."""
        values, old_ids = [], {}
        for slot, entry in enumerate(self.members(), start=1):
            try:
                prompt = Problem.from_equation("", STARTER if entry == "P1" else entry).prompt
            except ValueError:
                prompt = ""
                old_ids[slot] = entry
            values.append(prompt)
        return values, old_ids

    def save_equations(self, entries):
        if len(entries) > MAX_SET_SIZE:
            raise SetFull(f"A bank holds up to {MAX_SET_SIZE} problems.")
        prompts, errors = [], {}
        for slot, entry in enumerate(entries, start=1):
            if entry.strip():
                try:
                    prompts.append(Problem.from_equation("", entry).prompt)
                except ValueError as err:
                    errors[slot] = str(err)
        if not errors:
            self.store.replace_members(self.set_id, prompts)
        return errors


@dataclass(frozen=True)
class PracticeRound:
    number: int
    id: str
    source: str
    prompts: list[str]

    def problems(self):
        return [Problem.from_equation(f"P{i}", text)
                for i, text in enumerate(self.prompts, start=1)]

    def report(self, store):
        rows = []
        for problem in self.problems():
            entry = curator_report(store, self.id, problem.id)
            rows.append({"problem": problem, **entry})
        tried = sum(bool(row["attempts"]) for row in rows)
        correct = sum(any(a["correct"] for a in row["attempts"]) for row in rows)
        next_number = next((i for i, row in enumerate(rows, start=1)
                            if row["label"] in ("not attempted", "in progress")), None)
        return {"rows": rows, "tried": tried, "correct": correct, "next": next_number,
                "total": len(rows), "attempt_count": sum(len(row["attempts"]) for row in rows)}

    def save(self, store):
        store.save_round(asdict(self))


def saved_rounds(store):
    history = [PracticeRound(**record) for record in store.rounds()]
    if store.attempts_for("maya-1", "P1"):
        history.insert(0, PracticeRound(1, "maya-1", "Starter problem", [STARTER]))
    return history


def current_round(store, *, restart=False):
    """Preview a fresh round without saving it until the learner answers or restarts."""
    fields, _ = MemoryBank(store).editor()
    prompts = [text for text in fields if text]
    source = "Memory Bank" if prompts else "Starter problem"
    prompts = prompts or [STARTER]
    history = saved_rounds(store)
    if history and not restart:
        latest = history[-1]
        if latest.source == source and latest.prompts == prompts:
            return latest
    number = len(history) + 1
    return PracticeRound(number, f"{number}-{fingerprint([source, *prompts])}", source, prompts)
