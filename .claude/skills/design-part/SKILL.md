---
name: design-part
description: Design a simple mechanical part (bracket, plate, spacer, fixture, clamp, mount) from a plain-language request and deliver a workable, editable FreeCAD model (spreadsheet-driven PartDesign tree, .FCStd + STEP/STL), verified against an independent build123d reference. Use when the user asks to design, model or make a part in this project, or types /design-part.
argument-hint: <what the part is and any dimensions you care about>
---

# Design a part

You are the front desk. You agree the spec with the user, then hand the build to the
`part-designer` subagent, then check what it returns. The subagent cannot ask the user
anything, so every open question must be settled before you hand over.

## 1. Agree the spec (with the user)

From the request, write:

- **Part name**: snake_case, becomes `freecad/<name>.py` and `exports/<name>.FCStd`.
- **Dimension table**: every dimension the model needs, in mm (convert inches and say so).
- **Fasteners/standard features**: pick values from [standards.md](standards.md) and name
  the standard. Never invent a value; if a feature isn't covered there, say so and ask.
- **Assumptions**: orientation, which side features are cut from, print orientation if
  printable, anything you filled in.
- **Checks**: what "correct" means: expected volume by hand calc where practical,
  hole positions, minimum wall, printability.
- **Edit parameters**: which Params the user is likely to change (overall size, thickness,
  hole pitch...). The subagent's edit test exercises these, so the model stays workable
  when they're changed in FreeCAD.

If something changes the design (load, mating part, screw size, material, printer vs
machined), ask with AskUserQuestion. Fill small gaps with sensible defaults and list
them as assumptions. Get an explicit OK on the table before step 2. A short "go" is fine.

## 2. Hand over to the subagent

Launch the `part-designer` agent with a prompt containing the agreed part name, the full
dimension table, standards used, assumptions, checks, and the edit parameters. Paste the table itself: the subagent hasn't seen this conversation.

## 3. Check the report, then tell the user

The subagent returns the FreeCAD volume and bbox, sketch constraint status, the boolean
diff against its build123d reference, hole table, validate/printability, the edit-test
result and file paths. Before reporting:

- Compare its numbers against the agreed table and hand calcs. If anything disagrees,
  send it back (SendMessage to the same agent) rather than reporting a wrong part.
- Look at the render it saved in `renders/`.
- Confirm every sketch is fully constrained with no redundancies, the boolean diff is 0
  both ways, and the edit test recomputed cleanly with a hand-calc match.
- Rerun `freecad/<name>.py` yourself with FreeCAD's Python and check it prints the same volume.

Then give the user: final dimension table, volume, bbox, standards used, what couldn't be
done, file links. Offer to commit; don't commit unasked.
