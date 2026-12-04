"""Shared helpers for the FreeCAD part scripts in freecad/.

Run part scripts with FreeCAD's bundled Python:
    "%LOCALAPPDATA%/Programs/FreeCAD 1.1/bin/python.exe" freecad/<name>.py

Conventions every part follows (see the existing scripts):
- PARAMS dict at the top of the script is the single source of truth. It is copied
  into a "Params" spreadsheet with one alias per key (float = mm, int = unitless count,
  str = quantity with its unit, e.g. "90 deg"); every sketch dimension and
  feature length is an expression on that sheet, so the model is edited in FreeCAD by
  changing the sheet.
- One PartDesign Body. Fully constrained sketches attached to origin planes (never to
  generated faces). Draw rounds/chamfers into sketches where possible, because edge
  references in Fillet/Chamfer features break when topology changes.
- Native PartDesign::Hole for fastener holes.
- doc.recompute() before configuring each feature that depends on the previous one.
"""

import math
import os
import sys
from pathlib import Path

import FreeCAD as App
import Import
import Mesh
import Part
import Sketcher

V = App.Vector
C = Sketcher.Constraint
ROOT = Path(__file__).resolve().parent.parent
# CADPLAY_EXPORTS overrides the output folder (the benchmark uses it to keep runs out of exports/)
EXPORTS = Path(os.environ.get("CADPLAY_EXPORTS", ROOT / "exports"))


# ---------- document and parameters ----------

def param_cell(value):
    """Spreadsheet text for a PARAMS value: float -> mm, int -> unitless, str -> as given."""
    if isinstance(value, bool):
        raise TypeError("PARAMS values must be numbers or quantity strings")
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value} mm"
    return str(value)


def new_document(name, params, note=""):
    """New document with a Params sheet (A: name, B: value aliased by name, C: note)."""
    doc = App.newDocument(name)
    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    for row, (key, value) in enumerate(params.items(), start=1):
        sheet.set(f"A{row}", key)
        sheet.set(f"B{row}", param_cell(value))
        sheet.setAlias(f"B{row}", key)
    if note:
        sheet.set("C1", note)
    doc.recompute()
    body = doc.addObject("PartDesign::Body", "Body")
    return doc, body


# ---------- sketches ----------

def origin_plane(body, role):
    return next(f for f in body.Origin.OriginFeatures if f.Role == role)


def new_sketch(body, name, plane_role, offset_expr=None):
    """Sketch on an origin plane, optionally shifted along its normal by an expression."""
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(origin_plane(body, plane_role), "")]
    sk.MapMode = "FlatFace"
    if offset_expr:
        sk.setExpression(".AttachmentOffset.Base.z", offset_expr)
    return sk


def add_constraint(sketch, constraint, expr=None, name=None):
    """Add a constraint, optionally named and driven by a spreadsheet expression."""
    i = sketch.addConstraint(constraint)
    if name:
        sketch.renameConstraint(i, name)
    if expr:
        sketch.setExpression(f"Constraints[{i}]", expr)
    return i


def line(sk, a, b):
    return sk.addGeometry(Part.LineSegment(V(a[0], a[1], 0), V(b[0], b[1], 0)))


def centered_rectangle(sk, length, width, length_expr, width_expr):
    """Axis-aligned rectangle centred on the sketch origin, fully constrained."""
    hl, hw = length / 2, width / 2
    pts = [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]
    ls = [line(sk, pts[i], pts[(i + 1) % 4]) for i in range(4)]
    for i in range(4):
        sk.addConstraint(C("Coincident", ls[i], 2, ls[(i + 1) % 4], 1))
    sk.addConstraint(C("Horizontal", ls[0]))
    sk.addConstraint(C("Horizontal", ls[2]))
    sk.addConstraint(C("Vertical", ls[1]))
    sk.addConstraint(C("Vertical", ls[3]))
    sk.addConstraint(C("Symmetric", ls[0], 1, ls[2], 1, -1, 1))  # opposite corners about origin
    add_constraint(sk, C("DistanceX", ls[0], 1, ls[0], 2, length), length_expr, "Length")
    add_constraint(sk, C("DistanceY", ls[1], 1, ls[1], 2, width), width_expr, "Width")
    return ls


