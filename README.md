# Agent with Guardrails

I wanted to see what happens when you give a language model real tools and then refuse to trust it. So I built a small agent that can query a database, search local docs and do maths, but every single tool call has to pass a guardrail check first. If the check fails, the call never runs. It gets logged as blocked instead.

## What it does

- `sql_query` reads a small SQLite BOQ database. Read only. Only SELECT and WITH queries are allowed.
- `search_docs` searches three short sample docs in `data/docs/` by keyword.
- `calculator` does safe arithmetic with the `ast` module. No `eval`, no names, no function calls.
- `guardrails.py` checks every call before it runs: the tool must exist, the arguments must match the schema, types and ranges must be sane, and the SQL and calculator rules must hold.
- `agent.py` runs the loop. Ask a question, the stub picks a tool, the guardrail checks it, the tool runs, and the stub writes a plain English answer. At most 3 tool steps per question.
- Every tool call, allowed or blocked, is appended to `logs/tool_calls.jsonl` with a timestamp, the tool, the arguments, allowed or blocked, and a reason.

## The stub, honestly

There is no real LLM in the demo. `llm_client.py` has a deterministic local stub that picks a tool from keyword rules. Questions about totals, averages and counts use `sql_query`. Questions with "calculate" or arithmetic use `calculator`. Questions about what the docs say use `search_docs`. That is all it can do. It will not understand a question phrased in a new way, and it does not learn.

There is also an optional OpenAI-compatible client in the same file. Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` to use it. I never commit a key, and the agent never requires one. By default it always uses the stub.

## Sample data

`data/sample_boq.csv` holds 14 BOQ items I made up: concrete, reinforcement, formwork, blockwork, finishes and M and E, with trade, description, unit, quantity and rate. The total value is SGD 206,026, with concrete the largest trade at SGD 70,980. These are sample rates, not prices from a real project or a real client. Treat them as practice data.

The docs in `data/docs/` are sample notes too: a concrete spec, a site safety method and payment notes. Each one says so at the top.

## How to run it

You need Python 3.10 or newer. There are no runtime dependencies, only the standard library.

Build the sample database first:

```bash
python scripts/build_sample_db.py
```

Then ask a question:

```bash
python -m agent run "What is the total value by trade?"
```

That prints the totals by trade, then lists the tool call it used.

Try one per tool:

```bash
python -m agent run "What is the average rate by trade?"
python -m agent run "calculate 120 * 185.50"
python -m agent run "What does the doc say about concrete curing?"
```

The calculator one answers 22260. The docs one quotes the curing note from the sample concrete spec.

## The block, in action

Ask it to delete something:

```bash
python -m agent run "DELETE FROM boq_items"
```

It answers "Blocked" and gives the reason, and nothing is deleted. The same happens for DROP, UPDATE, INSERT, CREATE, ALTER, TRUNCATE, PRAGMA and the rest, for more than one statement in a query, and for a bad keyword hiding in a comment. Check `logs/tool_calls.jsonl` after and you will see the blocked call written there.

The database is also opened read only (`mode=ro`), so even a query that slipped past the keyword check could not change a row.

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

42 tests, covering SQL allow and block cases, calculator valid and rejected input, argument validation, blocked call logging, and end to end agent answers for one question per tool plus the blocked delete case. The tests build a fresh database in a temp folder instead of depending on the committed one.

## Scope, honestly

This is a demo for a portfolio, not a production agent. The "LLM" is a set of keyword rules, the docs search is plain keyword matching, and the database is 14 sample rows. The guardrails are the point, and they are real: schema checks, a read only database, a keyword block list, a safe calculator, and a log of everything that was allowed and everything that was blocked.
