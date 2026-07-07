import os

import requests

BASE_URL = "https://api.github.com"
TIMEOUT = 10  # seconds

# Optional: set a GitHub personal access token (no scopes needed for public
# data) to raise the rate limit from 60 requests/hour to 5,000/hour.
# https://github.com/settings/tokens
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")


def _headers() -> dict:
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


class GitHubAPIError(Exception):
    """Raised whenever a GitHub API call fails, with an HTTP status to relay."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _fetch_json(url: str, params: dict | None = None) -> dict | list:
    try:
        response = requests.get(
            url,
            params=params,
            timeout=TIMEOUT,
            headers=_headers(),
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response is not None else 502
        if status == 404:
            raise GitHubAPIError("Not found. Check the username and try again.", 404)
        if status == 403:
            raise GitHubAPIError("GitHub API rate limit exceeded. Please try again later.", 403)
        raise GitHubAPIError(f"HTTP error occurred: {e}", status)
    except requests.exceptions.ConnectionError:
        raise GitHubAPIError("Could not connect to the GitHub API.", 502)
    except requests.exceptions.Timeout:
        raise GitHubAPIError("The request to GitHub timed out.", 504)
    except requests.exceptions.RequestException as e:
        raise GitHubAPIError(f"Unexpected error: {e}", 500)


def search_users(name: str, limit: int = 20) -> list:
    result = _fetch_json(f"{BASE_URL}/search/users", params={"q": name, "per_page": limit})
    return result.get("items", [])


def get_user_profile(username: str) -> dict:
    return _fetch_json(f"{BASE_URL}/users/{username}")


def get_user_repos(username: str, limit: int = 10) -> list:
    return _fetch_json(
        f"{BASE_URL}/users/{username}/repos",
        params={"sort": "updated", "per_page": limit},
    )
