import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "codex_review", Path(__file__).parents[1] / "scripts/codex_review.py")
codex_review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codex_review)


def test_codex_never_sees_the_answer():
    s = [{"pmid": str(i), "text": f"Title {i}.\nPain fell."} for i in range(30)]
    f = [{"id": f"{i}-1", "pmid": str(i), "a": "x", "b": "y", "result": "pain",
          "label": "LEAK", "evidence": 987654, "also": [876543]} for i in range(30)]
    one, two = codex_review.batches(s, f, 1), codex_review.batches(s, f, 2)
    for text, _ in one + two:
        assert not any(x in text for x in ("LEAK", "987654", "876543"))
    assert sorted(i for _, ids in one for i in ids) == sorted(x["id"] for x in f)
    assert [ids for _, ids in one] != [ids for _, ids in two]


def test_marking_page_hides_ai_answers_until_all_are_marked(tmp_path, monkeypatch):
    import json

    from degrees import label, review

    monkeypatch.setattr(review, "PRIVATE", tmp_path)
    s = [{"pmid": str(i), "text": f"Title {i}.\nPain fell.", "after_cutoff": i % 2 == 0}
         for i in range(40)]
    f = [{"id": f"{i}-1", "pmid": str(i), "a": "x", "b": "y", "result": "pain", "label": "down",
          "evidence": 2, "also": []} for i in range(40)]
    label.save_jsonl(tmp_path / "t_summaries.jsonl", s)
    label.save_jsonl(tmp_path / "t_findings.jsonl", f)
    (tmp_path / "codex_t").mkdir()
    for n, answer in ((1, "up"), (2, "down")):
        (tmp_path / f"codex_t/pass{n}_000.json").write_text(json.dumps(
            [{"id": x["id"], "answer": answer, "evidence": 2, "parts_ok": True, "problem": ""}
             for x in f]))
    r = review.Review("t")
    recent = sum(int(i.split("-")[0]) % 2 == 0 for i in r.blind)
    assert len(r.blind) == 30 and recent == 15
    for i in r.blind:
        state = r.state()
        assert state["part"] == 1
        assert all(set(x) == {"id", "a", "b", "result", "sentences"} for x in state["items"])
        r.mark(i, "down")
    assert review.Review("t").state()["part"] == 2  # marks survive a restart
    assert len(r.state()["items"]) == 40 and r.state()["items"][0]["luna"] == "down"
