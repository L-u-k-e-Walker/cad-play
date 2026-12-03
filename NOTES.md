# Notes

## test_block (2026-12-03)
- 40 × 20 × 10 mm block, Ø6 mm through hole along Z, centered. Volume 7717.257 mm³ (matches hand calc 8000 − π·3²·10).
- Worked: first try; bbox, hole extents and volume all checked.
- Failed / friction: build123d-mcp tools weren't loaded in the session, so it was modeled with build123d from the venv directly. No VTK/matplotlib in the venv, so the preview used a throwaway PIL flat-shaded renderer.
