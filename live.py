"""Live parking map: remembers the state of every space and shares it with the web page.

Two modes:
  demo     (default) simulated cars come and go every few seconds
  sensors  only real events change the map. Before starting the app, set the environment
           variables PARKSENSE_MODE=sensors and PARKSENSE_KEY=<a long secret>

A sensor reports a car like this:
  POST /api/spaces/A01   header X-Sensor-Key: <the secret>   JSON body {"event": "enter"}
  Events: enter, leave, reserve, release
"""
import hmac
import json
import os
import random
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

import predict as ps

FOLDER = Path(__file__).parent
MODE = "sensors" if os.environ.get("PARKSENSE_MODE") == "sensors" else "demo"
KEY = os.environ.get("PARKSENSE_KEY", "")
DATABASE = FOLDER / f"parking_{MODE}.db"
LAYOUT = json.loads((FOLDER / "layout.json").read_text(encoding="utf-8"))
SPACE_IDS = [f"{zone}{n:02d}" for level in LAYOUT["levels"] for zone in level["zones"]
             for n in range(1, LAYOUT["spaces_per_row"] * 2 + 1)]
KUALA_LUMPUR = timezone(timedelta(hours=8))

STEP_SECONDS = 3     # demo: one car moves about every 3 seconds
HOLD_SECONDS = 120   # demo: leave a space alone this long after someone changes it by hand
RESERVED_SPACES = 6  # demo: roughly how many spaces are reserved

# event -> (states it is allowed from, new state)
EVENTS = {
    "enter": ({"free", "reserved", "unknown"}, "occupied"),
    "leave": ({"occupied", "unknown"}, "free"),
    "reserve": ({"free"}, "reserved"),
    "release": ({"reserved"}, "free"),
}

live = Blueprint("live", __name__)


def connect():
    db = sqlite3.connect(DATABASE, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


def get_meta(db, name):
    return db.execute("SELECT value FROM meta WHERE name = ?", (name,)).fetchone()["value"]


def set_status(db, space, status, hold_until=0):
    db.execute("UPDATE spaces SET status = ?, changed_at = ?, hold_until = ? WHERE id = ?",
               (status, time.time(), hold_until, space))
    db.execute("UPDATE meta SET value = value + 1 WHERE name = 'version'")


def expected_share():
    """How full the demo should be now, taken from the ParkSense forecast when it covers today."""
    now = datetime.now(KUALA_LUMPUR)
    hour = now.hour + (0.5 if now.minute >= 30 else 0)
    if not ps.OPEN <= hour <= ps.CLOSE:
        return 0.15
    if not ps.FIRST_DAY <= now.date() <= ps.LAST_DAY:
        return 0.55
    slot = next(s for s in ps.predict_day(now.date()) if s["hour"] == hour)
    return 1 - slot["free"] / ps.CAPACITY


def prepare_database():
    """Create the database, and match it to layout.json if the layout changed."""
    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS spaces (id TEXT PRIMARY KEY, status TEXT NOT NULL,"
                   " changed_at REAL NOT NULL, hold_until REAL NOT NULL DEFAULT 0)")
        db.execute("CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value REAL NOT NULL)")
        # Starting from the clock means a page left open never mistakes a new database for its old one
        db.execute("INSERT OR IGNORE INTO meta VALUES ('version', ?), ('last_step', ?)",
                   (int(time.time()), time.time()))
        known = {row["id"] for row in db.execute("SELECT id FROM spaces")}
        db.executemany("DELETE FROM spaces WHERE id = ?", [(s,) for s in known - set(SPACE_IDS)])
        new = [s for s in SPACE_IDS if s not in known]
        share = expected_share() if MODE == "demo" and new else 0
        for space in new:
            status = "unknown"
            if MODE == "demo":
                status = "occupied" if random.random() < share else "free"
            db.execute("INSERT INTO spaces VALUES (?, ?, ?, 0)", (space, status, time.time()))
        if known != set(SPACE_IDS):
            db.execute("UPDATE meta SET value = value + 1 WHERE name = 'version'")
        db.execute("COMMIT")


def move_demo_cars(db):
    """Catch up on the simulated cars since the last request, so no background program is needed."""
    if time.time() - get_meta(db, "last_step") < STEP_SECONDS:
        return
    db.execute("BEGIN IMMEDIATE")
    now = time.time()
    steps = int((now - get_meta(db, "last_step")) // STEP_SECONDS)  # check again: someone may have been first
    if steps > 0:
        db.execute("UPDATE meta SET value = ? WHERE name = 'last_step'", (now,))
        target = expected_share()
        for _ in range(min(steps, 20)):
            rows = db.execute("SELECT id, status, hold_until FROM spaces").fetchall()
            ready = {state: [r["id"] for r in rows if r["status"] == state and r["hold_until"] < now]
                     for state in ("free", "occupied", "reserved")}
            reserved = sum(r["status"] == "reserved" for r in rows)
            if reserved < RESERVED_SPACES and ready["free"] and random.random() < 0.3:
                set_status(db, random.choice(ready["free"]), "reserved")
                continue
            share = sum(r["status"] == "occupied" for r in rows) / len(rows)
            chance_enter = min(0.9, max(0.1, 0.5 + 3 * (target - share)))
            if random.random() < chance_enter:
                source = "reserved" if ready["reserved"] and random.random() < 0.1 else "free"
                if ready[source]:
                    set_status(db, random.choice(ready[source]), "occupied")
            elif ready["occupied"]:
                set_status(db, random.choice(ready["occupied"]), "free")
    db.execute("COMMIT")


@live.get("/api/layout")
def api_layout():
    return jsonify(levels=LAYOUT["levels"], spaces_per_row=LAYOUT["spaces_per_row"], mode=MODE,
                   controls=bool(current_app.config.get("LOCAL_CONTROLS")))


@live.get("/api/live")
def api_live():
    """The page asks this every 2 seconds. Spaces are sent only if something changed."""
    with closing(connect()) as db:
        if MODE == "demo":
            move_demo_cars(db)
        db.execute("BEGIN")
        version = int(get_meta(db, "version"))
        spaces = None
        if request.args.get("since", type=int) != version:
            spaces = {r["id"]: r["status"] for r in db.execute("SELECT id, status FROM spaces")}
        db.execute("COMMIT")
    reply = jsonify(version=version, spaces=spaces, server_time=int(time.time() * 1000))
    reply.headers["Cache-Control"] = "no-store"
    return reply


@live.post("/api/spaces/<space>")
def api_change_space(space):
    sent_key = request.headers.get("X-Sensor-Key", "")
    has_key = bool(KEY) and hmac.compare_digest(sent_key.encode(), KEY.encode())
    if not (has_key or current_app.config.get("LOCAL_CONTROLS")):
        return jsonify(error="A valid sensor key is needed."), 403
    body = request.get_json()  # refuses anything that is not JSON
    event = body.get("event") if isinstance(body, dict) else None
    if not isinstance(event, str) or event not in EVENTS:
        return jsonify(error=f"Use one of these events: {', '.join(EVENTS)}."), 400
    allowed, new_status = EVENTS[event]
    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT status FROM spaces WHERE id = ?", (space,)).fetchone()
        if row is None or row["status"] not in allowed:
            db.execute("ROLLBACK")
            if row is None:
                return jsonify(error=f"There is no space called {space}."), 404
            return jsonify(error=f"{space} is {row['status']}, so '{event}' is not possible."), 409
        set_status(db, space, new_status, time.time() + HOLD_SECONDS)
        db.execute("COMMIT")
    return jsonify(id=space, status=new_status)


prepare_database()
