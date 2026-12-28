import pytest

from degrees import label
from degrees.label import Budget, CapReached, clean, p_contradicts

ROW = {"pmid": "1", "text": "A trial of drug X.\nPain was lower with X than placebo (p = 0.01). "
       "Sleep was similar (p = 0.40). X reduces pain."}


def finding(**kw):
    return {"a": "drug X", "b": "placebo", "result": "pain", "evidence": 2, "also": [4],
            "answer": "down", **kw}


def test_cap_refuses_before_spending(tmp_path, monkeypatch):
    monkeypatch.setattr(label, "LEDGER", tmp_path / "s.jsonl")
    monkeypatch.setattr(label, "PRIVATE", tmp_path)
    b = Budget(cap=1.0)
    b.hold(0.6)
    with pytest.raises(CapReached):
        b.hold(0.5)
    b.settle(0.6, 0.55, "x")
    assert Budget(cap=1.0).used == pytest.approx(0.55)  # survives a restart
    with pytest.raises(CapReached):
        Budget(cap=1.0).hold(0.5)


@pytest.mark.parametrize("s,answer,bad", [
    ("x (p = 0.03)", "none", True), ("x (p = 0.03)", "up", False), ("x (P<0.001)", "none", True),
    ("x (p > 0.05)", "up", True), ("x (p = 0.40)", "none", False), ("x (p = 0.05)", "up", False),
    ("x (p = 0.01) y (p = 0.6)", "none", False), ("no p-value here", "up", False),
    ("x (p < 0.10)", "none", False),
])
def test_p_values(s, answer, bad):
    assert p_contradicts(s, answer) is bad


def test_clean_keeps_good_and_counts_bad():
    out = {"findings": [
        finding(), finding(a="placebo", b="drug X", answer="up"), finding(evidence=9),
        finding(b="baseline", result="mood"), finding(result="sleep", evidence=3, answer="up"),
        finding(result="sleep", evidence=3, answer="none", also=[99])]}
    keep, why = clean(ROW, out)
    assert [f["label"] for f in keep] == ["down", "none"] and keep[1]["also"] == []
    assert why == {"repeat": 1, "sentence number out of range": 1, "time point": 1,
                   "p-value disagrees": 1}
    assert clean(ROW, None) == ([], {})


def test_request_has_no_label():
    row = {**ROW, "a": "drug X", "b": "placebo", "result": "pain", "label": "SECRET"}
    assert "SECRET" not in str(label.request("ask", row, "low"))


def test_saved_run_resumes_and_survives_errors(tmp_path, monkeypatch):
    calls = []

    def fake(*_):
        def one(row):
            calls.append(row["pmid"])
            if row["pmid"] == "3" and calls.count("3") == 1:
                raise RuntimeError("lost")
            return {"ok": True, "out": {"findings": [row["pmid"]]}}
        return one

    monkeypatch.setattr(label, "caller", fake)
    rows, path = [{"pmid": str(i)} for i in range(6)], tmp_path / "raw.jsonl"
    first = label.run_saved("extract", rows, "low", None, "t", path, threads=2)
    assert set(first) == set("01245")
    with open(path, "a") as fh:
        fh.write('{"pmid": "9", "ou')  # cut short by a crash
    again = label.run_saved("extract", rows, "low", None, "t", path, threads=2)
    assert set(again) == set("012345") and calls.count("0") == 1
    assert set(label.run_saved("extract", rows, "low", None, "t", path)) == set("012345")
    with pytest.raises(ValueError):
        label.run_saved("extract", rows, "high", None, "t", path)
