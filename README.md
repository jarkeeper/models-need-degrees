# Do models need degrees?

Before a small model learns a hard job, does it help to teach it the job's basic skills first? Or
should the same text, labels and training go straight into the job?

**The job.** Read the summary of a medical trial. Compared with treatment B, did treatment A make a
result go up, go down, or make no clear difference?

**Status.** The pilot is done and the rules for the final runs are fixed. The final runs have not been
scored, so there are no findings yet. [PLAN.md](PLAN.md) has the pilot's scores, what will be compared
and what would count as a win.

## What is here

| Path | What it holds |
|---|---|
| `src/degrees/` | Data, labelling, questions, model, training, scoring and statistics |
| `scripts/` | The steps, one file each, with usage at the top |
| `configs/` | One file per set of training runs |
| `results/` | Scores and checks |
| `data/human_questions.json` | Which doctors' questions are in each pool |
| `data/pubmed_ids.json` | Which trial summaries were labelled |

## Run the checks

```bash
uv sync --extra gpu
```

```bash
uv run pytest -q
```

Tests that need the source data skip themselves until it is there. The human questions come from
[Evidence Inference 2.0](https://github.com/jayded/evidence-inference). Copy that repository to
`data/raw/evidence-inference`, then run `uv run python -m degrees.data`.

## What is not here

- **Model weights.** None will be released, from any version.
- **The gpt-6-luna labels**, until OpenAI's rules on publishing them are checked.
- **Summary text**, unless its licence allows it.
