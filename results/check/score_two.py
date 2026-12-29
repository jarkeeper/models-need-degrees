"""Run with ./py score.py from the directory containing TASK.md."""

import json
from itertools import product
from pathlib import Path

import numpy as np
from scipy.stats import t


VERSIONS = ("job_only", "same_text", "basics", "skills_first", "job_first")
COUNTS = (50, 250)
SEEDS = tuple(range(3, 13))
PAIRS = (
    ("basics", "job_only"),
    ("basics", "same_text"),
    ("skills_first", "job_only"),
    ("skills_first", "same_text"),
    ("skills_first", "basics"),
    ("skills_first", "job_first"),
)
CLASSES = ("up", "down", "none")
FIELDS = ("direct", "swapped", "built")
METRICS = ("macro_f1", "both_ways", "built_macro_f1")
DRAWS = 20_000


def load_data():
    with open("questions.jsonl") as f:
        questions = [json.loads(line) for line in f]
    ids = [q["id"] for q in questions]
    if len(ids) != 2088 or len(set(ids)) != 2088:
        raise ValueError("Expected 2,088 unique question IDs")
    if any(type(q["time_point"]) is not bool for q in questions):
        raise ValueError("Invalid time_point flag")
    truth = np.array([CLASSES.index(q["label"]) for q in questions])
    eligible = np.array([not q["time_point"] for q in questions])
    articles, group = np.unique([q["article"] for q in questions], return_inverse=True)
    print(f"{len(questions)} questions, {len(articles)} articles, {eligible.sum()} eligible for both_ways")

    files = {f"{v}-{n}-{s}.json": (v, n, s) for v, n, s in product(VERSIONS, COUNTS, SEEDS)}
    present = {p.name for p in Path("runs").iterdir()}
    problems = [f"Unexpected file: {name}" for name in sorted(present - files.keys())]
    errors = []
    seen = {}
    predictions = []
    for name, key in files.items():
        if name not in present:
            errors.append(f"Missing file: {name}")
            continue
        with open(Path("runs") / name) as f:
            run = json.load(f)
        if tuple(run.get(k) for k in ("version", "labels", "seed")) != key:
            problems.append(f"{name}: metadata differs from filename")
        answers = run["answers"]
        rows = {a["id"]: a for a in answers}
        if len(answers) != len(ids) or rows.keys() != set(ids):
            errors.append(f"{name}: missing, repeated or unexpected question IDs")
            continue
        if any(a.get(field) not in CLASSES for a in answers for field in FIELDS):
            errors.append(f"{name}: invalid or missing answer")
            continue
        # Canonical order makes equality independent of file order and metadata.
        pred = np.array([[CLASSES.index(rows[i][field]) for i in ids]
                         for field in FIELDS], dtype=np.int8)
        signature = pred.tobytes()
        if signature in seen:
            problems.append(f"{name} and {seen[signature]} have identical answers")
        else:
            seen[signature] = name
        predictions.append(pred)
    if errors:
        raise ValueError("\n".join(errors + problems))
    print(f"{len(predictions)} runs checked, {len(seen)} distinct answer sets", problems)
    return truth, eligible, group, np.stack(predictions, axis=1), problems


def article_counts(truth, eligible, group, predictions):
    direct, swapped, built = predictions
    flipped = np.array([1, 0, 2])[truth]
    both = eligible & (direct == truth) & (swapped == flipped)

    def counts(values):
        return np.stack([np.bincount(group, weights=row) for row in values], axis=1)

    def f1_counts(pred):
        # Per class, the denominator is the sum of true and predicted counts.
        hits, totals = [], []
        for k in range(3):
            actual = truth == k
            guessed = pred == k
            hits.append(2 * counts(actual & guessed))
            totals.append(counts(guessed) + np.bincount(group, weights=actual)[:, None])
        return hits + totals

    # Each row is a whole article. Only direct and both_ways need resampling.
    main = np.column_stack(f1_counts(direct) + [counts(both), np.bincount(group, weights=eligible)])
    return main, np.column_stack(f1_counts(built))


def macro_f1(totals):
    numerator, denominator = totals.reshape(len(totals), 2, 3, -1).transpose(1, 0, 2, 3)
    return (numerator / denominator).mean(axis=1)


