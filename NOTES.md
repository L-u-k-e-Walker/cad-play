# Notes

## test_block (2026-12-03)
- 40 × 20 × 10 mm block, Ø6 mm through hole along Z, centered. Volume 7717.257 mm³ (matches hand calc 8000 − π·3²·10).
- Worked: first try; bbox, hole extents and volume all checked.
- Failed / friction: build123d-mcp tools weren't loaded in the session, so it was modeled with build123d from the venv directly. No VTK/matplotlib in the venv, so the preview used a throwaway PIL flat-shaded renderer.

## l_bracket (2026-12-03)
- 40 × 40 × 40 mm L-bracket, 8 mm legs, R5 inner fillet, 4 mm centre gusset, 4× M4 counterbored holes (ISO 4762 head, ISO 273 medium Ø4.5 clearance, Ø8 × 4.4 cbore). Volume 22945.642 mm³.
- Worked: built entirely through build123d-mcp. Each step's volume delta matched a hand calc (fillet/chamfer/rounds +72.8, gusset +947, holes −1113.7). find_holes recognised all four counterbores with the right values; augura printability: 0 findings (base on bed); validate PASS.
- Failed / friction: measure() inside execute returns key 'bbox', not 'bounding_box'. The first iso render (azimuth 180) showed the outside of the L, hiding the gusset; azimuth −90 shows the inside.
- Design choice: heel chamfered (not filleted) so the bed edge has no overhang; leg thickness 8 so the M4 counterbore leaves a 3.6 mm floor.

