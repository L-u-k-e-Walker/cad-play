"""Grade the agent's FreeCAD models against the benchmark answer key.

Run with FreeCAD's Python:
    "%LOCALAPPDATA%/Programs/FreeCAD 1.1/bin/python.exe" bench/grade.py [case_id ...] [--md FILE]

Expects bench_out/<id>/<id>.py (written by the agent under test). For each case:
  build      rerun the script (CADPLAY_EXPORTS=bench_out/<id>) -> exit 0, <id>.FCStd written
  structure  one Body; no feature errors; every sketch fully constrained, no conflicts or
             redundancies; Params sheet with the required keys at the nominal values; every
             dimensional sketch constraint, feature length and pattern count driven by an
             expression;
             required feature types present
  geometry   single valid, non-self-intersecting solid; volume within 0.01 %; bbox within 0.01 mm; probe points
  workable   apply the case's edit to Params, recompute: no errors, valid single solid,
             volume within 0.01 %, edit probe points
Writes bench_out/<id>/grade.json; prints a summary table (and writes it to --md if given).
"""

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import FreeCAD as App
import Part  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "bench" / "cases"
OUT = ROOT / "bench_out"
sys.path.insert(0, str(ROOT / "freecad"))
from fc_common import exact_bbox, param_cell, self_intersections  # noqa: E402

VOL_TOL = 1e-4  # relative
BBOX_TOL = 1e-2  # mm
DIMENSIONAL = {"Distance", "DistanceX", "DistanceY", "Radius", "Diameter", "Angle"}
LENGTH_FEATURES = {"PartDesign::Pad", "PartDesign::Pocket"}


class Grade:
    def __init__(self, case_id):
        self.case_id = case_id
        self.groups = {g: [] for g in ("build", "structure", "geometry", "workable")}

    def add(self, group, name, ok, detail=""):
        self.groups[group].append({"check": name, "ok": bool(ok), "detail": detail})
        return ok

    def fail_all(self, groups, reason):
        for g in groups:
            self.add(g, "skipped", False, reason)

    def summary(self):
        s = {g: (sum(c["ok"] for c in cs), len(cs)) for g, cs in self.groups.items()}
        passed = sum(a for a, _ in s.values())
        total = sum(b for _, b in s.values())
        return s, passed, total

    def failures(self):
        return [f"{g}/{c['check']}" + (f" ({c['detail']})" if c["detail"] else "")
                for g, cs in self.groups.items() for c in cs if not c["ok"]]


def num(v):
    return float(v.split()[0]) if isinstance(v, str) else float(v)


def errored(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]


def expr_paths(obj):
    return {path.lstrip(".") for path, _ in obj.ExpressionEngine}


def undriven_constraints(sk):
    paths = expr_paths(sk)
    bad = []
    for i, c in enumerate(sk.Constraints):
        if c.Type not in DIMENSIONAL or not getattr(c, "Driving", True):
            continue
        if f"Constraints[{i}]" in paths or (c.Name and f"Constraints.{c.Name}" in paths):
            continue
        bad.append(f"{c.Type}[{i}]={c.Value:g}")
    return bad


def check_shape(g, group, shape, volume, solid, empty, bbox=None):
    selfint = self_intersections(shape) if shape.Solids else "no solid"
    valid = shape.isValid() and len(shape.Solids) == 1 and selfint is None
    g.add(group, "single valid solid", valid,
          f"valid={shape.isValid()} solids={len(shape.Solids)} self-intersection={selfint or 'none'}")
    if not valid and not shape.Solids:
        return
    v = shape.Volume
    g.add(group, "volume", abs(v - volume) / volume <= VOL_TOL, f"{v:.3f} vs {volume:.3f}")
    if bbox:
        bb = exact_bbox(shape)
        got = [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax]
        g.add(group, "bbox", all(abs(a - b) <= BBOX_TOL for a, b in zip(got, bbox)),
              f"{[round(x, 3) for x in got]}")
    wrong = [f"{p} should be solid" for p in solid if not shape.isInside(App.Vector(*p), 1e-6, True)]
    wrong += [f"{p} should be empty" for p in empty if shape.isInside(App.Vector(*p), 1e-6, True)]
    g.add(group, "probes", not wrong, "; ".join(wrong))


