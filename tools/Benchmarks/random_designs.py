"""Generates randomized and edge-case designs in Mechanism Studio (headless Edge), runs Studio's analyses on each and
writes their SOLIDWORKS exchange files (with Studio's results embedded) for analytic_benchmarks.py and the SOLIDWORKS
runner (MechanismStudio.TestRunner --verify-all).

    python -I random_designs.py <output folder> [--n 8] [--seed 1]

Random designs vary link lengths, cross-sections, materials, drive speeds and accelerations, motion range, assembly
branch, payload, external force and the direction and size of gravity. Edge cases are added deliberately: a four-bar
close to its change point, a slider-crank with a short rod, a 2R arm starting fully stretched, zero gravity, heavy
payloads and a non-Grashof four-bar driven past the angle where it can no longer assemble."""
import json, math, pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "StudioStudy"))
from cdp import Browser

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = sys.argv[1:]
def opt(name, default):
    if name in args: i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
    return default
N = int(opt("--n", "8")); SEED = int(opt("--seed", "1")); ONLY = opt("--only", None)
HEAVY = opt("--heavy", "0"); SKETCHES = opt("--sketches", "0"); BORES = opt("--bores", None); KINETO = opt("--kineto", "0")  # --kineto 1: Studio's own structural display in kineto-static mode; --heavy 1: two heavily loaded designs; --sketches k: k each of three random drawn types; --bores 4: joint bores (eye ends) on, 4 mm pin holes
out = pathlib.Path(args[0]); out.mkdir(parents=True, exist_ok=True)
rng = random.Random(SEED)
MATS = ["Aluminium", "Steel", "PLA", "ABS", "CarbonFiber"]


def section():
    return {"B": round(rng.uniform(5, 25), 1), "H": round(rng.uniform(3, 15), 1), "material": rng.choice(MATS)}


def loads():
    g = rng.choice([9.81, 9.81, 9.81, 0.0, 3.7])
    a = math.radians(rng.choice([-90, -90, -60, -120, 0]))
    return {"payload": round(rng.choice([0, rng.uniform(0, 0.5), rng.uniform(0.5, 2)]), 3),
            "fx": round(rng.uniform(-5, 5), 2), "fy": round(rng.uniform(-5, 5), 2),
            "gx": round(g * math.cos(a), 4), "gy": round(g * math.sin(a), 4)}


def drive():
    return {"omega": round(rng.uniform(0.2, 4), 3), "alpha": round(rng.choice([0, rng.uniform(-0.5, 2)]), 3)}


def serial(n, name, edge=None):
    links = []
    for k in range(n):
        l = {"L": round(rng.uniform(40, 250)), **section()}
        if k: l.update(angle=round(rng.uniform(-150, 150)), cmdSpeed=round(rng.uniform(-2, 2), 3), cmdAccel=round(rng.choice([0, rng.uniform(-1, 1)]), 3))
        links.append(l)
    q0 = round(rng.uniform(-180, 90)); span = rng.uniform(30, 240)
    d = {"preset": "2R planar" if n == 2 else "3R planar", "family": "Open-loop", "links": links,
         "qmin": q0, "qmax": round(q0 + span), "qsteps": 61, **drive(), **loads()}
    if edge == "stretched": links[1].update(angle=0, cmdSpeed=0.0, cmdAccel=0.0); d["note"] = "starts and stays fully stretched (singular arm)"
    return name, d


def four_bar(name, edge=None):
    while True:
        a, b, c, g = (rng.uniform(20, 200) for _ in range(4))
        s, l = min(a, b, c, g), max(a, b, c, g)
        if edge == "nongrashof":
            a, b, c, g = 80.0, 60.0, 70.0, 100.0  # s + l = 160 > p + q = 150; the loop opens for crank angles near 130-230 deg
            break
        if s + l < a + b + c + g - s - l and a == s: break  # Grashof crank-rocker: the crank turns fully
    if edge == "changepoint":
        a, g = 40.0, 100.0; b = rng.uniform(90, 140); c = g + b - a - 0.5  # a + c = b + g - 0.5 (within 0.2 % of a change point)
    d = {"preset": "Four-Bar", "family": "Closed-loop", "links": [{"L": round(a, 2), **section()}, {"L": round(b, 2), **section()}, {"L": round(c, 2), **section()}, {"L": round(g, 2), **section()}],
         "branch": rng.choice(["upper", "lower"]), "qmin": 0, "qmax": 360 if edge != "nongrashof" else 270, "qsteps": 91, **drive(), **loads()}
    if edge: d["note"] = {"changepoint": "close to the change point (a + c = b + g - 0.5 mm)", "nongrashof": "non-Grashof: cannot turn fully; range set past its limit"}[edge]
    return name, d


