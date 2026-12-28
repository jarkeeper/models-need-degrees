"""Step 6b: choose each version's settings from the tuning runs, by a rule fixed before they ran.

usage: pick_settings.py    Writes configs/pilot_small.toml and configs/pilot_large.toml.

The rule: the try with the highest average of macro F1 and "right both ways round" at 250 labels, over
the tuning seeds. On a tie, the earlier try in the config wins.
"""

import json
import tomllib

from degrees.data import ROOT


def score(name: str, seeds: list[int], folder) -> float:
    got = [json.loads((folder / f"{name}-250-{s}.json").read_text())["scores"] for s in seeds]
    return sum(g["macro_f1"] + g["both_ways"] for g in got) / (2 * len(got))


def choose(cfg: dict, folder) -> dict[str, dict]:
    best = {}
    for v in cfg["versions"]:
        kind = v["name"].rsplit("_", 1)[0]
        s = score(v["name"], cfg["seeds"], folder)
        if kind not in best or s > best[kind][0]:
            best[kind] = (s, v)
    return {k: {**v, "name": k} for k, (_, v) in best.items()}


def write(path, note: str, seeds: list[int], versions: list[dict], cfg: dict) -> None:
    rows = "".join("  { " + ", ".join(f"{k} = {json.dumps(x)}" for k, x in v.items()) + " },\n"
                   for v in versions)
    path.write_text(f"# {note} Made by scripts/pick_settings.py. Validation only.\n"
                    f'test_pool = "validation"\nseeds = {seeds}\nlabels = {cfg["labels"]}\n'
                    f'batch = {cfg["batch"]}\nlabel_batch = {cfg["label_batch"]}\nversions = [\n{rows}]\n')


def main() -> None:
    cfg = tomllib.loads((ROOT / "configs/pilot_tune.toml").read_text())
    best = choose(cfg, ROOT / "results/runs/pilot_tune")
    write(ROOT / "configs/pilot_small.toml", "Step 6c: the chosen settings on a third seed.", [2],
          list(best.values()), cfg)
    large = [{**v, "findings": 30000} for v in best.values() if v["first"] != "none"]
    write(ROOT / "configs/pilot_large.toml", "Step 6d: the chosen settings with 30,000 findings.",
          [0, 1, 2], large, cfg)
    for k, v in best.items():
        print(k, {x: v[x] for x in ("lr_first", "epochs") if x in v}, flush=True)


if __name__ == "__main__":
    main()
