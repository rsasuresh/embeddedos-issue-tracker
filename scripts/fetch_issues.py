#!/usr/bin/env python3
"""Collect issues from every public repository of a GitHub organization.

Writes data/issues.json (the current snapshot) and appends one row per day
to data/history.json (the trend). Standard library only.

Environment:
  ORG           organization login            (default: embeddedos-org)
  GITHUB_TOKEN  token used for the API calls  (optional, raises rate limits)
  REPOS         comma-separated repo names    (optional, default: all public)
  DATA_DIR      output folder                 (default: data)
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ORG = os.environ.get("ORG", "embeddedos-org")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
DATA_DIR = os.environ.get("DATA_DIR", "data")
API = "https://api.github.com"


def get(url):
    """GET one page; returns (parsed json, url of the next page or None)."""
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", f"{ORG}-issue-tracker")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                link = resp.headers.get("Link", "")
                nxt = re.search(r'<([^>]+)>;\s*rel="next"', link)
                return json.load(resp), (nxt.group(1) if nxt else None)
        except urllib.error.HTTPError as err:
            reset = err.headers.get("X-RateLimit-Reset")
            remaining = err.headers.get("X-RateLimit-Remaining")
            # A 403 is only worth retrying when it is a rate limit, not a refusal.
            limited = remaining == "0" or err.headers.get("Retry-After")
            retryable = err.code in (429, 500, 502, 503, 504) or (err.code == 403 and limited)
            if not retryable or attempt == 4:
                raise
            if remaining == "0" and reset:
                wait = max(1, min(900, int(reset) - int(time.time()) + 2))
            else:
                wait = int(err.headers.get("Retry-After") or 2 ** (attempt + 1))
            print(f"  HTTP {err.code}, retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
        except urllib.error.URLError:
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 1))


def paged(url):
    while url:
        page, url = get(url)
        yield from page


def list_repos():
    names = [r.strip() for r in os.environ.get("REPOS", "").split(",") if r.strip()]
    if names:
        return names
    repos = paged(f"{API}/orgs/{ORG}/repos?type=public&per_page=100")
    return [r["name"] for r in repos if r.get("has_issues") and not r.get("private")]


def slim(issue, repo):
    return {
        "repo": repo,
        "number": issue["number"],
        "title": issue["title"],
        "state": issue["state"],
        "reason": issue.get("state_reason"),
        "author": (issue.get("user") or {}).get("login") or "ghost",
        "assignees": [a["login"] for a in issue.get("assignees") or []],
        "labels": [
            {"name": l["name"], "color": l.get("color") or "888888"}
            for l in issue.get("labels") or []
            if isinstance(l, dict)
        ],
        "milestone": (issue.get("milestone") or {}).get("title"),
        "comments": issue.get("comments", 0),
        "created": issue["created_at"],
        "updated": issue["updated_at"],
        "closed": issue.get("closed_at"),
        "url": issue["html_url"],
    }


def main():
    now = dt.datetime.now(dt.timezone.utc)
    repos = sorted(list_repos(), key=str.lower)
    issues, failed = [], []
    for repo in repos:
        try:
            url = f"{API}/repos/{ORG}/{repo}/issues?state=all&per_page=100"
            # The issues endpoint also returns pull requests; skip those.
            found = [slim(i, repo) for i in paged(url) if "pull_request" not in i]
        except Exception as err:  # keep going; one bad repo must not empty the site
            print(f"{repo}: FAILED ({err})", file=sys.stderr)
            failed.append(repo)
            continue
        print(f"{repo}: {len(found)} issues")
        issues.extend(found)

    if not issues and failed:
        sys.exit("Every repository failed; keeping the previous data.")

    issues.sort(key=lambda i: i["updated"], reverse=True)
    os.makedirs(DATA_DIR, exist_ok=True)

    snapshot = {
        "org": ORG,
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repos": repos,
        "failed": failed,
        "issues": issues,
    }
    with open(os.path.join(DATA_DIR, "issues.json"), "w", encoding="utf-8") as fh:
        json.dump(snapshot, fh, ensure_ascii=False, separators=(",", ":"))

    # One history row per UTC day; re-running the same day replaces the row.
    hist_path = os.path.join(DATA_DIR, "history.json")
    try:
        with open(hist_path, encoding="utf-8") as fh:
            history = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        history = []
    today = now.strftime("%Y-%m-%d")
    open_issues = [i for i in issues if i["state"] == "open"]
    by_repo = {}
    for i in open_issues:
        by_repo[i["repo"]] = by_repo.get(i["repo"], 0) + 1
    row = {
        "date": today,
        "open": len(open_issues),
        "closed": len(issues) - len(open_issues),
        "open_by_repo": by_repo,
    }
    history = [h for h in history if h.get("date") != today] + [row]
    history.sort(key=lambda h: h["date"])
    with open(hist_path, "w", encoding="utf-8") as fh:
        json.dump(history, fh, separators=(",", ":"))

    print(f"Total: {len(issues)} issues ({len(open_issues)} open) in {len(repos)} repos")


if __name__ == "__main__":
    main()
