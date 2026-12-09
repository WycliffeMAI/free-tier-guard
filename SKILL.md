---
name: free-tier-guard
description: Keeps work inside free-tier limits on GitHub Actions, Vercel, Netlify, Render and Cloudflare Pages. Use before any git push, PR, deploy, CI workflow edit or redeploy, and whenever a build, check or deploy fails with a quota, rate-limit or "usage exceeded" error.
---

# Free-tier guard

Free plans on CI and hosting services meter **every push**. An agent that
pushes ten small fixes in a row can trigger ten CI runs and ten deployments,
and on Vercel's Hobby plan a team that hits 100 deployments in a day is locked
out for a full day. This skill makes you spend those runs on purpose.

Limits below were checked against official docs on **2026-12-09**. They
change; `references/limits.md` has every number with its source link. If a
number matters to a decision, re-check the source.

## The quick numbers

| Service (free plan) | What runs out | Limit | What happens |
|---|---|---|---|
| GitHub Actions | Private-repo runner time | $12/month of compute (about 2,000 Linux minutes); public repos are free | Workflows blocked until the cycle resets (no card on file) |
| GitHub Actions | Artifact storage | 500 MB (shared with Packages) | New artifacts fail |
| Vercel Hobby | Deployments | 100 per day, 100 per hour, 60 per 5 minutes | Wait out the window (up to a day) |
| Vercel Hobby | Concurrent builds | 1 | Builds queue behind each other |
| Vercel Hobby | Usage (bandwidth, functions, images) | e.g. 100 GB transfer, 1M invocations, 5,000 image transforms / month | Feature paused, often for 30 days |
| Netlify Free | Credits | 300 credits/month; each production deploy costs 15 (so about 20 prod deploys if nothing else uses credits); previews cost 0 | **All sites paused** until the month resets |
| Render Free | Instance hours / build minutes | 750 instance hours; build minutes shown in dashboard | Services suspended / new builds disabled for the month |
| Cloudflare Pages Free | Builds | 500 per month, 1 at a time, 20 min each | Builds stop until next month |

Key trap: on Vercel, a build skipped by the "Ignored Build Step" is still
**counted as a deployment**. Only stopping the deployment from being created
(`git.deploymentEnabled`, not pushing, or not connecting the branch) saves quota.

## Rules to follow every time

### 1. Check before you push or deploy

Before the first push or deploy of a session, and again before any burst of
pushes, run the checker if it is available:

```bash
python3 scripts/check_usage.py --github-repo OWNER/REPO --vercel
```

It prints how many GitHub workflow runs and Vercel deployments happened in
the last hour/day/month and warns at 70% and 90% of a limit. It needs `gh`
(logged in) and, for Vercel, a `VERCEL_TOKEN` env var. Missing access is
reported, not fatal. If it can't run, at least look at:

- `gh run list --limit 30` (how busy CI has been)
- `vercel ls` or the Vercel dashboard Usage tab

If any service is **over 70%**, tell the user before pushing, and propose
batching or skipping CI. If **over 90%**, do not push or deploy without the
user's explicit OK.

### 2. Batch commits, push once

- Commit locally as often as you like; commits are free. **Pushes** cost.
- Finish a coherent piece of work, run the build and tests **locally**, then
  push once. Never "push to see if CI passes" when you can run the same
  command locally.
- Don't push after every small fix during a review loop. Collect fixes, then
  push one time.
- A force-push or an amended commit re-triggers everything. Avoid them on
  branches connected to CI or hosting.
- Don't open a PR until the branch is ready; each PR adds `pull_request`
  runs and often a preview deployment on top of the `push` runs.

### 3. Skip CI for changes that don't need it

For docs, README, comments, or content-only commits, put a skip keyword in
the commit message:

```
Fix typo in README [skip ci]
```

GitHub accepts `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`,
`[actions skip]` on `push` and `pull_request` events. Netlify also honours
`[skip ci]` / `[skip netlify]`. Caveats:

- It only affects the commit that contains it (for a push of several
  commits, the newest one).
- Required checks will sit at "Pending" and block a merge. Don't use it on
  the final commit of a PR that needs green checks.
