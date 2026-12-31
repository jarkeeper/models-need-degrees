# Observations

Everything we saw in this project, in one place, so a report can be written from it later.
[RESULTS.md](RESULTS.md) is the official result and [PLAN.md](PLAN.md) has the rules. If this file ever
disagrees with them, they are right.

**How sure is each observation?** Each section carries one of these labels.

| Label | Meaning |
|---|---|
| **Claim** | Fixed before the final runs, and it passed. A report may state it as a finding |
| **Secondary** | Planned before the final runs, but supports no claim |
| **Unplanned** | Worked out after the scores were seen. A pattern to describe, not a finding |
| **Pilot** | Three repeats or fewer on the validation questions. Used for decisions only |
| **Extra check** | Planned after the final scores were seen, with its rule fixed before its runs began |
| **Guess** | Our explanation. Not tested |

Unless a line says otherwise, scores are macro F1 out of 100, averaged over 10 repeats on the 2,088 locked
questions. "Swap score" means right both ways round: right as written, and right with the two treatments
swapped.

## 1. The short version

1. **Did it work?** Half. Skills first beat no early lessons by 8.9 points, but did not beat practising the
   job itself, which was 2.2 points ahead.
2. **Do models need degrees?** On this job, no. On-the-job training did at least as well. A "degree" was
   still far better than no early training.
3. **The surprise.** Practising the job on gpt-6-luna's labels gave 91.4 before the model saw a single
   doctors' label. luna itself scores 92.1.

| Early lessons | 250 doctors' labels | Swap score | 50 doctors' labels | Swap score | No doctors' labels |
|---|---:|---:|---:|---:|---:|
| Job first | **91.8** | **91.2** | **91.3** | **90.8** | **91.4** |
| Skills first | 89.5 | 84.1 | 88.3 | 77.4 | 78.6 |
| Basics only | 84.9 | 77.8 | 78.7 | 57.7 | 19.5 |
| Same text | 82.0 | 73.4 | 64.7 | 37.2 | 40.4 |
| Job only (none) | 80.6 | 74.7 | 68.3 | 56.3 | not measured |

## 2. What we expected, and what happened

| Expected | When we said it | What happened |
|---|---|---|
| Skills first and job first roughly tie | Before any run, not recorded here | Skills first was behind in all 10 repeats, by 1.5 to 3.9 points. Under our 3-point bar, so no claim either way |
| That pair ends as "we cannot tell" | After the pilot | Right. The gap is clear of zero but too small to count under our rules |
| Skills do best on the swap score | Before any run, not recorded here | **Wrong against job first**, which led by 7.1. Right against job only (9.4 ahead) and same text (10.7 ahead) |
| Skills first is about 6 points above job only | After the pilot | It was 8.9 |
| Beating fake skills would be a useful test | Before the pilot, not recorded here | Wrong. Fake skills did so badly that beating them proves little, so basics only replaced them |

"Not recorded here" means it was an informal expectation that was never committed to this repository. A report
should not present those three as predictions. The two "after the pilot" ones are in [PLAN.md](PLAN.md).

## 3. What we can claim

**Claim.** Both use macro F1 with 250 doctors' labels, and needed a corrected p-value below 0.05 and a gap of
at least 3 points.

- **All five skills help.** 8.9 points over job only (95% interval 6.9 to 11.0) and 7.5 over same text (6.0
  to 9.1). Ahead in all 10 repeats against each.
- **The two job lessons beat more practice at naming the parts.** Skills first is 4.6 points over basics
  only (3.4 to 5.8), ahead in all 10 repeats.

**Extra check.** Both claims need skills first to beat same text, which had fewer passes over the doctors' labels
than job only. With 40 passes for same text, skills first still leads by 7.4 points (5.5 to 9.3), in all 10
repeats. The rule for this was fixed after the final scores were known, so say so. It adds no new claim.

**What we cannot claim**

- **Basics help.** They beat job only by 4.3 points (2.7 to 5.9), but beat same text by only 2.92 (1.4 to
  4.4). The bar was 3. This is a near miss, not evidence that basics do nothing.
- **Job first beats skills first.** 2.2 points ahead (1.3 to 3.2), which is under the bar. It is not a tie
  either: job first led in all 10 repeats.
- **Skills beat labelling the job.** The gap points the other way.

**How much of the gain comes from the basics?** It depends on the comparison, so give both:

| Measured against | All five skills | Basics alone | Share |
|---|---:|---:|---:|
| Job only (no extra text or labels) | 8.9 | 4.3 | about half |
| Same text (same summaries, no labels) | 7.5 | 2.9 | about two fifths |

Same text is the fairer one, because job only never saw the extra summaries.

## 4. Fewer doctors' labels make early lessons matter more

**Secondary**