def centered_rounded_rectangle(sk, length, width, radius, length_expr, width_expr, radius_expr):
    """Rectangle with tangent corner arcs, centred on the origin, fully constrained.

    Drawing the corner radii in the sketch avoids a Fillet feature (and its fragile
    edge references).
    """
    hl, hw, r = length / 2, width / 2, radius
    # corner arc centres, counter-clockwise from bottom-left, with their start angles
    corners = [((-hl + r, -hw + r), math.pi), ((hl - r, -hw + r), 1.5 * math.pi),
               ((hl - r, hw - r), 0.0), ((-hl + r, hw - r), 0.5 * math.pi)]
    arcs = [sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(cx, cy, 0), V(0, 0, 1), r), a0, a0 + math.pi / 2))
            for (cx, cy), a0 in corners]
    bottom = line(sk, (-hl + r, -hw), (hl - r, -hw))
    right = line(sk, (hl, -hw + r), (hl, hw - r))
    top = line(sk, (hl - r, hw), (-hl + r, hw))
    left = line(sk, (-hl, hw - r), (-hl, -hw + r))
    # arc i runs CCW from its start (1) to its end (2); lines run CCW too
    joins = [(arcs[0], 2, bottom, 1), (bottom, 2, arcs[1], 1), (arcs[1], 2, right, 1),
             (right, 2, arcs[2], 1), (arcs[2], 2, top, 1), (top, 2, arcs[3], 1),
             (arcs[3], 2, left, 1), (left, 2, arcs[0], 1)]
    for a, pa, b, pb in joins:
        sk.addConstraint(C("Tangent", a, pa, b, pb))  # endpoint-to-endpoint tangency
    sk.addConstraint(C("Horizontal", bottom))
    sk.addConstraint(C("Horizontal", top))
    sk.addConstraint(C("Vertical", left))
    sk.addConstraint(C("Vertical", right))
    for a in arcs[1:]:
        sk.addConstraint(C("Equal", arcs[0], a))
    add_constraint(sk, C("Radius", arcs[0], r), radius_expr, "CornerRadius")
    sk.addConstraint(C("Symmetric", arcs[0], 3, arcs[2], 3, -1, 1))
    add_constraint(sk, C("DistanceX", left, 1, right, 1, length), length_expr, "Length")
    add_constraint(sk, C("DistanceY", bottom, 1, top, 1, width), width_expr, "Width")
    return arcs, (bottom, right, top, left)


def hole_circles(sk, centers, dia, dia_expr, u_exprs, v_exprs):
    """Circles marking hole centres, each fully constrained from the sketch origin.

    centers: [(u, v)] in sketch coordinates. u_exprs/v_exprs: one expression per
    centre giving |u| and |v| (positive), e.g. "Params.HOLE_PITCH_X / 2".
    """
    ids = []
    for (u, v), ue, ve in zip(centers, u_exprs, v_exprs):
        i = sk.addGeometry(Part.Circle(V(u, v, 0), V(0, 0, 1), dia / 2))
        add_constraint(sk, C("Diameter", i, dia), dia_expr)
        for kind, val, expr in (("DistanceX", u, ue), ("DistanceY", v, ve)):
            if abs(val) < 1e-9:
                sk.addConstraint(C("PointOnObject", i, 3, -2 if kind == "DistanceX" else -1))
            elif val > 0:
                add_constraint(sk, C(kind, -1, 1, i, 3, val), expr)
            else:  # measure point -> origin so the dimension stays positive
                add_constraint(sk, C(kind, i, 3, -1, 1, -val), expr)
        ids.append(i)
    return ids


# ---------- features ----------

def pad(body, name, sketch, length_expr, midplane=False):
    body.Document.recompute()
    p = body.newObject("PartDesign::Pad", name)
    p.Profile = sketch
    p.Midplane = midplane
    p.setExpression("Length", length_expr)
    sketch.Visibility = False
    return p


