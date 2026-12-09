# Free-tier limits reference

Checked against official documentation on **2026-12-09**. Providers change
these often. Re-check the linked source before relying on a number for a
decision, and update this file (with the new date) when it changes.

## GitHub Actions (GitHub Free, personal accounts and organizations)

Source: https://docs.github.com/en/billing/concepts/product-billing/github-actions

- **Public repositories:** standard GitHub-hosted runners are free and do not
  use the allowance. Self-hosted runners are free too.
- **Private repositories:** included compute is **$12 USD per month**,
  expressed as money rather than minutes. At the Linux 2-core rate that is
  about 2,000 minutes.
- **Per-minute rates** (what the $12 is spent at):
  - Linux 1-core x64: $0.002
  - Linux 2-core x64: $0.006
  - Linux 2-core arm64: $0.005
  - Windows 2-core: $0.010 (about 1.7x Linux)
  - macOS 3/4-core: $0.062 (about 10x Linux)
- **Artifact storage:** 500 MB, shared with GitHub Packages.
- **Cache storage:** 10 GB per repository.
- **When exhausted:** with no payment method on file, Actions is blocked
  until the billing cycle resets. With a payment method, extra use is billed
  up to any budget you set. Email alerts at 90% and 100%.
- **Reset:** start of each billing cycle.

Checking usage via API (personal account):
`GET /users/{username}/settings/billing/usage/summary?product=actions`
Needs a fine-grained token (or GitHub App user token) with the **Plan: read**
user permission. Source: https://docs.github.com/en/rest/billing/usage

Skipping runs: `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`,
`[actions skip]`, or a `skip-checks: true` trailer. Works for `push` and
`pull_request` only, not `pull_request_target`. Skipped required checks stay
"Pending" and block merging.
Source: https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs

## Vercel (Hobby plan)

Sources: https://vercel.com/docs/plans/hobby (updated 2026-11-12),
https://vercel.com/docs/limits (updated 2026-09-16)

- **Deployments:** 100 per day; also 100 per hour and 60 per 5 minutes
  (API rate limits `api-deployments-free-per-day`, `-per-hour`, `-flood`).
  When hit, wait for the window (up to 24 hours).
- **Builds per hour:** 100. Static-only hosting (plain `index.html`) is not
  counted as a build; Next.js and similar framework builds are.
- **Concurrent builds:** 1.
- **Build time:** 45 minutes max per deployment.
- **Deploy hook triggers:** 60 per hour per project; 5 hooks per project.
- **CLI upload:** 100 MB of source, 15,000 files.
- **Projects:** 200. **Domains per project:** 50.
- **Monthly included usage (selected):** Fast Data Transfer 100 GB, Fast
  Origin Transfer 10 GB, CDN requests 1,000,000, function invocations
  1,000,000, Active CPU 4 CPU-hours, provisioned memory 360 GB-hours, image
  transformations 5,000, Web Analytics 50,000 events.
- **When usage limits are exceeded:** "In most cases ... you will have to wait
  until 30 days have passed before you can use the feature again."
- **Ignored Build Step:** a canceled (ignored) build **still counts** toward
  the deployment quota and uses the concurrent build slot.
  Source: https://vercel.com/docs/project-configuration/project-settings#ignored-build-step
  To actually avoid a deployment, stop it being created:
  `"git": { "deploymentEnabled": { "branch-name": false } }` in `vercel.json`.
  Keys are minimatch globs; if any matching key is `true`, the branch deploys;
  `"deploymentEnabled": false` turns off all automatic Git deployments.
  Source: https://vercel.com/docs/project-configuration/git-configuration
- Re-pushing a commit SHA that was already deployed does not create a new
  deployment.

## Netlify (Free, credit-based plans)

Sources: https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/how-credits-work/ ,
https://www.netlify.com/pricing/

- **Credits:** 300 per month, hard limit (no top-ups on Free).
- **Production deploy:** 15 credits. Failed deploys and rollbacks: 0.
- **Deploy Previews and branch deploys:** 0 credits.
- **Bandwidth:** 20 credits per GB. **Requests:** 2 credits per 10,000.
  **Compute:** 10 credits per GB-hour.
- **When credits run out:** all projects are paused and show "Site not
  available" until the next month.
- Accounts on Netlify's older (legacy) plans have build-minute limits instead
  of credits; check the account's billing page.

## Render (Free)

Source: https://render.com/docs/free

- **Instance hours:** 750 per workspace per month; services spin down after
  15 minutes idle (about 1 minute to wake). Out of hours: all free web
  services suspended until next month.
- **Build pipeline minutes and bandwidth:** a monthly included amount shown
  on the dashboard billing page (not stated in docs). Without a payment
  method, running out disables new builds (services keep running) or
  suspends services (bandwidth).
- **Free Postgres:** 1 GB, expires 30 days after creation (14-day grace,
  then deleted).

## Cloudflare

Sources: https://developers.cloudflare.com/pages/platform/limits/ ,
https://developers.cloudflare.com/workers/ci-cd/builds/limits-and-pricing/

- **Pages (Free):** 500 builds per month, 1 concurrent build, 20-minute build
  timeout, 20,000 files per site.
- **Workers Builds (Free):** 3,000 build minutes per month, 1 concurrent build,
  20-minute timeout.
