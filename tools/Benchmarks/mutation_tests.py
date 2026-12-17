"""Mutation tests: can the independent checks actually detect a modelling error?

    python -I mutation_tests.py <folder of *.msx.json> [--out report.md]

Each exchange file carries Studio's results. A mutation changes either the model the benchmark rebuilds (the same as Studio
having that bug) or Studio's own results, and analytic_benchmarks.py is run again. A mutation is DETECTED when some
quantity then differs from Studio by more than the benchmark's pass limit (0.05 % of peak); MISSED otherwise. Mutations
that cannot act on a design (for example gravity on a zero-gravity design) are reported as not applicable.

The mutations are the kinds of error a mechanism tool or a CAD transfer realistically makes: an inertia formula without the
width term, a link 1 % heavier, all lengths 1 % long, one joint 0.1 mm out of place, gravity reversed, one gravity
component dropped, payload or external force ignored, and Studio's efforts 0.2 % off or one sample late."""
import copy, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import analytic_benchmarks as ab

LIMIT = 0.05  # % of peak, as in analytic_benchmarks


def motion_cols(x):
    m = x["verification"]["motion"]
    return m["columns"], m["rows"]


_bar_props = ab.bar_props
INERTIA_SCALE = [1.0]
def _scaled_bar_props(seg):
    m, i = _bar_props(seg); return m, i * INERTIA_SCALE[0]
ab.bar_props = _scaled_bar_props

def m_inertia(x):
    INERTIA_SCALE[0] = 0.99  # every bar's centroidal inertia 1 % low
    return True

def m_mass(x):
    b = next(b for b in x["bodies"] if not b["ground"])
    for s in b["segments"]: s["massKg"] *= 1.01
    return True

def m_scale(x):
    f = 1.01
    for b in x["bodies"]:
        for s in b["segments"]:
            s["a"] = [v * f for v in s["a"]]; s["b"] = [v * f for v in s["b"]]; s["length"] *= f
    for j in x["joints"]: j["p"] = [v * f for v in j["p"]]
    x["endEffector"]["p"] = [v * f for v in x["endEffector"]["p"]]
    return True

def m_joint(x):
    # Move the first joint that is not the primary drive's joint by 0.1 mm, with every segment end that sits on it.
    drive_joint = x["drives"][0]["joint"]
    j = next((j for j in x["joints"] if j["id"] != drive_joint), None)
    if j is None: return False
    p0 = list(j["p"]); d = 0.1
    j["p"] = [p0[0] + d, p0[1]]
    for b in x["bodies"]:
        for s in b["segments"]:
            for k in ("a", "b"):
                if abs(s[k][0] - p0[0]) < 1e-6 and abs(s[k][1] - p0[1]) < 1e-6: s[k] = [p0[0] + d, p0[1]]
    if abs(x["endEffector"]["p"][0] - p0[0]) < 1e-6 and abs(x["endEffector"]["p"][1] - p0[1]) < 1e-6:
        x["endEffector"]["p"] = [p0[0] + d, p0[1]]
    return True

def m_gravity_sign(x):
    if not any(x["gravity"]): return False
    x["gravity"] = [-v for v in x["gravity"]]; return True

def m_gravity_component(x):
    g = x["gravity"]
    if not (g[0] and g[1]): return False
    k = 0 if abs(g[0]) < abs(g[1]) else 1  # drop the smaller component (the old tilted-gravity bug)
    g[k] = 0.0; return True

def m_payload(x):
    p = x.get("payload") or {}
    if not p.get("massKg"): return False
    p["massKg"] = 0.0; return True

def m_force(x):
    f = x.get("externalForce") or [0, 0]
    if not any(f): return False
    x["externalForce"] = [0.0, 0.0]; return True

def m_effort_scale(x):
    cols, rows = motion_cols(x)
    idx = [i for i, c in enumerate(cols) if c.startswith("effort")]
    for r in rows:
        for i in idx: r[i] *= 1.002
    return True

def m_effort_lag(x):
    cols, rows = motion_cols(x)
    idx = [i for i, c in enumerate(cols) if c.startswith("effort")]
    prev = [rows[0][i] for i in idx]
    for r in rows[1:]:
        cur = [r[i] for i in idx]
        for k, i in enumerate(idx): r[i] = prev[k]
        prev = cur
    return True


