"""Turn findings into questions: the job, the five skills and the five fake skills.

Every question has the same shape: a summary, a question, and options of which one is right.
Each finding fills five slots in every version, so versions differ only in what is asked.
"""

import random
import re
from dataclasses import dataclass

from degrees.label import P_VALUE
from degrees.text import contains, norm, sentences

SKILLS = ("parts", "statistics", "difference", "direction", "find")
OPTIONS = {"parts": 3, "statistics": 2, "difference": 2, "direction": 2, "find": 4, "job": 3}
FLIP = {"up": "down", "down": "up", "none": "none"}
JOB_OPTIONS = {"up": "it was higher", "down": "it was lower", "none": "there was no clear difference"}
JOB_WORDING = (
    "Compared with {b}, what happened to {r} with {a}?",
    "How did {r} with {a} compare with {b}?",
    "What was the effect of {a} on {r}, compared with {b}?",
    "In {a} versus {b}, what did the trial find for {r}?",
    "Looking at {r}, how did {a} differ from {b}?",
)
KIND_OPTIONS = ("a treatment or group being compared", "the result being measured")
PARTS_OPTIONS = {"a": "the treatment or group being studied",
                 "b": "the treatment or group it is compared with",
                 "result": "the result being measured"}
CONCLUSION = re.compile(r"^(conclusions?|discussion|interpretation|significance|implications?|"
                        r"summary|clinical (significance|relevance)|conclusions? and relevance)\b", re.I)
RESULTS = re.compile(r"^(results?|findings|main results|outcomes?|results? and .*)\b.*:$", re.I)
CLOSING = re.compile(r"\b(conclu|suggest|in summary|these (results|findings|data)|our (results|findings|"
                     r"data)|recommend|\b(could|may|might|should)\b)", re.I)
MOVES = {
    "up": re.compile(r"\b(increas\w*|higher|greater|more|longer|larger|rose|elevat\w*|improv\w*|"
                     r"better|superior\w*)\b", re.I),
    "down": re.compile(r"\b(decreas\w*|lower\w*|less|fewer|reduc\w*|shorter|smaller|declin\w*|fell|"
                       r"worse\w*|inferior\w*|attenuat\w*)\b", re.I),
    "none": re.compile(r"\b(no (\w+ ){0,3}differen\w*|not (\w+ ){0,2}(differ\w*|significant\w*)|similar\w*|"
                       r"comparable|non-?significant\w*|did not|equivalent|neither)\b", re.I),
}
COMMON = {"the", "and", "with", "for", "from", "that", "this", "was", "were", "are", "than", "between", "group", "groups", "patients", "rate", "score", "scores", "level", "levels", "after", "before", "during", "time"}


@dataclass(frozen=True)
class Question:
    kind: str
    text: str
    ask: str
    options: tuple[str, ...]
    answer: int
    source: str
    swapped: bool = False


def make(kind, text, ask, options, right, source, rng, swapped=False) -> Question:
    """Shuffle the options so position never gives the answer away."""
    options = list(options)
    rng.shuffle(options)
    return Question(kind, text, ask, tuple(options), options.index(right), source, swapped)


def job(f: dict, text: str, rng, wording: int = 0, swapped: bool = False) -> Question:
    a, b, label = (f["b"], f["a"], FLIP[f["label"]]) if swapped else (f["a"], f["b"], f["label"])
    ask = JOB_WORDING[wording].format(a=a, b=b, r=f["result"])
    return make("job", text, ask, JOB_OPTIONS.values(), JOB_OPTIONS[label], f["id"], rng, swapped)


def parts(f, text, rng, which: str) -> Question:
    ask = f'In this trial, what is "{f[which]}"?'
    return make("parts", text, ask, PARTS_OPTIONS.values(), PARTS_OPTIONS[which], f["id"], rng)


def kind(f, text, rng, which: str) -> Question:
    """The two-option stand-in for an empty slot. It depends on nothing but the names."""
    right = KIND_OPTIONS[1] if which == "result" else KIND_OPTIONS[0]
    return make("parts", text, f'In this trial, is "{f[which]}" a treatment or a result?',
                KIND_OPTIONS, right, f["id"], rng)