def grade_case(case, fc_python):
    cid = case["id"]
    g = Grade(cid)
    out = OUT / cid
    script = out / f"{cid}.py"
    fcstd = out / f"{cid}.FCStd"

    # ---- build
    if not g.add("build", "script exists", script.exists(), str(script.relative_to(ROOT))):
        g.fail_all(("structure", "geometry", "workable"), "no script")
        return g
    if fcstd.exists():
        fcstd.unlink()
    env = dict(os.environ, CADPLAY_EXPORTS=str(out))
    try:
        r = subprocess.run([fc_python, str(script)], env=env, capture_output=True, text=True, timeout=600)
        ok, tail = r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
        g.add("build", "script exits 0", ok, "" if ok else tail[0][:200])
    except subprocess.TimeoutExpired:
        g.add("build", "script exits 0", False, "timeout")
    if not g.add("build", "FCStd written", fcstd.exists()):
        g.fail_all(("structure", "geometry", "workable"), "no FCStd")
        return g

    # ---- structure
    doc = App.openDocument(str(fcstd))
    doc.recompute()
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    g.add("structure", "one Body", len(bodies) == 1, f"{len(bodies)} bodies")
    if not bodies:
        g.fail_all(("geometry", "workable"), "no Body")
        App.closeDocument(doc.Name)
        return g
    body = bodies[0]
    errs = errored(doc)
    g.add("structure", "no feature errors", not errs, ", ".join(errs))

    sketch_issues = []
    undriven = []
    for sk in (o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject"):
        solved = sk.solve() == 0
        if not (solved and getattr(sk, "FullyConstrained", False)) or sk.ConflictingConstraints or sk.RedundantConstraints:
            sketch_issues.append(f"{sk.Name}: full={getattr(sk, 'FullyConstrained', '?')} "
                                 f"conf={list(sk.ConflictingConstraints)} red={list(sk.RedundantConstraints)}")
        undriven += [f"{sk.Name}.{b}" for b in undriven_constraints(sk)]
    g.add("structure", "sketches fully constrained", not sketch_issues, "; ".join(sketch_issues))

    for f in body.Group:
        if f.TypeId in LENGTH_FEATURES and f.Type in ("Length", "TwoLengths") and "Length" not in expr_paths(f):
            undriven.append(f"{f.Name}.Length={f.Length.Value:g}")
        if f.TypeId in ("PartDesign::PolarPattern", "PartDesign::LinearPattern") and "Occurrences" not in expr_paths(f):
            undriven.append(f"{f.Name}.Occurrences={f.Occurrences}")
        if f.TypeId == "PartDesign::Hole":
            need = ["Diameter"] + (["HoleCutDiameter", "HoleCutDepth"] if f.HoleCutType == "Counterbore" else [])
            undriven += [f"{f.Name}.{n}" for n in need if n not in expr_paths(f)]
    g.add("structure", "dimensions driven by Params", not undriven, ", ".join(undriven[:8]))

    sheets = [o for o in doc.Objects if o.TypeId == "Spreadsheet::Sheet" and o.Label == "Params"]
    sheet = sheets[0] if sheets else None
    missing, wrong = [], []
    for key, val in case["params"].items():
        cell = sheet.getCellFromAlias(key) if sheet else None
        if not cell:
            missing.append(key)
            continue
        got = sheet.get(key)
        got = got.Value if hasattr(got, "Value") else float(got)
        if abs(got - num(val)) > 1e-6:
            wrong.append(f"{key}={got:g}")
    g.add("structure", "Params sheet keys", sheet is not None and not missing and not wrong,
          ("no Params sheet" if sheet is None else "") + " ".join([f"missing {m}" for m in missing] + wrong))

    present = {f.TypeId for f in body.Group}
    lacking = [t for t in case["required_features"] if t not in present]
    g.add("structure", "required features", not lacking, ", ".join(lacking))

    # ---- geometry
    e = case["expected"]
    check_shape(g, "geometry", body.Shape, e["volume"], e["solid"], e["empty"], e["bbox"])

    # ---- workable
    x = case["edit"]
    if sheet is None or missing:
        g.fail_all(("workable",), "Params sheet keys missing")
    else:
        for key, val in x["params"].items():
            sheet.set(sheet.getCellFromAlias(key), param_cell(val))
        doc.recompute()
        errs = errored(doc)
        g.add("workable", "recompute after edit", not errs, ", ".join(errs))
        check_shape(g, "workable", body.Shape, x["volume"], x["solid"], x["empty"])
    App.closeDocument(doc.Name)
    return g


def main(argv):
    md = None
    if "--md" in argv:
        i = argv.index("--md")
        md = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    fc_python = sys.executable
    cases = [tomllib.loads(f.read_text(encoding="utf-8")) for f in sorted(CASES.glob("*.toml"))]
    if argv:
        cases = [c for c in cases if c["id"] in argv]

    rows = ["| Case | Tier | Build | Structure | Geometry | Workable | Score | Failures |",
            "|---|---|---|---|---|---|---|---|"]
    grand = [0, 0, 0]
    for case in cases:
        g = grade_case(case, fc_python)
        s, passed, total = g.summary()
        allok = passed == total
        grand[0] += passed
        grand[1] += total
        grand[2] += allok
        (OUT / case["id"]).mkdir(parents=True, exist_ok=True)
        (OUT / case["id"] / "grade.json").write_text(json.dumps(
            {"case": case["id"], "passed": passed, "total": total, "groups": g.groups}, indent=2))
        cell = lambda grp: f"{s[grp][0]}/{s[grp][1]}"  # noqa: E731
        fails = "; ".join(g.failures()).replace("|", "/") or "-"
        rows.append(f"| {case['id']} | {case['tier']} | {cell('build')} | {cell('structure')} | "
                    f"{cell('geometry')} | {cell('workable')} | {'PASS' if allok else 'FAIL'} {passed}/{total} | {fails} |")
    rows.append(f"\n**{grand[2]}/{len(cases)} cases pass; {grand[0]}/{grand[1]} checks pass.**")
    text = "\n".join(rows)
    print(text)
    if md:
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
