# free-tier-guard

An agent skill that helps AI coding agents (Claude Code and others that read
`SKILL.md` files) stay inside the free plans of GitHub Actions, Vercel,
Netlify, Render and Cloudflare Pages.

Agents like to push small fixes one at a time. On a free plan, each push can
start a CI run and a deployment, and Vercel's Hobby plan stops deployments
for a day after 100. This skill teaches the agent to:

- check usage before pushing or deploying, and warn you when you're close;
- batch commits and push once, after testing locally;
- skip CI for docs-only changes (`[skip ci]`);
- write cheap CI workflows (path filters, cancel superseded runs, timeouts,
  caching, Linux runners);
- avoid preview deployments you don't need;
- stop and tell you in plain words when a limit is hit.

## Install

**Claude Code (personal, all projects):**

```bash
git clone https://github.com/WycliffeMAI/free-tier-guard ~/.claude/skills/free-tier-guard
```

**Claude Code (one project):** copy the folder to `.claude/skills/free-tier-guard/`
in the repository.

**Other agents:** point the agent at `SKILL.md` (for example, reference it
from `AGENTS.md` or your agent's rules file).

## Check usage yourself

```bash
python3 scripts/check_usage.py --github-repo OWNER/REPO --vercel
```

Needs Python 3, the GitHub CLI (`gh auth login`), and for Vercel a
`VERCEL_TOKEN` environment variable. Exit code 0 means fine, 1 means close
to a limit, 2 means stop. You can call it from a git `pre-push` hook.

## Keeping it current

Free-tier limits change. Every number lives in `references/limits.md` with a
link to the official page and the date it was checked (last: 2026-12-09).
Pull requests that update a limit should update the date and source too.

## License

MIT