def hole(body, name, sketch, dia_expr, cbore_dia_expr=None, cbore_depth_expr=None):
    """Through-all clearance hole, optionally counterbored, at each circle in sketch.

    The sketch must sit on the face the hole enters (drills against the sketch normal).
    """
    body.Document.recompute()  # previous feature's shape must exist first
    h = body.newObject("PartDesign::Hole", name)
    h.Profile = sketch
    h.Threaded = False
    h.ThreadType = "None"
    h.setExpression("Diameter", dia_expr)
    h.DepthType = "ThroughAll"
    if cbore_dia_expr:
        h.HoleCutType = "Counterbore"
        h.setExpression("HoleCutDiameter", cbore_dia_expr)
        h.setExpression("HoleCutDepth", cbore_depth_expr)
    else:
        h.HoleCutType = "None"
    sketch.Visibility = False
    return h


# ---------- check and save ----------

def exact_bbox(shape):
    """Tight bounding box. shape.BoundBox can be loose on spline surfaces (e.g. a helix sweep)."""
    try:
        return shape.optimalBoundingBox()
    except Exception:  # very old FreeCAD
        return shape.BoundBox


def self_intersections(shape):
    """None if the shape passes FreeCAD's full check including self-intersection, else the report.

    isValid() does not catch self-intersection: a spring with pitch < wire diameter is
    'valid' but its coils overlap and its volume counts the overlap twice.
    """
    try:
        shape.check(True)
        return None
    except Exception as e:  # check() raises with a text report on failure
        lines = [ln.strip() for ln in str(e).splitlines() if ln.strip()]
        issues = [ln for ln in lines if not ln.endswith(":")] or lines or [str(e)]
        return f"{len(issues)} issue(s), first: {issues[0][:120]}"


def finish(doc, body, name, stl=False):
    """Recompute, check, report and save exports/<name>.FCStd + .step (+ .stl).

    Exits non-zero if any feature errors, the solid is invalid or self-intersecting,
    or a sketch is not fully constrained / has conflicts or redundancies.
    """
    doc.recompute()
    problems = [f"{o.Name}: {o.State}" for o in doc.Objects
                if "Invalid" in o.State or "Error" in o.State]
    shape = body.Shape
    bb = exact_bbox(shape)
    selfint = self_intersections(shape)
    print(f"Valid: {shape.isValid()}  Solids: {len(shape.Solids)}  "
          f"Self-intersection check: {'OK' if selfint is None else selfint}")
    print(f"Volume: {shape.Volume:.3f} mm^3")
    print(f"BBox: X {bb.XMin:.3f}..{bb.XMax:.3f}  Y {bb.YMin:.3f}..{bb.YMax:.3f}  "
          f"Z {bb.ZMin:.3f}..{bb.ZMax:.3f}")
    if not shape.isValid() or len(shape.Solids) != 1:
        problems.append("body is not a single valid solid")
    if selfint is not None:
        problems.append(f"body fails the self-intersection check ({selfint})")
    for sk in (o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject"):
        ok = sk.solve() == 0
        full = getattr(sk, "FullyConstrained", False)
        conf, red = list(sk.ConflictingConstraints), list(sk.RedundantConstraints)
        print(f"  {sk.Name}: solve {'OK' if ok else 'FAILED'}, fully constrained={full}, "
              f"conflicting={conf}, redundant={red}")
        if not (ok and full) or conf or red:
            problems.append(f"sketch {sk.Name} not cleanly fully constrained")
    if problems:
        sys.exit("FAILED: " + "; ".join(problems))

    EXPORTS.mkdir(parents=True, exist_ok=True)
    doc.saveAs(str(EXPORTS / f"{name}.FCStd"))
    Import.export([body], str(EXPORTS / f"{name}.step"))
    written = [f"{name}.FCStd", f"{name}.step"]
    if stl:
        mesh = Mesh.Mesh(shape.tessellate(0.01))
        mesh.write(str(EXPORTS / f"{name}.stl"))
        written.append(f"{name}.stl")
    print(f"Saved to {EXPORTS}: {', '.join(written)}")
