"""Copy results from the GPU machine every few minutes. When its work ends, check the copies and delete it.

usage: gpu_watch.py    Runs on this Mac beside the timer in gpu.py, which deletes the machine regardless.
"""

import hashlib
import json
import subprocess
import time

import gpu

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


def sync() -> None:
    for there, here in (("/root/mnd/results/", "results/"), ("/root/mnd/configs/", "configs/"),
                        ("/root/logs/", "data/raw/gpu_logs/")):
        (gpu.ROOT / here).mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "-e", f"ssh -F {FOLDER}/config", f"gpu:{there}",
                        str(gpu.ROOT / here)], check=True, timeout=600)


def same() -> bool:
    """Every file on the machine is here, unchanged, and the list of finished runs is among them."""
    lines = over("cd /root/mnd && find results configs -type f | xargs sha256sum").splitlines()
    pairs = [x.split(maxsplit=1) for x in lines]
    names = {name for _, name in pairs}
    if "results/final_complete.json" not in names:
        return False
    listed = json.loads((gpu.ROOT / "results/final_complete.json").read_text())
    if not {f"results/runs/final/{x}.json" for x in listed["done"]} <= names:
        return False
    return all(
        hashlib.sha256((gpu.ROOT / name).read_bytes()).hexdigest() == h for h, name in pairs)


def main() -> None:
    machine = gpu.saved()["id"]
    while gpu.STATE.exists() and gpu.saved()["id"] == machine:
        try:
            configure()
            ended = "yes" in over("test -f /root/logs/done && echo yes || true")
            sync()
            print(time.ctime(), "copied", flush=True)
            if ended and same():
                print("work ended and every copy matches: deleting", over("cat /root/logs/done"), flush=True)
                gpu.delete(machine)
                return
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(time.ctime(), "will try again:", str(e)[:300], flush=True)
        time.sleep(180)


if __name__ == "__main__":
    main()
