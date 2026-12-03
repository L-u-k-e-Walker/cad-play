"""Test block: rectangular block with a centered through hole.

Run: uv run python parts/test_block.py
Exports STEP and STL to exports/.
"""

from pathlib import Path

from build123d import Align, Box, Cylinder, Mode, BuildPart, export_step, export_stl

# --- Parameters (mm) ---
LENGTH = 40.0  # X
WIDTH = 20.0  # Y
HEIGHT = 10.0  # Z
HOLE_DIAMETER = 6.0  # through hole along Z, centered in the XY face

EXPORT_DIR = Path(__file__).resolve().parent.parent / "exports"


def build():
    with BuildPart() as block:
        # Bottom face on Z=0, centered in XY
        Box(LENGTH, WIDTH, HEIGHT, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(
            HOLE_DIAMETER / 2,
            HEIGHT,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
            mode=Mode.SUBTRACT,
        )
    return block.part


if __name__ == "__main__":
    part = build()
    assert part.is_valid, "Part failed validation"

    bb = part.bounding_box()
    print(f"Volume: {part.volume:.3f} mm^3")
    print(f"Bounding box: {bb.size.X:.3f} x {bb.size.Y:.3f} x {bb.size.Z:.3f} mm")

    EXPORT_DIR.mkdir(exist_ok=True)
    export_step(part, EXPORT_DIR / "test_block.step")
    export_stl(part, EXPORT_DIR / "test_block.stl")
    print(f"Exported to {EXPORT_DIR}")
