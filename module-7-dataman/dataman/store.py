"""Storage for a local DataMan application. The logic uses the same API in tests."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock


class MemoryStore:
    def __init__(self):
        self.lock = RLock()
        self._data = {"attempts": [], "sets": {}, "rounds": []}

    def _persist(self, data):
        pass  # The in-memory version needs no disk write.

    def _update(self, **changes):
        updated = {**self._data, **changes}
        self._persist(updated)
        self._data = updated

    def attempts_for(self, session_id, problem_id):
        return [row for row in self._data["attempts"]
                if row["session_id"] == session_id and row["problem_id"] == problem_id]

    def save_attempt(self, session_id, problem_id, try_number, answer, correct):
        row = {"session_id": session_id, "problem_id": problem_id, "try": try_number,
               "answer": answer, "correct": correct}
        with self.lock:
            self._update(attempts=[*self._data["attempts"], row])

    def members(self, set_id):
        return list(self._data["sets"].get(set_id, []))

    def replace_members(self, set_id, members):
        with self.lock:
            if list(members) != self.members(set_id):
                self._update(sets={**self._data["sets"], set_id: list(members)})

    def add_member(self, set_id, problem_id):
        with self.lock:
            self.replace_members(set_id, [*self.members(set_id), problem_id])

    def rounds(self):
        return list(self._data["rounds"])

    def save_round(self, record):
        with self.lock:
            self._update(rounds=[*self._data["rounds"], record])


class JsonFileStore(MemoryStore):
    """Keep the previous save intact until a complete replacement is on disk."""

    def __init__(self, path="dataman_store.json"):
        super().__init__()
        self.path = Path(path)
        if self.path.exists():
            with self.path.open(encoding="utf-8") as source:
                self._data.update(json.load(source))

    def _persist(self, data):
        temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                  prefix=self.path.name + ".", suffix=".tmp", delete=False)
        temp_path = Path(temp.name)
        try:
            with temp:
                json.dump(data, temp, indent=2, ensure_ascii=False)
            temp_path.replace(self.path)
        finally:
            temp_path.unlink(missing_ok=True)
