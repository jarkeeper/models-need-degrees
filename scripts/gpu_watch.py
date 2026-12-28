"""Copy results from the GPU machine every few minutes. When its work ends, check the copies and delete it.

usage: gpu_watch.py    Runs on this Mac beside the timer in gpu.py, which deletes the machine regardless.
"""

import subprocess
import time

import gpu

from degrees import lock

FOLDER = gpu.ROOT / "data/private/gpu_ssh"
SSH = ["ssh", "-F", str(FOLDER / "config"), "gpu"]


def configure() -> None:
    address = next(n["ip_address"] for n in gpu.find(gpu.saved()["id"])["networks"]["v4"]
                   if n["type"] == "public")
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / "config").write_text(
        f"Host gpu\n  HostName {address}\n  User root\n  IdentityFile ~/.ssh/id_ed25519\n"
        "  IdentitiesOnly yes\n  ForwardAgent no\n  StrictHostKeyChecking accept-new\n"
        f"  UserKnownHostsFile {FOLDER}/known_hosts_{gpu.saved()['id']}\n  ConnectTimeout 10\n"
        "  ServerAliveInterval 20\n")


def over(command: str) -> str:
    return subprocess.run([*SSH, command], capture_output=True, text=True, check=True, timeout=120).stdout


def sync(ended: bool) -> None:
    """Final results and logs only, so nothing else on this Mac can be overwritten."""
    over("mkdir -p /root/mnd/results/runs/final")
    pairs = [("/root/logs/", "data/raw/gpu_logs/"), ("/root/mnd/results/runs/final/", "results/runs/final/")]
    if ended:
        pairs.append(("/root/mnd/results/final_complete.json", "results/final_complete.json"))
    for there, here in pairs:
        (gpu.ROOT / here).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "--exclude", "*.tmp", "-e", f"ssh -F {FOLDER}/config",
                        f"gpu:{there}", str(gpu.ROOT / here) + ("/" if here.endswith("/") else "")],
                       check=True, timeout=600)


def same() -> bool:
    """Every planned run is on the machine, and every file there is here, unchanged and whole."""
    lines = over("cd /root/mnd && find results/runs/final results/final_complete.json -type f"
                 " | xargs sha256sum").splitlines()
    there = {name: h for h, name in (x.split(maxsplit=1) for x in lines)}
    listed = lock.complete("final")
    needed = {"results/final_complete.json", *(f"results/runs/final/{x}.json" for x in listed["done"]),
              *(f"results/runs/final/{x}.failed" for x in listed["failed"])}
    return needed <= set(there) and all(lock.sha(gpu.ROOT / name) == h for name, h in there.items())


def main() -> None:
    machine = gpu.saved()["id"]
    while gpu.STATE.exists() and gpu.saved()["id"] == machine:
        try:
            configure()
            ended = "yes" in over("test -f /root/logs/done && echo yes || true")
            sync(ended)
            print(time.ctime(), "copied", over("cat /root/logs/held 2>/dev/null || true"), flush=True)
            if ended and same():
                print("work ended and every copy matches: deleting", over("cat /root/logs/done"), flush=True)
                gpu.delete(machine)
                return
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(time.ctime(), "will try again:", str(e)[:300], flush=True)
        time.sleep(180)


if __name__ == "__main__":
    main()
