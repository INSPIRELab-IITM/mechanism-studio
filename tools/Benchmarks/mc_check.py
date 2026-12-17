"""Monte Carlo statistics check: are Studio's tolerance statistics (mean and 95th percentile of the tip error from N random
trials) what N trials of the stated tolerance model should give, and is N large enough?

    python -I mc_check.py <folder of *.msx.json> [--out report.md]

Independent reference: the tip error is linearised with the per-parameter sensitivities in the exchange file (each one is
confirmed separately by rebuilding that perturbation in SOLIDWORKS, see --verify-all tolerance), and 400 000 trials are
drawn from Studio's stated tolerance model: every length, angle, encoder and backlash value uniform in +/- its tolerance;
each pin's clearance offset uniform over a disk of the clearance radius. From the reference distribution, 20 000 sets of
N trials give the range in which Studio's N-trial mean and 95th percentile should fall (99 % interval). Also reported:
the number of trials needed for the mean and the 95th percentile to be within +/- 5 % (95 % confidence).

Studio draws its trials from a seeded generator (mulberry32, default seed 42), so every design with the same parameter
list gets the same random numbers, and their samples are not independent: one unlucky draw puts all of them outside
the interval together. When a statistic falls outside, the check therefore replays Studio's exact seeded draws on the
linearised model. If the replay gives Studio's mean and 95th percentile within 5 %, Studio sampled the stated model
correctly and the result is "PASS (seeded sample)"; otherwise it is a FAIL."""
import json, pathlib, re, sys
import numpy as np


def p95(a, axis=-1):
    s = np.sort(a, axis=axis); n = s.shape[axis]
    return np.take(s, int(np.floor(0.95 * (n - 1))), axis=axis)  # Studio's definition


