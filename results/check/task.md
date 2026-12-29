# Work out these scores yourself

You are checking someone else's results. Write your own scoring code from the definitions here.
Work only inside this folder. Do not look for, open or import any other project, script or result on this computer.
Do not use the network. Write one script, score.py, and run it. Use Python 3 with numpy and scipy
(run it with ./py score.py). Use at most 2 threads. It should finish in about a minute.

## Files
- questions.jsonl: 2,088 questions. id, article, label (the correct answer: up, down or none), time_point (true or false).
- runs/VERSION-LABELS-SEED.json: 100 runs. Versions: job_only, same_text, basics, skills_first, job_first.
  LABELS is 50 or 250. Seeds 3 to 12. "answers" is a list with id, direct, swapped, built.
  direct = the model's answer to the question as written. swapped = its raw answer when treatments A and B
  trade places (not flipped back). built = an answer put together from two other answers.

## Definitions
1. macro_f1 of a run: for each of up, down, none, F1 = 2TP / (2TP + FP + FN) using direct against label.
   Average the three. built_macro_f1 is the same using built.
2. both_ways of a run: leave out time_point questions. The share of the rest where direct equals label AND
   swapped equals the flipped label (up becomes down, down becomes up, none stays none).
3. Average for a version at a label count: the mean of the ten runs' scores.
4. A gap "X - Y": for each seed, X's score minus Y's score. The gap is the mean over the ten seeds.
   Pairs: basics - job_only, basics - same_text, skills_first - job_only, skills_first - same_text,
   skills_first - basics, skills_first - job_first.
5. 95% interval and two-sided p-value for each gap. Questions from one article are linked, and there are only
   ten seeds, so the uncertainty must cover BOTH articles and seeds, keeping pairs matched by seed and by
   question. Resample whole articles (2,000 draws or more) and allow for the seeds, with a correction for
   there being only ten. Choose and describe your own way of doing it.
6. Holm correction over the six pairs, separately within each of four groups:
   macro_f1 at 250 (main), both_ways at 250, macro_f1 at 50, both_ways at 50.
7. Claims, from macro_f1 at 250 only. "X beats Y" = corrected p below 0.05 AND the gap is at least 3.0 points
   (0.03, before any rounding).
   - basics_help: basics beats job_only AND basics beats same_text
   - all_five_skills_help: skills_first beats job_only AND skills_first beats same_text
   - the_job_lessons_beat_more_basics: all_five_skills_help AND skills_first beats basics
   - basics_alone_beat_all_five: basics beats skills_first
   - skills_beat_labelling_the_job: all_five_skills_help AND skills_first beats job_first
   - labelling_the_job_beats_skills: job_first beats skills_first
   - basics_have_no_useful_gain: top of the 95% interval for basics - job_only is below 0.03
   - all_five_skills_have_no_useful_gain: top of the 95% interval for skills_first - job_only is below 0.03

## Also check the files
Every run has all 2,088 questions once, in any order. All answers are up, down or none. No two runs are
identical. All 100 runs are there. Report anything odd.

## Write scores.json, all scores as fractions from 0 to 1, unrounded
{"averages": {"VERSION": {"50": {"macro_f1":, "both_ways":, "built_macro_f1":}, "250": {...}}},
 "gaps": {"macro_f1 at 250": {"X - Y": {"gain":, "low":, "high":, "p":, "p_corrected":}}, "both_ways at 250": {...},
          "macro_f1 at 50": {...}, "both_ways at 50": {...}},
 "claims": {...}, "file_problems": [...]}

Finish with a short plain summary: the claims, any gap that is close to a cutoff, and any problem in the files.