def slider_crank(name, edge=None):
    r = rng.uniform(30, 150); l = r * (rng.uniform(1.3, 5) if edge != "shortrod" else 1.08)
    d = {"preset": "Slider-Crank", "family": "Closed-loop", "links": [{"L": round(r, 2), **section()}, {"L": round(l, 2), **section()}, {"L": round(rng.uniform(20, 80)), **section()}, None],
         "qmin": 0, "qmax": rng.choice([360, 720]), "qsteps": 121, **drive(), **loads()}
    if edge: d["note"] = "short connecting rod (l = 1.08 r): large rod angle and slider acceleration"
    return name, d


def sketch_js(family, nodes, edges, driver=None, ee=None):
    js = (f"family.value='{family}';updatePresetList();preset.value='Custom drawn';loadPreset();"
          f"sketchNodes={json.dumps([{'x': round(x, 2), 'y': round(y, 2), 'type': t} for x, y, t in nodes])};sketchEdges={json.dumps(edges)};")
    if driver is not None: js += f"document.getElementById('graphDriver').value={driver};document.getElementById('graphEE').value={ee};"
    return js + "buildLinksFromSketch();"


def sketch_two_loop(name):
    # Studio's two-loop graph (six bars, three ground pivots) with every joint moved at random by up to 12 mm.
    base = [(0, 0), (40, 40), (140, 40), (100, 0), (240, 40), (200, 0)]
    nodes = [(x + rng.uniform(-12, 12), y + rng.uniform(-12, 12), "fixed" if i in (0, 3, 5) else "revolute") for i, (x, y) in enumerate(base)]
    d = {"js": sketch_js("Closed-loop", nodes, [[0, 1], [1, 2], [2, 3], [3, 0], [2, 4], [4, 5], [5, 3]], 1, 5),
         "qmin": round(rng.uniform(0, 40)), "qsteps": 91, **drive(), **loads()}
    d["qmax"] = d["qmin"] + round(rng.uniform(30, 90)); d["note"] = "randomised drawn two-loop (six-bar) mechanism"
    return name, d


def sketch_four_bar(name):
    g = rng.uniform(80, 160); a = rng.uniform(20, 0.35 * g); t = math.radians(rng.uniform(30, 150))
    B = (a * math.cos(t), a * math.sin(t)); C = (g * rng.uniform(0.6, 1.1), rng.uniform(40, 110))
    nodes = [(0, 0, "fixed"), (B[0], B[1], "revolute"), (C[0], C[1], "revolute"), (g, 0, "fixed")]
    d = {"js": sketch_js("Closed-loop", nodes, [[0, 1], [1, 2], [2, 3], [3, 0]], 1, 2),
         "qmin": round(math.degrees(t)), "qsteps": 91, **drive(), **loads()}
    d["qmax"] = d["qmin"] + round(rng.uniform(20, 70)); d["note"] = "randomised drawn four-bar"
    return name, d


def sketch_tree(name):
    # Random branching open tree: first link driven, the other joints held (as in Studio's custom open trees).
    nodes = [(0, 0, "fixed"), (rng.uniform(50, 120), rng.uniform(-40, 60), "revolute")]
    edges = [[0, 1]]
    for k in range(rng.choice([2, 3])):
        p = rng.choice(range(1, len(nodes)))
        nodes.append((nodes[p][0] + rng.uniform(30, 90), nodes[p][1] + rng.uniform(-70, 70), "revolute")); edges.append([p, len(nodes) - 1])
    d = {"js": sketch_js("Open-loop", nodes, edges), "qmin": round(rng.uniform(-60, 0)), "qsteps": 61, **drive(), **loads()}
    d["qmax"] = d["qmin"] + round(rng.uniform(40, 120)); d["note"] = "randomised drawn open tree with held joints"
    return name, d


