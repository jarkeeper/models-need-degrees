"""Copy the extra runs and the first-stage weights to this Mac. When every copy matches, delete the machine.

usage: extra_watch.py    Runs on this Mac beside the timer in gpu.py, which deletes the machine regardless.
"""

import json
import subprocess
import time

import extra
import gpu
import gpu_watch

from degrees import lock

PLACES = {"/root/logs/": "data/raw/gpu_logs_extra/", "/root/mnd/results/runs/extra/": "results/runs/extra/",
          "/root/mnd/runs/extra/": "runs/extra/"}


def sync(ended: bool) -> None:
    gpu_watch.over("mkdir -p /root/mnd/results/runs/extra /root/mnd/runs/extra")
    pairs = dict(PLACES)
    if ended:
        pairs["/root/mnd/results/extra_complete.json"] = "results/extra_complete.json"
    for there, here in pairs.items():
        (gpu.ROOT / here).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "--exclude", "*.tmp", "--exclude", "*.part", "--exclude", "active.json",
                        "-e", f"ssh -F {gpu_watch.FOLDER}/config", f"gpu:{there}",
                        str(gpu.ROOT / here) + ("/" if here.endswith("/") else "")], check=True, timeout=1800)


def same() -> bool:
    """Every planned run and every repeat's first stage is here, unchanged and whole."""
    lines = gpu_watch.over("cd /root/mnd && find results/runs/extra results/extra_complete.json -type f"
                           " ! -name '*.tmp' | xargs sha256sum").splitlines()
    there = {name: h for h, name in (x.split(maxsplit=1) for x in lines)}
    listed = json.loads((gpu.ROOT / "results/extra_complete.json").read_text())
    checked = {k: v for k, v in listed.items() if k != "weights"}
    started = {f"{extra.FIRST}-{x.rsplit('-', 1)[1]}.pt" for x in listed["done"] if x.startswith(extra.FIRST)}
    return (checked == extra.verify("extra") and started <= set(listed["weights"])
            and all(lock.sha(gpu.ROOT / name) == h for name, h in there.items())
            and all(lock.sha(gpu.ROOT / "runs/extra" / name) == h for name, h in listed["weights"].items()))


def main() -> None:
    machine = gpu.saved()["id"]
    while gpu.STATE.exists() and gpu.saved()["id"] == machine:
        try:
            gpu_watch.configure()
            ended = "yes" in gpu_watch.over("test -f /root/logs/done && echo yes || true")
            sync(ended)
            print(time.ctime(), "copied", gpu_watch.over("cat /root/logs/held 2>/dev/null || true"), flush=True)
            if ended and same():
                print("work ended and every copy matches: deleting", gpu_watch.over("cat /root/logs/done"), flush=True)
                gpu.delete(machine)
                return
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(time.ctime(), "will try again:", str(e)[:300], flush=True)
        time.sleep(120)


if __name__ == "__main__":
    main()
