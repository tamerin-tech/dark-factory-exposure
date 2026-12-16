"""Create a run's room with exactly the seats and post the one human message, in one request.

Band's Human API creates the room, its participants and the first message together; if any part
fails, nothing is created, so a run can never start half-made. Run it on the operator's own
machine: the Band user key is read from the environment and never written anywhere.

Usage:
  python dispatch.py <room title> <dispatch file>           # dry run: checks only
  python dispatch.py <room title> <dispatch file> --send    # creates the room and posts

Environment:
  BAND_USER_API_KEY  a Band user key with Full access (needed only with --send)
  BAND_CMD           how to run the band CLI where the seats live; default "band", or for a remote
                     machine e.g. "ssh seatuser@host band"
  SEATS              seat handles, the coordinator first (default: lead builder specialist examiner)

The dispatch file is the filled dispatch.md; it must start with "@<Coordinator> ". The text sent,
its SHA-256 and the room id are written next to the dispatch file. Stdlib only.
"""
import hashlib
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.request

API = os.environ.get("BAND_API", "https://app.band.ai/api/v1")
SEATS = tuple(os.environ.get("SEATS", "lead builder specialist examiner").split())
LIMIT = 4800  # the room composer takes 5,000 characters; stay below it


def seat_ids():
    command = shlex.split(os.environ.get("BAND_CMD", "band")) + ["reconcile"]
    out = subprocess.run(command, capture_output=True, text=True, timeout=60).stdout
    ids = {}
    for line in out.splitlines():
        m = re.match(r"^(\S+)/(\S+) \[[^\]]+\] (\S+) agent=([0-9a-f-]{36}) remote=present", line)
        if m:
            ids[m.group(2)] = {"owner": m.group(1), "name": m.group(3), "id": m.group(4)}
    if sorted(ids) != sorted(SEATS):
        sys.exit(f"the seats on that machine are not exactly {SEATS}: found {sorted(ids)}")
    return ids


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    title, path = args
    content = pathlib.Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    seats = seat_ids()
    lead = seats[SEATS[0]]
    problems = []
    if not content.startswith(f"@{lead['name']} "):
        problems.append(f'the dispatch must start with "@{lead["name"]} "')
    if "{{" in content:
        problems.append("unfilled {{...}} placeholders")
    if len(content) > LIMIT:
        problems.append(f"{len(content)} characters, over {LIMIT}")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    print(f"room title: {title}")
    print(f"participants: {', '.join(seats[s]['name'] for s in SEATS)} (and you as owner)")
    print(f"dispatch: {len(content)} characters, sha256 {digest}")
    if problems:
        sys.exit("NOT SENT: " + "; ".join(problems))
    if "--send" not in sys.argv:
        print("dry run: nothing sent. Add --send to create the room and post the dispatch.")
        return
    key = os.environ.get("BAND_USER_API_KEY") or sys.exit("set BAND_USER_API_KEY in the environment")
    body = {"chat": {
        "title": title,
        "participants": [{"participant_id": seats[s]["id"]} for s in SEATS],
        "message": {"content": content,
                    "mentions": [{"id": lead["id"], "handle": f"{lead['owner']}/{SEATS[0]}",
                                  "name": lead["name"]}]},
    }}
    request = urllib.request.Request(
        f"{API}/me/chats", data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"X-API-Key": key, "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        sys.exit(f"NOT SENT: HTTP {exc.code}: {re.sub(r'band_[au]_[A-Za-z0-9_-]+', '<key>', detail)}")
    chat = data.get("data", data)
    room_id = chat.get("id") or chat.get("chat", {}).get("id")
    out = pathlib.Path(path).resolve().parent
    (out / "dispatch-sent.txt").write_bytes(content.encode("utf-8"))  # the exact bytes sent
    (out / "dispatch-sent.json").write_text(json.dumps(
        {"room_id": room_id, "title": title, "sha256": digest, "characters": len(content)},
        indent=2) + "\n")
    print(f"SENT. room id {room_id}. Do not post in this room again.")


if __name__ == "__main__":
    main()
