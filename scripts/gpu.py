"""Rent one GPU machine and delete it safely. NOT to be run without the owner's yes.

usage: gpu.py create | status | extend <hours to add> | delete

Only the machine whose ID was saved by create is ever deleted, and only if its name still matches.
A timer on this Mac deletes it after HOURS unless extended, so the Mac must stay awake and online.
"""

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

NAME, SIZE, REGION, IMAGE = "mnd-gpu-1", "gpu-6000adax1-48gb", "tor1", "gpu-h100x1-base"
HOURS = 8.9  # at most $14.13 at $1.57, even if billed by the whole hour, for the extra check. The final runs had 25.
ROOT = Path(__file__).parents[1]
STATE = ROOT / "data/private/gpu.json"
ENV = dict(x.split("=", 1) for x in (ROOT / ".env").read_text().splitlines() if "=" in x)
KEY, DO = ENV["GPU_SSH_KEY_ID"], ["doctl", "--context", ENV["GPU_DOCTL_CONTEXT"], "compute", "droplet"]


def doctl(*args: str) -> list[dict]:
    p = subprocess.run([*DO, *args, "-o", "json"], capture_output=True, text=True, check=False)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    return json.loads(p.stdout or "[]")


def saved() -> dict:
    if not STATE.exists():
        raise SystemExit("no machine is recorded")
    return json.loads(STATE.read_text())


def save(state: dict) -> None:
    """Replaced in one move, so the timer never reads half a file."""
    part = STATE.with_suffix(".part")
    part.write_text(json.dumps(state))
    os.replace(part, STATE)


def find(machine: int) -> dict | None:
    """The machine, or None only when the provider says plainly that this ID does not exist."""
    try:
        return doctl("get", str(machine))[0]
    except RuntimeError as e:
        if "404" in str(e) or "not found" in str(e).lower():
            return None
        raise


def create() -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    if STATE.exists():
        raise SystemExit("a machine is already recorded: run status")
    if any(d["name"] == NAME for d in doctl("list")):
        raise SystemExit(f"a machine named {NAME} already exists")
    save({"id": None, "delete_at": 0})  # proves the record can be written before anything is rented
    try:
        d = doctl("create", NAME, "--size", SIZE, "--region", REGION, "--image", IMAGE,
                  "--ssh-keys", KEY)[0]
    except Exception as e:
        if ": 422 " in str(e):  # refused outright, so nothing exists
            STATE.unlink()
            raise SystemExit(f"refused, nothing was rented: {e}") from None
        print(f"creation failed or is unclear: look for {NAME} before trying again")
        raise
    print("created", d["id"], flush=True)
    save({"id": d["id"], "delete_at": time.time() + HOURS * 3600})
    with open(STATE.with_name("gpu_timer.log"), "a") as log:
        subprocess.Popen(["caffeinate", "-i", sys.executable, __file__, "timer", str(d["id"])],
                         start_new_session=True, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(30):  # a rental can be accepted and then undone by the provider when it is sold out
        time.sleep(10)
        now = find(d["id"])
        if now is None:
            STATE.unlink()
            raise SystemExit("the provider undid it, nothing is rented: not available in this region")
        if now["status"] == "active":
            print("running", flush=True)
            return
    print("it exists but has not started after five minutes: run status")


def delete(machine: int | None = None) -> None:
    """Delete the recorded machine. The timer passes the one ID it was started for."""
    s = saved()
    if machine is not None and s["id"] != machine:
        raise SystemExit(f"the record is for {s['id']}, not {machine}: not deleting")
    if s["id"] is None:
        raise SystemExit(f"no ID was recorded: look for {NAME} by hand")
    d = find(s["id"])
    if d and d["name"] != NAME:
        raise SystemExit(f"machine {s['id']} is called {d['name']}, not {NAME}: not deleting")
    if d:
        subprocess.run([*DO, "delete", str(s["id"]), "--force"], check=True)
        for _ in range(12):
            time.sleep(10)
            if find(s["id"]) is None:
                break
        else:
            raise RuntimeError("it is still there")
    if saved()["id"] == s["id"]:
        STATE.unlink()
    print("gone. Machines left:", [x["name"] for x in doctl("list")])


def timer(machine: int) -> None:
    """Runs until its own machine is gone. Any error is logged and tried again a minute later."""
    while True:
        try:
            if not STATE.exists() or saved()["id"] != machine:
                return
            if time.time() > saved()["delete_at"]:
                delete(machine)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(time.ctime(), "will try again:", e, flush=True)
        time.sleep(60)


def status() -> None:
    s = saved()
    print("hours until deletion", round((s["delete_at"] - time.time()) / 3600, 1))
    d = find(s["id"])
    print("gone" if d is None else (d["name"], d["status"],
                                   [n["ip_address"] for n in d["networks"]["v4"]]))


def extend(hours: float) -> None:
    if not (math.isfinite(hours) and 0 < hours <= 24):
        raise SystemExit("give between 0 and 24 hours to add")
    s = saved()
    save({**s, "delete_at": s["delete_at"] + hours * 3600})
    status()


if __name__ == "__main__":
    do, rest = sys.argv[1], sys.argv[2:]
    if do == "timer":
        timer(int(rest[0]))
    elif do == "extend":
        extend(float(rest[0]))
    else:
        {"create": create, "status": status, "delete": delete}[do]()
