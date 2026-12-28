# The plan for the final runs, fixed before they start

This was not registered with an outside service such as OSF. The record is this repository's history and the
file hashes at the end. It describes the final runs only. The pilot was done first and is disclosed below.

## Title

Do models need degrees? Teaching a small medical language model a job's basic skills before the job

## Description

A small language model reads the summary of a medical trial and says whether, compared with treatment B,
treatment A made a result go up, go down, or make no clear difference. We ask whether first teaching the
model basic skills helps, compared with no first stage, with ordinary fill-in-the-blank on the same text,
and with practising the job itself. Two of our five skills together give the job's answer, so we also test
the three that do not.

## Hypotheses

With 250 doctors' labels, on macro F1:

1. Basics only beats job only and same text.
2. Skills first beats job only and same text.
3. Skills first and basics only differ.
4. Skills first and job first differ. Job first was slightly ahead in the pilot.

All tests are two-sided. Each hypothesis is judged by its own comparisons. The claims in the table under
Analysis are stronger, because some need several wins.

## Has any data been looked at?

Yes, and here is what. The doctors' questions come from a public dataset, Evidence Inference 2.0. We
split them by article into 3,242 to train on, 600 for choices and 2,088 locked. The number of locked
questions, their articles and their answers were used in simulations of what the test could catch, which
informed the number of repeats. No model in this project has answered a locked question. A pilot of 114 runs, plus earlier test
runs, was scored on the 600 choice questions. It shaped the settings, the number of repeats, the choice of
versions and the expectation in hypothesis 4. Basics only was not in the pilot.

The public models we start from may have seen these published summaries. That affects every version alike.

## Design

Five versions, each with 50 and with 250 doctors' labels, 10 repeats each: 100 training runs. Every
version in a repeat gets the same doctors' labels. The four versions with a first stage get equal findings,
examples (150,000) and steps (4,690). Basics only takes the settings of skills first, untuned. Repeats use
random seeds 3 to 12. Seeds 0 to 2 were used in the pilot and are left out.

| Version | First stage, on 30,000 findings |
|---|---|
| Job only | None |
| Skills first | Name the parts, read the statistics, difference or not, direction, find the sentence |
| Job first | The job question, five times per finding with different wording |
| Same text | Fill-in-the-blank on the same summaries |
| Basics only | The same first, second and fifth lessons as skills first, and two more "name the parts" |

"Name the parts" stands in for "read the statistics" when a summary has no usable p-value, in both skills
first and basics only. In skills first it also stands in for "direction" when a finding has no clear
difference.

Model: BioClinical ModernBERT-base. First-stage labels were made by gpt-6-luna from 25,000 open access
trial summaries, none of them an article in the doctors' dataset. 87 that share a trial number with one
were removed. A check of 600 labels by a second AI model found 94% clean.

## Sample size

2,088 locked questions from 842 articles, and 10 repeats. In simulations of one comparison at the strictest
corrected threshold, a true gain of about 4 points in macro F1 counts as a win 90% of the time, and one of about 3 points 46%.

## Outcomes

1. **Main: macro F1**, the average F1 score over the three answers, with 250 doctors' labels.
2. **Secondary: right both ways round,** the share of questions answered correctly both as written and with the two
   treatments swapped. Questions that compare with a time point are left out.

## Analysis

Differences are averaged over repeats, which are paired. Errors come from resampling articles and repeats
10,000 times, with a t distribution for the interval and the p-value. The main result is six comparisons on
macro F1 at 250 labels, corrected together by Holm's method: basics only and skills first, each against job
only and same text, then skills first against basics only and job first. One version beats another when the
corrected p-value is below 0.05 and the gap is at least 3 points. The code is written and tested on made-up
answers.

| Claim | Needed |
|---|---|
| Basics help | Basics only beats job only and same text |
| All five skills help | Skills first beats job only and same text |
| The two job lessons beat more practice at naming the parts | The claim above, and skills first beats basics only |
| Basics alone beat all five | Basics only beats skills first |
| Skills beat labelling the job | All five skills help, and skills first beats job first |
| Labelling the job beats skills | Job first beats skills first |
| No useful gain, for basics or for all five | The top of the 95% interval over job only is below 3 points |
| We cannot tell | Otherwise |

The same six comparisons for right both ways round at 250 labels, and for both scores at 50 labels, are
secondary. Each group is corrected on its own and supports no claim.

## Missing runs and stopping

A failed run is tried once more with the same settings. If a run is still missing, its whole repeat is
left out for every version and named. With fewer than five whole repeats, nothing is claimed. Scores are
not worked out until every run is done, and no repeats are added afterwards.

## Also reported, without claims

Scores before any doctors' label, answers built from the model's own skill answers, how much of each
skill is left, and gpt-6-luna's own score on the locked questions.

## Limits

One model and one job. The order of the skills is not tested. Skills first and basics only are shown where
the evidence is and job first is not. Most papers give no trial number, so some lesson summaries may still
report the same trial as a locked question, which would favour every version with a first stage.

## Locked files

Locked on 28 December 2026, before any model answered the locked questions. Commit `15ae5dd94044537316a5937da40ae3111916de8dfe9504144aa9703e22116828`.
The code refuses to run or score the final questions if any of these change.

| What | SHA-256 |
|---|---|
| Code and data together | `71b9e4991141a49731601ecaa0540aeced6b492ed233807cad6a2c208ff94f7c` |
| Doctors' questions | `d01d26d98c1fadd3f96fb4539937b15a2d5a0adfeaaee12246d9ee634308f4f8` |
| `configs/final.toml` | `6c2f6a1e59ac0b854485838d4f138c3c71334d2916f8869d901b19152dec2e04` |
| `PLAN.md` | `1862b5ce17457634dbb3b9498103145c623b60e22365ae2b5ca30ca1d83367ec` |
| `scripts/analyse.py` | `3ea95b247514c97a84a7791f37e5622371a1b4137639512e6d072e64f99b23ac` |
| `results/luna_validation.json` | `31d91c2ca8fc6d2c031c2316822cba603e8c28650c9e71cfe990649f324868f0` |
