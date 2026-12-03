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