def mulberry32(seed):  # Studio's seededRandom
    a = seed & 0xFFFFFFFF
    def imul(x, y): return (x * y) & 0xFFFFFFFF
    def r():
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF; t = a
        t = imul(t ^ (t >> 15), t | 1)
        t ^= (t + imul(t ^ (t >> 7), t | 61)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return r


def replay(t, sens, seed, n):
    """Studio's own N seeded trials (same generator, seed and parameter order as monteCarloReference) on the linear model."""
    rnd, out = mulberry32(seed), np.empty(n)
    for k in range(n):
        disks, ex, ey = {}, 0.0, 0.0
        for s in t["specs"]:
            tol = s.get("tol") or 0.0
            if s["kind"] != "clearance": v = (rnd() * 2 - 1) * tol
            else:
                m = re.match(r"(.*) clearance ([xy]) \(mm\)$", s["label"]); key = m.group(1)
                if key not in disks:
                    th = 2 * np.pi * rnd(); r = tol * np.sqrt(rnd()); disks[key] = (r * np.cos(th), r * np.sin(th))
                v = disks[key][0 if m.group(2) == "x" else 1]
            d = sens.get(s["label"], (0.0, 0.0)); ex += v * d[0]; ey += v * d[1]
        out[k] = np.hypot(ex, ey)
    return out


def run(path, rng):
    x = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    t = (x.get("verification") or {}).get("tolerance")
    if not t or not t.get("monteCarlo"): return None
    sens = {s["param"]: (s.get("dx") or 0.0, s.get("dy") or 0.0) for s in t["sensitivity"]}
    uni, disks, missing = [], {}, []
    for s in t["specs"]:
        tol = s.get("tol") or 0.0
        if tol <= 0: continue
        if s["label"] not in sens: missing.append(s["label"]); continue
        d = sens[s["label"]]
        if s["kind"] == "clearance":
            m = re.match(r"(.*) clearance ([xy]) \(mm\)$", s["label"])
            key = m.group(1); disks.setdefault(key, [tol, (0.0, 0.0), (0.0, 0.0)])
            disks[key][1 if m.group(2) == "x" else 2] = d
        else:
            uni.append((tol, d))
    M = 400_000
    e = np.zeros((M, 2))
    for tol, d in uni:
        u = rng.uniform(-tol, tol, M); e[:, 0] += u * d[0]; e[:, 1] += u * d[1]
    for tol, dx, dy in disks.values():
        th = rng.uniform(0, 2 * np.pi, M); r = tol * np.sqrt(rng.uniform(0, 1, M))
        cx, cy = r * np.cos(th), r * np.sin(th)
        e[:, 0] += cx * dx[0] + cy * dy[0]; e[:, 1] += cx * dx[1] + cy * dy[1]
    err = np.hypot(e[:, 0], e[:, 1])
    mc = t["monteCarlo"]; n = int(mc["n"])
    sets = err[rng.integers(0, M, size=(20_000, n))]
    means, p95s = sets.mean(axis=1), p95(sets, axis=1)
    lo_m, hi_m = np.percentile(means, [0.5, 99.5]); lo_p, hi_p = np.percentile(p95s, [0.5, 99.5])
    ref_mean, ref_p95, ref_std = err.mean(), p95(err), err.std()
    # trials for +/- 5 % at 95 % confidence: mean via the CLT; p95 via the binomial order-statistic interval
    n_mean = int(np.ceil((1.96 * ref_std / (0.05 * ref_mean)) ** 2))
    f = 1 / (np.percentile(err, 95.5) - np.percentile(err, 94.5)) * 0.01  # density at the 95th percentile
    n_p95 = int(np.ceil((1.96 * np.sqrt(0.95 * 0.05) / (f * 0.05 * ref_p95)) ** 2))
    seeded = None
    if not (lo_m <= mc["mean"] <= hi_m and lo_p <= mc["p95"] <= hi_p):
        rp = replay(t, sens, int(mc.get("seed", 42)), n)
        seeded = (float(rp.mean()), float(p95(rp)))
    return {"n": n, "studio_mean": mc["mean"], "studio_p95": mc["p95"], "ref_mean": ref_mean, "ref_p95": ref_p95, "seeded": seeded,
            "mean_range": (lo_m, hi_m), "p95_range": (lo_p, hi_p),
            "mean_ok": lo_m <= mc["mean"] <= hi_m, "p95_ok": lo_p <= mc["p95"] <= hi_p,
            "n_mean": n_mean, "n_p95": n_p95, "params": len(uni) + 2 * len(disks), "missing": missing}


def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args: i = args.index("--out"); out = pathlib.Path(args[i + 1]); del args[i:i + 2]
    rng = np.random.default_rng(2026)
    lines = ["| Mechanism | Parameters | Trials | Studio mean (mm) | Expected range | Studio 95th pct (mm) | Expected range | Linear reference mean / 95th (mm) | Trials for +/-5 % (mean / 95th) |",
             "|---|---|---|---|---|---|---|---|---|"]
    ok = True
    for f in sorted(pathlib.Path(args[0]).glob("*.msx.json")):
        r = run(f, rng)
        if r is None: continue
        name = f.name.replace(".msx.json", "")
        good = r["mean_ok"] and r["p95_ok"]; tag = "PASS" if good else "FAIL"
        if not good and r["seeded"]:
            sm, sp = r["seeded"]
            if abs(sm - r["studio_mean"]) <= 0.05 * r["studio_mean"] and abs(sp - r["studio_p95"]) <= 0.05 * r["studio_p95"]:
                good, tag = True, "PASS (seeded sample)"
        ok &= good
        print(f"{tag} {name:<24} mean {r['studio_mean']:.4f} in [{r['mean_range'][0]:.4f}, {r['mean_range'][1]:.4f}]  "
              f"p95 {r['studio_p95']:.4f} in [{r['p95_range'][0]:.4f}, {r['p95_range'][1]:.4f}]  N {r['n']}; for +/-5 %: {r['n_mean']} / {r['n_p95']}"
              + (f"  (no sensitivity for: {', '.join(r['missing'])})" if r["missing"] else "")
              + (f"; Studio's seeded draws on the linear model: mean {r['seeded'][0]:.4f}, p95 {r['seeded'][1]:.4f}" if r["seeded"] else ""))
        lines.append(f"| {name} | {r['params']} | {r['n']} | {r['studio_mean']:.4f} {'' if r['mean_ok'] else '(outside)'} | {r['mean_range'][0]:.4f}-{r['mean_range'][1]:.4f} | "
                     f"{r['studio_p95']:.4f} {'' if r['p95_ok'] else '(outside)'} | {r['p95_range'][0]:.4f}-{r['p95_range'][1]:.4f} | {r['ref_mean']:.4f} / {r['ref_p95']:.4f} | {r['n_mean']} / {r['n_p95']} |")
    if out: out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Studio's Monte Carlo statistics are consistent with the tolerance model." if ok else "Some statistics fall outside the expected range.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
