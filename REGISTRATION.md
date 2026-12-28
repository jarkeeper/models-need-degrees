# Registration: do models need degrees?

Written to be pasted into the [OSF](https://osf.io) form "OSF Preregistration", one heading per box. It
describes the final runs only. The pilot was done first and is disclosed below.

## Title

Do models need degrees? Teaching a small medical language model a job's basic skills before the job

## Description

A small language model reads the summary of a medical trial and says whether, compared with treatment B,
treatment A made a result go up, go down, or make no clear difference. We ask whether first teaching the
model five basic skills of that job helps, compared with no first stage, with useless lessons of the same
shape, with ordinary fill-in-the-blank on the same text, and with practising the job itself.

## Hypotheses

With 250 doctors' labels, on macro F1 and on "right both ways round":

1. Skills first beats job only, fake skills and same text.
2. Skills first and job first differ. In the pilot, job first was ahead, so we expect it to win.

All tests are two-sided.

## Has any data been looked at?

Yes, and here is what. The doctors' questions come from a public dataset, Evidence Inference 2.0. We
split them by article into 3,242 to train on, 600 for choices and 2,088 locked. The number of locked
questions, their articles and how often each answer occurs were used to estimate what the test could
catch. No model in this project has answered a locked question. A pilot of 114 runs, plus earlier test
runs, was scored on the 600 choice questions, and it shaped the settings, the number of repeats, the
added comparison with same text and the expectation in hypothesis 2.

The public models we start from may have seen these published summaries. That affects every version alike.

## Design

Five versions, each with 50 and with 250 doctors' labels, 10 repeats each: 100 training runs. Every
version in a repeat gets the same doctors' labels. Skills first, job first and fake skills get equal
findings, examples and steps. Same text gets the same summaries. Repeats use random seeds 3 to 12. Seeds
0 to 2 were used in the pilot and are left out.

| Version | First stage, on 30,000 findings |
|---|---|
| Job only | None |
| Skills first | Name the parts, read the statistics, difference or not, direction, find the sentence |
| Job first | The job question, five times per finding with different wording |
| Same text | Fill-in-the-blank on the same summaries |
| Fake skills | Five useless questions of the same shape |

Model: BioClinical ModernBERT-base. First-stage labels were made by gpt-6-luna from 25,000 open access
trial summaries, none of them from the doctors' dataset. They agreed with an outside check 94% of the time.

## Sample size

2,088 locked questions from 842 articles, and 10 repeats. In simulations at the strictest corrected
threshold, a true gain of about 4 points in macro F1 is caught 92% of the time and about 3 points 49%.

## Outcomes

1. **Macro F1:** the average F1 score over the three answers.
2. **Right both ways round:** the share of questions answered correctly both as written and with the two
   treatments swapped. Questions that compare with a time point are left out.

## Analysis

The difference between skills first and each other version is averaged over repeats, which are paired.
Errors come from resampling articles and repeats 10,000 times, with a t distribution for the interval and
the p-value. The eight tests at 250 labels are the main result, corrected together by Holm's method. The
eight at 50 labels are secondary, corrected separately. The code is written and tested on made-up answers.

| Claim, for each outcome | Needed at 250 labels |
|---|---|
| Skills help | Skills first beats job only, fake skills and same text, each with corrected p below 0.05 |
| Skills beat labelling the job | It also beats job first |
| Labelling the job beats skills | Job first beats skills first |
| No useful gain | The top of the 95% interval over job only is below 3 points |
| We cannot tell if skills help | Neither the first nor the fourth |

## Missing runs and stopping

A failed run is tried once more with the same settings. If a run is still missing, its whole repeat is
left out for every version and named. With fewer than five whole repeats, nothing is claimed. Scores stay
hidden until every run is done, and no repeats are added afterwards.

## Also reported, without claims

Scores before any doctors' label, answers built from the model's own skill answers, how much of each
skill is left, and gpt-6-luna's own score on the locked questions.

## Limits

One model and one job. The order of the skills is not tested. Skills first is shown where the evidence is
and job first is not. In the pilot, replacing that lesson changed little.

## Locked files

Draft: the commit and file hashes are added when the rules are locked.
