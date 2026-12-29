"""Run with ./py score.py. All tests use paired differences on the fraction scale.

For each pair, resample articles with replacement, using the same article
multiplicities for every run. Recompute the scores separately for every seed.
The variance of the bootstrap mean gap includes article-by-seed interaction,
as does the variance of the ten observed seed gaps divided by ten. To avoid
counting the interaction twice, subtract its estimate from the article term:
use the variance across seeds of the bootstrap fluctuations, averaged over
draws and divided by ten. Truncate the remaining article variance at zero.

Use a Welch-Satterthwaite t approximation for the sum of the two variance
components, with 9 degrees of freedom for seeds and 841 for articles. Use
the same standard error and degrees of freedom for pointwise 95% intervals
and two-sided tests of zero. Adjust only the p-values within each family.
"""
import os
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "2"

import json
from itertools import product
from pathlib import Path

import numpy as np
from scipy.stats import t

VERSIONS = ("job_only", "same_text", "basics", "skills_first", "job_first")
COUNTS = (250, 50)
SEEDS = tuple(range(3, 13))
PAIRS = (("basics", "job_only"), ("basics", "same_text"),
         ("skills_first", "job_only"), ("skills_first", "same_text"),
         ("skills_first", "basics"), ("skills_first", "job_first"))
CODES = {"up": 0, "down": 1, "none": 2}
FIELDS = ("direct", "swapped", "built")
METRICS = ("macro_f1", "both_ways", "built_macro_f1")
DRAWS = 20000
PROBLEMS = []


def read_data():
    with open("questions.jsonl") as f:
        questions = [json.loads(line) for line in f]
    index = {q["id"]: i for i, q in enumerate(questions)}
    if len(index) != 2088 or len(questions) != 2088:
        PROBLEMS.append(f"{len(questions)} questions with {len(index)} unique IDs")
    for q in questions:
        if q.get("label") not in CODES or type(q.get("time_point")) is not bool or not q.get("article"):
            PROBLEMS.append(f"Invalid question {q['id']}")
    if PROBLEMS:
        return None

    expected = {f"{v}-{n}-{s}.json": (v, n, s)
                for v, n, s in product(VERSIONS, COUNTS, SEEDS)}
    files = {p.name for p in Path("runs").glob("*.json")}
    for name in sorted(files - expected.keys()):
        PROBLEMS.append(f"Unexpected run {name}")
    seen = {}
    data = []
    for name, key in expected.items():
        if name not in files:
            PROBLEMS.append(f"Missing run {name}")
            continue
        try:
            run = json.loads((Path("runs") / name).read_text())
            rows = run["answers"]
            if not isinstance(rows, list):
                raise ValueError("Expected an answers list")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            PROBLEMS.append(f"{name} could not be read ({exc})")
            continue
        if (run.get("version"), run.get("labels"), run.get("seed")) != key:
            PROBLEMS.append(f"{name} metadata differs from filename")
        answers = np.full((len(index), 3), -1, dtype=np.int8)
        present = set()
        for row in rows:
            qid = row.get("id") if isinstance(row, dict) else None
            if qid not in index or qid in present:
                issue = "duplicate" if qid in present else "unknown"
                PROBLEMS.append(f"{name} {issue} ID {qid}")
                continue
            present.add(qid)
            for j, field in enumerate(FIELDS):
                value = row.get(field)
                if value not in CODES:
                    PROBLEMS.append(f"{name} ID {qid} invalid {field} {value!r}")
                else:
                    answers[index[qid], j] = CODES[value]
        if len(present) != len(index):
            PROBLEMS.append(f"{name} missing {len(index) - len(present)} questions")
        if (answers < 0).any():
            continue
        signature = answers.tobytes()
        if signature in seen:
            PROBLEMS.append(f"{name} has identical answers to {seen[signature]}")
        else:
            seen[signature] = name
        data.append(answers)
    if len(data) != len(expected):
        return None
    labels = np.array([CODES[q["label"]] for q in questions])
    eligible = np.array([not q["time_point"] for q in questions])
    _, articles = np.unique([q["article"] for q in questions], return_inverse=True)
    return labels, eligible, articles, np.stack(data)


def article_totals(labels, eligible, articles, answers):
    # F1 denominator is the number predicted plus the number labelled.
    direct, swapped, built = answers.transpose(2, 0, 1)
    columns = [eligible[:, None]]
    for prediction in (direct, built):
        for c in CODES.values():
            actual = labels == c
            predicted = prediction == c
            columns.extend([(predicted & actual).T, (predicted.astype(int) + actual).T])
    flipped = np.array([1, 0, 2])[labels]
    columns.append(((direct == labels) & (swapped == flipped) & eligible).T)
    totals = np.zeros((articles.max() + 1, 1 + 13 * len(answers)))
    np.add.at(totals, articles, np.hstack(columns))
    return totals


