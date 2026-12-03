"""Printable 40 x 40 mm L-bracket with a centre gusset and counterbored M4 holes.

Run: uv run python parts/l_bracket.py
Exports STEP and STL to exports/.

Coordinates: outer heel on the Y axis; base leg along +X on Z=0, upright leg
along +Z on X=0, width centred on Y. Print orientation: base leg on the bed.

Fastener standards used:
- M4 socket head cap screw, ISO 4762 (head dia 7.0, head height 4.0)
- Clearance hole dia 4.5, ISO 273 medium fit
- Counterbore dia 8.0 x 4.4 deep (head flush + 0.4 mm)
"""

from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Cylinder,
    Plane,
    Polygon,
    Pos,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
)

# --- Parameters (mm) ---
LEG_LENGTH = 40.0  # both legs, measured from the outer heel
WIDTH = 40.0  # Y
THICKNESS = 8.0  # leg thickness

INNER_FILLET = 5.0  # inside corner radius
END_RADIUS = 3.0  # rounds on the free-end corners
HEEL_CHAMFER = 2.0  # 45 deg chamfer on the outer heel (no overhang on the bed edge)

GUSSET_SIZE = 22.0  # triangle legs, measured from the inner faces
GUSSET_THICKNESS = 4.0

CLEARANCE_DIA = 4.5  # M4, ISO 273 medium
CBORE_DIA = 8.0  # for ISO 4762 M4 head (7.0)
CBORE_DEPTH = 4.4  # head height 4.0 + 0.4
HOLE_OFFSET = 26.0  # hole centre distance from the outer face of each leg
HOLE_Y = 12.0  # holes at Y = +/- HOLE_Y

EXPORT_DIR = Path(__file__).resolve().parent.parent / "exports"


def _edges_at(shape, axis, **coords):
    """Edges parallel to axis whose centre matches the given X/Y/Z values."""
    return [
        e
        for e in shape.edges().filter_by(axis)
        if all(abs(getattr(e.center(), k) - v) < 1e-6 for k, v in coords.items())
    ]


def _counterbore_cutter(plane):
    """Through hole + counterbore. Plane origin on the counterbore face, z out of material."""
    align = (Align.CENTER, Align.CENTER, Align.MIN)
    hole = plane * Pos(0, 0, -THICKNESS) * Cylinder(CLEARANCE_DIA / 2, THICKNESS, align=align)
    cbore = plane * Pos(0, 0, -CBORE_DEPTH) * Cylinder(CBORE_DIA / 2, CBORE_DEPTH, align=align)
    return hole + cbore


def build():
    T, L = THICKNESS, LEG_LENGTH

    with BuildPart() as legs:
        Box(L, WIDTH, T, align=(Align.MIN, Align.CENTER, Align.MIN))
        Box(T, WIDTH, L, align=(Align.MIN, Align.CENTER, Align.MIN))
    part = legs.part

    part = fillet(_edges_at(part, Axis.Y, X=T, Z=T), INNER_FILLET)
    part = chamfer(_edges_at(part, Axis.Y, X=0, Z=0), HEEL_CHAMFER)
    part = fillet(_edges_at(part, Axis.Z, X=L) + _edges_at(part, Axis.X, Z=L), END_RADIUS)

    # Gusset: triangle in XZ, embedded 1 mm into the legs so the union is clean
    with BuildPart() as gusset:
        with BuildSketch(Plane.XZ):
            Polygon(
                (T - 1, T - 1),
                (T + GUSSET_SIZE, T - 1),
                (T + GUSSET_SIZE, T),
                (T, T + GUSSET_SIZE),
                (T - 1, T + GUSSET_SIZE),
                align=None,
            )
        extrude(amount=GUSSET_THICKNESS / 2, both=True)
    part = part + gusset.part

    for y in (-HOLE_Y, HOLE_Y):
        part = part - _counterbore_cutter(Plane(origin=(HOLE_OFFSET, y, T), z_dir=(0, 0, 1)))
        part = part - _counterbore_cutter(Plane(origin=(T, y, HOLE_OFFSET), z_dir=(1, 0, 0)))

    return part


if __name__ == "__main__":
    part = build()
    assert part.is_valid, "Part failed validation"

    bb = part.bounding_box()
    print(f"Volume: {part.volume:.3f} mm^3")
    print(f"Bounding box: {bb.size.X:.3f} x {bb.size.Y:.3f} x {bb.size.Z:.3f} mm")

    EXPORT_DIR.mkdir(exist_ok=True)
    export_step(part, EXPORT_DIR / "l_bracket.step")
    export_stl(part, EXPORT_DIR / "l_bracket.stl")
    print(f"Exported to {EXPORT_DIR}")