designs = []
if HEAVY == "1":
    # Heavily loaded designs (bar safety factor near 2) for the structural comparison at realistic stress.
    al = lambda L, B, H, **k: {"L": L, "B": B, "H": H, "material": "Aluminium", **k}
    designs += [("heavy_2R", {"preset": "2R planar", "family": "Open-loop", "links": [al(200, 8, 5), al(150, 8, 5, angle=-30, cmdSpeed=0.3, cmdAccel=0)],
                              "qmin": -30, "qmax": 30, "qsteps": 31, "omega": 0.3, "alpha": 0, "payload": 2.0, "fx": 0, "fy": 0, "gx": 0, "gy": -9.81,
                              "note": "2 kg payload on thin aluminium bars (bar SF about 2)"}),
                ("heavy_fourbar", {"preset": "Four-Bar", "family": "Closed-loop", "links": [al(None, 6, 4), al(None, 6, 4), al(None, 6, 4), al(None, 6, 4)],
                                   "qmin": 0, "qmax": 360, "qsteps": 73, "omega": 1.0, "alpha": 0, "payload": 0.5, "fx": 120, "fy": -120, "gx": 0, "gy": -9.81,
                                   "note": "170 N load on the coupler of a thin aluminium four-bar"})]
    for _, d in designs:
        for l in d["links"]:
            if l.get("L") is None: del l["L"]
for i in range(int(SKETCHES)):
    designs += [sketch_two_loop(f"sketch_twoloop_{i + 1:02d}"), sketch_four_bar(f"sketch_fourbar_{i + 1:02d}"), sketch_tree(f"sketch_tree_{i + 1:02d}")]
for i in range(N):
    designs.append(serial(2, f"rand_2R_{i + 1:02d}"))
    designs.append(serial(3, f"rand_3R_{i + 1:02d}"))
    designs.append(four_bar(f"rand_fourbar_{i + 1:02d}"))
    designs.append(slider_crank(f"rand_slider_{i + 1:02d}"))
designs += [serial(2, "edge_2R_stretched", "stretched"), four_bar("edge_fourbar_changepoint", "changepoint"),
            four_bar("edge_fourbar_nongrashof", "nongrashof"), slider_crank("edge_slider_shortrod", "shortrod")]
zname, z = serial(2, "edge_2R_zero_gravity"); z.update(gx=0, gy=0, payload=2.0, note="zero gravity, 2 kg payload"); designs.append((zname, z))

SET = """(d=>{if(d.js){(0,eval)(d.js);}else{family.value=d.family;updatePresetList();preset.value=d.preset;loadPreset();}
  const set=(id,v)=>{const e=document.getElementById(id);if(!e||v===undefined)return;e.value=String(v);e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'));};
  if(d.branch)set('fourbarBranch',d.branch);
  (d.links||[]).forEach((l,i)=>{if(l)Object.assign(links[i],l);});
  for(const k of ['qmin','qmax','qsteps','omega','alpha','payload','fx','fy','gx','gy'])set(k,d[k]);
  if(d.kineto){set('structLoadMode','kineto');}
  if(d.bores){set('pinDia',d.bores);const jb=document.getElementById('jointBores');jb.checked=true;jb.dispatchEvent(new Event('change'));}
  renderAll();return 1;})"""
RUN = "(async()=>{taskRunning=true;cancelRequested=false;let err=null;try{await evaluateAll();}catch(e){err=String(e&&e.message||e);}finally{taskRunning=false;}return {err,status:statusBox.textContent};})()"

b = Browser((ROOT / "Studio" / "index.html").as_uri())
index = {}
try:
    for name, d in designs:
        if ONLY and name not in ONLY.split(","): continue
        try:
            b.eval(SET + "(" + json.dumps({**d, "bores": BORES, "kineto": KINETO == "1"}) + ")")
            r = b.eval(RUN, timeout_ms=900_000)
            x = b.eval(f"swExchange({{pose:'start',includeResults:true,name:'{name}'}})", timeout_ms=900_000)
            (out / f"{name}.msx.json").write_text(json.dumps(x), encoding="utf-8")
            rows = len(((x.get("verification") or {}).get("motion") or {}).get("rows", []))
            index[name] = {"design": d, "studioError": r["err"], "status": r["status"], "motionRows": rows, "warnings": x.get("warnings", [])}
            print(f"{name:<28} rows {rows:4d}  {('ERROR ' + r['err']) if r['err'] else ''} {' | '.join(x.get('warnings', []))[:160]}", flush=True)
        except Exception as e:
            index[name] = {"design": d, "failed": str(e)}
            print(f"{name:<28} FAILED {e}", flush=True)
finally:
    prev = out / "designs.json"
    merged = json.loads(prev.read_text(encoding="utf-8")) if ONLY and prev.exists() else {}
    merged.update(index)
    prev.write_text(json.dumps(merged, indent=1), encoding="utf-8")
    b.close()
