# Do models need degrees?

Before a small model learns a hard job, does it help to teach it the job's basic skills first? Or
should the same text, labels and training go straight into the job?

**The job.** Read the summary of a medical trial. Compared with treatment B, did treatment A make a
result go up, go down, or make no clear difference?

**The answer.** Teaching the skills first helped a lot compared with no first stage: 89.5 against 80.6 macro
F1, with 250 doctors' labels. It did not beat practising the job itself on the same findings, which scored
91.8.

**What to read**

- [RESULTS.md](RESULTS.md): every result and its limits.
- [OBSERVATIONS.md](OBSERVATIONS.md): everything else we noticed, and how sure each part is.
- [PLAN.md](PLAN.md): the rules, fixed before the final runs, and the pilot. [REGISTRATION.md](REGISTRATION.md) has
  the same plan in more detail, with the hashes of the locked files. It was not registered with an outside service.
- [EXTRA_CHECK.md](EXTRA_CHECK.md): the rule for one more check, planned after we saw the results.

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
