# An extra check, planned after we saw the results

**This is not part of the locked plan.** The final results were known when it was written, and the locked questions
had already been used and scored. Its rule was fixed and committed before any of its runs began. Every result will
be reported, whichever way it goes. The original results stay as they are.

## Why

In the final runs, job only read the doctors' labels 40 times and every other version read them 10 times. So same
text may have scored low because it had too few passes, which would make skills first look better than it is.

## The runs

Repeats 3 to 12, the same as the final runs, with 50 and 250 doctors' labels. That is 60 runs.

| Name | First stage | Passes over the doctors' labels |
|---|---|---:|
| `same_text_40` | Same text, trained again | 40 |
| `same_text_10` | The same saved weights as `same_text_40` | 10 |
| `job_only_10` | None | 10 |

The original first-stage weights were deleted with the rented machine, so same text's first stage is trained again
with the same code, data, settings and seeds. Only the number of passes differs from `configs/final.toml`. The
locked code does the training and must still match the lock. The settings are in `configs/extra.toml`.

## The rule

**Our claim that skills beat same text stands only if skills first is at least 3 points ahead of `same_text_40` in
macro F1 at 250 labels, with a corrected p below 0.05.**

- **Corrected** means Holm's method over the same six comparisons as the locked plan, with `same_text_40` in place of
  same text. Skills first, basics only, job first and job only keep their original runs.
- The method is the locked one: repeats are paired, and articles and repeats are both resampled.
- **If the rule fails,** we withdraw two claims: "all five skills help", and "the two job lessons beat more practice at
  naming the parts". The locked plan needs skills first to beat same text for both.
- **If the rule passes,** both claims stay as they were. It adds no new claim.

## Does the rerun match the original?

`same_text_10` repeats the original same text runs. It **matches** if its average macro F1 at 250 labels is within
1 point of the original. The rule above uses `same_text_40` either way. If the rerun does not match, we say so beside
the result.

## Also reported, with no claims

- Both scores at 50 and 250 labels for all three versions, and every repeat.
- The six comparisons for the other three outcomes, each group corrected on its own.
- Every version with 10 passes against `job_only_10`, and `job_only_10` against the original job only.
  These p-values are not corrected.

## If something goes wrong

A failed run gets one more try. A repeat with any run missing is left out for every version, and named. Fewer than
five whole repeats means nothing is scored. The runs are scored once, by `scripts/extra_score.py`, after all of them
end. The rental is capped at $15, so a timer deletes the machine after 8.9 hours. If that happens before the runs end,
the whole repeats already copied back are scored under the same rule, if there are at least five, and the missing ones
are named. Repeats run in order from 3 to 12, so which ones finish does not depend on their scores.

## Limits

- Forty passes was the best of three tries for job only. It was never tuned for same text.
- The locked questions have been used before, so this is weaker evidence than the locked results.
- Basics only, skills first and job first still have 10 passes.
