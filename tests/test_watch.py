"""The machine may be deleted only when every planned run is on it, and here, unchanged."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import gpu_watch

from degrees import lock


@pytest.fixture
def copied(tmp_path, monkeypatch):
    names = ["results/final_complete.json", "results/runs/final/a.json", "results/runs/final/b.failed"]
    (tmp_path / "results/runs/final").mkdir(parents=True)
    for n in names:
        (tmp_path / n).write_text(n)
    monkeypatch.setattr(gpu_watch.gpu, "ROOT", tmp_path)
    monkeypatch.setattr(lock, "complete", lambda _: {"done": ["a"], "failed": ["b"]})
    there = {n: lock.sha(tmp_path / n) for n in names}
    monkeypatch.setattr(gpu_watch, "over", lambda _: "\n".join(f"{h}  {n}" for n, h in there.items()))
    return there


def test_all_there_and_the_same(copied):
    assert gpu_watch.same()


@pytest.mark.parametrize("name", ["results/final_complete.json", "results/runs/final/a.json",
                                  "results/runs/final/b.failed"])
def test_missing_or_different_on_the_machine(copied, name):
    was = copied.pop(name)
    assert not gpu_watch.same()
    copied[name] = was[::-1]
    assert not gpu_watch.same()
