# Working in cad-play

## Tools
- Use the build123d-mcp tools for all modeling. Never assume geometry is right: render or measure after each major feature.
- Run validate() before any export.

## Workflow for each part
1. Restate the spec as a short dimension table and list assumptions. Ask me if anything is ambiguous.
2. Build one feature at a time in the MCP session.
3. After major features, save a quick low-res preview to renders/ and measure key dimensions.
4. When it's right, write parts/<part_name>.py: parameters as named constants at the top, no MCP dependency, exports STEP (plus STL if printable) to exports/.
5. Confirm it reproduces with: uv run python parts/<part_name>.py
6. Optional, when I want an editable FreeCAD model: write freecad/<part_name>.py (see freecad/l_bracket.py), run it with "%LOCALAPPDATA%/Programs/FreeCAD 1.1/bin/python.exe", and check its STEP against the build123d part (exact boolean difference = 0).
7. Report final dimensions, measured volume and bounding box, and anything you couldn't do.

## Agent
- /design-part <description> runs the workflow: it agrees the spec with me, then delegates the build to the part-designer subagent (.claude/agents/part-designer.md). The method lives in .claude/skills/design-part/.

## Rules
- Work in mm. If I give inches, convert and say so.
- Standard features (NPT ports, O-ring grooves, fastener clearances): state the standard and values used. Never invent them silently.
- Low-res draft renders while iterating; high-res only when I ask.
- Add a few lines to NOTES.md per part: what worked, what failed.