def p_values(text: str) -> list[tuple[str, bool, str]]:
    """P-values that the 0.05 rule can settle: (as written, real difference, sign)."""
    out = []
    for s in sentences(text):
        for sign, number in P_VALUE.findall(s):
            p, shown = float(number), f"p {sign} {number}"
            if sign == "=" and p != 0.05:
                out.append((shown, p < 0.05, "="))
            elif (sign == "<" and p <= 0.05) or (sign in "≤⩽" and p < 0.05):
                out.append((shown, True, "<"))
            elif sign in ">≥⩾" and p >= 0.05:
                out.append((shown, False, ">"))
    return out


def statistics(f, text, rng) -> Question | None:
    pool = p_values(text)
    exact = [x for x in pool if x[2] == "="]  # "<" and ">" give the answer away
    if not pool:
        return None
    shown, real, _ = rng.choice(exact or pool)
    # only the number is quoted: its sentence would give away the answers to the later skills
    ask = f"This trial reports {shown}. Does that count as a clear difference?"
    return make("statistics", text, ask, ("yes, it counts", "no, it does not"),
                "yes, it counts" if real else "no, it does not", f["id"], rng)


def difference(f, text, rng, swapped=False) -> Question:
    a, b = (f["b"], f["a"]) if swapped else (f["a"], f["b"])
    ask = f"Was there a clear difference in {f['result']} between {a} and {b}?"
    right = "no clear difference" if f["label"] == "none" else "a clear difference"
    return make("difference", text, ask, ("a clear difference", "no clear difference"), right,
                f["id"], rng, swapped)


def direction(f, text, rng, swapped=False) -> Question | None:
    if f["label"] == "none":
        return None
    a, b = (f["b"], f["a"]) if swapped else (f["a"], f["b"])
    ask = f"Between {a} and {b}, which had the higher {f['result']}?"
    return make("direction", text, ask, (f["a"], f["b"]), f["a"] if f["label"] == "up" else f["b"],
                f["id"], rng, swapped)


def states_result(sentence: str, f: dict) -> bool:
    """Shares the result's wording and could report it: it says the result moved, or gives numbers
    or a comparison. Meant to refuse too many sentences rather than too few."""
    names = re.findall(r"[a-z0-9]{2,}", f["result"].lower())
    key = {w for w in names if len(w) > 2 and w not in COMMON} or set(names)
    low = sentence.lower()
    shared = {w for w in key if re.search(rf"\b{re.escape(w[:6])}", low)}
    reports = re.search(r"\d|\b(versus|vs|than|compared|respectively|between)\b", low)
    return len(shared) * 2 >= len(key) and bool(
        reports or any(m.search(sentence) for m in MOVES.values()))


def content_words(x: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z0-9]{3,}", x.lower()) if w not in COMMON}


def distractors(f: dict, text: str) -> list[str]:
    """Safe wrong answers, most tempting first: those sharing most words with the question.

    Without this, picking the sentence that repeats the question's words is right 77% of the time.
    """
    s, zone, found = sentences(text), "", []
    asked = content_words(f"{f['a']} {f['b']} {f['result']}")
    right = s[f["evidence"] - 1]
    for i, x in enumerate(s, 1):
        if len(x) < 60 and x.endswith(":"):
            zone = "end" if CONCLUSION.match(x) else "results" if RESULTS.match(x) else ""
            continue
        if (i == 1 or zone == "end" or CONCLUSION.match(x) or CLOSING.search(x) or i in f["also"]
                or i == f["evidence"] or contains(x, right) or contains(right, x)
                or len(x.split()) < 6 or states_result(x, f)):
            continue
        found.append((len(asked & content_words(x)), zone == "results", -i, x))
    return [x for *_, x in sorted(found, reverse=True)]


