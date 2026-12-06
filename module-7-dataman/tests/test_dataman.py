"""Regression checks for the Bank, the two-try flow, and saved reports."""
import json
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from werkzeug.datastructures import MultiDict

from app import create_app
from dataman.logic import Problem, saved_rounds
from dataman.store import JsonFileStore, MemoryStore


def hidden_fields(page):
    return dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"',
                           page.get_data(as_text=True)))


def save_bank(client, entries, form=None):
    fields = hidden_fields(client.get("/bank")) if form is None else form
    data = MultiDict(fields.items())
    data.setlist("equation", entries)
    return client.post("/bank", data=data, follow_redirects=True)


def submit(client, page, answer):
    return client.post("/practice", data={**hidden_fields(page), "answer": answer},
                       follow_redirects=True)


@pytest.fixture
def practice_app():
    store = MemoryStore()
    app = create_app(store)
    app.testing = True
    return app, store


def test_ten_bank_entries_play_in_order_and_an_eleventh_is_declined(practice_app):
    app, store = practice_app
    client = app.test_client()
    entries = [f"{i} + 2" for i in range(10)]
    assert client.get("/bank").data.count(b'name="equation"') == 10
    assert b"10 / 10 saved" in save_bank(client, entries).data
    assert save_bank(client, entries + ["1 + 1"]).status_code == 422
    assert store.members("set-1") == entries
    for i in range(10):
        page = client.get("/practice")
        assert f"Problem {i + 1} of 10" in page.get_data(as_text=True)
        assert hidden_fields(page)["number"] == str(i + 1)
        # Use the last problem for a two-miss reveal.
        if i == 9:
            page = submit(client, page, 99)
            assert b"Try 2 of 2" in page.data
            assert b"The answer is 11." in submit(client, page, 98).data
        else:
            assert b"GO to next problem" in submit(client, page, i + 2).data
    assert b"9 correct out of 10" in client.get("/practice").data
    results = saved_rounds(store)[0].report(store)
    assert (results["tried"], results["correct"], results["attempt_count"]) == (10, 9, 11)
    assert results["next"] is None
    assert b"Two misses" in client.get("/report").data


def test_refresh_double_submit_and_stale_tabs_do_not_consume_tries(practice_app):
    app, store = practice_app
    client = app.test_client()
    first = client.get("/practice")
    assert b"Enter a whole number" in submit(client, first, "five").data
    assert not saved_rounds(store)
    original = {**hidden_fields(first), "answer": "5"}

    def post_first_try(_):
        with app.test_client() as separate_tab:
            return separate_tab.post("/practice", data=original).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(post_first_try, range(2))) == [303, 303]
    retry = client.get("/practice")
    assert b"Try 2 of 2" in retry.data
    client.get("/practice?number=1")
    assert len(store.attempts_for(saved_rounds(store)[0].id, "P1")) == 1
    final_page = submit(client, retry, "56")
    assert b"Round complete" in final_page.data
    assert b"Second-try success" in client.get("/report").data
    replay = hidden_fields(final_page)
    client.post("/practice/again", data=replay)
    client.post("/practice/again", data=replay)
    submit(client, retry, "5")
    assert len(saved_rounds(store)) == 2
    assert not saved_rounds(store)[1].report(store)["attempt_count"]
    assert b"Try 1 of 2" in client.get("/practice").data


def test_bank_validation_and_stale_edits_preserve_saved_entries(practice_app):
    app, store = practice_app
    client = app.test_client()
    original = hidden_fields(client.get("/bank"))
    save_bank(client, ["", "9 + 4", "", "7 * 8"], original)
    stale = save_bank(client, ["3 + 4"], original)
    assert stale.status_code == 409
    invalid = save_bank(client, ["1 + 1", "2 / 0", "P3"])
    assert invalid.status_code == 422
    assert b'aria-invalid="true"' in invalid.data and b'value="P3"' in invalid.data
    assert store.members("set-1") == ["9 + 4", "7 × 8"]
    old_question = client.get("/practice")
    save_bank(client, ["17 / 5"])
    assert b"whole-number quotient" in submit(client, old_question, "13").data
    assert not saved_rounds(store)
    assert b"3 remainder 2" in submit(client, client.get("/practice"), "3").data


def test_quit_power_on_and_server_restart_restore_progress(tmp_path):
    path = tmp_path / "dataman_store.json"
    client = create_app(JsonFileStore(path)).test_client()
    save_bank(client, ["4 - 9", "7 x 8"])
    submit(client, client.get("/practice"), "0")
    assert b"DataMan is <em>off" in client.post("/quit", follow_redirects=True).data
    assert client.get("/practice").location.endswith("/quit")
    assert b"Main menu" in client.post("/power-on", follow_redirects=True).data
    fresh = create_app(JsonFileStore(path)).test_client()
    assert b"Try 2 of 2" in fresh.get("/practice").data
    submit(fresh, fresh.get("/practice"), "-5")
    save_bank(fresh, ["0 + 1", "0 + 1"])
    submit(fresh, fresh.get("/practice"), 1)
    assert b"Problem 2 of 2" in fresh.get("/practice").data
    assert b"Second-try success" in fresh.get("/report?round=1").data
    assert b"Round 2" in fresh.get("/report").data


def test_station_json_keeps_known_problem_and_historical_attempt(tmp_path):
    path = tmp_path / "dataman_store.json"
    path.write_text(json.dumps({"sets": {"set-1": ["P1", "P8"]}, "attempts": [
        {"session_id": "maya-1", "problem_id": "P1", "try": 1, "answer": 55, "correct": False}
    ]}), encoding="utf-8")
    client = create_app(JsonFileStore(path)).test_client()
    assert b"Earlier ID P8" in client.get("/bank").data
    assert b"55" in client.get("/report").data
    save_bank(client, ["7 x 8", "5 + 3"])
    submit(client, client.get("/practice"), 56)
    assert b"55" in client.get("/report?round=1").data
    assert b"First-try success" in client.get("/report?round=2").data


@pytest.mark.parametrize(("equation", "answer", "remainder"), [
    (" 0 + 4 = ", 4, 0), ("4 − 9", -5, 0), ("7X8", 56, 0),
    ("17 ÷ 5", 3, 2), ("4 / 9", 0, 4), ("20 / 4", 5, 0),
])
def test_arithmetic(equation, answer, remainder):
    result = Problem.from_equation("P1", equation)
    assert (result.answer, result.remainder) == (answer, remainder)