# (title, mutation, size applied, unit of size) - size None: an all-or-nothing error.
MUTATIONS = [
    ("Bar centroidal inertia low", m_inertia, 1.0, "%"),
    ("First moving link heavier", m_mass, 1.0, "%"),
    ("All lengths long", m_scale, 1.0, "%"),
    ("One joint out of place", m_joint, 0.1, "mm"),
    ("Studio efforts high", m_effort_scale, 0.2, "%"),
    ("Gravity reversed", m_gravity_sign, None, ""),
    ("Smaller gravity component dropped", m_gravity_component, None, ""),
    ("Payload ignored", m_payload, None, ""),
    ("External force ignored", m_force, None, ""),
    ("Studio efforts one sample late", m_effort_lag, None, ""),
]
NOISE_FACTOR = 10  # sensitivity limit: 10 x the unmutated difference of the same design


def worst(path_or_x):
    tmp = pathlib.Path(TMP) / "mutant.msx.json"
    tmp.write_text(json.dumps(path_or_x), encoding="utf-8")
    try:
        name, res, skip = ab.run(tmp)
    except ValueError as e:
        return float("inf"), "loop cannot close: " + str(e)[:60]
    if res is None: return None, skip
    best, what = 0.0, ""
    for c, (d, pk, _) in res["motion"].items():
        if pk > 0 and 100 * d / pk > best: best, what = 100 * d / pk, c
    if res.get("rcm") and res["rcm"][0] > 0.001 and best < LIMIT: best, what = float("inf"), "remote centre moves"
    return best, what


def main():
    global TMP
    args = sys.argv[1:]
    out = None
    if "--out" in args: i = args.index("--out"); out = pathlib.Path(args[i + 1]); del args[i:i + 2]
    folder = pathlib.Path(args[0])
    TMP = pathlib.Path(__file__).resolve().parent / "__mutants__"; TMP.mkdir(exist_ok=True)
    files = sorted(folder.glob("*.msx.json"))
    # per mutation: designs applied, detected at the 0.05 % limit, detected at the noise limit, smallest detectable sizes
    tally = {m[0]: {"n": 0, "lim": 0, "noise": 0, "na": 0, "min_lim": [], "min_noise": []} for m in MUTATIONS}
    lines = ["| Design | Mutation | Size | Largest difference (% of peak) | Quantity | At 0.05 % limit | At noise limit | Smallest detectable (0.05 % / noise) |", "|---|---|---|---|---|---|---|---|"]
    for f in files:
        x0 = json.loads(f.read_text(encoding="utf-8"))
        base, _ = worst(x0)
        if base is None:
            print(f"{f.stem}: no independent model, skipped"); continue
        noise = max(NOISE_FACTOR * base, 1e-9)
        print(f"== {f.stem} (unmutated: {base:.2g} % of peak; noise limit {noise:.2g} %)")
        for title, fn, size, unit in MUTATIONS:
            x = copy.deepcopy(x0); t = tally[title]
            applies = fn(x)
            if not applies:
                t["na"] += 1; INERTIA_SCALE[0] = 1.0; continue
            w, what = worst(x); INERTIA_SCALE[0] = 1.0
            if w is None: t["na"] += 1; continue
            t["n"] += 1
            a, b = w > LIMIT, w > noise
            t["lim"] += a; t["noise"] += b
            smallest = ""
            if size is not None and w > 0 and w != float("inf"):
                s1, s2 = size * LIMIT / w, size * noise / w
                t["min_lim"].append(s1); t["min_noise"].append(s2)
                smallest = f"{s1:.3g} {unit} / {s2:.3g} {unit}"
            label = f"{size} {unit}" if size is not None else ""
            print(f"   {title:<36} {label:<7} {w:12.4g} %  {'yes' if a else 'no ':<4} {'yes' if b else 'no ':<4} {smallest}  {what}")
            lines.append(f"| {f.stem} | {title} | {label} | {w:.4g} | {what} | {'detected' if a else 'missed'} | {'detected' if b else 'missed'} | {smallest} |")
    summary = ["| Mutation | Size applied | Designs | Detected at 0.05 % of peak | Detected at noise limit | Smallest detectable at 0.05 % (median, worst) | Smallest detectable at noise limit (median, worst) |", "|---|---|---|---|---|---|---|"]
    import statistics as st
    for title, fn, size, unit in MUTATIONS:
        t = tally[title]
        def rng(v): return f"{st.median(v):.3g} {unit}, {max(v):.3g} {unit}" if v else ""
        summary.append(f"| {title} | {f'{size} {unit}' if size is not None else 'all or nothing'} | {t['n']} | {t['lim']}/{t['n']} | {t['noise']}/{t['n']} | {rng(t['min_lim'])} | {rng(t['min_noise'])} |")
    print("\n".join(summary))
    if out: out.write_text("\n".join(summary) + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    missed = sum(t["n"] - t["noise"] for t in tally.values())
    print("Every applicable mutation is detected at the noise limit." if missed == 0 else f"{missed} mutation(s) not detected even at the noise limit.")
    return 0 if missed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