- It does **not** stop Vercel. Use rule 5 for that.

### 4. Make workflows cheap (when you edit `.github/workflows/`)

Add these to every workflow you create or touch, unless the user objects.
Full copy-paste examples are in `examples/github-workflow.yml`.

- **Cancel superseded runs:**
  ```yaml
  concurrency:
    group: ${{ github.workflow }}-${{ github.ref }}
    cancel-in-progress: true
  ```
- **Path filters** so docs or images don't run the test suite:
  ```yaml
  on:
    push:
      branches: [main]
      paths-ignore: ['**.md', 'docs/**', '**/*.png', '**/*.jpg']
    pull_request:
      paths-ignore: ['**.md', 'docs/**']
  ```
- **Don't run on both `push` and `pull_request` for the same branch**:
  limit `push` to `main` so a PR branch runs once, not twice.
- **Timeouts:** `timeout-minutes: 10` (or a sensible value) on every job so
  a hung job doesn't burn up to 6 hours.
- **Cache dependencies** (`actions/setup-node` with `cache: npm`,
  `actions/setup-python` with `cache: pip`).
- **Prefer `ubuntu-latest`**. Windows costs about 1.7x and macOS about 10x the
  Linux rate per minute in private repos.
- **Schedules:** a `cron` that runs every 5 minutes is about 8,600 runs a
  month. Use daily or weekly unless there is a real need.
- **Avoid matrix explosions**; test the one version you deploy on unless the
  project is a library.
- **Artifacts:** set `retention-days: 3` (or less) and don't upload what you
  don't need, to stay under 500 MB.
- If the repo can be public, it gets standard runners free. Mention this to
  the user as an option; never change visibility yourself.

### 5. Stop unnecessary preview deployments (Vercel, Netlify, Cloudflare)

Every push to a connected branch normally creates a deployment.

- **Vercel:** in `vercel.json`, turn off deployments for branches that don't
  need them (this prevents the deployment, so it saves quota):
  ```json
  { "git": { "deploymentEnabled": { "main": true, "**": false } } }
  ```
  Branch keys are glob patterns (`**` also matches names with `/`, like
  `feature/x`); if any matching rule is `true`, the branch deploys.
  Ask the user first: this turns off preview URLs they may rely on.
  The "Ignored Build Step" setting saves build time but still counts each
  push as a deployment.
- **Netlify:** previews are free in credits; production deploys cost 15
  credits each. Batch merges to the production branch. An `ignore` command in
  `netlify.toml` can skip builds with no relevant changes.
- **Cloudflare Pages:** every build counts toward 500/month. Use build watch
  paths, or turn off preview branches you don't need.
- **Render:** turn off auto-deploy for services that don't need every commit,
  or set build filters to relevant paths.
- **Don't deploy from the CLI in a loop.** `vercel deploy`, `netlify deploy`
  etc. each count. Test locally (`vercel dev`, `npm run build`) first.

### 6. When a limit is hit

1. Stop pushing and deploying. Every retry is another attempt against the
   same quota, and nothing gets through until the window resets.
2. Read the error. Tell the user in plain words which limit was hit, when it
   resets (see table), and what still works (e.g. the site stays live; only
   new deploys are blocked).
3. Keep working locally and commit without pushing. Push once when the
   window has reset.
4. Offer, without pushing for it: making the repo public (free Actions), a
   self-hosted runner, or a paid plan. Never upgrade, add a card, or change
   visibility on the user's behalf.

## Talking to the user

Most people hitting these limits are not CI experts. When you warn them:

- Say what is running out, how much is left, and what you'll do differently,
  in one or two sentences. Example: *"You've used 84 of Vercel's 100 daily
  deployments. I'll hold my changes and push them together once they're done."*
- Ask before turning off preview deployments, changing workflow triggers, or
  anything that changes how their site gets published.

## Files in this skill

- `references/limits.md`: every limit, with source links and the date checked.
- `examples/github-workflow.yml`: a cheap, copy-paste CI workflow.
- `examples/vercel.json`: preview-deployment controls.
- `scripts/check_usage.py`: usage checker (Python 3 standard library, uses
  `gh` and the Vercel REST API).
