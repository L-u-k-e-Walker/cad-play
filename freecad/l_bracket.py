"""Build the L-bracket as a native, editable FreeCAD model (feature tree + spreadsheet).

Run with FreeCAD's bundled Python (it cannot import build123d, and doesn't need to):
    "%LOCALAPPDATA%/Programs/FreeCAD 1.1/bin/python.exe" freecad/l_bracket.py

Single source of truth: parameter values are read from parts/l_bracket.py, so
editing a constant there changes both the build123d and the FreeCAD output.

Writes exports/l_bracket.FCStd (open in FreeCAD and edit the Params sheet or any
feature) and exports/l_bracket_freecad.step (used to check against build123d).
Note: rerunning overwrites the .FCStd, so save a copy if you edit it by hand.
"""

import math
import sys
from pathlib import Path

import FreeCAD as App
import Import
import Part  # noqa: F401  (registers Part types)
import Sketcher

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import read_params  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
P = read_params(ROOT / "parts" / "l_bracket.py")
V = App.Vector

PARAM_NAMES = [
    "LEG_LENGTH", "WIDTH", "THICKNESS", "INNER_FILLET", "END_RADIUS", "HEEL_CHAMFER",
    "GUSSET_SIZE", "GUSSET_THICKNESS", "CLEARANCE_DIA", "CBORE_DIA", "CBORE_DEPTH",
    "HOLE_OFFSET", "HOLE_Y",
]


def add_constraint(sketch, constraint, expr=None, name=None):
    """Add a constraint, optionally driven by a spreadsheet expression and named."""
    i = sketch.addConstraint(constraint)
    if name:
        sketch.renameConstraint(i, name)
    if expr:
        sketch.setExpression(f"Constraints[{i}]", expr)
    return i


def origin_plane(body, role):
    return next(f for f in body.Origin.OriginFeatures if f.Role == role)


def new_sketch(body, name, plane_role, offset_expr=None):
    sk = body.newObject("Sketcher::SketchObject", name)
    sk.AttachmentSupport = [(origin_plane(body, plane_role), "")]
    sk.MapMode = "FlatFace"
    if offset_expr:
        # shift the sketch along its own normal (AttachmentOffset z)
        sk.setExpression(".AttachmentOffset.Base.z", offset_expr)
    return sk


