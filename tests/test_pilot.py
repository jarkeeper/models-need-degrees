"""The pilot runs unattended, so the step that picks settings is tested with made-up scores."""

import importlib.util
import json
import tomllib

from degrees.data import ROOT

spec = importlib.util.spec_from_file_location("pick", ROOT / "scripts/pick_settings.py")
pick = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pick)


def test_equal_tries_and_the_best_is_carried_on(tmp_path):
    cfg = tomllib.loads((ROOT / "configs/pilot_tune.toml").read_text())
    names = [v["name"] for v in cfg["versions"]]
    kinds = [n.rsplit("_", 1)[0] for n in names]
    assert len(set(names)) == 18 and {kinds.count(k) for k in kinds} == {3}
    for i, n in enumerate(names):
        for s in cfg["seeds"]:
            x = 0.9 if i % 3 == 2 else 0.8
            (tmp_path / f"{n}-250-{s}.json").write_text(json.dumps({"scores": {"macro_f1": x, "both_ways": x}}))
    best = pick.choose(cfg, tmp_path)
    assert best["job_only"]["epochs"] == 40 and len(best) == 6
    assert all(v["lr_first"] == 1e-4 for k, v in best.items() if k != "job_only")
    (tmp_path / "job_only_e40-250-1.json").unlink()  # a try that failed on one seed is out
    assert pick.choose(cfg, tmp_path)["job_only"]["epochs"] == 10
    pick.write(tmp_path / "x.toml", "n.", [2], list(best.values()), cfg)
    again = tomllib.loads((tmp_path / "x.toml").read_text())
    assert again["versions"] == list(best.values()) and again["labels"] == [50, 250]
