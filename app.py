import csv
import io
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_file, g

import github_service as gh

app = Flask(__name__)
DB_PATH = Path(__file__).parent / "app_data.db"

def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS search_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            searched_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS favorites (
            login TEXT PRIMARY KEY,
            avatar_url TEXT,
            html_url TEXT,
            added_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


# ------------------------------------------------------------------- pages --
@app.route("/")
def index():
    return render_template("index.html")


# --------------------------------------------------------------------- api --
@app.route("/api/search")
def api_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Please enter a name or username to search."}), 400

    try:
        items = gh.search_users(query)
    except gh.GitHubAPIError as e:
        return jsonify({"error": e.message}), e.status_code

    db = get_db()
    db.execute(
        "INSERT INTO search_history (query, searched_at) VALUES (?, ?)",
        (query, datetime.now(timezone.utc).isoformat()),
    )
    db.commit()

    results = [
        {
            "login": u.get("login"),
            "avatar_url": u.get("avatar_url"),
            "html_url": u.get("html_url"),
            "type": u.get("type", "User"),
        }
        for u in items
    ]
    return jsonify({"query": query, "count": len(results), "results": results})


@app.route("/api/profile/<username>")
def api_profile(username):
    try:
        profile = gh.get_user_profile(username)
        repos = gh.get_user_repos(username)
    except gh.GitHubAPIError as e:
        return jsonify({"error": e.message}), e.status_code

    return jsonify(
        {
            "profile": {
                "login": profile.get("login"),
                "name": profile.get("name"),
                "bio": profile.get("bio"),
                "company": profile.get("company"),
                "location": profile.get("location"),
                "public_repos": profile.get("public_repos", 0),
                "followers": profile.get("followers", 0),
                "following": profile.get("following", 0),
                "avatar_url": profile.get("avatar_url"),
                "html_url": profile.get("html_url"),
                "created_at": profile.get("created_at"),
            },
            "repos": [
                {
                    "name": r.get("name"),
                    "description": r.get("description"),
                    "language": r.get("language"),
                    "stargazers_count": r.get("stargazers_count", 0),
                    "forks_count": r.get("forks_count", 0),
                    "html_url": r.get("html_url"),
                    "updated_at": r.get("updated_at"),
                }
                for r in (repos or [])
            ],
        }
    )


@app.route("/api/history", methods=["GET"])
def api_history():
    db = get_db()
    rows = db.execute(
        "SELECT query, searched_at FROM search_history ORDER BY id DESC LIMIT 15"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/history", methods=["DELETE"])
def api_clear_history():
    db = get_db()
    db.execute("DELETE FROM search_history")
    db.commit()
    return jsonify({"cleared": True})


@app.route("/api/favorites", methods=["GET"])
def api_get_favorites():
    db = get_db()
    rows = db.execute(
        "SELECT login, avatar_url, html_url, added_at FROM favorites ORDER BY added_at DESC"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/favorites", methods=["POST"])
def api_add_favorite():
    data = request.get_json(silent=True) or {}
    login = (data.get("login") or "").strip()
    if not login:
        return jsonify({"error": "Missing login."}), 400

    db = get_db()
    db.execute(
        """
        INSERT OR REPLACE INTO favorites (login, avatar_url, html_url, added_at)
        VALUES (?, ?, ?, ?)
        """,
        (login, data.get("avatar_url"), data.get("html_url"), datetime.now(timezone.utc).isoformat()),
    )
    db.commit()
    return jsonify({"added": login})


@app.route("/api/favorites/<login>", methods=["DELETE"])
def api_remove_favorite(login):
    db = get_db()
    db.execute("DELETE FROM favorites WHERE login = ?", (login,))
    db.commit()
    return jsonify({"removed": login})


@app.route("/api/export/<username>.csv")
def api_export_csv(username):
    try:
        profile = gh.get_user_profile(username)
        repos = gh.get_user_repos(username, limit=100)
    except gh.GitHubAPIError as e:
        return jsonify({"error": e.message}), e.status_code

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Field", "Value"])
    for key in (
        "login", "name", "bio", "company", "location",
        "public_repos", "followers", "following", "html_url",
    ):
        writer.writerow([key, profile.get(key, "")])
    writer.writerow([])
    writer.writerow(["Repository", "Language", "Stars", "Forks", "Description", "URL"])
    for r in (repos or []):
        writer.writerow(
            [
                r.get("name", ""),
                r.get("language", ""),
                r.get("stargazers_count", 0),
                r.get("forks_count", 0),
                (r.get("description") or "").replace("\n", " "),
                r.get("html_url", ""),
            ]
        )

    mem = io.BytesIO(buffer.getvalue().encode("utf-8"))
    return send_file(
        mem,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"{username}_github_report.csv",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