def build_profile(body):
    """L profile in the XZ plane: legs, R inner fillet arc, 45 deg heel chamfer."""
    L, T, r, c = P["LEG_LENGTH"], P["THICKNESS"], P["INNER_FILLET"], P["HEEL_CHAMFER"]
    sk = new_sketch(body, "ProfileSketch", "XZ_Plane")
    pts = [(c, 0), (L, 0), (L, T), (T + r, T)]  # P0..P3
    pts2 = [(T, T + r), (T, L), (0, L), (0, c)]  # P4..P7
    # lines P0P1, P1P2, P2P3, [arc P4->P3], P4P5, P5P6, P6P7, P7P0
    g = lambda a, b: sk.addGeometry(Part.LineSegment(V(*a, 0), V(*b, 0)))  # noqa: E731
    l01, l12, l23 = g(pts[0], pts[1]), g(pts[1], pts[2]), g(pts[2], pts[3])
    arc = sk.addGeometry(Part.ArcOfCircle(
        Part.Circle(V(T + r, T + r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
    l45, l56, l67, l70 = g(pts2[0], pts2[1]), g(pts2[1], pts2[2]), g(pts2[2], pts2[3]), g(pts2[3], pts[0])

    C = Sketcher.Constraint
    for a, b in [(l01, l12), (l12, l23), (l45, l56), (l56, l67), (l67, l70)]:
        sk.addConstraint(C("Coincident", a, 2, b, 1))
    sk.addConstraint(C("Coincident", l70, 2, l01, 1))
    # arc start (1) = P4 joins l45 start; arc end (2) = P3 joins l23 end; tangent both
    sk.addConstraint(C("Tangent", l23, 2, arc, 2))
    sk.addConstraint(C("Tangent", arc, 1, l45, 1))
    for ln in (l01, l23, l56):
        sk.addConstraint(C("Horizontal", ln))
    for ln in (l12, l45, l67):
        sk.addConstraint(C("Vertical", ln))
    sk.addConstraint(C("PointOnObject", l01, 1, -1))  # P0 on X axis
    sk.addConstraint(C("PointOnObject", l67, 2, -2))  # P7 on vertical axis

    add_constraint(sk, C("DistanceX", -1, 1, l01, 1, c), "Params.HEEL_CHAMFER", "HeelX")
    add_constraint(sk, C("DistanceY", -1, 1, l67, 2, c), "Params.HEEL_CHAMFER", "HeelZ")
    add_constraint(sk, C("DistanceX", -1, 1, l01, 2, L), "Params.LEG_LENGTH", "BaseLength")
    add_constraint(sk, C("DistanceY", l12, 1, l12, 2, T), "Params.THICKNESS", "BaseThickness")
    add_constraint(sk, C("DistanceY", -1, 1, l56, 1, L), "Params.LEG_LENGTH", "UprightLength")
    add_constraint(sk, C("DistanceX", l56, 2, l56, 1, T), "Params.THICKNESS", "UprightThickness")
    add_constraint(sk, C("Radius", arc, r), "Params.INNER_FILLET", "InnerFillet")
    return sk


def build_gusset_sketch(body):
    T, G = P["THICKNESS"], P["GUSSET_SIZE"]
    sk = new_sketch(body, "GussetSketch", "XZ_Plane")
    a, b, c = (T, T), (T + G, T), (T, T + G)
    g = lambda p, q: sk.addGeometry(Part.LineSegment(V(*p, 0), V(*q, 0)))  # noqa: E731
    l0, l1, l2 = g(a, b), g(b, c), g(c, a)
    C = Sketcher.Constraint
    sk.addConstraint(C("Coincident", l0, 2, l1, 1))
    sk.addConstraint(C("Coincident", l1, 2, l2, 1))
    sk.addConstraint(C("Coincident", l2, 2, l0, 1))
    sk.addConstraint(C("Horizontal", l0))
    sk.addConstraint(C("Vertical", l2))
    add_constraint(sk, C("DistanceX", -1, 1, l0, 1, T), "Params.THICKNESS", "CornerX")
    add_constraint(sk, C("DistanceY", -1, 1, l0, 1, T), "Params.THICKNESS", "CornerZ")
    add_constraint(sk, C("DistanceX", l0, 1, l0, 2, G), "Params.GUSSET_SIZE", "GussetBase")
    add_constraint(sk, C("DistanceY", l2, 2, l2, 1, G), "Params.GUSSET_SIZE", "GussetHeight")
    return sk


def build_hole_sketch(body, name, plane_role, offset_expr, centers, along_x_expr, along_y_expr):
    """Two circles marking hole centres. centers: [(u, v)] in sketch coordinates."""
    sk = new_sketch(body, name, plane_role, offset_expr)
    C = Sketcher.Constraint
    ids = [sk.addGeometry(Part.Circle(V(u, v, 0), V(0, 0, 1), P["CLEARANCE_DIA"] / 2)) for u, v in centers]
    for i, (u, v) in zip(ids, centers):
        add_constraint(sk, C("Diameter", i, P["CLEARANCE_DIA"]), "Params.CLEARANCE_DIA")
        exprs = {"u": along_x_expr, "v": along_y_expr}
        for axis, val in (("u", u), ("v", v)):
            kind = "DistanceX" if axis == "u" else "DistanceY"
            if val >= 0:
                add_constraint(sk, C(kind, -1, 1, i, 3, val), exprs[axis])
            else:  # measure from the point to the origin so the value stays positive
                add_constraint(sk, C(kind, i, 3, -1, 1, -val), exprs[axis])
    return sk


def add_hole(body, name, sketch):
    body.Document.recompute()  # the previous feature's shape must exist before configuring this one
    h = body.newObject("PartDesign::Hole", name)
    h.Profile = sketch
    h.Threaded = False
    h.ThreadType = "None"
    h.setExpression("Diameter", "Params.CLEARANCE_DIA")
    h.DepthType = "ThroughAll"
    h.HoleCutType = "Counterbore"
    h.setExpression("HoleCutDiameter", "Params.CBORE_DIA")
    h.setExpression("HoleCutDepth", "Params.CBORE_DEPTH")
    sketch.Visibility = False
    return h


def end_corner_edges(shape):
    """Edge names of the four free-end corners (vertical at X=L, along X at Z=L)."""
    L, half_w = P["LEG_LENGTH"], P["WIDTH"] / 2
    names = []
    for i, e in enumerate(shape.Edges, start=1):
        if not isinstance(e.Curve, Part.Line):
            continue
        a, b = e.Vertexes[0].Point, e.Vertexes[1].Point
        on_side = abs(abs(a.y) - half_w) < 1e-6 and abs(abs(b.y) - half_w) < 1e-6
        if not on_side:
            continue
        if abs(a.x - L) < 1e-6 and abs(b.x - L) < 1e-6 and abs(a.z - b.z) > 1e-6:
            names.append(f"Edge{i}")
        elif abs(a.z - L) < 1e-6 and abs(b.z - L) < 1e-6 and abs(a.x - b.x) > 1e-6:
            names.append(f"Edge{i}")
    return names


def build():
    doc = App.newDocument("l_bracket")

    sheet = doc.addObject("Spreadsheet::Sheet", "Params")
    for row, name in enumerate(PARAM_NAMES, start=1):
        sheet.set(f"A{row}", name)
        sheet.set(f"B{row}", f"{P[name]} mm")
        sheet.setAlias(f"B{row}", name)
    sheet.set("C1", "Values copied from parts/l_bracket.py when generated")
    doc.recompute()

    body = doc.addObject("PartDesign::Body", "Bracket")

    profile = build_profile(body)
    pad = body.newObject("PartDesign::Pad", "Legs")
    pad.Profile = profile
    pad.Midplane = True
    pad.setExpression("Length", "Params.WIDTH")
    profile.Visibility = False

    gsk = build_gusset_sketch(body)
    gusset = body.newObject("PartDesign::Pad", "Gusset")
    gusset.Profile = gsk
    gusset.Midplane = True
    gusset.setExpression("Length", "Params.GUSSET_THICKNESS")
    gsk.Visibility = False
    doc.recompute()

    rounds = body.newObject("PartDesign::Fillet", "EndRounds")
    rounds.Base = (gusset, end_corner_edges(gusset.Shape))
    rounds.setExpression("Radius", "Params.END_RADIUS")
    doc.recompute()

    o, y = P["HOLE_OFFSET"], P["HOLE_Y"]
    # base leg: XY plane lifted to the top face; sketch (u, v) = global (X, Y)
    bsk = build_hole_sketch(body, "BaseHoleSketch", "XY_Plane", "Params.THICKNESS",
                            [(o, y), (o, -y)], "Params.HOLE_OFFSET", "Params.HOLE_Y")
    add_hole(body, "BaseHoles", bsk)
    # upright leg: YZ plane pushed to the inner face; sketch (u, v) = global (Y, Z)
    usk = build_hole_sketch(body, "UprightHoleSketch", "YZ_Plane", "Params.THICKNESS",
                            [(y, o), (-y, o)], "Params.HOLE_Y", "Params.HOLE_OFFSET")
    add_hole(body, "UprightHoles", usk)

    doc.recompute()
    return doc, body


if __name__ == "__main__":
    doc, body = build()
    errors = [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
    if errors:
        sys.exit(f"Recompute errors in: {errors}")
    shape = body.Shape
    bb = shape.BoundBox
    print(f"Valid: {shape.isValid()}  Solids: {len(shape.Solids)}")
    print(f"Volume: {shape.Volume:.3f} mm^3")
    print(f"BBox: X {bb.XMin:.3f}..{bb.XMax:.3f}  Y {bb.YMin:.3f}..{bb.YMax:.3f}  Z {bb.ZMin:.3f}..{bb.ZMax:.3f}")
    for sk in (o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject"):
        status = "solve OK" if sk.solve() == 0 else "SOLVE FAILED"
        print(f"  {sk.Name}: {status}, fully constrained={getattr(sk, 'FullyConstrained', '?')}, "
              f"conflicting={list(sk.ConflictingConstraints)}, redundant={list(sk.RedundantConstraints)}")

    out = ROOT / "exports"
    out.mkdir(exist_ok=True)
    doc.saveAs(str(out / "l_bracket.FCStd"))
    Import.export([body], str(out / "l_bracket_freecad.step"))
    print(f"Saved {out / 'l_bracket.FCStd'} and l_bracket_freecad.step")
