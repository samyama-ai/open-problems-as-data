# Reproducing the open-problems-as-data papers

This repository backs two papers:

- *Rebuilding a Field's Open-Problem Catalog from the Literature: A Two-Layer Knowledge Graph,
  and Why Status Must Stay Proposed* — arXiv:2610.39641v1 (the full version, "paper29" below).
- *Open Problems as Data: Toward Living, Queryable Knowledge Graphs of a Research Field* —
  ICDE 2027, Data Engineering Future Technologies track, vision ("paper28" below).

Both were written against tag `v1.0-paper29`, commit `98bcb1c`. Every measured number in them
resolves to one of three result files committed in [`benchmarks/results/`](benchmarks/results/),
never typed in by hand.

## Quick check (no API keys, under a second)

```bash
git clone https://github.com/samyama-ai/open-problems-as-data.git
cd open-problems-as-data
./run.sh
```

`run.sh` needs only `bash`, `sha256sum`, `git` and Python 3.10+ (standard library; checked
with 3.12). It:

1. checks the three result files against [`SHA256SUMS`](SHA256SUMS), so a changed input is caught
   before anything runs;
2. runs `python3 scripts/paper_numbers.py`, which
   - recounts the hand check (paper29 Tables VII and VIII, the hand-check rows of paper28 Table I)
     from the 41 per-verdict records in `verdict-handcheck.json`, rather than copying the stored
     totals;
   - computes every share, sum and difference the papers print (grounded share, ontology shares,
     unlinked people, unmatched papers, token millions, snapshot MB, the 3,856 graded links, the 104
     ideas) from its component counts;
   - checks 47 consistency rules before writing anything — the stored hand-check totals, patterns
     and mean confidences against the records, every `solves`/`refutes` verdict the status check
     produced against the records hand-checked (all of them, not a sample), the bridge, query,
     verdict, grounding, ontology, idea and cost breakdowns against their totals — and exits
     non-zero if any disagrees;
   - writes [`benchmarks/results/paper-numbers.json`](benchmarks/results/paper-numbers.json), laid
     out by the table each number appears in;
3. fails unless `paper-numbers.json` comes out byte-for-byte as committed.

| Input (in `benchmarks/results/`) | Feeds |
|---|---|
| `dbms-v1-vs-v3.json` | the Databases column of paper29 Tables II, IV, V, VI and X, the DB rows of Table III, the non-regression result (47 of 47) and the V1-limited outcomes; the DBMS column of paper28 Table I |
| `ai-v1-vs-v3.json` | the AI column of paper29 Tables II, IV, V, VI and X, the AI rows of Table III, Table IX (ontology grounding), the non-regression result (34 of 35, 26 + 8) and the V1-limited outcomes; the AI column of paper28 Table I |
| `verdict-handcheck.json` | paper29 Table VII (9 correct / 30 partly / 2 wrong of 41; 1 of 7 `solves` correct), Table VIII (failure patterns, e.g. 9 "methods fail") and the mean-confidence figures in the prose; the hand-check rows of paper28 Table I |

Every number in the bodies of paper29 Tables II–X and paper28 Table I appears in
`paper-numbers.json`.

## How the data is pinned

- **Code and results**: tag `v1.0-paper29` (commit `98bcb1c`). The three result files are
  unchanged since that commit, and `SHA256SUMS` pins them.
- **Catalogs**: the exact commits each run used are recorded in the result files themselves
  (`source` in `dbms-v1-vs-v3.json` and `ai-v1-vs-v3.json`): `samyama-ai/dbms_research` @
  `5fff7f7` with `samyama-ai/dbms-research-kg` @ `78c1486`, and `samyama-ai/ai_research` @
  `a02e87b` with `samyama-ai/ai-research-kg` @ `4742747`.
- **Vocabularies**: not redistributed; `vocab/resources.yaml` carries each publisher's URL with a
  sha256, and `vocab/fetch_vocab.py` verifies against it.

## Unit tests

With the dependencies in [`pyproject.toml`](pyproject.toml) installed (for example `uv sync`),
`pytest` runs 37 unit tests of the pipeline code, offline. They are not part of `run.sh` because
they need those dependencies and check no paper number.

## What the quick check does not re-run

- **The pipeline.** The result files summarise two full builds (Databases run 2026-10-20, AI run
  2026-10-23): an OpenAlex harvest, four model stages, a graph build in a Samyama engine and the
  benchmark queries against it. Re-running needs the model and OpenAlex API keys, Docker and the
  catalog exports; see [`README.md`](README.md) ("Run it"). The model outputs vary and OpenAlex
  keeps changing, so a re-run is expected to land near the committed numbers, not on them; the
  committed files are the record the papers report.
- **The raw run files.** The per-call model logs, cached OpenAlex responses and per-query bench
  files (`runs/`) are not published — they are large and hold third-party abstracts. So the values
  the summaries read off those runs (graph sizes, bridge counts, verdict counts, token usage, the
  answers to the V1 and V3 queries) cannot be re-derived here; `run.sh` checks that they are
  internally consistent and that the papers' tables follow from them, nothing more. The `where`
  fields in `dbms-v1-vs-v3.json` and `source.files` in `ai-v1-vs-v3.json` name, where recorded, the
  run files the values came from.
- **Judgements.** The hand-check judgements are one LLM-assisted reviewer's reading, not
  independent domain experts; `run.sh` recounts them, it does not re-judge. The improvement
  grades for the V1-limited questions (better, mixed, unchanged) are likewise the authors'
  reading of the returned rows; no automatic checker covers them.
- **Prose figures not stored as fields.** "No `refutes` verdict (0 of 34) disproves an open
  problem" and "5 of the 8 correct AI `refutes` are on problems whose statement names the claim"
  are readings of the records in `benchmarks/verdict-handcheck.md`; the 34 and the 8 are counted
  by `run.sh`, the 0 and the 5 are not. The length range of the AI problem statements comes from
  the catalog, not from this repository.
- **The 8,769 count.** The first Databases build's "papers the catalog cites" figure is quoted
  from that build's run report; the build no longer exists, and both papers say it could not be
  recomputed. `run.sh` carries it through unchanged.
