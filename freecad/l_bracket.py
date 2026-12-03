"""40 x 40 x 40 mm L-bracket, 8 mm legs, R5 inner fillet, centre gusset, 4x M4 counterbored holes.

Run: "%LOCALAPPDATA%/Programs/FreeCAD 1.1/bin/python.exe" freecad/l_bracket.py
Writes exports/l_bracket.FCStd (editable: change the Params sheet or any feature),
exports/l_bracket.step and exports/l_bracket.stl (printable, base on the bed).

Coordinates: outer heel on the Y axis, base leg along +X, upright along +Z,
centred on Y.

Fastener standards:
- M4 socket head cap screw, ISO 4762 (head dia 7.0, head height 4.0)
- Clearance hole dia 4.5, ISO 273 medium
- Counterbore dia 8.0 x 4.4 deep: house rule (dk + 1.0, k + 0.4), 3.6 mm floor
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fc_common import V, add_constraint, finish, hole, new_document, new_sketch, pad  # noqa: E402  (loads FreeCAD)

import Part  # noqa: E402  (needs FreeCAD loaded first)
import Sketcher  # noqa: E402

NAME = "l_bracket"
PARAMS = {
    "LEG_LENGTH": 40.0,  # both legs, measured from the outer heel
    "WIDTH": 40.0,  # Y
    "THICKNESS": 8.0,  # leg thickness
    "INNER_FILLET": 5.0,  # inside corner radius
    "END_RADIUS": 3.0,  # rounds on the free-end corners
    "HEEL_CHAMFER": 2.0,  # 45 deg chamfer on the outer heel (no overhang on the bed edge)
    "GUSSET_SIZE": 22.0,  # triangle legs, measured from the inner faces
    "GUSSET_THICKNESS": 4.0,
    "CLEARANCE_DIA": 4.5,  # M4, ISO 273 medium
    "CBORE_DIA": 8.0,  # house rule: ISO 4762 M4 dk 7.0 + 1.0
    "CBORE_DEPTH": 4.4,  # house rule: k 4.0 + 0.4
    "HOLE_OFFSET": 26.0,  # hole centre distance from the outer face of each leg
    "HOLE_Y": 12.0,  # holes at Y = +/- HOLE_Y
}
STL = True
P = PARAMS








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
    doc, body = new_document(NAME, P, f"Generated by freecad/{NAME}.py")

    pad(body, "Legs", build_profile(body), "Params.WIDTH", midplane=True)
    gusset = pad(body, "Gusset", build_gusset_sketch(body), "Params.GUSSET_THICKNESS", midplane=True)
    doc.recompute()

    rounds = body.newObject("PartDesign::Fillet", "EndRounds")
    rounds.Base = (gusset, end_corner_edges(gusset.Shape))
    rounds.setExpression("Radius", "Params.END_RADIUS")

    o, y = P["HOLE_OFFSET"], P["HOLE_Y"]
    # base leg: XY plane lifted to the top face; sketch (u, v) = global (X, Y)
    bsk = build_hole_sketch(body, "BaseHoleSketch", "XY_Plane", "Params.THICKNESS",
                            [(o, y), (o, -y)], "Params.HOLE_OFFSET", "Params.HOLE_Y")
    hole(body, "BaseHoles", bsk, "Params.CLEARANCE_DIA", "Params.CBORE_DIA", "Params.CBORE_DEPTH")
    # upright leg: YZ plane pushed to the inner face; sketch (u, v) = global (Y, Z)
    usk = build_hole_sketch(body, "UprightHoleSketch", "YZ_Plane", "Params.THICKNESS",
                            [(y, o), (-y, o)], "Params.HOLE_Y", "Params.HOLE_OFFSET")
    hole(body, "UprightHoles", usk, "Params.CLEARANCE_DIA", "Params.CBORE_DIA", "Params.CBORE_DEPTH")
    return doc, body


if __name__ == "__main__":
    doc, body = build()
    finish(doc, body, NAME, stl=STL)