def scores(totals):
    size = (len(totals), len(VERSIONS), len(COUNTS), len(SEEDS))
    values = totals[:, 1:].reshape(len(totals), -1, int(np.prod(size[1:])))

    def f1(start):
        num = 2 * values[:, start:start + 6:2]
        den = values[:, start + 1:start + 6:2]
        return (num / den).mean(axis=1).reshape(size)

    both = (values[:, -1] / totals[:, :1]).reshape(size)
    result = [f1(0), both]
    if values.shape[1] == 13:
        result.append(f1(6))
    return np.stack(result, axis=2)


def bootstrap(totals):
    rng = np.random.default_rng(48723)
    a = len(totals)
    # Built scores are needed only for the point estimates.
    runs = len(VERSIONS) * len(COUNTS) * len(SEEDS)
    compact = np.ascontiguousarray(np.column_stack((totals[:, :1 + 6*runs], totals[:, -runs:])))
    draws = []
    for offset in range(0, DRAWS, 500):
        weights = rng.multinomial(a, np.full(a, 1/a), size=min(500, DRAWS - offset))
        sample = weights.astype(float) @ compact
        draws.append(scores(sample))
    return np.concatenate(draws)


def inference(observed, draws, n_articles):
    gain = float(observed.mean())
    n = len(observed)
    seed_var = observed.var(ddof=1) / n
    fluctuations = draws - draws.mean(axis=0)
    interaction = fluctuations.var(axis=1, ddof=1).sum() / ((len(draws) - 1) * n)
    article_var = max(0., draws.mean(axis=1).var(ddof=1) - interaction)
    variance = article_var + seed_var
    if variance == 0:
        return dict(gain=gain, low=gain, high=gain, p=float(gain == 0))
    df = variance**2 / (seed_var**2 / (n - 1) + article_var**2 / (n_articles - 1))
    se = np.sqrt(variance)
    half = t.ppf(.975, df) * se
    return dict(gain=gain, low=float(gain - half), high=float(gain + half),
                p=float(2 * t.sf(abs(gain) / se, df)))


def holm(group):
    running = 0.
    for i, result in enumerate(sorted(group.values(), key=lambda r: r["p"])):
        running = max(running, (len(group) - i) * result["p"])
        result["p_corrected"] = min(1., running)


def claims(main):
    def beats(pair, direction=1):
        r = main[pair]
        return r["p_corrected"] < .05 and direction * r["gain"] >= .03

    all_five = beats("skills_first - job_only") and beats("skills_first - same_text")
    return {
        "basics_help": beats("basics - job_only") and beats("basics - same_text"),
        "all_five_skills_help": all_five,
        "the_job_lessons_beat_more_basics": all_five and beats("skills_first - basics"),
        "basics_alone_beat_all_five": beats("skills_first - basics", -1),
        "skills_beat_labelling_the_job": all_five and beats("skills_first - job_first"),
        "labelling_the_job_beats_skills": beats("skills_first - job_first", -1),
        "basics_have_no_useful_gain": main["basics - job_only"]["high"] < .03,
        "all_five_skills_have_no_useful_gain": main["skills_first - job_only"]["high"] < .03,
    }


def main():
    output = dict(averages={}, gaps={}, claims={}, file_problems=PROBLEMS)
    data = read_data()
    if data is not None:
        totals = article_totals(*data)
        observed = scores(totals.sum(axis=0, keepdims=True))[0]
        draws = bootstrap(totals)
        for v, version in enumerate(VERSIONS):
            output["averages"][version] = {
                str(count): {metric: float(observed[v, m, c].mean())
                             for m, metric in enumerate(METRICS)}
                for c, count in enumerate(COUNTS)}
        for c, count in enumerate(COUNTS):
            for m, metric in enumerate(METRICS[:2]):
                group = {}
                for x, y in PAIRS:
                    i, j = VERSIONS.index(x), VERSIONS.index(y)
                    group[f"{x} - {y}"] = inference(
                        observed[i, m, c] - observed[j, m, c],
                        draws[:, i, m, c] - draws[:, j, m, c], len(totals))
                holm(group)
                output["gaps"][f"{metric} at {count}"] = group
        output["claims"] = claims(output["gaps"]["macro_f1 at 250"])
    Path("scores.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(output["claims"], PROBLEMS)


if __name__ == "__main__":
    main()
