# Results of the final runs

Scored once, on 29 December 2026, with the rules in [PLAN.md](PLAN.md). All 100 runs finished, none failed
and none was left out. The raw answers were committed before anything was scored. The plan was locked in this
repository and was not registered with an outside service.

## Short answer

**Yes, teaching the skills first helped a lot compared with not teaching anything first. It did not beat
simply practising the job itself.** With 250 doctors' labels, skills first scored 89.5, job only 80.6 and
job first 91.8.

The three basic lessons alone gave about half of that gain over job only: 4.3 of 8.9 points. The two lessons
that together give the job's answer added another 4.6. Even so, "basics help" is not a claim we can make,
because basics only beat same text by 2.92 points and the bar was 3.

## Scores

Average of 10 repeats on 2,088 locked questions, out of 100.

| Version | 250 labels: macro F1 | Right both ways round | 50 labels: macro F1 | Right both ways round |
|---|---:|---:|---:|---:|
| Job first | **91.8** | **91.2** | **91.3** | **90.8** |
| Skills first | 89.5 | 84.1 | 88.3 | 77.4 |
| Basics only | 84.9 | 77.8 | 78.7 | 57.7 |
| Same text | 82.0 | 73.4 | 64.7 | 37.2 |
| Job only | 80.6 | 74.7 | 68.3 | 56.3 |

gpt-6-luna, which made the first-stage labels, scores 92.1 macro F1 on the same questions.

## Main result: macro F1 at 250 labels

A win needs a corrected p-value below 0.05 and a gap of at least 3 points.

| Comparison | Gap in points | 95% interval | Corrected p | Win? |
|---|---:|---:|---:|---|
| Skills first over job only | 8.9 | 6.9 to 11.0 | below 0.0001 | Yes |
| Skills first over same text | 7.5 | 6.0 to 9.1 | below 0.0001 | Yes |
| Skills first over basics only | 4.6 | 3.4 to 5.8 | below 0.0001 | Yes |
| Basics only over job only | 4.3 | 2.7 to 5.9 | below 0.0001 | Yes |
| Basics only over same text | 2.92 | 1.4 to 4.4 | 0.0003 | **No, just under 3 points** |
| Skills first over job first | -2.2 | -3.2 to -1.3 | below 0.0001 | **No. It is behind, by less than 3 points** |

| Claim fixed before the runs | Result |
|---|---|
| All five skills help | **Yes** |
| The two job lessons beat more practice at naming the parts | **Yes** |
| Basics help | Not shown. It needed two wins and got one |
| Basics alone beat all five | No |
| Skills beat labelling the job | No |
| Labelling the job beats skills | Not claimed. Job first was ahead in all 10 repeats, by 1.5 to 3.9 points, but the average gap is under our bar |
| No useful gain, for basics or for all five | No |

## Secondary results, with no claims

Gaps in points, with 95% intervals. Each column was corrected on its own.

| Comparison | Both ways round, 250 labels | Macro F1, 50 labels | Both ways round, 50 labels |
|---|---:|---:|---:|
| Skills first over job only | 9.4 (7.1 to 11.6) | 19.9 (17.5 to 22.4) | 21.1 (18.3 to 23.8) |
| Skills first over same text | 10.7 (8.8 to 12.6) | 23.5 (21.1 to 26.0) | 40.2 (34.7 to 45.6) |
| Skills first over basics only | 6.3 (4.7 to 7.8) | 9.6 (7.5 to 11.6) | 19.7 (15.0 to 24.4) |
| Basics only over job only | 3.1 (1.2 to 5.0) | 10.4 (7.4 to 13.3) | 1.4 (-3.7 to 6.5) |
| Basics only over same text | 4.4 (2.3 to 6.6) | 14.0 (11.2 to 16.8) | 20.5 (14.2 to 26.8) |
| Skills first over job first | -7.1 (-8.5 to -5.7) | -3.0 (-4.2 to -1.9) | -13.4 (-15.6 to -11.2) |

