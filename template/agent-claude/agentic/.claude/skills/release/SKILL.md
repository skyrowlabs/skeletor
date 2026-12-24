---
name: release
description: Cut a release — drive the integration branch to a tagged release as a phased state machine across multiple turns. Preflight every gate locally, sweep docs and close the report window, open and babysit the release PR, stop for the human to merge, then freeze the reports and back-merge, then attach any builds the tree declares. Use when the user says "cut a release" or "ship it".
---

# /release — Release Train

Drives `{{BASE_BRANCH}}` → tagged release on `{{RELEASE_BRANCH}}`. It is a **state
machine across turns**, not one long run: each phase ends at a checkpoint you
report, and Phase D stops entirely for a human.

**It never merges a release pull request itself** — and in a two-branch tree
there are two, below.

---

## Phase A — Preflight

Run every gate the release PR will run, locally, against the tree being shipped.

```bash
git fetch origin {{BASE_BRANCH}}
git status --porcelain           # must be clean — a dirty tree grades the wrong thing
git rev-parse HEAD origin/{{BASE_BRANCH}}   # must match
{{CLI}} check pre-push
```

**Refuse to proceed if HEAD is not `origin/{{BASE_BRANCH}}`.** A release gate run
against whatever branch the shared tree was sitting on reports a verdict about
the wrong code — and the error always flatters the branch being shipped, which
is the direction that ships something broken.

Report the gate table. Red → stop; name the gate and what is failing.

**Then move the clock past the release's life.** A test holding a literal date
inside a window goes red on a calendar day, not on a commit, so nothing else here
finds it before it does:

```bash
{{CLI}} test clock-ahead 30      # use your product's longest date window if it is longer
```

Red → stop, as above. Exit 3 is `no subject`: report it and go on. Report the
`not shifted:` line too — the suites it names were not run with the clock moved,
and a clock bug can wait in one of them.

**Then check that this release will publish anything.** Release Please opens no
release pull request when every commit since the last release is a hidden type —
the sections marked `"hidden": true` in `.github/release-please-config.json`. Its
log says `No user facing commits found` and nothing else happens. List them:

```bash
git log --format=%s "$(git describe --tags --abbrev=0 --match 'v[0-9]*')"..origin/{{BASE_BRANCH}}
```

A breaking change (`type!:` or a `BREAKING CHANGE:` footer) always counts. If
every subject is hidden, report that and let the human choose: stop here, or force
a version with an empty commit on `{{BASE_BRANCH}}` whose body is
`Release-As: X.Y.Z`. Do not pick for them.

## Phase B — Docs and reports for the closing window

The window that is about to close is `<previous tag>..HEAD`. Get it from one
place:

```bash
{{CLI}} docs release-window
```

1. Spawn the documenter with `--mode=repository-report --release=<the new tag>`
   so each in-flight report's prose describes the closing window in the past
   tense.
2. `{{CLI}} docs index` — the tank and archive indexes must be current.
3. `{{CLI}} check docs` — links, refs, tables, anchors.
4. Commit as one `docs:` commit.

<!-- SCAFFOLD-IF-DIFFER {{BASE_BRANCH}} {{RELEASE_BRANCH}} -->
## Phase C — Open the release PR and babysit it

```bash
gh pr create --base {{RELEASE_BRANCH}} --head {{BASE_BRANCH}} \
  --title "chore(release): promote {{BASE_BRANCH}} to {{RELEASE_BRANCH}}" --body "<the changelog Release Please will generate>"
```

No version in the title: Release Please has not chosen one yet, and it is the one
that does (sky.boss).

The title becomes the merge commit's message, and Release Please reads it as one
more commit. `chore` is a hidden section, so it adds nothing to the changelog; a
`fix(...)` title appeared in sky.boss's 0.2.0 changelog a second time.

A PR into the release branch runs **everything**. Watch it; fix what breaks; push
fixes to `{{BASE_BRANCH}}`. Report when every check is green.

## Phase D — STOP. The human merges, twice.

Report that the PR is green and ready, with its number and URL. **Do not merge
it.** Admin enforcement is deliberately off on the release branch precisely so
this step is a human's.

