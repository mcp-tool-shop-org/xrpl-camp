# xrpl-camp: how it works

Mapped at 2026-12-08 from commit 8a3125b by Atlas 1.28.0.

## What this is

8 parts, mostly Python (44 files), shell (29), CSS (2), JavaScript (2), TypeScript (2) and Astro (1). Work enters through 8 doors; the busiest is CI, which reaches 5 parts. It publishes to npm and PyPI, and a container image. It deploys a site to GitHub Pages. People run xrpl-camp.

## What changed since 2026-12-05 (e6d7987)

- fuzz now imports xrpl_camp.
- tests now imports fuzz.
- CI's push trigger now also names `Dockerfile`, `fuzz/**`, `package-lock.json` and `uv.lock`.
- CI now also checks fuzz/.
- Publish now also checks uv.lock.
- And 1 more change to a door.
- bin/xrpl-camp.js is now also read by package-lock.json.
- fuzz is a new part, drawn from `fuzz/**`.
- 7 files added and 16 changed content, across 5 parts.

## What comes in

1. **CI.** On a pull request; on a push touching 16 paths; or by hand. Runs scripts/check-versions.sh and scripts/verify.sh; checks bin/xrpl-camp.js, xrpl_camp/, fuzz/ and 32 more.
2. **Publish.** When a tag matching `v*` is pushed; or by hand. On a tag push, it runs docker-entrypoint.sh, scripts/check_bundle.py, scripts/verify-pypi-publish.sh and 1 more; builds xrpl_camp/__main__.py; packs LICENSE, README.md, pyproject.toml and 12 more into an image.
3. **Deploy site to GitHub Pages.** On a push to main touching 2 paths; or by hand. Runs site/astro.config.mjs and site/src/.
4. **Release (npm).** When a tag matching `v*` is pushed; or by hand. Runs scripts/check-versions.sh.
5. **Freshness Check.** On a schedule (`0 8 * * 1`), Monday at 08:00 UTC; or by hand. Runs scripts/check-freshness.sh.
6. **OpenSSF Scorecard.** On a `branch_protection_rule` event; on a schedule (`23 9 * * 2`), Tuesday at 09:23 UTC; or by hand. Runs no file this map can see.
7. **xrpl-camp** (a command people run, from package.json). Runs bin/xrpl-camp.js.
8. **xrpl-camp** (a command people run, from pyproject.toml). Runs xrpl_camp/cli.py.

## What happens through CI

1. The workflow runs scripts/check-versions.sh and scripts/verify.sh in scripts; it checks bin/xrpl-camp.js in bin, fuzz/ in fuzz, scripts/ in scripts, tests/ in tests and xrpl_camp/ in xrpl_camp.
2. It uploads coverage to Codecov.

## Who reads the results

CI writes nothing this map can see.

## The other doors

**Publish** runs docker-entrypoint.sh, scripts/check_bundle.py, scripts/verify-pypi-publish.sh and 1 more and packs LICENSE, README.md, pyproject.toml and 12 more into an image on a tag push, and publishes to PyPI and a container image, creates a GitHub release, and builds xrpl_camp/__main__.py into binaries for darwin-arm64, linux-x64 and win-x64 and uploads them to the release, on a tag push.

**Deploy site to GitHub Pages** runs site/astro.config.mjs and site/src/, and deploys the site.

**Release (npm)** runs scripts/check-versions.sh and publishes to npm.

**Freshness Check** runs scripts/check-freshness.sh, writes to .github/freshness-report.md, commits .github/freshness-report.md and pushes to a branch for review, never to main, and opens an issue.

**OpenSSF Scorecard** runs no file this map can see and uploads a SARIF report to code scanning.

**xrpl-camp** (a command people run, from package.json) runs bin/xrpl-camp.js.

**xrpl-camp** (a command people run, from pyproject.toml) runs xrpl_camp/cli.py.

## What breaks what

- **xrpl_camp** is imported by 1 part (fuzz), and by 1 more only from tests; it sits on the path of 3 doors.
- **scripts** is imported only from tests, by 1 part (tests), and sits on the path of 4 doors.
- **bin** is imported by no other part and sits on the path of 2 doors.
- **fuzz** is imported only from tests, by 1 part (tests), and sits on the path of 1 door.

## What tends to change together

- **xrpl_camp/lessons.py** and **xrpl_camp/transport.py** changed together in 4 of 6 commits, inside the xrpl_camp part.
- **xrpl_camp/proof_pack.py** and **xrpl_camp/transport.py** changed together in 4 of 6 commits, inside the xrpl_camp part.
- **xrpl_camp/cli.py** and **xrpl_camp/proof_pack.py** changed together in 4 of 7 commits, inside the xrpl_camp part.

Confidence is low: fewer than 25 source files reach 10 revisions in the window.

Window: 180 days; a pair counts from 3 shared commits, since 0 source files reach 10 revisions; the floor rises to 10 when 25 do.

## What no test touches

- **bin** is imported by no test.

## Written but never read

- **.github/freshness-report.md** is written by .github/workflows/freshness-check.yml and read by nothing else in this repository.

## Helpers that look duplicated

No two parts export a helper that looks alike.

## Generated, never hand-edited

- **.github/freshness-report.md** is written by .github/workflows/freshness-check.yml.

## Hand-authored

People write the repository root, scripts/ and site/. Nothing in this repository writes to them.

## Where to start

xrpl_camp/cli.py → xrpl_camp/errors.py → xrpl_camp/models.py

Read those in order to follow one run of xrpl-camp end to end. This path follows xrpl-camp (a command people run, from pyproject.toml) from its entry, since CI only checks code.

## What this map cannot see

- 1 import could not be resolved: `xrpl_camp/cli.py` imports a path built at run time.
- 6 reads use paths built at run time and are not named here.
- 4 writes and 10 reads go to a path their caller passes, not to this repository.
- 1 write goes to a temporary directory, not to this repository.
- 1044 files belong to no part: docs/receipts/1.4.1-live-check/README.md, docs/receipts/1.4.1-live-check/account_checks.txt, docs/receipts/1.4.1-live-check/channels/npm-dryrun.cmd and 1041 more.
- Statistics confidence is low: fewer than 25 source files reach 10 revisions in the window.

Regenerate with `npx --yes @dogfood-lab/atlas map`.
