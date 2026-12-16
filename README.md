# EmbeddedOS issue tracker

A single-page dashboard of every issue in the public repositories of the
`embeddedos-org` GitHub organization, refreshed about every 5 minutes by GitHub Actions
and served by GitHub Pages.

- `index.html`: the page (no build step, no dependencies)
- `scripts/fetch_issues.py`: collects the issues (Python standard library only)
- `.github/workflows/update.yml`: runs the script every 5 minutes and publishes the site; commits the data once a day
- `data/issues.json`: current snapshot
- `data/history.json`: one row per day, drives the trend chart

## Where it lives

Repository: `rsasuresh/embeddedos-issue-tracker`. Site:
<https://rsasuresh.github.io/embeddedos-issue-tracker/>. Pages is set to
**Source: GitHub Actions** (Settings → Pages).

## Daily use

- The workflow runs every 5 minutes, the shortest interval GitHub allows.
  GitHub often starts scheduled runs late, so expect gaps of 5 to 20 minutes.
  Change the `cron` line in `update.yml` to move it. Use **Run workflow** for
  a refresh on demand. An open page reloads itself when new data is published.
- Click a username to see that person's issues. Filters are stored in the URL,
  so a view can be bookmarked or shared, for example
  `…/embeddedos-issue-tracker/#user=srpatcha&role=assignee`.
- **Download CSV** exports whatever is currently filtered.

## Notes

- Only public repositories are read, using the workflow's built-in token.
  Private repositories are left out on purpose: the page is public.
- Pull requests are not included.
- To run locally: `python3 scripts/fetch_issues.py && python3 -m http.server`
  (set `GITHUB_TOKEN` to avoid the anonymous rate limit).

Issue data comes from the public GitHub API of the `embeddedos-org` organization.
