#!/usr/bin/env python3
"""Inspect and optionally advance the owner's upstream candidate branch."""

import argparse
import base64
import os
from pathlib import Path
import subprocess
import tempfile


ORIGIN = "https://github.com/chngz1/ikincibeyin.git"
UPSTREAM = "https://github.com/avenoxai/avenoxbeyin.git"
MAIN = "refs/heads/main"
SYNC = "refs/heads/upstream-sync"
CONTROL_PATHS = (".github/workflows", ".github/upstream-sync.py")


class Blocked(Exception):
    pass


def git(repo, *args, env=None, allowed=(0,)):
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", f"core.hooksPath={os.devnull}",
         "-c", "http.followRedirects=false", *args],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode not in allowed:
        raise Blocked(f"git {args[0]} failed (exit {result.returncode})")
    return result


def remote_refs(repo, remote, *refs):
    output = git(repo, "ls-remote", "--refs", remote, *refs).stdout.decode("ascii")
    return {ref: sha for sha, ref in (line.split("\t") for line in output.splitlines())}


def push_env(origin):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    for key in ("GIT_TRACE", "GIT_TRACE_CURL", "GIT_CURL_VERBOSE", "GIT_TRACE_PACKET",
                "GIT_TRACE2", "GIT_TRACE2_EVENT", "GIT_TRACE2_PERF"):
        env.pop(key, None)
    token = env.pop("SYNC_TOKEN", None)
    if env.get("GITHUB_ACTIONS") == "true":
        if origin != ORIGIN or not token:
            raise Blocked("candidate publication requires the fork workflow's token")
        credential = base64.b64encode(f"x-access-token:{token}".encode()).decode("ascii")
        env["GIT_CONFIG_COUNT"] = "1"
        env["GIT_CONFIG_KEY_0"] = f"http.{origin}.extraHeader"
        env["GIT_CONFIG_VALUE_0"] = f"Authorization: Basic {credential}"
    return env


def summarize(status, detail=""):
    line = f"{status}: {detail}" if detail else status
    print(line, flush=True)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as summary:
            summary.write(f"{line}\n\n")


def synchronize(repo, origin, upstream, *, publish):
    git(repo, "init", "--quiet", "--bare")
    git(repo, "fetch", "--no-tags", origin, f"{MAIN}:refs/sync/main",
        f"{SYNC}:refs/sync/previous")
    git(repo, "fetch", "--no-tags", upstream, f"{MAIN}:refs/sync/candidate")
    main, previous, candidate = git(
        repo, "rev-parse", "refs/sync/main", "refs/sync/previous", "refs/sync/candidate",
    ).stdout.decode("ascii").splitlines()
    summarize("Refs", f"main={main}, previous={previous}, upstream={candidate}")
    if previous == candidate:
        summarize("No-op", "upstream-sync already matches upstream main")
        return

    if git(repo, "merge-base", "--is-ancestor", previous, candidate, allowed=(0, 1)).returncode:
        raise Blocked("upstream was rewritten or the candidate branch diverged")
    changes = git(repo, "log", "--full-history", "-m", "--format=", "--name-only",
                  "--no-renames", f"{previous}..{candidate}", "--", *CONTROL_PATHS)
    if changes.stdout.strip():
        raise Blocked("incoming workflow or sync-controller history requires owner review")
    if git(repo, "merge-tree", "--write-tree", main, candidate, allowed=(0, 1)).returncode:
        raise Blocked("candidate conflicts with owner main")
    if not publish:
        summarize("Dry run", "candidate can advance and merges cleanly into owner main")
        return

    if (remote_refs(repo, origin, MAIN, SYNC) != {MAIN: main, SYNC: previous}
            or remote_refs(repo, upstream, MAIN) != {MAIN: candidate}):
        raise Blocked("a remote ref changed during inspection; retry with the new refs")
    git(repo, "push", origin, f"{candidate}:{SYNC}", env=push_env(origin))
    if remote_refs(repo, origin, SYNC) != {SYNC: candidate}:
        raise Blocked("candidate publication could not be confirmed")
    summarize("Published", f"upstream-sync={candidate}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="advance upstream-sync")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="upstream-sync-") as scratch:
        try:
            synchronize(Path(scratch), ORIGIN, UPSTREAM, publish=args.publish)
        except Blocked as error:
            summarize("Blocked", str(error))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
