# Standard values for simple parts

Use these and name the source in the report. If a value you need isn't here, ask the
user. Don't guess. All mm.

## Metric socket head cap screws: ISO 4762 heads, ISO 273 clearance holes

| Size | Clearance fine (ISO 273) | Clearance medium (ISO 273) | Head Ø dk (ISO 4762) | Head height k (ISO 4762) | Counterbore Ø (house rule) | Counterbore depth (house rule) |
|---|---|---|---|---|---|---|
| M2   | 2.2  | 2.4  | 3.8  | 2.0  | 4.5  | 2.4  |
| M2.5 | 2.7  | 2.9  | 4.5  | 2.5  | 5.5  | 2.9  |
| M3   | 3.2  | 3.4  | 5.5  | 3.0  | 6.5  | 3.4  |
| M4   | 4.3  | 4.5  | 7.0  | 4.0  | 8.0  | 4.4  |
| M5   | 5.3  | 5.5  | 8.5  | 5.0  | 9.5  | 5.4  |
| M6   | 6.4  | 6.6  | 10.0 | 6.0  | 11.0 | 6.4  |
| M8   | 8.4  | 9.0  | 13.0 | 8.0  | 14.0 | 8.4  |
| M10  | 10.5 | 11.0 | 16.0 | 10.0 | 17.0 | 10.4 |

- Default to the **medium** clearance.
- **House rule, not a standard:** counterbore Ø = dk + 1.0, depth = k + 0.4, which seats
  the head flush with 0.4 mm to spare. Say "house rule" when you use it. For a
  counterbored hole, require at least 2 mm of material under the head (counterbore floor);
  otherwise thicken the part or ask.
- Edge distance: hole centre at least 1.5 × clearance Ø from any edge, and the counterbore
  wall to the edge at least 2 mm.

## 3D printing (FDM, 0.4 mm nozzle): project defaults

- Minimum wall: 1.2 mm (3 perimeters); 2 mm or more for anything load-bearing.
- Overhangs: keep to 45° or steeper from horizontal. Chamfer (don't fillet) edges that
  sit on the bed. Horizontal round holes up to about Ø10 print without support.
- Printed holes come out about 0.1–0.2 mm undersize. Don't compensate in the model unless
  the user asks. Mention it instead.

## Not covered yet: ask before using

Threads and tapped holes (bd_warehouse has ISO threads, which need sizes agreed first),
heat-set inserts, NPT/BSP ports, O-ring grooves, bearings, press fits, tolerance classes.
