#!/usr/bin/env python3
"""Keeps claims in order: labels them, points out double ones, reminds after 14 quiet days and frees the object 7 days
later. Runs in a workflow. With --dry-run it only says what it would do.
打理认领：加标签，指出重复的，14 天没有动静就提醒，再过 7 天放回待认领。在工作流里运行；加 --dry-run 只说会做什么。"""

import argparse
import datetime
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import CLAIM, HOME, REMAKE, REPOSITORY, SKIPPED, categories, gh, stop

BOT = "github-actions[bot]"
QUIET, GRACE = datetime.timedelta(days=14), datetime.timedelta(days=7)
REMINDER, UNKNOWN = "<!-- claim: reminder -->", "<!-- claim: unknown -->"
TEXTS = {
    "remind": REMINDER + "\nAre you still working on this? Two weeks have passed without a word. Answer here if you are; otherwise the object is free again in 7 days.\n\n还在做吗？已经两周没有动静。还在做就在这里回一句，不然 7 天后放回待认领。",
    "free": "The object is free again, and anybody can claim it, you too.\n\n这件已放回待认领，谁都可以认领，你也可以。",
    "done": "This object is finished already. Choose another one with `python tools/todo.py`.\n\n这件已经做好了。用 `python tools/todo.py` 挑别的。",
    "double": "Somebody claimed this earlier, in #{}. Please choose another one, or ask there whether you can take over.\n\n更早有人认领了，见 #{}。请换一件，或者去那里问能不能接手。",
    "unknown": UNKNOWN + "\nThe title has to be `claim: ` and the name of a mesh in lists/props.csv that is still to be made, for example `claim: bucket_b`. Please correct it with Edit.\n\n标题要写成 `claim: ` 加网格名，名字在 lists/props.csv 里，而且是要做的，例如 `claim: bucket_b`。请点 Edit 改一下。",
}


def when(text): return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
def mesh_of(issue): return CLAIM.fullmatch(issue["title"].strip())[1].lower()


def claimed_at(issue, events):
    """Since when an issue claims its mesh. An old issue that gets a new title or is opened again counts from that moment,
    so nobody can push in before a claim that is already there."""
    mesh, since = mesh_of(issue), when(issue["created_at"])
    for event in events:
        if event["event"] == "reopened": since = max(since, when(event["created_at"]))
        if event["event"] == "renamed":
            before = CLAIM.fullmatch(event["rename"]["from"].strip())
            if not before or before[1].lower() != mesh: since = max(since, when(event["created_at"]))
    return since


def decide(issue, since, comments, now, first, finished, reviewed, wanted):
    """What to do with one claim: the name of a text, or None. `since` is when it began, and `first` maps a mesh to the
    number of the claim that came first."""
    mesh = mesh_of(issue)
    ours = [comment for comment in comments if comment["user"]["login"] == BOT]
    if mesh not in wanted: return None if any(UNKNOWN in comment["body"] for comment in ours) else "unknown"
    if mesh in finished: return "done"
    if first[mesh] != issue["number"]: return "double"
    if mesh in reviewed: return None
    heard = max([since] + [when(comment["created_at"]) for comment in comments if comment["user"]["login"] != BOT])
    reminders = [when(comment["created_at"]) for comment in ours if REMINDER in comment["body"] and when(comment["created_at"]) > heard]
    if reminders: return "free" if now - reminders[-1] >= GRACE else None
    return "remind" if now - heard >= QUIET else None


def pages(path):
    out = []
    for page in range(1, 51):
        text = gh("api", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if text is None: stop("GitHub did not answer.", "GitHub 没有回答。")
        things = json.loads(text)
        out += things
        if len(things) < 100: break
    return out


def main(repository, dry):
    things = pages(f"repos/{repository}/issues?state=open&sort=created&direction=asc")
    claims = [thing for thing in things if "pull_request" not in thing and CLAIM.fullmatch(thing["title"].strip())]
    reviewed = {found[1] for thing in things if "pull_request" in thing and (found := REMAKE.fullmatch(thing["title"].strip()))}
    finished = {path.stem for path in (HOME / "props").glob("*/*.glb")}
    wanted = {name for name, kind in categories("prop").items() if kind not in SKIPPED}
    since = {claim["number"]: claimed_at(claim, pages(f"repos/{repository}/issues/{claim['number']}/events")) for claim in claims}
    first = {}
    for claim in sorted(claims, key=lambda claim: (since[claim["number"]], claim["number"])): first.setdefault(mesh_of(claim), claim["number"])
    now = datetime.datetime.now(datetime.timezone.utc)
    for claim in claims:
        number = str(claim["number"])
        if not any(label["name"] == "claim" for label in claim["labels"]):
            print(f"#{number}: label")
            if not dry: gh("issue", "edit", number, "--repo", repository, "--add-label", "claim")
        what = decide(claim, since[claim["number"]], pages(f"repos/{repository}/issues/{number}/comments") if claim["comments"] else [], now, first, finished, reviewed, wanted)
        if not what: continue
        print(f"#{number}: {what}")
        if dry: continue
        text = TEXTS[what].format(*[first[mesh_of(claim)]] * 2)
        if what in ("remind", "unknown"): done = gh("issue", "comment", number, "--repo", repository, "--body", text)
        else: done = gh("issue", "close", number, "--repo", repository, "--reason", "not planned", "--comment", text)
        if done is None: stop(f"Could not answer #{number}.", f"#{number} 没能回复。")


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--dry-run", action="store_true")
    main(os.environ.get("GITHUB_REPOSITORY", REPOSITORY), options.parse_args().dry_run)
