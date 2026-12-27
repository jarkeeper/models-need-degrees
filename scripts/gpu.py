"""Rent one GPU machine and delete it safely. NOT to be run without the owner's yes.

usage: gpu.py create | status | extend <hours> | delete

Only the machine whose ID was saved by create is ever deleted, and only if its name still matches.
A timer on this Mac deletes it after 12 hours unless extended, so the Mac must stay awake and online.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

NAME, SIZE, REGION, IMAGE = "mnd-gpu-1", "gpu-6000adax1-48gb", "tor1", "gpu-h100x1-base"
HOURS = 12
ROOT = Path(__file__).parents[1]
STATE = ROOT / "data/private/gpu.json"
ENV = dict(x.split("=", 1) for x in (ROOT / ".env").read_text().splitlines() if "=" in x)
KEY, DO = ENV["GPU_SSH_KEY_ID"], ["doctl", "--context", ENV["GPU_DOCTL_CONTEXT"], "compute", "droplet"]


def doctl(*args: str) -> list[dict]:
    p = subprocess.run([*DO, *args, "-o", "json"], capture_output=True, text=True, check=False)
    if p.returncode:
        raise SystemExit(p.stdout + p.stderr)
    return json.loads(p.stdout or "[]")


def saved() -> dict:
    if not STATE.exists():
        raise SystemExit("no machine is recorded")
    return json.loads(STATE.read_text())


def create() -> None:
    if STATE.exists():
        raise SystemExit("a machine is already recorded: run status")
    if any(d["name"] == NAME for d in doctl("list")):
        raise SystemExit(f"a machine named {NAME} already exists")
    d = doctl("create", NAME, "--size", SIZE, "--region", REGION, "--image", IMAGE,
              "--ssh-keys", KEY)[0]
    STATE.write_text(json.dumps({"id": d["id"], "delete_at": time.time() + HOURS * 3600}))
    with open(STATE.with_name("gpu_timer.log"), "a") as log:
        subprocess.Popen(["caffeinate", "-i", sys.executable, __file__, "timer"],
                         start_new_session=True, stdout=log, stderr=subprocess.STDOUT)
    print("created", d["id"])


def delete() -> None:
    s = saved()
    found = [d for d in doctl("list") if d["id"] == s["id"]]
    if found and found[0]["name"] != NAME:
        raise SystemExit(f"machine {s['id']} is called {found[0]['name']}, not {NAME}: not deleting")
    if found:
        subprocess.run([*DO, "delete", str(s["id"]), "--force"], check=True)
        time.sleep(20)
    left = doctl("list")
    if any(d["id"] == s["id"] for d in left):
        raise SystemExit("it is still there: check by hand")
    STATE.unlink()
    print("gone. Machines left:", [d["name"] for d in left])


def timer() -> None:
    while STATE.exists():
        if time.time() > saved()["delete_at"]:
            try:
                delete()
            except (SystemExit, subprocess.CalledProcessError) as e:
                print(time.ctime(), "delete failed, trying again:", e, flush=True)
        time.sleep(60)


def status() -> None:
    s = saved()
    print("hours until deletion", round((s["delete_at"] - time.time()) / 3600, 1))
    for d in doctl("list"):
        if d["id"] == s["id"]:
            print(d["name"], d["status"], [n["ip_address"] for n in d["networks"]["v4"]])


def extend() -> None:
    s = saved()
    s["delete_at"] = time.time() + float(sys.argv[2]) * 3600
    STATE.write_text(json.dumps(s))
    status()


if __name__ == "__main__":
    {"create": create, "status": status, "extend": extend, "delete": delete, "timer": timer}[sys.argv[1]]()