## l_bracket — native FreeCAD model (2026-12-03)
- freecad/l_bracket.py (run with FreeCAD's bundled python.exe) builds an editable PartDesign tree: Params spreadsheet → fully constrained profile sketch (fillet arc + heel chamfer drawn in) → Pad → gusset sketch + Pad → EndRounds fillet → two native counterbore Hole features. Parameters are read from parts/l_bracket.py with ast, so the build123d script stays the single source of truth.
- Verified: identical volume (22945.642), exact boolean difference 0 both ways, find_holes positions identical. Edited THICKNESS / LEG_LENGTH / WIDTH in the sheet: all recompute cleanly and match build123d rebuilt with the same values.
- Failed / friction: configuring a second PartDesign feature before recomputing the first → "Base feature's TopoShape is invalid"; fix is doc.recompute() between features. In the MCP session, show()-registered objects aren't reachable as variables, so comparisons use import_step() inside execute. Putting the fillet and chamfer in the sketch (not as edge features) avoids FreeCAD's topological-naming fragility; the end rounds still use edge refs and survived the edits.

## mounting_plate (2026-12-03)
- 60 × 30 × 6 mm machined plate, R4 vertical corners, 4× M3 counterbored holes on a 48 × 18 pattern (ISO 273 medium Ø3.4, ISO 4762 head, house-rule Ø6.5 × 3.4 cbore, 2.6 mm floor). Volume 10171.879 mm³ (hand calc 10171.879, diff < 1e-9).
- Worked: whole part in one execute call with inline hand-calc checks; fillet (−82.407) and holes (−545.713) matched to 1e-9. find_holes reported all four at (±24, ±9) with the right cbore; validate PASS; script reproduces volume; STEP round-trip boolean difference 0 both ways.
- Friction: none really. Spec agreed beforehand (thickened 5 → 6 for the cbore floor rule), so the build was mechanical. Default iso at elevation 20 showed all counterbores clearly.

## Workflow change: FreeCAD-first (2026-12-03)
- The deliverable is now an editable FreeCAD model. freecad/<name>.py holds PARAMS and builds the PartDesign tree; build123d (MCP) only builds an independent reference to check against. parts/ and freecad/params.py removed; shared helpers in freecad/fc_common.py (Params sheet, centred rectangle / rounded rectangle sketches, hole circles, pad, Hole, finish() which fails on unconstrained sketches or recompute errors).
- Migrated test_block, l_bracket, mounting_plate. All three match the old build123d STEPs exactly (boolean diff 0 both ways, find_holes identical) and every sketch is fully constrained with no redundancies. The mounting plate's R4 corners are now drawn in the sketch instead of using a Fillet feature.
- Edit test (change Params in the saved FCStd, recompute): all three recompute cleanly. Mounting plate at 80 × 30 × 8, R8, 66 pitch gives 18142.148 mm³, matching the hand calc of 18142.2.
- Friction: `import Part` fails in FreeCAD's python unless `FreeCAD` was imported first.

## Benchmark built (2026-12-03)
- bench/ holds 6 cases across 3 tiers (standoff, slotted_plate, tray, flanged_bushing, bolt_flange, v_block), a build123d reference that verifies the answer key, and a FreeCAD-side grader covering build, structure, geometry and the workable/edit test. /run-bench proctors the part-designer agent through them one at a time.
- All 12 answer-key volumes agree with hand calcs. Two probe points were wrong on first writing (inside a slot / counterbore after the edit), and reference.py caught both. My v_block edit hand calc forgot that a taller block lengthens the through-holes.
- Grader validated: hand-written solutions pass 17/17. It catches an unconstrained sketch, a bare-number dimension, a hard-coded PolarPattern count (structure check added after the first negative test missed it) and a missing script.
- fc_common: CADPLAY_EXPORTS output override; PARAMS ints are unitless counts and strings carry units ("90 deg"). PolarPattern Occurrences driven by an int Params cell works in FreeCAD 1.1.

## Benchmark run 2026-12-03-1
- Tier 1 only (standoff, slotted_plate): 2/2 cases, 34/34 checks. The agent's self-reports matched the grader exactly; no false claims. ~33k and ~42k tokens, 55 s and 90 s.
- The pipeline works end to end: answer key → proctored prompt → bench_out → grade → results file.
- The slotted_plate agent's own edit test happened to use the hidden edit values. They're plausible round numbers, but it shows the unenforced "don't read bench/" rule matters; consider moving the answer key outside the repo or choosing less guessable edit values.
- Tier 1 is too easy to discriminate. The real signal will come from tray, flanged_bushing, bolt_flange and v_block.

## Benchmark run 2026-12-03-2
- Tiers 2 and 3 (tray, flanged_bushing, bolt_flange, v_block): 4/4 cases, 68/68 checks. Combined with run 1 that's 6/6 cases and 102/102 checks, at ~33-42k tokens and under 90 s per part. All self-reports were accurate.
- The benchmark is saturated: it no longer separates a good agent from a better one. The next cases need things the current method hasn't been tested on: features attached to generated geometry, fillets on edges a sketch can't make, multi-body or Boolean work, mirror/linear patterns, a spec with a deliberate contradiction (does it stop and ask?), and edits that change topology (e.g. a count to 1, or a radius larger than the wall).
- Repeated agent friction worth fixing: add pocket() and polar_pattern() helpers to fc_common, and a way for out-of-tree scripts to import it.

## compression_spring (2026-12-03)
- d 1.5, D 12, p 3.5, 8 turns, plain open ends, RH, free length 29.5. FreeCAD tree is just a 3-constraint circle sketch on XZ + PartDesign::AdditiveHelix (pitch-turns-angle, axis = sketch V_Axis). Volume 532.959 vs Pappus 532.9586 (+2.3e-7 rel); build123d reference (Helix + Frenet sweep) differs by 1e-6 rel and the boolean diff is 0 both ways (intersection = full volume; a left-hand reference gives a diff of 281 mm³, so the check does tell the wind apart).
- Edits (TURNS 10/PITCH 4/MEAN_DIA 16; TURNS 5/PITCH 5/d 2/D 10; TURNS 7) recompute cleanly, all within 2.4e-7 of the formula.
- Friction: the Mode enum is "pitch-turns-angle" (plural), not "pitch-turn-angle". finish() reports a loose BoundBox for helix splines (X -10.86, Z -0.675..30.175); optimalBoundingBox() / build123d give the true -6.75..6.75, 0..29.5.
- Gotcha for users: PITCH < WIRE_DIA (1.2 with d 1.5) recomputes with no error and isValid()=True, but the solid self-intersects (check(True) gives BOPAlgo SelfIntersect) and the volume still reads the formula value, so the overlap is counted twice. finish() wouldn't catch it; only a BOP check does.
- Follow-up fixes (2026-12-03): fc_common.finish() now prints a tight bbox (optimalBoundingBox; BoundBox was loose on the helix: X -10.9..6.75 instead of ±6.75) and fails on FreeCAD's self-intersection check (shape.check(True)). A spring with PITCH 1.2 < WIRE_DIA 1.5 now fails with "34 issue(s), first: Error in Face: BOPAlgo SelfIntersect" instead of saving a 'valid' model whose volume counts the overlap twice. The grader uses both helpers; all four parts and all six bench outputs still pass, with no measurable extra run time.
