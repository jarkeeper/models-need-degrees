# Plan

## Versions

Each version has a first stage, then trains on the same 50 or 250 doctors' labels.

| Version | First stage |
|---|---|
| Job only | None |
| **Skills first** | Five skills, in order |
| Job first | The job question on the same findings, five times each with different wording |
| Same text | Ordinary fill-in-the-blank on the same summaries |
| **Basics only** | Three of the five skills: name the parts, read the statistics, find the sentence |

Every version with a first stage uses equal findings, examples and steps. Basics only has the same three
lessons as skills first, word for word. In place of "difference or not" and "direction" it gets two more
"name the parts" questions, with two options each. Skills first gets one of those too when a finding has no
clear difference, because there is no direction to ask about. In both, a finding whose summary has no usable
p-value gets one in place of "read the statistics". Basics only is in the final runs and was not in the pilot. The pilot had two
others: skills with "find the sentence" replaced by more "name the parts", and **fake skills**, five
useless questions of the same shape.

**Why basics only is there.** "Difference or not" and "direction" together give the job's answer. So if
skills first wins, that may only show that practising the job in two halves helps.

**The five skills:** name the parts, read the statistics, difference or not, direction, find the
sentence. Half of all questions that name both treatments have them swapped.

**Where first-stage labels come from:** gpt-6-luna lists the findings in 25,000 open access trial
summaries. Code makes the p-value labels and the fake skills.

## Were the labels good enough?

| Check | Result |
|---|---|
| Against doctors' labels, 600 questions | 94.0% right |
| First prompt, GPT 6.3 Astra, 898 findings | About 86% right |
| Corrected prompt, GPT 6.3 Astra twice, 237 findings | 97.0% clean |
| **Full set, GPT 6.3 Astra twice, 600 random findings** | **94.2% clean** (95% interval 92.0% to 95.8%) |

"Clean" means both passes gave the label maker's answer and accepted the names. The bar, set before the
full run, was 90%. The first prompt missed it, one correction was allowed, and its labels are not used.
The most common problem left is a label that gives a direction when the summary only says a result
"improved".

A person approved GPT 6.3 Astra's answers to 89 findings from the first prompt after seeing them. That
is not an independent check. The doctors' labels are the only independent human one.

Word counting alone cannot answer the job question (33%, the same as guessing), but it gets 79% on
"find the sentence". A skill counts as learned only if the model beats word counting on it.

## Human questions

From Evidence Inference 2.0, a question is kept when its label and reasoning are marked valid, the
marked evidence is in the title or abstract, all valid labels agree, and the text is 80 to 600 words.
That gives 5,930 questions: 3,242 to train on, 600 for every choice we make, and 2,088 that stay
locked until the final runs. Articles never cross pools.

## Outcomes

1. **Macro F1**, the average score over the three answers.
2. **Right both ways round:** right as written and with the treatments swapped. Questions that compare
   with a time point are left out.

