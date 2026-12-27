"""The GPU script against a pretend provider: nothing real is called."""

import importlib.util
import json
from pathlib import Path

import pytest

FILE = Path(__file__).parents[1] / "scripts/gpu.py"


@pytest.fixture
def gpu(tmp_path, monkeypatch):
    if not (FILE.parents[1] / ".env").exists():
        pytest.skip("no .env")
    spec = importlib.util.spec_from_file_location("gpu", FILE)
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    g.machines = {1: "other-server", 7: g.NAME}

    def doctl(*args):
        if args[0] == "get":
            if int(args[1]) not in g.machines:
                raise RuntimeError("404 not found")
            return [{"id": int(args[1]), "name": g.machines[int(args[1])]}]
        return [{"id": k, "name": v} for k, v in g.machines.items()]

    def run(cmd, **_):
        g.machines.pop(int(cmd[cmd.index("delete") + 1]))

    monkeypatch.setattr(g, "doctl", doctl)
    monkeypatch.setattr(g.subprocess, "run", run)
    monkeypatch.setattr(g.time, "sleep", lambda _: None)
    monkeypatch.setattr(g, "STATE", tmp_path / "gpu.json")
    return g


def test_deletes_only_its_own(gpu):
    gpu.save({"id": 7, "delete_at": 0})
    gpu.delete()
    assert gpu.machines == {1: "other-server"} and not gpu.STATE.exists()


def test_refuses_another_name_or_id(gpu):
    gpu.save({"id": 1, "delete_at": 0})
    with pytest.raises(SystemExit):
        gpu.delete()
    gpu.save({"id": 7, "delete_at": 0})
    with pytest.raises(SystemExit):
        gpu.delete(5)  # an old timer must not touch a newer machine
    gpu.timer(5)
    assert len(gpu.machines) == 2


def test_extend_adds_time(gpu):
    gpu.save({"id": 7, "delete_at": 1000})
    gpu.status = lambda: None
    gpu.extend(2)
    assert json.loads(gpu.STATE.read_text())["delete_at"] == 1000 + 7200
    with pytest.raises(SystemExit):
        gpu.extend(float("nan"))
