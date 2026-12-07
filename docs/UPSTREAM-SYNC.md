# Upstream synchronization

`origin` is `https://github.com/chngz1/ikincibeyin.git`. `upstream` is
`https://github.com/avenoxai/avenoxbeyin.git`. The automation updates only
`origin/upstream-sync`. Included commits retain their upstream SHAs.

In Actions, select **Upstream sync** and run it from `main`. Keep **dry_run**
selected to inspect the current candidate. Clear it to publish a clean
fast-forward to `upstream-sync`. The job summary records the three inspected
SHAs and reports a dry run, publication, no-op, or blocked attempt.

The scheduled job checks and advances the candidate daily at 02:17 UTC
(06:17 in Baku). Use manual dispatch if GitHub delays or disables the schedule.

Before promotion, compare `main...upstream-sync` and review the source diff,
especially installers, updater code, and hooks. Open an owner-reviewed PR and
use **Create a merge commit** so upstream commits remain in `main` ancestry.
Keep inherited upstream CI and release workflows isolated. Source updates are
independent of the stable runtime package and release process.

## Local recovery

Run from a trusted copy of the fork's reviewed `main` using authenticated Git.
Replace the existing `upstream` URL with `git remote set-url` if it is already set.

```powershell
git fetch --no-tags origin main
git switch main
git merge --ff-only origin/main
git remote -v
python .github/upstream-sync.py
python .github/upstream-sync.py --publish
```

To add the upstream remote to a fresh clone, run
`git remote add upstream https://github.com/avenoxai/avenoxbeyin.git`.
The controller uses the two fixed URLs above and resolves each attempt in a
temporary bare Git repository. A blocked attempt leaves both GitHub branches
as they were. For changed remote refs, repeat the inspection. For ancestry,
workflow history, or merge conflicts, review the incoming commits before any
retry. Workflow-file changes require a separate owner decision on fork workflow
isolation. Preserve the existing candidate and use a reviewed reconciliation
branch if the source history has been rewritten.

The workflow uses standard Ubuntu in the public fork and uses no cache,
uploaded artifact, or third-party action. Leave the private vault outside the
workflow's access scope.