With 50 labels, part of each gap to same text came from its fewer passes over the doctors' labels. See the
[extra check](#extra-check-done-after-we-saw-the-results).

Job first practised with about twice as many swapped questions, so its lead on "right both ways round" may
come from that.

## Also reported, with no claims

- **Before any doctors' label**, job first already scores 91.4 and skills first 78.6. The doctors' labels add
  almost nothing to job first.
- **Learned but not used.** For skills first, the answer built from its own two skill answers scores a little
  better than its direct answer: 80.2 against 78.6 before any doctors' label, 89.7 against 88.3 with 50, and
  90.5 against 89.5 with 250. So a little of what it learned goes unused. The built answer is still below job
  first.
- **Skills left at the end**, on the validation questions, for skills first with 250 labels: name the parts
  68.8, down from 91.8 after its own lesson. The other four are between 93 and 97.

## The check

Two separate sessions of GPT 6.3 Astra got the raw answers and the written definitions, not our code or our
scores, and each wrote its own scoring code ([results/check](results/check)). All 60 averages and all 24
gaps are the same as ours, and so are all eight claims. Each chose its own way of working out the
intervals. So the interval ends differ from ours by up to 0.3 points, and some of the
second session's p-values are larger (at most 0.002 in the main group). No win or claim changes. The check covers the scoring. It
does not cover the training code, the first-stage labels or which questions are in the pools.

## Extra check, done after we saw the results

**This was not part of the locked plan.** We already knew the final results, and the locked questions had been
used once. The rule was committed before any of these runs began (commit `abdd410`, in
[EXTRA_CHECK.md](EXTRA_CHECK.md)). All 60 runs finished, none failed, and they were scored once, on 30 December
2026. The tables above are unchanged.

**Why.** Job only read the doctors' labels 40 times, and every other version read them 10 times. Same text may have
scored low only because it had fewer passes.

**The rule.** Our claim that skills beat same text stands only if skills first is at least 3 points ahead of same
text with 40 passes, in macro F1 with 250 labels, with a corrected p below 0.05.

**Result: the claim stands.** Skills first is ahead by **7.4 points** (5.5 to 9.3, corrected p below 0.0001), and
ahead in all 10 repeats. The original gap was 7.5. No new claim is added.

| Version | Passes | 250 labels: macro F1 | Right both ways round | 50 labels: macro F1 | Right both ways round |
|---|---:|---:|---:|---:|---:|
| Skills first, original | 10 | 89.5 | 84.1 | 88.3 | 77.4 |
| Same text, original | 10 | 82.0 | 73.4 | 64.7 | 37.2 |
| Same text, trained again | 10 | 82.3 | 73.8 | 66.0 | 40.1 |
| Same text, trained again | 40 | 82.1 | 75.5 | 70.9 | 59.1 |
| Job only | 10 | 80.6 | 72.6 | 62.6 | 36.1 |
| Job only, original | 40 | 80.6 | 74.7 | 68.3 | 56.3 |

- **The rerun matches the original.** Same text with 10 passes averages 82.3 against 82.0, inside the 1 point set
  beforehand. It is not an exact copy: single repeats differ by up to 3.6 points with 250 labels and 9.9 with 50.
- **With 250 labels, passes hardly change macro F1:** 0.2 points lower with 40 for same text (-2.2 to 1.8), and no
  change for job only (-1.6 to 1.5). They add about 2 points to "right both ways round" for each.
- **With 50 labels, passes matter.** Forty passes add 4.9 points to same text (1.9 to 7.9) and 5.7 to job only
  (2.3 to 9.1). They add 19.0 and 20.2 points to "right both ways round".
- **So the original 50-label gaps to same text were too big.** Part of them came from the passes:

| Gap in points | Same text, 10 passes (original) | Same text, 40 passes |
|---|---:|---:|
| Skills first, 250 labels, macro F1 | 7.5 (6.0 to 9.1) | **7.4 (5.5 to 9.3)** |
| Skills first, 250 labels, both ways round | 10.7 (8.8 to 12.6) | 8.5 (6.7 to 10.4) |
| Skills first, 50 labels, macro F1 | 23.5 (21.1 to 26.0) | 17.4 (14.1 to 20.7) |
| Skills first, 50 labels, both ways round | 40.2 (34.7 to 45.6) | 18.3 (14.6 to 22.0) |
| Basics only, 250 labels, macro F1 | 2.9 (1.4 to 4.4) | 2.8 (0.9 to 4.6) |
| Basics only, 250 labels, both ways round | 4.4 (2.3 to 6.6) | 2.3 (0.5 to 4.1) |
| Basics only, 50 labels, macro F1 | 14.0 (11.2 to 16.8) | 7.8 (4.6 to 11.1) |
| Basics only, 50 labels, both ways round | 20.5 (14.2 to 26.8) | -1.3 (-7.0 to 4.3) |

Only the bold gap decides a claim. "Basics help" is still not shown: 2.8 is under the bar of 3 as well.

**Limits of this check.** Forty passes was the best of three tries for job only, and was never tuned for same text.
Skills first, basics only and job first were not run with 40 passes. The locked questions had been used before, so this is
weaker evidence than the main result. A second scoring script, written before any of these runs ended, got the same
averages and gaps ([results/check/score_extra.py](results/check/score_extra.py)). Its intervals differ from ours by at
most 0.4 points.

## Limits

- One model, one job, one source of doctors' questions.
- "Difference or not" and "direction" together give the job's answer. The help from all five skills may
  mostly show that practising the job in two halves works.
- Basics only got the settings chosen for skills first and no tuning of its own.
- Job only got no text beyond the doctors' questions. Its gap to the others mixes the extra text with the
  extra labels. Same text is the comparison that separates them.
- The first-stage labels come from one model, gpt-6-luna. About 94% of them passed the check.
- 87 lesson summaries that share a trial number with a doctors' article were removed. Only 356 of the 842
  locked articles give a number, so some shared trials may remain.
- Basics only replaced fake skills after the pilot and before the locked questions were opened.
- Nothing here tests the order of the lessons.

Every score is in [results/final_comparisons.json](results/final_comparisons.json), and every run's answers
are in [results/runs/final](results/runs/final). The extra check is in
[results/extra_comparisons.json](results/extra_comparisons.json) and [results/runs/extra](results/runs/extra).