**That merge does not publish anything.** It is a push to `{{RELEASE_BRANCH}}`,
and on that push the release job opens a **second** pull request — Release
Please's own, titled `chore({{RELEASE_BRANCH}}): release <version>`, from
`release-please--branches--{{RELEASE_BRANCH}}`, authored by whichever App or
token the release job used, carrying the version bump and the changelog. The tag
is published when *that* one merges.
Watch for it, report its number and URL, and stop again: it is a human's merge
for the same reason. This phase used to end at "watch for the tag", which reads
as though the first merge produces one; no release pull request had ever opened
in a tree scaffolded from here, so nothing showed the gap.
<!-- /SCAFFOLD-IF -->
<!-- SCAFFOLD-IF-SAME {{BASE_BRANCH}} {{RELEASE_BRANCH}} -->
## Phase C — Push to the release branch and babysit it

This tree was scaffolded with `--base-branch` and `--release-branch` both
`{{RELEASE_BRANCH}}` — one branch, so there is no release PR for you to open.
`gh` refuses a pull request whose head and base name the same branch, so the
two-branch form of this phase would hand you a command that fails rather than
one that harmlessly does nothing.

Push Phase B's commit to `{{RELEASE_BRANCH}}`. That push is what a merge into
the release branch is in a two-branch tree: it runs everything, and it is what
Release Please watches. Watch its checks, fix what breaks, and report when they
are green.

## Phase D — STOP. The human merges.

The pull request to stop at is **Release Please's own**, opened against
`{{RELEASE_BRANCH}}` by the push in Phase C. Report its number and URL. **Do not
merge it.** Admin enforcement is deliberately off on the release branch
precisely so this step is a human's.

Then watch for the tag Release Please publishes.
<!-- /SCAFFOLD-IF -->

## Phase E — Close the window

Once the tag lands:

```bash
{{CLI}} docs freeze-release --tag <tag>   # archive editions, re-anchor regular/, rebuild the index
```
<!-- SCAFFOLD-IF-DIFFER {{BASE_BRANCH}} {{RELEASE_BRANCH}} -->

Then back-merge, so `{{BASE_BRANCH}}` carries the release commit and the next
release PR does not re-propose it:

```bash
git fetch origin && git switch {{BASE_BRANCH}} && git merge --ff-only origin/{{RELEASE_BRANCH}} && git push
```

If git refuses the fast-forward, `{{BASE_BRANCH}}` moved after the promote. Do not
make a merge commit locally: no check has run on it, so it lands only by admin
bypass. Open the back-merge as a pull request from `{{RELEASE_BRANCH}}`, report it,
and stop; a human merges it with a merge commit, never a squash.
<!-- /SCAFFOLD-IF -->

Report: tag, what shipped, where the frozen editions went, and anything left
open. Then offer `/report-triage` on `docs/reports/releases/<tag>/`: the editions
just frozen are what it reads.

## Phase F — Attach the builds (only if the tree declares them)

Release Please publishes a release with no assets. A tree that ships builds
declares them by creating an executable `release_assets.sh` in `scripts/`: it
builds from the checkout it runs in and prints each file to upload, one path per
line. **No such file: skip this phase and say so.** Otherwise build from the tag itself, never
from `{{BASE_BRANCH}}`:

```bash
git switch --detach <tag>
scripts/release_assets.sh > tmp/release-assets.txt   # a non-zero exit stops the phase
xargs -d '\n' gh release upload <tag> < tmp/release-assets.txt
git switch {{BASE_BRANCH}}
```

- **A failed build or smoke run stops the phase.** Never upload what did not pass.
- **Upload with plain `gh`, not `gh-agent`.** A bot token is refused release
  asset uploads (node-zero).
- **Never stop a process the build did not start**, such as an editor holding
  the project.
- **No human stop.** The merges are done and the tag exists.

Report: each asset name, and `gh release view <tag> --json assets`.

---

## Rules

1. **One phase per turn.** Each ends at a checkpoint you report; the user
   decides whether to continue.
2. **Never merge any release pull request.** Phase D says how many there are.
   If Release Please's pull request does not appear, read the release job's log
   before waiting longer: `No user facing commits found` is Phase A's hidden-only
   case, and no pull request is coming.
3. **Never hand-edit `CHANGELOG.md` or `VERSION`.** Release Please owns both.
4. **Never edit a frozen report edition.** Corrections go in an `## Errata`
   block on the current in-flight edition.
5. **A red gate stops the train.** Do not proceed "to see if CI agrees" — CI
   agreeing would only mean two runs of the same wrong thing.
