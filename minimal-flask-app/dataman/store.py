"""In-memory practice problems and progress for the DataMan checker."""


class MemoryStore:
    """Keep a small ordered bank and each session's progress for one run."""

    def __init__(self):
        self._problems = {
            "P1": {"prompt": "7 x 8", "answer": 56, "next_id": "P2"},
            "P2": {"prompt": "6 x 7", "answer": 42, "next_id": None},
        }
        self._active_problems = {}
        self._attempts = []

    def active_problem_id(self, session_id):
        return self._active_problems.get(session_id, "P1")

    def set_active_problem(self, session_id, problem_id):
        self._active_problems[session_id] = problem_id
    def get_problem(self, problem_id):
        """Read one problem by ID."""
        return self._problems[problem_id].copy()

    def get_attempts(self, session_id, problem_id):
        """Return attempts for this session and problem in submission order."""
        return [
            attempt.copy()
            for attempt in self._attempts
            if attempt["session_id"] == session_id and attempt["problem_id"] == problem_id
        ]

    def save_attempt(self, attempt):
        """Store a copy of a numbered attempt."""
        self._attempts.append(attempt.copy())
