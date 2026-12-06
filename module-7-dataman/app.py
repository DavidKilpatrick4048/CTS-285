"""DataMan’s Flask interface and local browser launcher."""
import os
from pathlib import Path
import re
import secrets
import sys
from threading import Thread
import webbrowser

from flask import (Flask, flash, redirect, render_template, request, session,
                   url_for)
from werkzeug.serving import make_server

from dataman.logic import (MAX_ATTEMPTS, MAX_SET_SIZE, MemoryBank, PracticeSession,
                           SetFull, current_round, fingerprint, saved_rounds)
from dataman.store import JsonFileStore


def create_app(store=None):
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    if store is None:
        program_file = sys.executable if getattr(sys, "frozen", False) else __file__
        default_path = Path(program_file).with_name("dataman_store.json")
        store = JsonFileStore(os.environ.get("DATAMAN_STORE", default_path))

    @app.before_request
    def check_power():
        if session.get("powered_off") and request.endpoint not in ("quit_app", "power_on", "static"):
            return redirect(url_for("quit_app"), code=303)

    @app.after_request
    def keep_pages_current(response):
        if request.endpoint != "static":
            response.cache_control.no_store = True
        return response

    @app.get("/")
    def home():
        with store.lock:
            fields, _ = MemoryBank(store).editor()
            return render_template("home.html", count=sum(bool(value) for value in fields),
                                   limit=MAX_SET_SIZE)

    @app.route("/bank", methods=["GET", "POST"])
    def bank():
        with store.lock:
            memory = MemoryBank(store)
            fields, old_ids = memory.editor()
            count = sum(bool(value) for value in fields)
            revision = fingerprint(memory.members())
            errors, notice, status = {}, "", 200
            if request.method == "POST":
                fields = request.form.getlist("equation")
                if request.form.get("revision") != revision:
                    notice = "The bank changed in another tab. Reload the saved bank to review it."
                    status = 409
                else:
                    try:
                        errors = memory.save_equations(fields)
                    except SetFull as err:
                        notice = str(err)
                    if not errors and not notice:
                        size = len(memory.members())
                        message = f"Bank saved with {size} {'problem' if size == 1 else 'problems'}."
                        flash(message, "success")
                        return redirect(url_for("bank"), code=303)
                    status = 422
            fields = (fields + [""] * MAX_SET_SIZE)[:MAX_SET_SIZE]
            return render_template("bank.html", values=fields, old_ids=old_ids, errors=errors,
                                   notice=notice, conflict=status == 409, revision=revision,
                                   count=count, limit=MAX_SET_SIZE), status

    @app.route("/practice", methods=["GET", "POST"])
    def practice():
        with store.lock:
            game = current_round(store)
            score = game.report(store)
            active = score["next"]
            number = request.values.get("number", type=int)
            if request.method == "POST":
                if request.form.get("round_id") != game.id or number is None or number != active:
                    flash("That practice screen has changed. Your latest progress is shown below.", "info")
                    return redirect(url_for("practice"), code=303)
                problem = score["rows"][number - 1]["problem"]
                turn = PracticeSession(store, game.id, problem)
                raw = request.form.get("answer", "").strip().replace("−", "-")
                if request.form.get("try_number", type=int) != turn.next_try():
                    flash("This try was already recorded.", "info")
                elif len(raw) > 42 or not re.fullmatch(r"[+-]?[0-9]+", raw):
                    flash("Enter a whole number. You still have this try.", "error")
                else:
                    history = saved_rounds(store)
                    if not history or history[-1].id != game.id:
                        game.save(store)
                    turn.submit(int(raw))
                return redirect(url_for("practice", number=number), code=303)

            last_available = active or score["total"]
            if number is None or not 1 <= number <= last_available:
                number = last_available
            row = score["rows"][number - 1]
            return render_template("practice.html", game=game, score=score, row=row,
                                   number=number, max_tries=MAX_ATTEMPTS)

    @app.post("/practice/again")
    def practice_again():
        with store.lock:
            game = current_round(store)
            if request.form.get("round_id") == game.id and game.report(store)["next"] is None:
                current_round(store, restart=True).save(store)
        return redirect(url_for("practice"), code=303)

    @app.get("/report")
    def report():
        with store.lock:
            history = saved_rounds(store)
            number = request.args.get("round", type=int)
            game = next((item for item in history if item.number == number), None)
            if game is None and history:
                game = history[-1]
            return render_template("report.html", history=history, game=game,
                                   score=game.report(store) if game else None)

    @app.route("/quit", methods=["GET", "POST"])
    def quit_app():
        session["powered_off"] = True
        if request.method == "POST":
            return redirect(url_for("quit_app"), code=303)
        return render_template("quit.html")

    @app.post("/power-on")
    def power_on():
        session.pop("powered_off", None)
        return redirect(url_for("home"), code=303)

    return app


app = create_app()

if __name__ == "__main__":
    host = "127.0.0.1"
    with make_server(host, 5000, app, threaded=True) as server:
        url = f"http://{host}:{server.server_port}/"
        print(f"Open DataMan at {url} if your browser does not open automatically.", flush=True)
        print("Keep this window open while using DataMan. Press Ctrl+C to quit.", flush=True)
        # The server is already listening before the browser can request the menu.
        Thread(target=webbrowser.open_new_tab, args=(url,), daemon=True).start()
        server.serve_forever()
