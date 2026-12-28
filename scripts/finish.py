"""Has every planned run either finished or failed twice? usage: finish.py <config name>

Only then is results/<name>_complete.json written. The analysis and the watcher both wait for it.
"""

import json
import sys
import tomllib

from degrees.data import ROOT


def main(name: str) -> None:
    cfg, folder = tomllib.loads((ROOT / f"configs/{name}.toml").read_text()), ROOT / "results/runs" / name
    done, failed, waiting = [], [], []
    for s in cfg["seeds"]:
        for v in cfg["versions"]:
            for n in cfg["labels"]:
                run = f"{v['name']}-{n}-{s}"
                bad = folder / f"{run}.failed"
                if (folder / f"{run}.json").exists():
                    done.append(run)
                elif bad.exists() and json.loads(bad.read_text())["tries"] >= 2:
                    failed.append(run)
                else:
                    waiting.append(run)
    print(len(done), "done,", len(failed), "failed twice,", len(waiting), "still to do", flush=True)
    if waiting:
        raise SystemExit(1)
    (ROOT / f"results/{name}_complete.json").write_text(json.dumps({"done": done, "failed": failed}))


if __name__ == "__main__":
    main(sys.argv[1])
