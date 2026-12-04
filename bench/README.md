# part-designer benchmark

Measures how reliably the part-designer agent turns a spec into a **workable FreeCAD model**.
Run it with `/run-bench [case_id ...]`.

**This folder is the answer key.** Agents under test are told not to read it. That rule
isn't enforced.

| File | Purpose |
|---|---|
| `cases/<n>_<id>.toml` | `spec`, `[params]`, `required_features`: what the agent is given. `[expected]`, `[edit]`: hidden answers |
| `reference.py` | build123d reference per case; verifies the answer key (`uv run python bench/reference.py`) |
| `grade.py` | grades `bench_out/<id>/<id>.py` under FreeCAD's Python; writes `grade.json` and a table |
| `results/` | one markdown file per run |

## Cases

| # | id | Tier | Tests |
|---|---|---|---|
| 1 | standoff | 1 | Pad of a circle, native through Hole |
| 2 | slotted_plate | 1 | slot sketch, through Pocket |
| 3 | tray | 2 | rounded pocket that follows WALL and FLOOR |
| 4 | flanged_bushing | 2 | Revolution with chamfers drawn into the profile |
| 5 | bolt_flange | 3 | counterbored Hole + PolarPattern driven by an int count |
| 6 | v_block | 3 | groove defined by width + angle constraint, 4 counterbored Holes |

## Grading (per case, every check pass/fail; a case passes only if all checks do)

- **build**: the script exists, exits 0 under FreeCAD's Python and writes `<id>.FCStd`
- **structure**: one Body; no feature errors; every sketch fully constrained with no
  conflicting or redundant constraints; Params sheet with the required keys at their
  nominal values; every dimensional constraint, Pad/Pocket length, Hole size and pattern
  count driven by an expression; the required feature types are present
- **geometry**: a single valid solid that passes FreeCAD's self-intersection check; volume within 0.01 %; bbox within 0.01 mm (tight bbox, not FreeCAD's loose one); probe
  points (must be solid / must be empty)
- **workable**: apply the hidden edit to Params and recompute. No errors, a valid solid,
  the volume matches, and the edit probe points are right

## Adding a case

1. Write `cases/<n>_<id>.toml` like the others, with `volume = 0.0` placeholders, and add a
   builder for it to `reference.py`.
2. `uv run python bench/reference.py <id>` prints the volumes. Check them against a hand
   calc, fill them in, and rerun until it prints OK (it also verifies the bbox and every probe).
3. Choose edit values that change topology-relevant parameters (count, angle, wall) and add
   probe points that only pass if the edit propagates.

Grader validation (2026-12-03): hand-written correct solutions for standoff and bolt_flange
scored 17/17. Broken variants were caught: an unconstrained sketch, a bare-number
dimension, a hard-coded pattern count and a missing script.
