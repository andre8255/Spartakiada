from flask import Flask, render_template, request, jsonify
from pathlib import Path
import json
import threading

app = Flask(__name__)

TEAMS = [
    "Blachownia",
    "Dąbrowa Zielona",
    "Janów",
    "Kamienica Polska",
    "Kłomnice",
    "Koniecpol",
    "Konopiska",
    "Kruszyna",
    "Lelów",
    "Mstów",
    "Mykanów",
    "Olsztyn",
    "Poczesna",
    "Przyrów",
    "Rędziny",
    "Starcza",
]

DEFAULT_EVENTS = [f"Konkurencja {i}" for i in range(1, 17)]

DATA_FILE = Path("data/state.json")
LOCK = threading.Lock()


def create_initial_state():
    return {
        "teams_enabled": {team: True for team in TEAMS},
        "events": [
            {
                "name": name,
                "approved": False,
                "scores": {team: 0.0 for team in TEAMS},
            }
            for name in DEFAULT_EVENTS
        ],
    }


def normalize_state(state):
    if not isinstance(state, dict):
        state = create_initial_state()

    teams_enabled = state.get("teams_enabled")
    if not isinstance(teams_enabled, dict):
        teams_enabled = {}

    fixed_enabled = {}
    for team in TEAMS:
        fixed_enabled[team] = bool(teams_enabled.get(team, True))
    state["teams_enabled"] = fixed_enabled

    events = state.get("events")
    if not isinstance(events, list):
        events = []

    events = events[:16]

    while len(events) < 16:
        events.append(
            {
                "name": f"Konkurencja {len(events) + 1}",
                "approved": False,
                "scores": {team: 0.0 for team in TEAMS},
            }
        )

    fixed_events = []
    for i, ev in enumerate(events):
        if not isinstance(ev, dict):
            ev = {}

        name = ev.get("name")
        if not isinstance(name, str) or not name.strip():
            name = f"Konkurencja {i + 1}"

        approved = bool(ev.get("approved", False))

        scores = ev.get("scores")
        if not isinstance(scores, dict):
            scores = {}

        fixed_scores = {}
        for team in TEAMS:
            try:
                val = float(scores.get(team, 0))
            except Exception:
                val = 0.0
            fixed_scores[team] = max(0.0, round(val, 2))

        fixed_events.append(
            {
                "name": name,
                "approved": approved,
                "scores": fixed_scores,
            }
        )

    state["events"] = fixed_events
    return state


def load_state():
    with LOCK:
        if not DATA_FILE.exists():
            state = create_initial_state()
            save_state(state)
            return state

        try:
            state = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except Exception:
            state = create_initial_state()
            save_state(state)
            return state

        state = normalize_state(state)
        save_state(state)
        return state


def save_state(state):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    normalized = normalize_state(state)
    DATA_FILE.write_text(
        json.dumps(normalized, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def compute_ranking(state, only_approved=True):
    events = state["events"]
    if only_approved:
        events = [e for e in events if e["approved"]]

    totals = []
    for team in TEAMS:
        if not state.get("teams_enabled", {}).get(team, True):
            continue

        total = sum(float(ev["scores"].get(team, 0)) for ev in events)
        totals.append(
            {
                "team": team,
                "total": round(total, 2),
            }
        )

    totals.sort(key=lambda x: (-x["total"], x["team"]))

    result = []
    last_total = None
    last_rank = 0

    for idx, item in enumerate(totals, start=1):
        if item["total"] != last_total:
            last_rank = idx
            last_total = item["total"]

        result.append(
            {
                "team": item["team"],
                "total": item["total"],
                "rank": last_rank,
            }
        )

    return result


@app.get("/")
def root():
    return render_template("home.html")


@app.get("/admin")
def admin():
    return render_template("admin.html", teams=TEAMS)


@app.get("/telebim")
def telebim():
    return render_template("telebim.html")


@app.get("/api/state")
def api_state():
    state = load_state()
    only_approved = request.args.get("only_approved", "1") == "1"
    ranking = compute_ranking(state, only_approved=only_approved)

    return jsonify(
        {
            "state": state,
            "teams": TEAMS,
            "ranking": ranking,
        }
    )


@app.post("/api/reset")
def api_reset():
    state = create_initial_state()
    with LOCK:
        save_state(state)
    return jsonify({"ok": True, "state": state})


@app.post("/api/import")
def api_import():
    payload = request.get_json(force=True, silent=True) or {}
    state = normalize_state(payload)

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})


@app.post("/api/event")
def api_event():
    payload = request.get_json(force=True, silent=True) or {}

    try:
        idx = int(payload.get("index", -1))
    except Exception:
        idx = -1

    field = payload.get("field")
    value = payload.get("value")

    state = load_state()

    if idx < 0 or idx >= len(state["events"]):
        return jsonify({"ok": False, "error": "Nieprawidłowy indeks konkurencji"}), 400

    ev = state["events"][idx]

    if field == "name":
        ev["name"] = str(value or "").strip() or f"Konkurencja {idx + 1}"
    elif field == "approved":
        ev["approved"] = bool(value)
    else:
        return jsonify({"ok": False, "error": "Nieprawidłowe pole"}), 400

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})


@app.post("/api/score")
def api_score():
    payload = request.get_json(force=True, silent=True) or {}

    try:
        idx = int(payload.get("index", -1))
    except Exception:
        idx = -1

    team = payload.get("team")
    value = payload.get("value", 0)

    state = load_state()

    if idx < 0 or idx >= len(state["events"]):
        return jsonify({"ok": False, "error": "Nieprawidłowy indeks konkurencji"}), 400

    if team not in TEAMS:
        return jsonify({"ok": False, "error": "Nieprawidłowa drużyna"}), 400

    try:
        value = float(value)
    except Exception:
        value = 0.0

    value = max(0.0, round(value, 2))
    state["events"][idx]["scores"][team] = value

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})


@app.post("/api/team_enabled")
def api_team_enabled():
    payload = request.get_json(force=True, silent=True) or {}

    team = payload.get("team")
    enabled = bool(payload.get("enabled", True))

    state = load_state()

    if team not in TEAMS:
        return jsonify({"ok": False, "error": "Nieprawidłowa drużyna"}), 400

    state["teams_enabled"][team] = enabled

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})


if __name__ == "__main__":
    load_state()
    app.run(host="0.0.0.0", port=8000, debug=False)