- Skills first beats job only by 19.9 points with 50 labels, and by 8.9 with 250.
- Job first loses almost nothing with 50 labels: 91.3 against 91.8.
- Skills first with **50** labels (88.3) scores above job only with **250** (80.6). We did not test this pair.
- Basics only beats job only by 10.4 points with 50 labels, but its swap score is no better: 1.4 points, with
  an interval from -3.7 to 6.5, and ahead in only 6 of 10 repeats.

**Unplanned**

- With 50 labels, same text (64.7) scored below job only (68.3), and its swap score was far lower (37.2
  against 56.3). Do not read this as "reading the text hurts". Job only got 160 steps on those labels and
  every other version got 40, because that suited each best in tuning.

**Extra check** ([RESULTS.md](RESULTS.md#extra-check-done-after-we-saw-the-results))

- **The number of passes explains that.** With 40 passes each, same text (70.9) is no longer below job only (68.3).
  With 10 each, it is 66.0 against 62.6. Neither gap is clear of zero.
- **With 50 labels, 40 passes help both a lot**, mostly on the swap score: 19.0 points for same text and 20.2 for
  job only. With 250 labels they hardly change macro F1.
- So the original 50-label gaps to same text were too big. Skills first leads it by 17.4, not 23.5, and by 18.3 on
  the swap score, not 40.2. Basics only no longer leads it on the swap score (-1.3, from -7.0 to 4.3).
- We did not run skills first, basics only or job first with 40 passes, so we do not know if they would gain too.

## 5. Before any doctors' label

**Secondary**

- Job first scores 91.4 with no doctors' labels. 250 of them add 0.4 points.
- Skills first scores 78.6. 50 labels take it to 88.3, and 250 to 89.5.
- Its swap score starts at 43.5 and reaches 84.1 with 250 labels.

**Unplanned**

- **Doctors' labels lift skills first and make its repeats alike.** With 50 labels every repeat rose, by 3.5
  to 28.5 points, or 9.7 on average. The spread (standard deviation) fell from 7.1 points to 0.8. Most of
  that early spread is one low repeat at 59.8. The other nine ran from 76.3 to 85.1, a spread of 2.8. The low
  one reached 88.3 with 50 labels, in line with the rest.
- **Basics only answers "no clear difference" 99.5% of the time** before it sees a doctors' label. It was
  never taught to answer the job question, so its 19.5 means "always gives the same answer", not "worse than
  guessing at medicine".
- More early training also makes runs more alike. With 250 labels the spread is 2.1 points for job only, 1.0
  for same text and basics only, 0.6 for skills first and 0.5 for job first.

**Guess.** The skills hold most of what the job needs, and a few real examples teach the model how to put
them together for this exact question.

## 6. What kinds of mistakes each version makes

**Unplanned.** With 250 doctors' labels. Average mistakes per run, out of 2,088 questions
([results/describe.json](results/describe.json)). The last column is out of the 2,014 that do not compare with a
time point.

| Version | All mistakes | Opposite direction | Said there was a difference, there was none | Missed a real difference | Right, but fails the swap |
|---|---:|---:|---:|---:|---:|
| Job only | 400 | 168 | 149 | 82 | 128 |
| Same text | 372 | 139 | 138 | 95 | 182 |
| Basics only | 310 | 133 | 113 | 64 | 153 |
| Skills first | 214 | 90 | 71 | 54 | 122 |
| Job first | 169 | 61 | 58 | 50 | 28 |

- **Direction is the main difference between the top two.** Skills first makes about 45 more mistakes than
  job first, and about 29 of those are "up" for "down" or the reverse.
- **The swap is the biggest gap.** Skills first gets about 122 questions right as written, then fails when
  the treatments trade places. Job first does that about 28 times.
- Skills first's answers agree with themselves after a swap 89.6% of the time, right or wrong. Job first's do
  97.1% of the time.
- Compared with same text, basics cut mistakes about whether there is a difference (233 to 178) far more than
  mistakes about direction (139 to 133). That fits what they teach: the p-value lesson is about differences,
  and no basic lesson is about direction. Compared with job only, they cut both by about a fifth.

**Guess.** Job first practised with about twice as many swapped questions, and it is the only version that
practised turning "up" into "down". That may explain much of its swap lead. We did not run a version that
evens this out.

## 7. Does job first pick up luna's mistakes?

**Unplanned.** No version saw luna's answers to these questions. So this asks whether learning from luna's
labels on other summaries passed on its habits. luna disagrees with the doctors on 164 of the 2,088 questions.

| On those 164 questions, with 250 labels | Gives luna's answer | Gives the doctors' answer |
|---|---:|---:|
| Job only (never saw luna's labels) | 27.8% | 61.3% |
| Same text (never saw luna's labels) | 27.8% | 62.0% |
| Basics only | 28.1% | 60.2% |
| Skills first | 30.3% | 60.2% |
| Job first | 32.6% | 60.8% |

- Job first gives luna's answer about 5 points more often than the two versions that never saw its labels. It
  was higher than job only in 9 of 10 repeats and than same text in all 10. So it may have picked up some of
  luna's habits, but most of the overlap is there without them. No interval was worked out.
- It makes about as many mistakes as luna, 169 against 164, but about 105 of them are on questions luna got
  right.
- We have not read these 164 questions. Some may be mistakes in the doctors' labels.

## 8. What happened to each skill

**Secondary.** Scores on skill questions made from the validation questions, for skills first. Lessons ran in
this order.

| After | Name the parts | Read the statistics | Difference or not | Direction | Find the sentence |
|---|---:|---:|---:|---:|---:|
| No lessons | 35.3 | 49.6 | 59.7 | 56.3 | 18.9 |
| 1. Name the parts | **91.8** | 63.9 | 59.9 | 59.0 | 25.1 |
| 2. Read the statistics | 86.3 | **100.0** | 69.4 | 58.6 | 43.5 |
| 3. Difference or not | 86.6 | 97.6 | **94.4** | 58.7 | 50.6 |
| 4. Direction | 68.5 | 93.9 | 79.1 | **94.5** | 35.6 |
| 5. Find the sentence | 58.1 | 87.4 | 86.9 | 93.7 | **97.9** |
| 250 doctors' labels | 68.8 | 93.3 | 94.6 | 94.6 | 96.8 |

- **Every skill was learned**, straight after its own lesson.
- **The first skill faded most.** Name the parts fell from 91.8 to 58.1 by the end of the lessons. The biggest
  single drop, 18 points, came during the direction lesson.
- **The doctors' labels brought some skills back**, with no skill questions asked: difference or not rose from
  86.9 to 94.6, and name the parts from 58.1 to 68.8.

**Unplanned**

- **Job first got the best score without having all the skills.** It scores only 43.0 on name the parts and
  49.1 on find the sentence, yet it is best at the job. This is evidence against the idea that a model must
  master the parts to do the whole. One caution: it never saw questions in that form, so low scores may partly
  mean an unfamiliar question.
- **Practising the job taught some skills anyway.** Without a lesson on them, job first reached 93.1 on
  difference or not, 85.7 on direction and 88.7 on read the statistics by the end of its first stage.
- Reading the same text taught none of the five skills. Its scores stayed where they started.
- Basics only lost "difference or not" during its lessons, from 59.7 to 50.0, which is guessing.

## 9. Learned, but not fully used

**Secondary.** We built an answer from the model's own replies to "difference or not" and "direction", and
compared it with its direct answer.

| Skills first | Direct answer | Built from its skills | Gap |
|---|---:|---:|---:|
| No doctors' labels | 78.6 | 80.2 | 1.6 |
| 50 labels | 88.3 | 89.7 | 1.5 |
| 250 labels | 89.5 | 90.5 | 1.0 |

- The built answer was ahead in 7 of 10 repeats with no labels, all 10 with 50, and 9 with 250. So a little of
  what it learned goes unused. No interval was worked out for these gaps.
- The built answer still does not reach job first.
- For every other version the built answer is worse than the direct one.

## 10. Seen in the pilot

**Pilot.** Validation questions, seeds 0 to 2, some of which helped choose the settings.

- **More findings helped both main versions.** From 3,000 to 30,000 findings, with 250 labels: skills first
  88.0 to 91.5, job first 90.1 to 93.0, same text 84.2 to 84.4.
- **Pointing at the evidence is not why skills work.** Replacing "find the sentence" with more "name the
  parts" changed little: 90.4 against 91.5 with 250 labels, 90.2 against 90.0 with 50.
- **Fake skills scored far lower.** Five useless questions of the same shape gave 48.5, against 85.4 for no
  early lessons at all. The model did learn to answer them. We do not know why it did so badly, and we have not
  ruled out a fault in that version. Nothing should be concluded from it.
- **Skills may replace a lot of doctors' labels.** Skills first with 50 labels scored 90.0. An earlier run of
  job only with 1,000 labels scored 89.1 on the same questions. The settings differ, so this is only a hint.
- **Finding the evidence is part of the difficulty.** Given only the evidence sentence, job only scored 87.9
  with 250 labels, against 83.6 with the whole summary.

## 11. Observations about the labels

- luna matched the doctors on 94.0% of 600 validation questions and 92.1% of the 2,088 locked ones.
- **The first prompt was not good enough**, at about 86% right. One correction was allowed, and the new prompt
  passed: 97.0% clean on 237 findings, then 94.2% on 600 random findings from the full set (92.0 to 95.8).
- **The most common problem left** is a direction given when the summary only says a result "improved".
- luna found 67,814 usable findings in 20,105 of the 25,000 summaries.
- Counting words cannot answer the job question (33%, the same as guessing), but gets 79% on "find the
  sentence". That skill counts as learned only because the model reached 97.9%.
- The checker, GPT 6.3 Astra, is also an OpenAI model and may share luna's mistakes. Doctors' labels are the
  only independent human check. A person approved 89 of the checker's answers after seeing them, which is not
  an independent check.

## 12. Observations about running it

- All 100 final runs finished, with no second tries. The pilot was 114 runs and the baseline 30.
- luna cost $7.43 in total. The rented GPU cost about $64 for the plan and about $11 for the extra check, worked
  out from hours, not from a bill.
- The extra check was 60 more runs, with no second tries. Training same text again gave a close average (82.3
  against 82.0) but not the same answers: 90.8% agreed with 250 labels, and 82.3% with 50.
- The first stage took about half an hour per run. Training on the doctors' labels took one to three minutes.
- Two separate Codex sessions got the same 60 averages, 24 gaps and 8 claims from the raw answers. They
  checked the scoring only.

## 13. What changed along the way

Say all of these in any report.

- Basics only replaced fake skills after the pilot, before the locked questions were opened.
- Same text moved from pilot only to the final runs.
- Two main scores became one, with a smallest gap that counts.
- 10 repeats, not 20, because of cost and because the pilot gaps were larger than assumed.
- "Labelling the job beats skills" was added as a claim, because the pilot pointed that way.
- 87 summaries sharing a trial number with a doctors' article were removed. The pilot was run with them.
- The plan was locked in this repository. It was not registered with an outside service.
- An extra check on passes over the doctors' labels was added after the final scores were seen.

## 14. Limits

- One small model (BioClinical ModernBERT-base), one job, one source of doctors' questions.
- "Difference or not" and "direction" together give the job's answer. So part of the skills gain may be job
  practice in two halves.
- Basics only got the settings chosen for skills first, with no tuning of its own.
- Job only never saw the extra summaries, so its gap to the others mixes extra text with extra labels.
- Skills first and basics only are shown where the evidence is. Job first is not.
- Some lesson summaries may still report the same trial as a locked question. That would help every version
  except job only.
- Nothing here tests the order of the lessons.

## 15. Wording to use in the report

| Do not write | Write |
|---|---|
| Skills first and job first tied | Job first was 2.2 points ahead in all 10 repeats, under the 3-point gap we required |
| Job first won | As above. No claim is made |
| Basics do not help | Basics only missed our bar by one comparison, 2.92 against 3 |
| Basics give half the gain | About half against job only, about two fifths against same text |
| Small models beat large ones | The small model came close to its teacher on this job: 91.8 against 92.1 |
| Doctors' labels are not needed | They added 0.4 points to job first here, and were needed to check everything |
| Skills first beat same text by 23.5 points with 50 labels | It led by 17.4 once same text had 40 passes, in an extra check done after the results |
| Registered in advance | Fixed in advance in this repository, not registered elsewhere |

## 16. Questions this leaves open

1. Would skills first catch up on the swap score if it practised as many swapped questions as job first?
2. Why did fake skills score so low? Is it a real effect or a fault?
3. Is job first still ahead when the teacher's labels are worse?
4. Does the order of the lessons matter, given that the first skill fades most?
5. Does mixing the lessons, or keeping some skill practice to the end, stop that fading?
6. Who is right on the 164 questions where luna and the doctors disagree?
7. Does any of this hold for another model or another job?

## 17. Where each number comes from

| Sections | File |
|---|---|
| 1 to 5, 8, 9 | [results/final_comparisons.json](results/final_comparisons.json) |
| 5 to 7 (unplanned) | [results/describe.json](results/describe.json), made by [scripts/describe.py](scripts/describe.py) |
| Extra check | [results/extra_comparisons.json](results/extra_comparisons.json), made by [scripts/extra_score.py](scripts/extra_score.py) |
| 10 | [results/pilot.json](results/pilot.json), [results/baseline.json](results/baseline.json) |
| 11 | [results/luna_locked.json](results/luna_locked.json), [luna_validation](results/luna_validation.json), [luna_labels](results/luna_labels.json), [codex_check](results/codex_check.json), [codex_try](results/codex_try.json), [codex_pilot](results/codex_pilot.json), [shortcuts_full](results/shortcuts_full.json) |
| Codex check | [results/check](results/check) |

Section 7 needs luna's own answers, which are not in this repository, so a reader cannot rebuild it. Some
figures are not in a result file and were worked out from the raw answers: how many repeats rose and by
how much in section 5, how many repeats were ahead in sections 7 and 9, and the spread without the low repeat.

**Still to do before a report cites earlier studies:** read each one. The notes gathered at the start of the
project have not been checked, so no number from them appears here.
