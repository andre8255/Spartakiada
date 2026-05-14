from flask import Flask, render_template, request, jsonify
from pathlib import Path
import json
import threading

app = Flask(__name__)

TEAMS = [
    "Blachownia", "Dąbrowa Zielona", "Janów", "Kamienica Polska",
    "Kłomnice", "Koniecpol", "Konopiska", "Kruszyna",
    "Lelów", "Mstów", "Mykanów", "Olsztyn",
    "Poczesna", "Przyrów", "Rędziny", "Starcza"
]

DEFAULT_EVENTS = [f"Konkurencja {i}" for i in range(1, 18)]

DATA_FILE = Path("data/state.json")
LOCK = threading.Lock()

def create_initial_state():
    return {
        "team_enabled": {team: True for team in TEAMS},
        "events": [
            {
                "name": name,
                "enabled": True,
                "approved": False,
                "scores": {team: 0 for team in TEAMS}
            }
            for name in DEFAULT_EVENTS
        ]
    }

def normalize_state(state):
    if not isinstance(state, dict):
        state = create_initial_state()

    team_enabled = state.get("team_enabled")
    if not isinstance(team_enabled, dict):
        team_enabled = {}

    fixed_team_enabled = {}
    for team in TEAMS:
        fixed_team_enabled[team] = bool(team_enabled.get(team, True))
    state["team_enabled"] = fixed_team_enabled

    events = state.get("events")
    if not isinstance(events, list):
        events = []

    events = events[:17]
    while len(events) < 17:
        events.append({
            "name": f"Konkurencja {len(events) + 1}",
            "enabled": True,
            "approved": False,
            "scores": {team: 0 for team in TEAMS}
        })

    for i, ev in enumerate(events):
        if not isinstance(ev, dict):
            events[i] = {
                "name": f"Konkurencja {i + 1}",
                "enabled": True,
                "approved": False,
                "scores": {team: 0 for team in TEAMS}
            }
            continue

        if not isinstance(ev.get("name"), str):
            ev["name"] = f"Konkurencja {i + 1}"

        ev["enabled"] = bool(ev.get("enabled", True))
        ev["approved"] = bool(ev.get("approved", False))

        scores = ev.get("scores")
        if not isinstance(scores, dict):
            scores = {}

        fixed_scores = {}
        for team in TEAMS:
            try:
                val = float(scores.get(team, 0))
            except Exception:
                val = 0.0
            fixed_scores[team] = max(0, val)

        ev["scores"] = fixed_scores

    state["events"] = events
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
    DATA_FILE.write_text(
        json.dumps(normalize_state(state), ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def active_teams_from_state(state):
    return [team for team in TEAMS if state["team_enabled"].get(team, True)]

def visible_events_from_state(state):
    return [ev for ev in state["events"] if ev.get("enabled", True)]

def compute_ranking(state, only_approved=True):
    events = visible_events_from_state(state)
    if only_approved:
        events = [e for e in events if e["approved"]]

    active_teams = active_teams_from_state(state)
    totals = []

    for team in active_teams:
        total = sum(float(ev["scores"].get(team, 0)) for ev in events)
        totals.append({"team": team, "total": total})

    totals.sort(key=lambda x: (-x["total"], x["team"]))

    result = []
    last_total = None
    last_rank = 0
    for idx, item in enumerate(totals, start=1):
        if item["total"] != last_total:
            last_rank = idx
            last_total = item["total"]
        result.append({"team": item["team"], "total": item["total"], "rank": last_rank})

    return result

@app.get("/")
def root():
    return render_template("home.html")

@app.get("/admin")
def admin():
    return render_template("admin.html")

@app.get("/telebim")
def telebim():
    return render_template("telebim.html")

@app.get("/telefon")
def telefon():
    return render_template("telefon.html")

@app.get("/api/state")
def api_state():
    state = load_state()
    only_approved = request.args.get("only_approved", "1") == "1"
    ranking = compute_ranking(state, only_approved=only_approved)
    return jsonify({
        "state": state,
        "teams": TEAMS,
        "active_teams": active_teams_from_state(state),
        "visible_events": visible_events_from_state(state),
        "ranking": ranking
    })

@app.post("/api/team")
def api_team():
    payload = request.get_json(force=True, silent=True) or {}
    team = payload.get("team")
    enabled = bool(payload.get("enabled", True))

    if team not in TEAMS:
        return jsonify({"ok": False, "error": "Nieprawidłowa drużyna"}), 400

    state = load_state()
    state["team_enabled"][team] = enabled

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})

@app.post("/api/event")
def api_event():
    payload = request.get_json(force=True, silent=True) or {}
    idx = int(payload.get("index", -1))
    field = payload.get("field")
    value = payload.get("value")

    state = load_state()
    if idx < 0 or idx >= len(state["events"]):
        return jsonify({"ok": False, "error": "Nieprawidłowy indeks konkurencji"}), 400

    ev = state["events"][idx]

    if field == "name":
        ev["name"] = str(value or "")
    elif field == "approved":
        ev["approved"] = bool(value)
    elif field == "enabled":
        ev["enabled"] = bool(value)
    else:
        return jsonify({"ok": False, "error": "Nieprawidłowe pole"}), 400

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})

@app.post("/api/score")
def api_score():
    payload = request.get_json(force=True, silent=True) or {}
    idx = int(payload.get("index", -1))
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
    value = max(0, value)

    state["events"][idx]["scores"][team] = value

    with LOCK:
        save_state(state)

    return jsonify({"ok": True})

if __name__ == "__main__":
    load_state()
    app.run(host="0.0.0.0", port=8000, debug=False)