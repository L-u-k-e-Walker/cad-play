"""Independent build123d references for the benchmark cases: checks the answer key.

Run: uv run python bench/reference.py [case_id ...]

For each case it builds the part from [params] and from [params] + [edit].params, then
checks the case file's expected volume, bbox and probe points against it. A probe or
bbox mismatch means the answer key is wrong. Volumes still at 0.0 are printed so they
can be filled in. This file is part of the answer key: agents under test must not read bench/.
"""

import math
import sys
import tomllib
from pathlib import Path

from build123d import (Align, Axis, Box, Cylinder, Location, Plane, Polygon, Pos, Rot,
                       RectangleRounded, SlotCenterToCenter, Vector, chamfer, extrude)

CASES = Path(__file__).resolve().parent / "cases"
MIN = (Align.CENTER, Align.CENTER, Align.MIN)
VOL_TOL = 1e-4  # relative


def num(v):
    """PARAMS value -> float (strings like '90 deg' -> 90.0)."""
    return float(v.split()[0]) if isinstance(v, str) else float(v)


def cbore_holes(part, centers, top, clr, cbd, cbdepth, height):
    for x, y in centers:
        part -= Pos(x, y, top - height) * Cylinder(clr / 2, height, align=MIN)
        part -= Pos(x, y, top - cbdepth) * Cylinder(cbd / 2, cbdepth, align=MIN)
    return part


def standoff(p):
    return Cylinder(p["OUTER_DIA"] / 2, p["LENGTH"], align=MIN) - Cylinder(p["HOLE_DIA"] / 2, p["LENGTH"], align=MIN)


def slotted_plate(p):
    part = Box(p["LENGTH"], p["WIDTH"], p["THICKNESS"], align=MIN)
    for x in (-p["SLOT_SPACING"] / 2, p["SLOT_SPACING"] / 2):
        part -= extrude(Pos(x, 0) * SlotCenterToCenter(p["SLOT_TRAVEL"], p["SLOT_WIDTH"]), p["THICKNESS"])
    return part


def tray(p):
    w = p["WALL"]
    part = Box(p["LENGTH"], p["WIDTH"], p["HEIGHT"], align=MIN)
    pocket = RectangleRounded(p["LENGTH"] - 2 * w, p["WIDTH"] - 2 * w, p["INNER_RADIUS"])
    return part - Pos(0, 0, p["FLOOR"]) * extrude(pocket, p["HEIGHT"] - p["FLOOR"])


def flanged_bushing(p):
    L, c = p["LENGTH"], p["CHAMFER"]
    rs, rb = p["SHAFT_DIA"] / 2, p["BORE_DIA"] / 2
    part = Cylinder(p["FLANGE_DIA"] / 2, p["FLANGE_THICKNESS"], align=MIN) + Cylinder(rs, L, align=MIN)
    part -= Cylinder(rb, L, align=MIN)
    edges = [e for e in part.edges().filter_by(lambda e: e.geom_type.name == "CIRCLE")
             if (abs(e.radius - rs) < 1e-6 and abs(e.center().Z - L) < 1e-6) or abs(e.radius - rb) < 1e-6]
    assert len(edges) == 3, len(edges)
    return chamfer(edges, c)


def bolt_flange(p):
    part = Cylinder(p["OUTER_DIA"] / 2, p["THICKNESS"], align=MIN) - Cylinder(p["BORE_DIA"] / 2, p["THICKNESS"], align=MIN)
    n, r = int(p["HOLE_COUNT"]), p["PCD"] / 2
    centers = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return cbore_holes(part, centers, p["THICKNESS"], p["CLEARANCE_DIA"], p["CBORE_DIA"], p["CBORE_DEPTH"], p["THICKNESS"])


def v_block(p):
    L, H, gw = p["LENGTH"], p["HEIGHT"], p["GROOVE_WIDTH"]
    depth = (gw / 2) / math.tan(math.radians(p["GROOVE_ANGLE"]) / 2)
    part = Box(L, p["WIDTH"], H, align=MIN)
    tri = Plane.YZ * Polygon((-gw / 2, H), (gw / 2, H), (0, H - depth), align=None)
    part -= extrude(tri, L / 2, both=True)
    hx, hy = p["HOLE_PITCH_X"] / 2, p["HOLE_PITCH_Y"] / 2
    centers = [(sx * hx, sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
    return cbore_holes(part, centers, H, p["CLEARANCE_DIA"], p["CBORE_DIA"], p["CBORE_DEPTH"], H)


BUILDERS = {f.__name__: f for f in (standoff, slotted_plate, tray, flanged_bushing, bolt_flange, v_block)}


def check(part, vol_expected, bbox_expected, solid, empty, label):
    ok = True
    assert part.is_valid and len(part.solids()) == 1, f"{label}: reference invalid"
    v = part.volume
    if vol_expected:
        rel = abs(v - vol_expected) / vol_expected
        if rel > VOL_TOL:
            ok = False
            print(f"  {label}: VOLUME {v:.3f} != expected {vol_expected:.3f}")
    else:
        print(f"  {label}: volume {v:.3f} (fill in)")
    if bbox_expected:
        bb = part.bounding_box()
        got = [bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z]
        if any(abs(a - b) > 1e-3 for a, b in zip(got, bbox_expected)):
            ok = False
            print(f"  {label}: BBOX {[round(g, 3) for g in got]} != {bbox_expected}")
    for pts, want in ((solid, True), (empty, False)):
        for pt in pts:
            if part.is_inside(Vector(*pt)) != want:
                ok = False
                print(f"  {label}: PROBE {pt} should be {'solid' if want else 'empty'}")
    return ok, v


def main(ids):
    all_ok = True
    for f in sorted(CASES.glob("*.toml")):
        case = tomllib.loads(f.read_text(encoding="utf-8"))
        if ids and case["id"] not in ids:
            continue
        build = BUILDERS[case["id"]]
        p = {k: num(v) for k, v in case["params"].items()}
        e, x = case["expected"], case["edit"]
        ok1, v1 = check(build(p), e["volume"], e["bbox"], e["solid"], e["empty"], "nominal")
        pe = dict(p, **{k: num(v) for k, v in x["params"].items()})
        ok2, v2 = check(build(pe), x["volume"], None, x["solid"], x["empty"], "edit")
        status = "OK" if ok1 and ok2 else "MISMATCH"
        all_ok &= ok1 and ok2
        print(f"{case['id']:16s} {status}  nominal {v1:.3f}  edit {v2:.3f}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