def find(f, text, rng, swapped=False) -> Question | None:
    wrong = distractors(f, text)
    if len(wrong) < 3:
        return None
    right = sentences(text)[f["evidence"] - 1]
    a, b = (f["b"], f["a"]) if swapped else (f["a"], f["b"])
    ask = f"Which sentence reports how {a} and {b} compared on {f['result']}?"
    return make("find", text, ask, (right, *rng.sample(wrong[:4], 3)), right, f["id"], rng, swapped)


def skill_slots(f: dict, text: str, seed: int, use_find: bool = True,
                unclear: frozenset = frozenset()) -> list[Question]:
    """Five questions in teaching order. An empty slot becomes another "name the parts" question.

    Slot k has the same number of options for every finding, so the shape never hints at the answer.
    unclear holds phrases that are A in one finding and B in another from the same trial.
    """
    rng = random.Random(f"{seed}-{f['id']}")
    flip = rng.random() < 0.5  # one of the two A/B questions is swapped, the other is not
    role = [w for w in ("a", "b", "result") if norm(f[w]) not in unclear]
    side = rng.choice("ab")
    return [parts(f, text, rng, rng.choice(role)),
            statistics(f, text, rng) or kind(f, text, rng, "result"),
            difference(f, text, rng, flip),
            direction(f, text, rng, not flip) or kind(f, text, rng, side),
            find(f, text, rng, rng.random() < 0.5) if use_find
            else parts(f, text, rng, rng.choice(role))]


def basics_slots(f: dict, text: str, seed: int, real: list[Question]) -> list[Question]:
    """The same lessons as skills first, word for word, except the two that add up to the job's answer.

    Those become two-option "name the parts" questions, one on a treatment and one on the result.
    """
    rng = random.Random(f"basics-{seed}-{f['id']}")
    which = [rng.choice("ab"), "result"]
    rng.shuffle(which)
    return [real[0], real[1], kind(f, text, rng, which[0]), kind(f, text, rng, which[1]), real[4]]


def job_slots(f: dict, text: str, seed: int) -> list[Question]:
    """The job question five times, reworded, with two or three copies swapped."""
    rng = random.Random(f"{seed}-{f['id']}")
    start = rng.random() < 0.5
    return [job(f, text, rng, w, swapped=(w % 2 == 0) == start) for w in range(5)]


def fake_slots(f: dict, text: str, seed: int, other: str, shape: list[int]) -> list[Question]:
    """Useless questions with the same number of options as the real skill in each slot."""
    rng = random.Random(f"fake-{seed}-{f['id']}")
    body = [x for x in sentences(text) if len(x.split()) >= 6]
    have = {w.lower() for w in re.findall(r"[A-Za-z]{5,}", text)}
    alien = sorted({w.lower() for w in re.findall(r"[A-Za-z]{5,}", other)} - have)

    def word():
        right = rng.choice(sorted(have))
        return make("fake", text, "Which of these words appears in the summary?",
                    (right, *rng.sample(alien, 2)), right, f["id"], rng)

    def first():
        i, j = sorted(rng.sample(range(len(body)), 2))
        return make("fake", text, "Which of these sentences comes first in the summary?",
                    (body[i], body[j]), body[i], f["id"], rng)

    def scrambled():
        x, y = rng.sample(body, 2)
        w = x.split()
        while " ".join(w) == x:
            rng.shuffle(w)
        return make("fake", text, "Which of these sentences has its words out of order?",
                    (" ".join(w), y), " ".join(w), f["id"], rng)

    def misspelled():
        x, y = rng.sample(sorted(w for w in have if len(set(w[1:-1])) > 1), 2)
        i = rng.choice([k for k in range(1, len(x) - 2) if x[k] != x[k + 1]] or [0])
        bad = x[:i] + x[i + 1] + x[i] + x[i + 2 :]
        return make("fake", text, "Which of these words is misspelled?", (bad, y), bad, f["id"], rng)

    def longest():
        four, seen = [], set()
        for x in rng.sample(body, len(body)):
            if len(x) not in seen:
                four.append(x)
                seen.add(len(x))
        four = four[:4]
        return make("fake", text, "Which of these sentences is the longest?", four,
                    max(four, key=len), f["id"], rng)

    two = iter((first, scrambled, misspelled))
    return [{3: word, 4: longest}[n]() if n != 2 else next(two)() for n in shape]


