"""GA synthesis check: does Studio's genetic algorithm reach a target that is known to be reachable, and does it do so
consistently across random seeds?

    python -I ga_check.py [--seeds 5]

For each case the target point is placed where the mechanism can certainly reach it (it is the end-effector position of a
known design, or well inside the arm's reach), all of Studio's design variables for that preset are enabled, and the GA
is run from the default design with several seeds. Reported: the target error before and after, evaluations, invalid
designs and run time. Pass: every seed brings the error below 1 % of the initial error or below 0.5 mm."""
import json, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "StudioStudy"))
from cdp import Browser

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = sys.argv[1:]
SEEDS = int(args[args.index("--seeds") + 1]) if "--seeds" in args else 5
REFINE = "--no-refine" not in args  # Studio's Nelder-Mead polish after the GA (on by default in Studio)
OUT = pathlib.Path(args[args.index("--out") + 1]) if "--out" in args else None
STUDIO = pathlib.Path(args[args.index("--studio") + 1]) if "--studio" in args else None  # another Studio build to test
RAW = "--raw-terms" in args  # objective in native units (Dimensionless terms off), the pre-normalisation behaviour
CASES = [
    ("2R arm, point well inside reach", "Open-loop", "2R planar", 120, 90),
    ("3R arm, point well inside reach", "Open-loop", "3R planar", 150, 60),
    ("Four-bar, coupler point target", "Closed-loop", "Four-Bar", 110, 70),
    # Straight-line path generation over a 0-120 deg crank stroke: no exact solution, so there is no pass mark; the spread
    # over seeds is the result.
    ("Four-bar, straight line y = 60 mm, x 40-140 mm", "Closed-loop", "Four-Bar", None, None),
]
SET = """((fam,ch,tx,ty,seed,refine,raw)=>{gaRefine.checked=refine;const nt=document.getElementById('normTerms');if(nt)nt.checked=!raw;family.value=fam;updatePresetList();preset.value=ch;loadPreset();
  document.querySelectorAll('[data-opt]').forEach(e=>{e.checked=true;e.dispatchEvent(new Event('change'));});
  const set=(k,v)=>{const e=document.getElementById(k);e.value=String(v);e.dispatchEvent(new Event('change'));};
  if(tx===null){set('qmin',0);set('qmax',120);set('targetMode','equation');set('pathEq','60');set('pathXmin',40);set('pathXmax',140);}else{set('targetMode','point');set('tx',tx);set('ty',ty);}set('pop',30);set('gen',40);set('gaSeed',seed);
  return [...document.querySelectorAll('[data-opt]')].map(e=>e.dataset.opt);})"""
RUN = "(async()=>{taskRunning=true;cancelRequested=false;try{await runGA();}catch(e){return {err:e.message}}finally{taskRunning=false;}const g=lastGA;return {first:g.history[0],last:g.history[g.history.length-1],evals:g.evals,invalid:g.invalid,elapsed:g.elapsed,terms:g.terms.raw||g.terms.terms,best:g.best,refine:g.refine};})()"

b = Browser((STUDIO or ROOT / "Studio" / "index.html").resolve().as_uri(), port=9334)
ok_all = True
summary = ["| Case | Method | Seeds | Best (mm) | Median (mm) | 90th percentile (mm) | Worst (mm) | Seeds below 0.1 mm |", "|---|---|---|---|---|---|---|---|"]
lines = ["| Case | Variables | Seed | Initial objective | Final objective | Target error (mm) | Evaluations | Invalid | Time (s) |", "|---|---|---|---|---|---|---|---|---|"]
try:
    for title, fam, ch, tx, ty in CASES:
        finals = []
        for seed in range(1, SEEDS + 1):
            var = b.eval(SET + f"({json.dumps(fam)},{json.dumps(ch)},{json.dumps(tx)},{json.dumps(ty)},{seed},{json.dumps(REFINE)},{json.dumps(RAW)})")
            r = b.eval(RUN, timeout_ms=1_800_000)
            if r.get("err"):
                print(f"{title} seed {seed}: ERROR {r['err']}"); ok_all = False; continue
            err = r["terms"][0]
            good = tx is None or err < 0.5 or err < 0.01 * r["first"]
            ok_all &= good
            finals.append(err)
            print(f"{'PASS' if good else 'FAIL'} {title:<34} seed {seed}: objective {r['first']:.4g} -> {r['last']:.4g}, target error {err:.4g} mm, {r['evals']} evals, {r['invalid']} invalid, {r['elapsed']:.1f} s, refinement {(r.get('refine') or {}).get('evaluations', 0)} evals", flush=True)
            lines.append(f"| {title} | {', '.join(var)} | {seed} | {r['first']:.4g} | {r['last']:.4g} | {err:.3g} | {r['evals']} | {r['invalid']} | {r['elapsed']:.1f} |")
        if finals:
            s = sorted(finals)
            summary.append(f"| {title} | {'GA + Nelder-Mead' if REFINE else 'GA only'} | {len(s)} | {s[0]:.3g} | {statistics.median(s):.3g} | {s[max(0, round(0.9 * len(s)) - 1)]:.3g} | {s[-1]:.3g} | {sum(e < 0.1 for e in s)}/{len(s)} |")
            print(f"     {title}: final target error median {statistics.median(finals):.3g} mm, worst {max(finals):.3g} mm over {len(finals)} seeds")
finally:
    b.close()
print("\n".join(lines))
print("\n".join(summary))
if OUT: OUT.write_text("\n".join(summary) + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
print("All GA cases converged." if ok_all else "Some GA runs did not reach the target.")
sys.exit(0 if ok_all else 1)
