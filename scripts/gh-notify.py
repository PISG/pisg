#!/usr/bin/env python3
"""Print one line per new commit / release of a GitHub repo since the last run (the patch notes).

Called by pisg-github.tcl on the eggdrop every few minutes; the Tcl script says each line in #pisg.
Nothing is printed on the very first run (it only remembers where the repo is), so a fresh install
does not flood the channel.

    gh-notify.py [--repo PISG/pisg] [--branch master] [--label PISG] [--state FILE]

State is one small JSON file: the newest commit and release already announced.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

API = "https://api.github.com/repos/%s/%s"
MAX_LINES = 5                                           # per run; the rest is summarised in one line


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pisg-irc-notifier", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def clean(text, limit=200):
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text.splitlines()[0] if text else "")
    return text[:limit].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="PISG/pisg")
    ap.add_argument("--branch", default="master")
    ap.add_argument("--label", default="")
    ap.add_argument("--state", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "gh-notify.json"))
    a = ap.parse_args()
    name = a.label or a.repo.split("/")[1]

    try:
        with open(a.state) as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}

    lines = []
    commits = get(API % (a.repo, "commits?sha=%s&per_page=15" % a.branch))
    if commits:
        old = state.get("commit")
        if old:
            new = []
            for c in commits:                           # newest first
                if c["sha"] == old:
                    break
                new.append(c)
            else:
                new = new[:MAX_LINES]                   # old sha is out of the window: take the latest few
            for c in reversed(new[:MAX_LINES]):
                who = (c.get("author") or {}).get("login") or c["commit"]["author"]["name"]
                lines.append("[%s] %s: %s %s" % (name, who, clean(c["commit"]["message"]),
                                                  "https://github.com/%s/commit/%s" % (a.repo, c["sha"][:7])))
            if len(new) > MAX_LINES:
                lines.append("[%s] ...and %d more commits: https://github.com/%s/commits/%s" % (name, len(new) - MAX_LINES, a.repo, a.branch))
        state["commit"] = commits[0]["sha"]

    rel = get(API % (a.repo, "releases?per_page=1"))
    if rel:
        if state.get("release") and state["release"] != rel[0]["id"]:
            lines.append("[%s] New release %s: %s" % (name, clean(rel[0]["tag_name"], 60), rel[0]["html_url"]))
        state["release"] = rel[0]["id"]

    tmp = a.state + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)

    os.replace(tmp, a.state)
    print("\n".join(lines))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:                            # rate limit, network: stay quiet, try again next time
        print("gh-notify: %s" % exc, file=sys.stderr)
        sys.exit(1)