The rules for the final runs are in [Final runs](#final-runs-written-before-they-start).

## Baseline: job only, on validation

Five runs each, as mean macro F1 ([results/baseline.json](results/baseline.json)).

| Doctors' labels | Whole summary | Right both ways round | Evidence sentence only |
|---|---:|---:|---:|
| 50 | 65.4 | 38.3 | 75.5 |
| 250 | 83.6 | 76.2 | 87.9 |
| 1,000 | 89.1 | 86.8 | 91.0 |

The label maker scores 93.7 on the same questions.

## Pilot rules, written before it ran

- Every version gets three tries on seeds 0 and 1 with 3,000 findings: three first-stage learning rates,
  or for job only, 10, 20 or 40 passes over the human labels.
- The try with the best average of the two outcomes at 250 labels is kept. A try that fails on a seed is
  out. Choosing on those seeds flatters all versions a little, so pilot scores are for decisions, not claims.
- The kept settings then run on seed 2 with 3,000 findings, and on seeds 0 to 2 with 30,000. They are not
  tuned again for 30,000.
- **A skill counts as learned** if, straight after its own block and averaged over seeds, it is at least
  10 points above the untrained model and above word counting
  ([results/shortcuts_full.json](results/shortcuts_full.json)). How much of it is left at the end of the
  first stage is reported beside it.
- The pilot stops the experiment only if skills are not learned, something is broken, or the cost is too
  high. Skills failing to win is not a reason to stop.

## Pilot results, on validation

Three seeds each, chosen settings, 30,000 findings (job only has none). All 114 runs finished. These
are for decisions, not claims. Everything is in [results/pilot.json](results/pilot.json).

| Version | 50 labels: macro F1 | Both ways round | 250 labels: macro F1 | Both ways round |
|---|---:|---:|---:|---:|
| Job first | 91.4 | 91.1 | 93.0 | 92.7 |
| Skills first | 90.0 | 79.1 | 91.5 | 86.6 |
| Skills without "find the sentence" | 90.2 | 81.8 | 90.4 | 87.4 |
| Job only | 74.2 | 61.8 | 85.4 | 80.7 |
| Same text | 71.7 | 51.0 | 84.4 | 76.0 |
| Fake skills | 44.8 | 30.0 | 48.5 | 30.9 |

- All five skills passed the bar for learned. Name the parts then faded, from 91% after its own block to
  57% at the end of the first stage.
- "Find the sentence" is not what makes the skills work: replacing it with more "name the parts" changed
  little.
- Before any human label, job first already scores 91.7, close to the 93.7 of the model that labelled its
  examples. Human labels add little to it. Skills first scores 82.1 at that point.
- The fake questions were learned, with loss near zero, yet that version did far worse than no first stage
  at all. Beating it is a weak test.

## Final runs, written before they start

**Runs.** Five versions (job only, same text, basics only, skills first, job first), 50 and 250 doctors'
labels, 10 repeats: 100 runs. Settings are the pilot's choices, with 30,000 findings, in
[configs/final.toml](configs/final.toml). Basics only takes skills first's settings and gets no tuning of
its own. The repeats use random seeds 3 to 12. Seeds 0 to 2 helped choose the settings, so they are not used.

| Version | First-stage examples | First-stage steps | Steps on 50 labels | Steps on 250 labels |
|---|---:|---:|---:|---:|
| Job only | 0 | 0 | 160 | 640 |
| Same text, basics only, skills first, job first | 150,000 | 4,690 | 40 | 160 |

Job only gets more passes over the doctors' labels because that worked best for it in tuning.

**Questions.** The 2,088 locked questions, from 842 articles. No model here has answered them. Their
labels and articles were used before the runs, in simulations of what the test can catch, and those informed
the number of repeats. The code saves only the answers. Scores are worked out once, after every run is done.

**Main result:** macro F1 at 250 labels, in six comparisons corrected together (Holm). A version **beats**
another when the corrected p-value is below 0.05 and the gap is at least 3 points.

| Claim | Needed |
|---|---|
| Basics help | Basics only beats job only and same text |
| All five skills help | Skills first beats job only and same text |
| The two job lessons beat more practice at naming the parts | All five skills help, and skills first beats basics only |
| Basics alone beat all five | Basics only beats skills first |
| Skills beat labelling the job | All five skills help, and skills first beats job first |
| Labelling the job beats skills | Job first beats skills first |
| No useful gain, for basics or for all five | The top of the 95% interval over job only is below 3 points |
| Otherwise | We cannot tell |

Each comparison is also reported on its own, whichever way it goes. The claims are stronger than single
comparisons: skills first may beat basics only without earning a claim, if it does not also beat job only and
same text.

**Secondary, with no claims:** the same six comparisons for "right both ways round" at 250 labels, and for
both scores at 50 labels. Each group is corrected on its own.

Runs are compared repeat by repeat. Errors come from resampling both articles and repeats, so questions
from one article are treated as linked, with a t distribution because there are few repeats
([src/degrees/stats.py](src/degrees/stats.py)). The analysis is [scripts/analyse.py](scripts/analyse.py),
tested on made-up answers with known gains.

**What 10 repeats can catch**, in simulations of one comparison at the strictest corrected threshold
([results/power.json](results/power.json)). A claim that needs two wins is harder to reach.

| True gain in macro F1 | Counted as a win |
|---|---:|
| None | 0% |
| About 3 points | 46% |
| About 4 points | 90% |
| About 5.5 points | 100% |

In the pilot, skills first was about 6 points above job only. Job first was only 1.4 above skills first, so
that pair will probably end as "we cannot tell".

**Shared trials.** No lesson summary is an article behind a doctors' question. Two papers can still report
one trial, so 87 lesson summaries that share a trial number with any doctors' article were removed
([data/linked_trials.json](data/linked_trials.json)). The full papers were searched, but only 356 of the
842 locked articles give a number, so some links may remain. They would favour every version with a first
stage over job only.

**If something goes wrong**
- A failed run is tried once more with the same settings and code. A run that kills the process counts as
  failed.
- If any run of a repeat is still missing, that repeat is left out for every version, and we say so.
- With fewer than five whole repeats, nothing is claimed.
- No repeats are added after the scores are seen.

**Also reported, without claims:** scores before any doctors' label, the answer built from the model's own
skill answers against its direct answer, how much of each skill is left (on the validation questions), and
the label maker's own score on the locked questions.

**Changed after the pilot, before the locked questions were opened**
- Basics only replaced fake skills. Fake skills did so badly that beating them proves little, and we do
  not know why, so nothing is claimed about it.
- Same text moved from pilot only to the final runs.
- One main score instead of two, and a smallest gap that counts.
- 10 repeats, not 20. The gaps were larger than assumed, and 20 would have cost about $68.
- "Labelling the job beats skills" was added as a claim, because the pilot pointed that way.
- The 87 linked summaries were removed. The pilot was run with them.

## Limits

- It tests one model.
- No version shuffles the skills, so it says nothing about whether their order matters.
- Skills first and basics only are told where the evidence is and job first is not. In the pilot, replacing
  that lesson changed little.
- Both kinds of lesson swap the two treatments in about half of the questions that name both. Job first has about
  twice as many of those, and only it practises turning "up" into "down". That may help it on "right both
  ways round".
- The label maker and one of its checkers are both OpenAI models and may share mistakes. Doctors'
  labels are the main check.
