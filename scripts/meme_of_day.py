#!/usr/bin/env python3
"""Post one never-before-posted meme from the Fuqmea vault to Discord.

Reads assets/images/gallery.json from the repo checkout. Posted state lives in
a JSON file (normally checked out from the meme-bot-state branch).

Environment:
  DISCORD_MEME_WEBHOOK   Discord webhook URL (required unless --dry-run)
  MEME_OF_DAY_EVENT      'schedule' (default) or 'workflow_dispatch'
  MEME_OF_DAY_FORCE      'true' to bypass the once-per-Denver-day guard
  MEME_OF_DAY_NOW        Optional ISO-8601 timestamp for tests

Exit codes:
  0  posted, dry-run, or intentional skip
  1  error (missing webhook, post failed, bad gallery/state)
  2  every gallery meme has already been posted
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

BASE = "https://fuqmea.com/"
GALLERY = os.path.join("assets", "images", "gallery.json")
ROLE_ID = "1588664628152504351"  # Daily Meme role
DENVER = ZoneInfo("America/Denver")
USER_AGENT = "FuqmeaMemeBot/1.0"


def denver_now(now_arg: str | None) -> dt.datetime:
    raw = now_arg or os.environ.get("MEME_OF_DAY_NOW")
    if not raw:
        return dt.datetime.now(DENVER)
    parsed = dt.datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=DENVER)
    return parsed.astimezone(DENVER)


def load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("%s must contain a JSON object" % path)
    return data


def save_state(path: str, state: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def meme_name(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def image_url(path: str) -> str:
    return BASE + urllib.parse.quote(path)


def build_payload(path: str, sequence: int) -> dict:
    return {
        "username": "Meme of the Day",
        "content": "<@&%s>" % ROLE_ID,
        "allowed_mentions": {"roles": [ROLE_ID]},
        "embeds": [
            {
                "title": "\U0001F602 MEME OF THE DAY #%d" % sequence,
                "description": "More in the [Meme Vault](https://fuqmea.com/memes.html)",
                "color": 0x39FF14,
                "image": {"url": image_url(path)},
                "footer": {"text": "fuqmea.com"},
            }
        ],
    }


def post_webhook(hook: str, payload: dict) -> None:
    req = urllib.request.Request(
        hook,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError("Discord webhook HTTP %s" % exc.code) from None
    except urllib.error.URLError as exc:
        raise RuntimeError("Discord webhook request failed: %s" % exc.reason) from None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the payload; do not post or write state")
    parser.add_argument("--force", action="store_true", help="Allow a post even if one already went out today")
    parser.add_argument("--manual", action="store_true", help="Treat this run as workflow_dispatch (skip the noon-hour check)")
    parser.add_argument("--state", default="posted_memes.json", help="Path to posted-state JSON")
    parser.add_argument("--gallery", default=GALLERY, help="Path to gallery.json")
    parser.add_argument("--now", default=None, help="Override current time (ISO-8601) for tests")
    return parser.parse_args(argv)


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    dry = args.dry_run
    force = args.force or truthy(os.environ.get("MEME_OF_DAY_FORCE"))
    event = (os.environ.get("MEME_OF_DAY_EVENT") or "").strip() or (
        "workflow_dispatch" if args.manual else "schedule"
    )
    manual = args.manual or event == "workflow_dispatch"

    try:
        now = denver_now(args.now)
    except ValueError as exc:
        print("ERROR invalid --now / MEME_OF_DAY_NOW:", exc)
        return 1

    denver_date = now.date().isoformat()
    print(
        "NOW Denver %s (hour=%d) event=%s force=%s dry_run=%s"
        % (now.isoformat(timespec="seconds"), now.hour, event, force, dry)
    )

    if not manual and now.hour != 12:
        print("SKIP not the 12 o'clock hour in America/Denver")
        return 0

    try:
        gallery = load_json(args.gallery)
        images = gallery.get("images")
        if not isinstance(images, list) or not images:
            print("ERROR gallery.json is missing a non-empty 'images' list")
            return 1
        images = [p for p in images if isinstance(p, str) and p]
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("ERROR could not read gallery:", exc)
        return 1

    try:
        state = load_json(args.state) if os.path.exists(args.state) else {"posted": []}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("ERROR could not read state:", exc)
        return 1

    posted_list = state.get("posted")
    if not isinstance(posted_list, list):
        print("ERROR state 'posted' must be a list")
        return 1
    posted_paths = [p for p in posted_list if isinstance(p, str)]
    posted = set(posted_paths)

    last_date = state.get("last_posted_denver_date")
    if not force and last_date == denver_date:
        print("SKIP already posted on Denver date %s" % denver_date)
        return 0

    pool = [p for p in images if p not in posted]
    if not pool:
        print(
            "EXHAUSTED every meme in gallery.json has already been posted "
            "(total=%d). Add new memes or reset posted state; nothing was sent."
            % len(images)
        )
        return 2

    pick = random.SystemRandom().choice(pool)
    if pick in posted:
        print("ERROR picked a meme that is already in posted state")
        return 1

    # Sequence is the posted-list length after this meme is recorded, so the
    # seeded 2027-01-01 post is #1 and the next Actions post is #2.
    sequence = len(posted_paths) + 1
    payload = build_payload(pick, sequence)
    name = meme_name(pick)
    remaining_after = len(pool) - 1

    if dry:
        print("DRY-RUN would post: #%d %s" % (sequence, name))
        print("DRY-RUN image:", image_url(pick))
        print("DRY-RUN remaining after:", remaining_after)
        print("DRY-RUN payload:")
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    hook = (os.environ.get("DISCORD_MEME_WEBHOOK") or "").strip()
    if not hook:
        print("ERROR missing DISCORD_MEME_WEBHOOK secret")
        return 1

    try:
        post_webhook(hook, payload)
    except RuntimeError as exc:
        print("ERROR post failed:", exc)
        return 1

    state.setdefault("posted", []).append(pick)
    state["last_posted_denver_date"] = denver_date
    state.setdefault("log", []).append(
        {
            "at": now.isoformat(timespec="seconds"),
            "denver_date": denver_date,
            "meme": pick,
        }
    )
    try:
        save_state(args.state, state)
    except OSError as exc:
        print("ERROR posted to Discord but could not write state:", exc)
        return 1

    print("POSTED #%d %s | REMAINING %d" % (sequence, name, remaining_after))
    return 0


if __name__ == "__main__":
    sys.exit(main())
