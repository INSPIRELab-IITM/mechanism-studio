"""Runs a full Mechanism Studio study on the RCM (ABDE/BCFG) preset in headless Edge:
baseline full analysis, GA, full analysis (quasi-static and kineto-static), workspace, Euler-Lagrange
method check, trajectory uncertainty, wrench; saves every Studio export plus the SolidWorks exchange file."""
import base64, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from cdp import Browser

out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "Documents" / "Mechanism Studio" / "Studies" / ("RCM_study_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
out.mkdir(parents=True, exist_ok=True)
page = pathlib.Path(pathlib.Path(__file__).resolve().parents[2] / "Studio" / "index.html").as_uri()

SETUP = r"""
window.__files={};window.__pending=[];
HTMLAnchorElement.prototype.click=function(){const name=this.download||'file',href=this.href;
  if(href.startsWith('data:')){__files[name]={b64:href.split(',')[1]};return;}
  __pending.push(fetch(href).then(r=>r.arrayBuffer()).then(buf=>{let s='',u=new Uint8Array(buf);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));__files[name]={b64:btoa(s)};}));};
window.__flush=async()=>{await Promise.all(__pending);__pending=[];const f=__files;window.__files={};return f;};
window.__text=id=>{const e=document.getElementById(id);return e?e.innerText:null;};
window.__metrics=()=>Object.fromEntries(['mWs','mPath','mTau','mSF','mCond','mManip','mEnergy','mMC','mRCM','mSens'].map(id=>{const e=document.getElementById(id);return [id,{label:e?.previousElementSibling?.textContent,value:e?.textContent,unit:e?.nextElementSibling?.textContent}];}));
family.value='Closed-loop';updatePresetList();preset.value='RCM supplied';loadPreset();
'ok'
"""

def step(b, name, js, files_prefix=None):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {name}…", flush=True)
    r = b.eval(js, timeout_ms=1_800_000)
    files = b.eval("__flush()")
    for fname, v in (files or {}).items():
        p = out / ((files_prefix + "_") if files_prefix else "") / fname if False else out / (((files_prefix + "_") if files_prefix else "") + fname)
        p.write_bytes(base64.b64decode(v["b64"]))
        print("    saved", p.name)
    return r

b = Browser(page)
summary = {}
try:
    step(b, "Load RCM — ABDE / BCFG preset", SETUP)
    summary["baseline_project"] = b.eval("projectSnapshot(false)")

    summary["baseline"] = step(b, "Baseline: Evaluate all (kinematics, inverse dynamics, structural, sensitivity, Monte Carlo)", r"""
      (async()=>{taskRunning=true;try{structLoadMode.value='static';await evaluateAll();}finally{taskRunning=false;}
       exportCSV();return {metrics:__metrics(),evalText:__text('evalText'),stress:__text('newStress'),
        analysis:__text('analysisPanel'),links:links.map(l=>({name:l.name,L:l.L,angle:l.angle}))};})()""", "baseline")

    # GA: deeper tool-tip target on the RCM shaft line, RCM lock kept (BG fixed so the remote centre stays at (-BG, 0)).
    summary["ga_setup"] = step(b, "GA setup", r"""
      (()=>{showPanel('optimizationPanel',document.querySelector("[onclick*='optimizationPanel']"));renderOptTable();
       targetMode.value='point';tx.value=-483.45;ty.value=-200;
       weight1.value=1;weight2.value=0;weight3.value=0;weight4.value=0;weight5.value=1;weight6.value=0;weight7.value=1;
       pop.value=30;gen.value=20;gaSeed.value=42;mutRate.value=0.25;mutScale.value=0.08;gaCrossover.value='blend';
       const vars={'6.L':[150,350]};
       for(const [k,[lo,hi]] of Object.entries(vars)){document.querySelector(`[data-opt="${k}"]`).checked=true;
         document.querySelector(`[data-min="${k}"]`).value=lo;document.querySelector(`[data-max="${k}"]`).value=hi;}
       inspectObjective();
       return {bounds:getOptBounds(),target:[tx.value,ty.value],weights:[1,2,3,4,5,6,7].map(i=>document.getElementById('weight'+i).value),
               population:pop.value,generations:gen.value,seed:gaSeed.value,baselineObjective:__text('objectivePreview')};})()""")

    summary["ga"] = step(b, "Run GA (30 × 21 generations)", r"""
      (async()=>{taskRunning=true;try{await runGA();}finally{taskRunning=false;}
       return {report:__text('gaReport'),history:lastGA.history,elapsed:lastGA.elapsed,evals:lastGA.evals,invalid:lastGA.invalid,
               best:lastGA.best,original:lastGA.original,terms:lastGA.terms,links:links.map(l=>({name:l.name,L:l.L,angle:l.angle}))};})()""")
    step(b, "GA convergence chart", r"""(()=>{showPanel('optimizationPanel',document.querySelector("[onclick*='optimizationPanel']"));renderGAHistory();
       const c=document.getElementById('chartGA');if(c&&c.toDataURL){__files['ga_convergence.png']={b64:c.toDataURL('image/png').split(',')[1]};}return 1;})()""")

    summary["optimized_quasi_static"] = step(b, "Optimized: Evaluate all, quasi-static structural", r"""
      (async()=>{taskRunning=true;try{structLoadMode.value='static';await evaluateAll();}finally{taskRunning=false;}
       exportCSV();return {metrics:__metrics(),evalText:__text('evalText'),stress:__text('newStress'),analysis:__text('analysisPanel')};})()""", "optimized_quasistatic")

    summary["optimized_kineto_static"] = step(b, "Optimized: Evaluate all, kineto-static structural (includes inertia)", r"""
      (async()=>{taskRunning=true;try{structLoadMode.value='kineto';await evaluateAll();}finally{taskRunning=false;}
       exportCSV();return {metrics:__metrics(),evalText:__text('evalText'),stress:__text('newStress'),analysis:__text('analysisPanel')};})()""", "optimized_kinetostatic")

    summary["workspace"] = step(b, "Independent workspace sampling", r"""
      (async()=>{taskRunning=true;try{workspaceN.value=100;await sampleWorkspace();}finally{taskRunning=false;}
       exportWorkspace();return {points:reachablePoints.length,text:__text('chartsPanel')};})()""")

    summary["method_check"] = step(b, "Euler–Lagrange vs virtual-work method check", r"""
      (async()=>{taskRunning=true;try{await runMethodCheck();}finally{taskRunning=false;}
       saveNewCSV('method_verification.csv',methodRows);return __text('methodSummary');})()""")

    summary["trajectory_uncertainty"] = step(b, "Trajectory uncertainty", r"""
      (async()=>{taskRunning=true;try{await runTrajectoryUncertainty();}finally{taskRunning=false;}
       saveNewCSV('trajectory_uncertainty.csv',trajectoryRows);saveNewCSV('trajectory_trials.csv',trajectoryTrials);
       return __text('analysisPanel');})()""")

    summary["wrench"] = step(b, "Force/wrench reconstruction", r"""(()=>{runWrench();return __text('wrenchSummary');})()""")

    step(b, "Chart images", r"""
      (()=>{showPanel('chartsPanel',document.querySelector("[onclick*='chartsPanel']"));drawAllCharts(lastRows,mcErrors);
       for(const [id,n] of [['chartWorkspace','workspace_plot'],['chartVelocity','velocity_profile'],['chartAcceleration','acceleration_profile'],
         ['chartTorque','torque_profile'],['chartPower','power_profile'],['chartJacobian','jacobian_condition'],['chartSafety','safety_factor'],
         ['chartMC','monte_carlo_histogram'],['chartReachable','sampled_workspace']]){const c=document.getElementById(id);
         if(c&&c.toDataURL)__files[n+'.png']={b64:c.toDataURL('image/png').split(',')[1]};}return 1;})()""")

    x = b.eval("""swExchange({pose:'start',includeResults:true,name:'rcm_ga_optimized'})""")
    (out / "rcm_ga_optimized.msx.json").write_text(json.dumps(x, indent=1), encoding="utf-8")
    (out / "optimized_project.json").write_text(json.dumps(b.eval("projectSnapshot(true)"), indent=1), encoding="utf-8")
    (out / "baseline_project.json").write_text(json.dumps(summary.pop("baseline_project"), indent=1), encoding="utf-8")
    print("    saved rcm_ga_optimized.msx.json, projects")
finally:
    (out / "study_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    b.close()
print("OUT", out)