def usable(f: dict, text: str) -> bool:
    """The same findings must work in every version, so each must fill every slot."""
    body = {len(x) for x in sentences(text) if len(x.split()) >= 6}
    return len(body) >= 4 and norm(f["a"]) != norm(f["b"]) and len(distractors(f, text)) >= 3


def unclear_names(findings: list[dict]) -> dict[str, frozenset]:
    """Per trial, phrases that play more than one part across its findings."""
    seen = {}
    for f in findings:
        for w in ("a", "b", "result"):
            seen.setdefault(f["pmid"], {}).setdefault(norm(f[w]), set()).add(w)
    return {p: frozenset(k for k, v in d.items() if len(v) > 1) for p, d in seen.items()}


ALL = ("skills", "skills_no_find", "basics", "job", "fake")


def versions(findings: list[dict], texts: dict[str, str], seed: int,
             only: tuple[str, ...] = ALL) -> dict[str, list[list[Question]]]:
    """First-stage questions as five blocks each. Block k holds slot k of every finding."""
    out = {k: [[] for _ in range(5)] for k in only}
    unclear = unclear_names(findings)
    keep = [f for f in findings if usable(f, texts[f["pmid"]])
            and norm(f["result"]) not in unclear[f["pmid"]]]
    for n, f in enumerate(keep):
        text, names = texts[f["pmid"]], unclear[f["pmid"]]
        real = skill_slots(f, text, seed, unclear=names)

        def fake(n=n, f=f, text=text, real=real):
            far = [keep[(n + len(keep) * k // 7) % len(keep)]["pmid"] for k in range(1, 7)]
            other = " ".join(texts[p] for p in far if p != f["pmid"])
            return fake_slots(f, text, seed, other, [len(q.options) for q in real])

        slots = {"skills": lambda real=real: real,
                 "skills_no_find": lambda f=f, t=text, u=names: skill_slots(f, t, seed, False, u),
                 "basics": lambda f=f, t=text, real=real: basics_slots(f, t, seed, real),
                 "job": lambda f=f, t=text: job_slots(f, t, seed), "fake": fake}
        for name in only:
            for k, q in enumerate(slots[name]()):
                out[name][k].append(q)
    return out


def from_human(r: dict) -> dict | None:
    """A doctor's question in the same form as a finding, with its evidence as a sentence number."""
    s = sentences(r["text"])
    hits = [i for i, x in enumerate(s, 1)
            if any(contains(x, e) or (len(norm(x)) > 30 and contains(e, x)) for e in r["evidence"])]
    if not hits:
        return None
    return {"id": r["id"], "pmid": r["article"], "a": r["a"], "b": r["b"], "result": r["result"],
            "label": r["label"], "evidence": hits[0], "also": hits[1:]}


def skill_tests(rows: list[dict], seed: int = 0) -> dict[str, list[Question]]:
    """One test per skill from doctors' questions, plus the same questions swapped where that is fair."""
    out = {k: [] for k in SKILLS}
    done = set()
    for r in rows:
        rng, f = random.Random(f"test-{seed}-{r['id']}"), from_human(r)
        if f is None:
            continue
        flip = not r["time_point"] and rng.random() < 0.5
        out["parts"].append(parts(f, r["text"], rng, rng.choice(("a", "b", "result"))))
        out["difference"].append(difference(f, r["text"], rng, flip))
        out["direction"].append(direction(f, r["text"], rng, flip))
        if not f["also"]:  # with several marked sentences it is unclear which one is right
            out["find"].append(find(f, r["text"], rng, flip))
        if r["article"] not in done:
            done.add(r["article"])
            out["statistics"].append(statistics(f, r["text"], rng))
    return {k: [q for q in v if q] for k, v in out.items()}
