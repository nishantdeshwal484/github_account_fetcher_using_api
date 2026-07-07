# GitHub Explorer

A full-stack web app for looking up public GitHub profiles — search by name,
browse matches, drill into a profile and their recent repos, and keep a
history/favorites log. Built by turning a Python CLI script into a proper
client-server web app.

## How it relates to the original script

`github_api_fetcher.py` (the file this project started from) was a
single-process CLI: it called the GitHub REST API, then immediately
`print()`ed the result or read the next choice with `input()`.

For a web app, the same logic needs to be **split in two**:
a backend that only fetches/returns data, and a frontend that only
displays it and reacts to clicks. So the refactor was:

| Original script | This project |
|---|---|
| `fetch_json()` → prints an error and returns `None` | `github_service.py` → raises `GitHubAPIError(message, status_code)` |
| `display_profile()`, `display_search_results()`, `display_repos()` (print to console) | `templates/`, `static/script.js` (render to DOM) |
| `input()` to pick a result / next action | Buttons and fetch() calls in `script.js` |
| Nothing persisted between runs | SQLite (`app_data.db`) stores search history + favorites |

`search_users`, `get_user_profile`, and `get_user_repos` in `github_service.py`
are almost line-for-line the same calls as the original — same endpoints,
same params, same timeout. Only the error handling changed shape.

## Features

- **Search** GitHub users by name/username (`GET /search/users`)
- **Profile view**: bio, company, location, follower/following/repo counts
- **Recent repositories**: language, stars, forks, description
- **Search history** (persisted in SQLite, last 15 shown, clearable)
- **Favorites**: save/remove profiles, jump back into them anytime
- **CSV export** of a profile + its repos, for offline reporting
- Graceful handling of 404 (bad username), 403 (rate limit), timeouts, and
  connection errors — same failure modes the original script handled,
  now surfaced as clean UI messages instead of console prints

## Tech stack

- **Backend**: Flask (Python), SQLite (via `sqlite3`, no ORM needed)
- **Frontend**: vanilla HTML/CSS/JS (no build step, no framework — easy to
  run and easy to explain in a viva)
- **External API**: [GitHub REST API](https://docs.github.com/en/rest) (public, no auth required for basic use)

## Project structure

```
github-explorer/
├── app.py                 # Flask routes (pages + JSON API)
├── github_service.py      # GitHub API wrapper (refactored from the CLI script)
├── requirements.txt
├── templates/
│   └── index.html         # single-page frontend shell
├── static/
│   ├── style.css          # dark, git-log inspired theme
│   └── script.js          # search / profile / history / favorites logic
└── app_data.db            # created automatically on first run (SQLite)
```

## Running it locally

```bash
# 1. create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. run the app
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

### Avoiding GitHub's rate limit

GitHub allows **60 unauthenticated requests/hour per IP** for most endpoints
(and a stricter limit for search specifically). That's fine for a quick demo,
but if you hit a "rate limit exceeded" error while testing, it's not a bug —
it's this limit. To raise it to 5,000/hour:

1. Create a token at https://github.com/settings/tokens (no scopes needed —
   this app only reads public data).
2. Set it as an environment variable before running the app:
   ```bash
   export GITHUB_TOKEN=ghp_your_token_here   # Windows: set GITHUB_TOKEN=...
   python app.py
   ```
`github_service.py` picks it up automatically if present, and works fine
without it if you don't set one.

## Making it "live" for submission

Running it locally (`python app.py`) satisfies "has a working backend," but
if your college wants a live, clickable link, deploy it to any host that
runs a persistent Python process. **Render** is a common free option:

1. Push this project to a GitHub repository.
2. On [render.com](https://render.com) → **New → Web Service** → connect the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app` (`gunicorn` is already in `requirements.txt` — Flask's dev server used by `python app.py` isn't meant for production hosting)
5. Add an environment variable `GITHUB_TOKEN` (recommended, see above).
6. Deploy — Render gives you a public `https://your-app.onrender.com` URL.

Railway and PythonAnywhere work the same way if Render isn't preferred.
Note: on free tiers, SQLite data (history/favorites) may reset on redeploys —
that's expected for a demo and worth mentioning if a reviewer asks.

## Possible extensions (if you want to go further)

- Swap SQLite for per-visitor history using a session/cookie ID
- Add pagination for search results and repo lists
- Cache profile lookups briefly to cut down on API calls
- Add a "compare two users" view
