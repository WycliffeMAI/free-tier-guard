# Examples

- `github-workflow.yml`: a cheap CI workflow (path filters, cancel-in-progress,
  timeout, caching, Linux runner).
- `vercel.json`: only `main` creates Vercel deployments; pushes to every other
  branch create none, which saves the 100/day Hobby quota. This turns off
  preview URLs for those branches, so confirm with the project owner first.
  To keep previews for some branches, list them with `true`
  (e.g. `"staging": true`). Patterns use glob syntax: `**` matches every branch, including ones with `/` like `feature/x`. Merge this into an existing `vercel.json`
  rather than replacing it.
