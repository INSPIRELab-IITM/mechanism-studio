"""GA check with a mixed objective: position, velocity and orientation weighted together.

    python -I ga_mixed_check.py [--seeds 20] [--out report.md] [--pop 30] [--gen 40] [--only "Four-bar"]

For each preset a reference design is made by moving every GA variable to a fixed fraction of its range. That design's
end-effector position, velocity (linear and angular) and orientation at mid-motion become the target, so a design
that meets all three terms exactly is known to exist. The GA then starts from the preset's default design with weights
1/1/1 on the position, velocity and orientation terms, in 'combined' target mode, and is run with the dimensionless
terms on (the default) and off (native units, the behaviour before normalisation).

Reported per run: the final position error (mm), velocity error (mm/s and deg/s), orientation error (deg), and whether
the objective scales stayed locked at the starting design's values during the run. Pass (dimensionless terms only):
position < 0.5 mm, linear velocity < 1 % of the target speed, orientation < 0.5 deg, and the scales locked."""
import json, math, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "StudioStudy"))
from cdp import Browser

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = sys.argv[1:]
SEEDS = int(args[args.index("--seeds") + 1]) if "--seeds" in args else 20
OUT = pathlib.Path(args[args.index("--out") + 1]) if "--out" in args else None
POP = int(args[args.index("--pop") + 1]) if "--pop" in args else 30
GEN = int(args[args.index("--gen") + 1]) if "--gen" in args else 40
ONLY = args[args.index("--only") + 1] if "--only" in args else None
CASES = [("2R arm", "Open-loop", "2R planar"), ("3R arm", "Open-loop", "3R planar"), ("Four-bar", "Closed-loop", "Four-Bar")]

# Build the reference design, read its mid-motion state, restore the default design and set the target.
SET = """((fam,ch,seed,raw,pop,gen)=>{family.value=fam;updatePresetList();preset.value=ch;loadPreset();gaRefine.checked=true;
  document.getElementById('normTerms').checked=!raw;
  document.querySelectorAll('[data-opt]').forEach(e=>{e.checked=true;e.dispatchEvent(new Event('change'));});
  const b=getOptBounds(),base=cloneLinks(),fr=[0.3,0.7,0.35,0.65,0.4,0.6];
  b.forEach((x,i)=>applyParam(x.key,x.min+fr[i%fr.length]*(x.max-x.min)));
  const plan=motionPlan(),i=Math.floor(plan.n/2),q=val('qmin')+(val('qmax')-val('qmin'))*i/(plan.n-1),s=stateAt(q,plan);
  const ref={x:s.m.ee[0],y:s.m.ee[1],vx:s.tip.v[0]*1000,vy:s.tip.v[1]*1000,w:(s.tip.w??0)*R2D,yaw:s.m.yaw,design:b.map(x=>x.key)};
  restoreLinks(base);
  const set=(k,v)=>{const e=document.getElementById(k);e.value=String(v);e.dispatchEvent(new Event('change'));};
  set('targetMode','combined');set('tx',ref.x);set('ty',ref.y);set('tvx',ref.vx);set('tvy',ref.vy);set('tw',ref.w);set('tyaw',ref.yaw);
  for(let k=1;k<=7;k++)set('weight'+k,[1,1,1,0,1,0,1][k-1]);
  set('pop',pop);set('gen',gen);set('gaSeed',seed);
  ref.startScales=objectiveScales();return ref;})"""
RUN = """(async()=>{taskRunning=true;cancelRequested=false;try{await runGA();}catch(e){return {err:e.message}}finally{taskRunning=false;}
  const g=lastGA,t=g.terms;return {raw:t.raw,dimless:t.dimless,lockedScales:t.scales,afterScales:objectiveScales(),evals:g.evals,elapsed:g.elapsed};})()"""

b = Browser(ROOT.joinpath("Studio", "index.html").resolve().as_uri(), port=9338)
ok_all = True
rows = ["| Case | Terms | Seed | Position (mm) | Velocity (mm/s) | Orientation (deg) | Scales locked | Evals | Time (s) |",
        "|---|---|---|---|---|---|---|---|---|"]
summary = ["| Case | Terms | Seeds | Position median / worst (mm) | Velocity median / worst (% of target speed) | Orientation median / worst (deg) | Pass |",
           "|---|---|---|---|---|---|---|"]
try:
    for title, fam, ch in CASES:
        if ONLY and title != ONLY: continue
        for raw in (False, True):
            label = "native units" if raw else "dimensionless"
            pos, vel, ori, passes = [], [], [], 0
            for seed in range(1, SEEDS + 1):
                ref = b.eval(SET + f"({json.dumps(fam)},{json.dumps(ch)},{seed},{json.dumps(raw)},{POP},{GEN})")
                r = b.eval(RUN, timeout_ms=1_800_000)
                if r.get("err"):
                    print(f"ERROR {title} {label} seed {seed}: {r['err']}"); ok_all = False; continue
                speed = math.hypot(ref["vx"], ref["vy"])
                e_pos, e_vel, e_ori = r["raw"][0], r["raw"][1], r["raw"][2]
                vel_pct = 100 * e_vel / speed if speed > 0 else float("nan")
                locked = all(abs(r["lockedScales"][k] - ref["startScales"][k]) <= 1e-9 * max(1, abs(ref["startScales"][k])) for k in "LVWA")
                good = e_pos < 0.5 and vel_pct < 1 and e_ori < 0.5 and locked
                if not raw:
                    ok_all &= good
                passes += good
                pos.append(e_pos); vel.append(vel_pct); ori.append(e_ori)
                print(f"{'PASS' if good else ('FAIL' if not raw else 'info')} {title:<9} {label:<13} seed {seed:>2}: position {e_pos:.3g} mm, velocity {e_vel:.3g} mm/s ({vel_pct:.3g} %), orientation {e_ori:.3g} deg, scales locked {locked}, {r['evals']} evals, {r['elapsed']:.1f} s", flush=True)
                rows.append(f"| {title} | {label} | {seed} | {e_pos:.3g} | {e_vel:.3g} | {e_ori:.3g} | {'yes' if locked else 'NO'} | {r['evals']} | {r['elapsed']:.1f} |")
            if pos:
                summary.append(f"| {title} | {label} | {len(pos)} | {statistics.median(pos):.3g} / {max(pos):.3g} | {statistics.median(vel):.3g} / {max(vel):.3g} | {statistics.median(ori):.3g} / {max(ori):.3g} | {passes}/{len(pos)} |")
finally:
    b.close()
print("\n".join(summary))
if OUT: OUT.write_text("\n".join(summary) + "\n\n" + "\n".join(rows) + "\n", encoding="utf-8")
print("All dimensionless mixed-objective runs pass." if ok_all else "Some dimensionless mixed-objective runs failed.")
sys.exit(0 if ok_all else 1)
