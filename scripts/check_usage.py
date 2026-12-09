#!/usr/bin/env python3
"""Check free-tier usage before pushing or deploying.

Reports GitHub Actions and Vercel usage against free-plan limits and warns
when you are close. Standard library only.

Usage:
  python3 check_usage.py --github-repo OWNER/REPO [--github-repo ...] [--vercel]

Access it uses (all optional; anything missing is reported and skipped):
  - GitHub: the `gh` CLI, logged in (`gh auth login`), or a GITHUB_TOKEN /
    GH_TOKEN env var. The account-wide Actions bill needs a fine-grained token
    with the "Plan: read" user permission; without it the script falls back
    to counting runs per repository.
  - Vercel: a VERCEL_TOKEN env var (create one at vercel.com/account/tokens),
    plus VERCEL_TEAM_ID if the projects live under a team.

Exit codes: 0 = fine, 1 = warning (>= 70% of a limit), 2 = stop (>= 90%),
so an agent or a git pre-push hook can act on the result.

Limits were checked on 2026-12-09; see references/limits.md for sources.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

WARN = 0.70
STOP = 0.90

# Free-plan limits (see references/limits.md)
GITHUB_FREE_COMPUTE_USD = 12.0          # included Actions compute per month, private repos
GITHUB_LINUX_2CORE_USD_PER_MIN = 0.006  # used to turn dollars into "Linux minutes"
GITHUB_ARTIFACT_MB = 500
VERCEL_LIMITS = [                        # (label, window, max deployments)
    ("last 5 minutes", timedelta(minutes=5), 60),
    ("last hour", timedelta(hours=1), 100),
    ("last 24 hours", timedelta(days=1), 100),
]

worst = 0  # 0 ok, 1 warn, 2 stop
NOW = datetime.now(timezone.utc)


def level(used, limit):
    return 0 if limit <= 0 else (2 if used / limit >= STOP else 1 if used / limit >= WARN else 0)


def report(label, used, limit, unit=""):
    global worst
    lv = level(used, limit)
    worst = max(worst, lv)
    tag = ["ok  ", "WARN", "STOP"][lv]
    pct = 100 * used / limit if limit else 0
    print(f"  [{tag}] {label}: {used:g}{unit} of {limit:g}{unit} ({pct:.0f}%)")


def note(msg):
    print(f"  [info] {msg}")


# ---------------------------------------------------------------- GitHub ---

def gh_api(path):
    """Call the GitHub REST API via `gh api`, or urllib with a token."""
    if shutil.which("gh"):
        r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", path],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "gh api failed")
        return json.loads(r.stdout or "null")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("no `gh` CLI and no GITHUB_TOKEN/GH_TOKEN set")
    req = urllib.request.Request("https://api.github.com/" + path.lstrip("/"), headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "free-tier-guard"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {path}") from None


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def github_account():
    print("GitHub Actions (account, this month)")
    try:
        login = gh_api("user")["login"]
        data = gh_api(f"users/{login}/settings/billing/usage/summary?product=actions")
    except Exception as e:  # noqa: BLE001
        note(f"account bill not readable ({e}). Needs a token with 'Plan: read'. "
             "Check github.com/settings/billing instead.")
        return
    gross = sum(i.get("grossAmount", 0) for i in data.get("usageItems", [])
                if "storage" not in str(i.get("sku", "")).lower())
    report("Actions compute (private repos)", round(gross, 2), GITHUB_FREE_COMPUTE_USD, " USD")
    note(f"about {gross / GITHUB_LINUX_2CORE_USD_PER_MIN:.0f} of ~"
         f"{GITHUB_FREE_COMPUTE_USD / GITHUB_LINUX_2CORE_USD_PER_MIN:.0f} Linux minutes. "
         "Public repos don't count.")


def github_repo(repo):
    print(f"GitHub Actions: {repo}")
    try:
        info = gh_api(f"repos/{repo}")
    except Exception as e:  # noqa: BLE001
        note(f"can't read repo ({e})")
        return
    private = info.get("private", False)
    note("private repo: runs use the free monthly allowance" if private
         else "public repo: standard runners are free; only artifact storage is limited")

    for label, delta in (("last 24 hours", timedelta(days=1)), ("last 30 days", timedelta(days=30))):
        since = (NOW - delta).strftime("%Y-%m-%dT%H:%M:%SZ")
        q = urllib.parse.quote(f">={since}")
        minutes, count, page = 0.0, 0, 1
        try:
            while page <= 10:  # cap at 1,000 runs
                d = gh_api(f"repos/{repo}/actions/runs?created={q}&per_page=100&page={page}")
                runs = d.get("workflow_runs", [])
                count = d.get("total_count", count)
                for r in runs:
                    a, b = parse_time(r.get("run_started_at")), parse_time(r.get("updated_at"))
                    if a and b and r.get("status") == "completed":
                        minutes += max((b - a).total_seconds(), 0) / 60
                if len(runs) < 100:
                    break
                page += 1
        except Exception as e:  # noqa: BLE001
            note(f"can't list runs ({e})")
            return
        note(f"{label}: {count} workflow runs, about {minutes:.0f} minutes wall-clock")

    try:
        arts = gh_api(f"repos/{repo}/actions/artifacts?per_page=100")
        mb = sum(a.get("size_in_bytes", 0) for a in arts.get("artifacts", [])
                 if not a.get("expired")) / 1e6
        report("artifact storage (this repo, first 100)", round(mb, 1), GITHUB_ARTIFACT_MB, " MB")
    except Exception as e:  # noqa: BLE001
        note(f"can't list artifacts ({e})")


# ---------------------------------------------------------------- Vercel ---

def vercel_get(path, params):
    token = os.environ["VERCEL_TOKEN"]
    team = os.environ.get("VERCEL_TEAM_ID")
    if team:
        params["teamId"] = team
    url = f"https://api.vercel.com{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                               "User-Agent": "free-tier-guard"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def vercel():
    print("Vercel (Hobby limits count every project on the account or team)")
    if not os.environ.get("VERCEL_TOKEN"):
        note("VERCEL_TOKEN not set; skipped. Check the Usage tab on vercel.com instead.")
        return
    since_ms = int((NOW - timedelta(days=1)).timestamp() * 1000)
    created, until = [], None
    try:
        for _ in range(10):
            params = {"since": since_ms, "limit": 100}
            if until:
                params["until"] = until
            d = vercel_get("/v6/deployments", params)
            created += [x["created"] for x in d.get("deployments", []) if x.get("created")]
            until = (d.get("pagination") or {}).get("next")
            if not until:
                break
    except Exception as e:  # noqa: BLE001
        note(f"can't list deployments ({e})")
        return
    for label, window, limit in VERCEL_LIMITS:
        cutoff = (NOW - window).timestamp() * 1000
        report(f"deployments, {label}", sum(1 for c in created if c >= cutoff), limit)
    note("builds skipped by 'Ignored Build Step' still count as deployments.")


# ------------------------------------------------------------------ main ---

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--github-repo", action="append", default=[], metavar="OWNER/REPO",
                   help="repository to check (repeatable)")
    p.add_argument("--no-github-account", action="store_true",
                   help="skip the account-wide Actions bill")
    p.add_argument("--vercel", action="store_true", help="check Vercel deployments")
    a = p.parse_args()

    print(f"Free-tier usage check, {NOW:%Y-%m-%d %H:%M} UTC\n")
    if not a.no_github_account:
        github_account()
        print()
    for repo in a.github_repo:
        github_repo(repo)
        print()
    if a.vercel:
        vercel()
        print()

    print(["Result: OK to push/deploy.",
           "Result: WARNING. Close to a limit. Batch changes and tell the user before pushing.",
           "Result: STOP. At or near a limit. Don't push or deploy without the user's OK."][worst])
    sys.exit(worst)


if __name__ == "__main__":
    main()
