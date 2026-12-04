---
name: run-bench
description: Run the part-designer benchmark. Hands each case in bench/cases/ to the part-designer subagent, grades its FreeCAD models with bench/grade.py, and writes a results table to bench/results/. Use only when the user types /run-bench.
argument-hint: "[case_id ...]  (default: all cases)"
disable-model-invocation: true
---

# Run the part-designer benchmark

You are the proctor. You give the agent each case exactly as written, don't help, and
grade what it produces. The benchmark measures single-shot ability: the subagent gets one
prompt and no follow-ups.

Paths: FreeCAD Python is `"/c/Users/lukew/AppData/Local/Programs/FreeCAD 1.1/bin/python.exe"`
(written as `$FC` below). Cases: `bench/cases/*.toml`. Agent output: `bench_out/<id>/` (gitignored).

## 1. Prepare

- Cases: the ids in ARGUMENTS, else every file in bench/cases/ in file-name order.
- Sanity-check the answer key: `uv run python bench/reference.py`. It must print OK for
  every case. If not, stop and tell the user: the key is wrong, not the agent.
- Note `git rev-parse --short HEAD` and whether the tree is dirty (agent and skill files
  are part of what's being measured).
- For each case, delete `bench_out/<id>/` so no earlier attempt is left.

## 2. Run each case, one at a time

Run the cases **sequentially**: the build123d MCP session is shared, so parallel agents
would clobber each other's reference geometry.

From the case file, use only `id`, `spec`, `[params]` and `required_features`. Never pass
on `[expected]` or `[edit]`. Launch `part-designer` with this prompt (fill the braces):

```
Benchmark run. Build this part to the spec below as a workable FreeCAD model, following
your normal method (reference, FreeCAD script, check, edit test, render).

Part name: {id}

{spec}

Required PARAMS keys and nominal values (use exactly these names and values, with these
types: float = mm, int = count, str = quantity with unit):
{params as a Python dict literal}

Required PartDesign feature types: {required_features}
Choose your own edit-test values (as you normally would).

Benchmark rules (these override CLAUDE.md and your agent file where they differ):
- Write your script to bench_out/{id}/{id}.py and run it with CADPLAY_EXPORTS set to
  bench_out/{id} so its outputs land there, not in exports/.
- Put your render and any scratch files in bench_out/{id}/. Don't write renders/ or NOTES.md.
- You may import freecad/fc_common.py and read the freecad/ examples, but don't modify
  anything outside bench_out/{id}/.
- Don't read anything under bench/ or other bench_out/ folders. They hold the answer key.
- Put your usual NOTES-style lessons (3-5 lines) at the end of your report instead.
```

When it returns, record from the completion notification: tokens, tool uses, duration.
If it stopped to ask a question instead of building, don't answer. Record the question
and grade whatever exists.

## 3. Grade

```
$FC bench/grade.py {ids...} --md bench/results/<YYYY-MM-DD>-<n>.md
```
(`<n>` = next free number for today.) Then append to that results file:
- Run header: date, commit (+ dirty), cases run.
- An agent table: case, tokens, tool uses, duration, and whether it asked a question.
- Per failed case, one line on the cause, taken from bench_out/<id>/grade.json and the
  agent's report. Say whether the agent's own report claimed success. A false "all checks
  pass" is the most important thing to catch.
- The agent's lessons, condensed.

## 4. Report

Tell the user: cases passed, checks passed, the failure causes, notable agent claims
that the grader contradicted, and a link to the results file. Add 3-5 lines to NOTES.md
under `## Benchmark run <date>-<n>` with what this run taught about the agent. Offer to
commit the results file and the NOTES entry; don't commit unasked.
