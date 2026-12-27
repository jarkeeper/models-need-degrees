# Plan

## Versions

Each version has a first stage, then trains on the same 50 or 250 doctors' labels.

| Version | First stage |
|---|---|
| Job only | None |
| **Skills first** | Five skills, in order |
| Job first | The job question on the same findings, five times each with different wording |
| Fake skills | Five useless questions of the same shape on the same summaries |

Skills first, job first and fake skills use equal findings, examples and steps. The pilot adds two
more: skills without "find the sentence", and ordinary fill-in-the-blank on the same summaries.

**The five skills:** name the parts, read the statistics, difference or not, direction, find the
sentence. Half of all questions that name both treatments have them swapped.

**Where first-stage labels come from:** gpt-6-luna lists the findings in 25,000 open access trial
summaries. Code makes the p-value labels and the fake skills.

## Human questions

From Evidence Inference 2.0, a question is kept when its label and reasoning are marked valid, the
marked evidence is in the title or abstract, all valid labels agree, and the text is 80 to 600 words.
That gives 5,930 questions: 3,242 to train on, 600 for every choice we make, and 2,088 that stay
locked until the final runs. Articles never cross pools.

## Outcomes

1. **Macro F1**, the average score over the three answers.
2. **Right both ways round:** right as written and with the treatments swapped. Questions that compare
   with a time point are left out.

**Main result, at 250 labels:** skills first against job only, fake skills and job first, on both
outcomes. That is six tests, corrected together. The same six at 50 labels are secondary.

| Claim | Needed at 250 labels |
|---|---|
| Skills help | Beats both job only and fake skills on the same outcome |
| Skills beat labelling the job | Also beats job first on it |
| No useful gain | The top of the interval is below 3 points |
| Otherwise | We cannot tell |

Runs are compared seed by seed, and errors come from resampling articles and seeds. In simulations
([results/power.json](results/power.json)), 10 seeds catch a true 3-point gain in macro F1 about eight
times in ten at the strictest corrected threshold, and a 2-point gain about one time in three. With 20
seeds, a 2-point gain is caught about eight times in ten.

## Limits

- It tests one model.
- No version shuffles the skills, so it says nothing about whether their order matters.
- Skills first is told where the evidence is and job first is not. The pilot measures how much that
  matters.
- The label maker and one of its checkers are both OpenAI models and may share mistakes. Doctors'
  labels are the main check.