def scores(totals):
    f1 = macro_f1(totals[:, :6 * N_RUNS])
    both = totals[:, 6 * N_RUNS:-1] / totals[:, -1:]
    return np.stack([f1, both], axis=1)


N_RUNS = len(VERSIONS) * len(COUNTS) * len(SEEDS)
LEFT, RIGHT = np.array([[VERSIONS.index(x), VERSIONS.index(y)] for x, y in PAIRS]).T


def by_run(values):
    return values.reshape(*values.shape[:-1], len(VERSIONS), len(COUNTS), len(SEEDS))


def differences(values):
    # Output axes end in (metric, pair, label count, seed).
    return values[..., LEFT, :, :] - values[..., RIGHT, :, :]


def article_variance(main):
    rng = np.random.default_rng(20261229)
    n = len(main)
    estimates = []
    for start in range(0, DRAWS, 500):
        size = min(500, DRAWS - start)
        # Use exactly the same article multiplicities for every version and seed.
        draws = rng.integers(n, size=(size, n))
        weights = np.stack([np.bincount(sample, minlength=n) for sample in draws])
        sample_scores = by_run(scores(weights.astype(float) @ main))
        estimates.append(differences(sample_scores).mean(axis=-1))
    return np.var(np.concatenate(estimates), axis=0, ddof=1)


def holm(p):
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    scaled = p[order] * np.arange(len(p), 0, -1)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(scaled))
    return adjusted


def gap_results(points, main):
    paired = differences(points[:2])
    gain = paired.mean(axis=-1)
    # Add the variance of the mean across paired seeds to the whole-article
    # bootstrap variance. This conservative approximation can count seed-by-
    # article interaction twice. Use t with 9 df for both the CI and the test.
    seed_var = paired.var(axis=-1, ddof=1) / len(SEEDS)
    se = np.sqrt(article_variance(main) + seed_var)
    df = len(SEEDS) - 1
    margin = t.ppf(0.975, df) * se
    p = 2 * t.sf(np.abs(gain) / se, df)
    gaps = {}
    for j in (1, 0):
        for m in (0, 1):
            group = {}
            corrected = holm(p[m, :, j])
            for i, (x, y) in enumerate(PAIRS):
                d, radius = gain[m, i, j], margin[m, i, j]
                group[f"{x} - {y}"] = dict(gain=d, low=d - radius, high=d + radius,
                                            p=p[m, i, j], p_corrected=corrected[i])
            gaps[f"{METRICS[m]} at {COUNTS[j]}"] = group
    return gaps


def make_claims(main):
    def beats(x, y):
        forward = f"{x} - {y}"
        if forward in main:
            result = main[forward]
            gain = result["gain"]
        else:
            result = main[f"{y} - {x}"]
            gain = -result["gain"]
        return bool(result["p_corrected"] < 0.05 and gain >= 0.03)

    def helps(x):
        return beats(x, "job_only") and beats(x, "same_text")

    skills = helps("skills_first")
    return {
        "basics_help": helps("basics"),
        "all_five_skills_help": skills,
        "the_job_lessons_beat_more_basics": skills and beats("skills_first", "basics"),
        "basics_alone_beat_all_five": beats("basics", "skills_first"),
        "skills_beat_labelling_the_job": skills and beats("skills_first", "job_first"),
        "labelling_the_job_beats_skills": beats("job_first", "skills_first"),
        "basics_have_no_useful_gain": bool(main["basics - job_only"]["high"] < 0.03),
        "all_five_skills_have_no_useful_gain": bool(main["skills_first - job_only"]["high"] < 0.03),
    }


def run():
    truth, eligible, group, predictions, problems = load_data()
    main, built = article_counts(truth, eligible, group, predictions)
    direct_and_both = scores(main.sum(axis=0, keepdims=True))[0]
    built_scores = macro_f1(built.sum(axis=0, keepdims=True))
    points = by_run(np.vstack([direct_and_both, built_scores]))
    means = points.mean(axis=-1)
    averages = {
        version: {str(n): dict(zip(METRICS, means[:, i, j])) for j, n in enumerate(COUNTS)}
        for i, version in enumerate(VERSIONS)
    }
    gaps = gap_results(points, main)
    claims = make_claims(gaps["macro_f1 at 250"])
    result = dict(averages=averages, gaps=gaps, claims=claims, file_problems=problems)
    Path("scores.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run()
