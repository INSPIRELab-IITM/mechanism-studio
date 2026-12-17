"""End-to-end mutation test for the SOLIDWORKS comparison: writes deliberately wrong copies of an exchange file.

    python -I sw_mutants.py <exchange file> <output folder>
    MechanismStudio.TestRunner --verify-all <output folder> --out <cad folder> --skip workspace,structural,tolerance

Each copy keeps Studio's results (the verification block) but changes the model that SOLIDWORKS builds, exactly as a bug
in Studio's export, mass model or the CAD transfer would. Every copy must end in FAIL / DISAGREE; the unmutated control
must agree."""
import copy, json, pathlib, sys

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
x0 = json.loads(src.read_text(encoding="utf-8"))
stem = src.name.replace(".msx.json", "")
moving = [b for b in x0["bodies"] if not b["ground"]]


def mass_model(x):
    b = next(bb for bb in x["bodies"] if bb["id"] == moving[1]["id"])
    for s in b["segments"]: s["massKg"] *= 1.05
    b["expectedMassKg"] = sum(s["massKg"] for s in b["segments"])
    return "Studio's mass model 5 % high on " + b["name"]


def joint(x, d=0.5):
    drive_joint = x["drives"][0]["joint"]
    j = next(j for j in x["joints"] if j["id"] != drive_joint)
    p0 = list(j["p"]); j["p"] = [p0[0] + d, p0[1]]
    for b in x["bodies"]:
        for s in b["segments"]:
            for k in ("a", "b"):
                if abs(s[k][0] - p0[0]) < 1e-6 and abs(s[k][1] - p0[1]) < 1e-6: s[k] = [p0[0] + d, p0[1]]
    for k in ("p",):
        e = x["endEffector"][k]
        if abs(e[0] - p0[0]) < 1e-6 and abs(e[1] - p0[1]) < 1e-6: x["endEffector"][k] = [p0[0] + d, p0[1]]
    return f"joint {j['id']} built {d} mm out of place"


def gravity(x):
    x["gravity"] = [-v for v in x["gravity"]]; return "gravity reversed in the export"


def load(x):
    p = x.get("payload") or {}
    if p.get("massKg"):
        p["massKg"] *= 2; return "payload mass doubled in the export"
    x["externalForce"] = [-v for v in x["externalForce"]]; return "external force reversed in the export"


def speed(x):
    x["drives"][0]["speed"] *= 1.01; return "drive speed 1 % high in the export"


cases = [("control", lambda x: "unmutated control"), ("mass", mass_model), ("joint", joint), ("gravity", gravity), ("load", load), ("speed", speed)]
index = {}
for key, fn in cases:
    x = copy.deepcopy(x0)
    what = fn(x)
    x["name"] = f"{stem}_mut_{key}"
    (out / f"{x['name']}.msx.json").write_text(json.dumps(x), encoding="utf-8")
    index[x["name"]] = what
    print(f"{x['name']:<30} {what}")
(out / "mutations.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
