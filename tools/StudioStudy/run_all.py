"""Runs every Mechanism Studio analysis for a set of mechanisms (presets and custom-drawn) in headless Edge and writes,
per mechanism, all Studio exports plus a SolidWorks exchange file whose `verification` block lets the SOLIDWORKS side
repeat the analyses (tools\\TestRunner --motion / --structural / --workspace / --tolerance).

    python -I run_all.py [output folder] [--only name1,name2] [--project file.json ...]

Without --project the built-in catalogue below is used; each --project adds a saved Studio project (any mechanism)."""
import base64, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from cdp import Browser

ROOT = pathlib.Path(__file__).resolve().parents[2]
args = sys.argv[1:]
only = None
projects = []
out_root = None
i = 0
while i < len(args):
    if args[i] == "--only": only = set(args[i + 1].split(",")); i += 2
    elif args[i] == "--project": projects.append(pathlib.Path(args[i + 1])); i += 2
    else: out_root = pathlib.Path(args[i]); i += 1
out_root = out_root or pathlib.Path.home() / "Documents" / "Mechanism Studio" / "Studies" / ("All_mechanisms_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
out_root.mkdir(parents=True, exist_ok=True)

def preset(family, choice):
    return f"family.value='{family}';updatePresetList();preset.value='{choice}';loadPreset();"

def sketch(family, nodes, edges, after=""):
    # Custom drawn: Studio's own sketch builder (buildLinksFromSketch), then optional edits to the links table.
    return (preset(family, "Custom drawn") +
            f"sketchNodes={json.dumps([{'x': x, 'y': y, 'type': t} for x, y, t in nodes])};sketchEdges={json.dumps(edges)};"
            "buildLinksFromSketch();" + after + "renderAll();")

CATALOGUE = {
    "open_2R": preset("Open-loop", "2R planar"),
    "open_3R": preset("Open-loop", "3R planar"),
    # Branching tree drawn by hand: first link driven, the others passive (held, i.e. locked in CAD).
    "custom_open_tree": sketch("Open-loop", [(0, 0, "fixed"), (90, 30, "revolute"), (170, 10, "revolute"), (150, 90, "revolute")], [[0, 1], [1, 2], [1, 3]]),
    # Custom serial R-P-R arm: second joint prismatic (linear motor), third revolute; all three driven.
    "custom_open_RPR": sketch("Open-loop", [(0, 0, "fixed"), (100, 0, "revolute"), (160, 60, "revolute"), (220, 60, "revolute")], [[0, 1], [1, 2], [2, 3]],
        "links[1].joint='prismatic';links[1].actuator='servo';links[1].angle=20;links[1].cmdSpeed=10;links[1].cmdAccel=0;"
        "links[2].actuator='servo';links[2].cmdSpeed=0.3;links[2].cmdAccel=0;"),
    "four_bar": preset("Closed-loop", "Four-Bar"),
    "slider_crank": preset("Closed-loop", "Slider-Crank"),
    "rcm": preset("Closed-loop", "RCM supplied"),
    # Studio's custom two-loop graph example (drawn mechanism).
    "custom_closed_two_loop": preset("Closed-loop", "Custom drawn") + "graphExample();buildLinksFromSketch();renderAll();",
    # A custom closed four-bar drawn by hand (different proportions from the preset).
    "custom_closed_four_bar": preset("Closed-loop", "Custom drawn") +
        "document.getElementById('graphDriver').value=1;document.getElementById('graphEE').value=2;" +
        "sketchNodes=" + json.dumps([{"x": x, "y": y, "type": t} for x, y, t in [(0, 0, "fixed"), (30, 50, "revolute"), (150, 70, "revolute"), (120, 0, "fixed")]]) +
        ";sketchEdges=[[0,1],[1,2],[2,3],[3,0]];buildLinksFromSketch();renderAll();",
}

SETUP = r"""
window.__files={};window.__pending=[];
HTMLAnchorElement.prototype.click=function(){const name=this.download||'file',href=this.href;
  if(href.startsWith('data:')){__files[name]={b64:href.split(',')[1]};return;}
  __pending.push(fetch(href).then(r=>r.arrayBuffer()).then(buf=>{let s='',u=new Uint8Array(buf);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));__files[name]={b64:btoa(s)};}));};
window.__flush=async()=>{await Promise.all(__pending);__pending=[];const f=__files;window.__files={};return f;};
window.__text=id=>{const e=document.getElementById(id);return e?e.innerText:null;};
window.__metrics=()=>Object.fromEntries(['mWs','mPath','mTau','mSF','mCond','mManip','mEnergy','mMC','mRCM','mSens'].map(id=>{const e=document.getElementById(id);return [id,{label:e?.previousElementSibling?.textContent,value:e?.textContent,unit:e?.nextElementSibling?.textContent}];}));
window.__run=async fn=>{taskRunning=true;cancelRequested=false;try{return await fn();}finally{taskRunning=false;}};
'ok'"""

ANALYSES = r"""
(async()=>{const out={};
  structLoadMode.value='kineto';
  await __run(evaluateAll); exportCSV();
  out.metrics=__metrics(); out.evalText=__text('evalText'); out.stress=__text('newStress');
  out.drives=activeActs().map(({i,l})=>({link:i,name:l.name,joint:l.joint}));
  const n=activeActs().length; workspaceN.value=n===1?100:n===2?40:15;
  try{await __run(sampleWorkspace);exportWorkspace();out.workspacePoints=reachablePoints.length;}catch(e){out.workspaceError=e.message;}
  try{await __run(runMethodCheck);saveNewCSV('method_verification.csv',methodRows);out.methodCheck=__text('methodSummary');}catch(e){out.methodError=e.message;}
  try{await __run(runTrajectoryUncertainty);saveNewCSV('trajectory_uncertainty.csv',trajectoryRows);saveNewCSV('trajectory_trials.csv',trajectoryTrials);}catch(e){out.trajectoryError=e.message;}
  try{runWrench();out.wrench=__text('wrenchSummary');if(typeof wrenchRows!=='undefined'&&wrenchRows.length)saveNewCSV('force_wrench_reconstruction.csv',wrenchRows);}catch(e){out.wrenchError=e.message;}
  out.project=projectSnapshot(false);
  return out;})()"""

def save_files(b, folder):
    for name, v in (b.eval("__flush()") or {}).items():
        (folder / name).write_bytes(base64.b64decode(v["b64"]))

b = Browser((ROOT / "Studio" / "index.html").as_uri())
index = {}
try:
    b.eval(SETUP)
    jobs = [(k, v) for k, v in CATALOGUE.items() if not only or k in only]
    for p in projects:
        jobs.append((p.stem, "applyProject(" + json.dumps(json.loads(p.read_text(encoding="utf-8-sig"))) + ");"))
    for name, setup_js in jobs:
        folder = out_root / name
        folder.mkdir(exist_ok=True)
        print(f"[{datetime.datetime.now():%H:%M:%S}] {name}", flush=True)
        try:
            b.eval("(()=>{" + setup_js + "return 1;})()")
            info = b.eval("({preset:currentPreset,family:currentFamily,links:links.length,drives:activeActs().length,status:statusBox.textContent})")
            print(f"    {info['preset']} ({info['family']}): {info['links']} links, {info['drives']} drive(s)")
            res = b.eval(ANALYSES, timeout_ms=1_800_000)
            save_files(b, folder)
            x = b.eval(f"swExchange({{pose:'start',includeResults:true,name:'{name}'}})", timeout_ms=600_000)
            (folder / f"{name}.msx.json").write_text(json.dumps(x), encoding="utf-8")
            (folder / "project.json").write_text(json.dumps(res.pop("project"), indent=1), encoding="utf-8")
            (folder / "studio_summary.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
            v = x.get("verification", {})
            tol = v.get("tolerance") or {}
            summary = {
                "preset": info["preset"], "drives": info["drives"], "bodies": len(x["bodies"]), "joints": len(x["joints"]),
                "motionRows": len((v.get("motion") or {}).get("rows", [])),
                "structuralPoses": len((v.get("structural") or {}).get("poses", [])),
                "workspacePoints": len((v.get("workspace") or {}).get("rows", [])),
                "toleranceVariants": len(tol.get("variants", [])),
                "errors": {k: res[k] for k in res if k.endswith("Error")} | {k: v[k] for k in v if k.endswith("Error")},
            }
            index[name] = summary
            print("    " + json.dumps(summary))
        except Exception as e:
            index[name] = {"error": str(e)}
            print("    FAILED: " + str(e))
finally:
    (out_root / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    b.close()
print("OUT", out_root)
