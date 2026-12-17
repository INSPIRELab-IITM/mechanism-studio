"""Automated click-through of Mechanism Studio's guided workflow (standalone browser, no SOLIDWORKS), in headless Edge.

    python -I studio_ui_test.py

Clicks the real buttons the way a user would and checks what the page shows: every definition route (preset open and
closed, drawn open tree and closed loops, empty sketch), Next/Back through all six steps, running single studies and
"Run all", stale-result chips after an edit, the CAD export download (with the requested SOLIDWORKS studies), the
results export, the classic/guided toggle and the block on SOLIDWORKS studies when the loop cannot assemble over the
whole range. Any uncaught page error fails the test. Exit code 0 only if every check passes."""
import json, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "StudioStudy"))
from cdp import Browser

ROOT = pathlib.Path(__file__).resolve().parents[2]
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""), flush=True)


HOOKS = r"""
window.__errors=[];window.addEventListener('error',e=>__errors.push(String(e.message)));window.addEventListener('unhandledrejection',e=>__errors.push('unhandled: '+String(e.reason&&e.reason.message||e.reason)));
window.__files={};window.__pending=[];
const __origClick=HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click=function(){if(!this.download)return __origClick.call(this);const name=this.download,href=this.href;
  if(href.startsWith('data:')){__files[name]={size:href.length};return;}
  __pending.push(fetch(href).then(r=>r.text()).then(t=>{__files[name]={size:t.length,text:t.length<5e7?t:null};}));};
window.__flush=async()=>{await Promise.all(__pending);__pending=[];const f=__files;window.__files={};return f;};
window.__step=()=>+(document.querySelector('.wfStep.active')?.dataset.step||0);
window.__msg=()=>{const m=document.getElementById('wfMsg');return m&&!m.hidden?m.textContent:'';};
window.__click=sel=>{const e=document.querySelector(sel);if(!e)throw Error('missing '+sel);e.click();return true;};
window.__idle=async(ms=600000)=>{const t0=Date.now();await new Promise(r=>setTimeout(r,50));while(taskRunning&&Date.now()-t0<ms)await new Promise(r=>setTimeout(r,100));return !taskRunning;};
window.__chips=()=>Object.fromEntries([...document.querySelectorAll('#wfStudyList .wfStudy')].map(r=>[r.querySelector('[data-study]').dataset.study,r.querySelector('.wfChip').textContent]));
1"""

b = Browser((ROOT / "Studio" / "index.html").as_uri(), port=9336)
try:
    b.eval("localStorage.clear();1")
    b.call("Page.reload"); time.sleep(3)
    b.eval(HOOKS)
    check("page loads in guided mode", b.eval("document.body.classList.contains('wfGuided')"))
    check("starts at step 1", b.eval("__step()") == 1)

    # --- empty drawn closed sketch: Next must stay on step 1 with a message
    b.eval("__click('.wfChoice[data-def=drawClosed]')")
    check("draw-closed route selects Custom drawn", b.eval("currentPreset") == "Custom drawn")
    check("drawing checklist visible", b.eval("!document.getElementById('wfCheck').hidden"))
    b.eval("__click('#wfNext')")
    check("empty sketch: Next stays on step 1", b.eval("__step()") == 1)
    check("empty sketch: explains what to do", len(b.eval("__msg()") + b.eval("statusBox.textContent")) > 0)

    # --- drawn closed loops (Studio's two-loop example) builds on Next
    b.eval("graphExample();1")
    b.eval("__click('#wfNext')")
    check("drawn closed loop builds on Next and moves to step 2", b.eval("__step()") == 2 and b.eval("links.length") > 0, f"step {b.eval('__step()')}, links {b.eval('links.length')}, msg {b.eval('__msg()')}")
    for n in (3, 4, 5, 6):
        b.eval("__click('#wfNext')")
        check(f"Next reaches step {n}", b.eval("__step()") == n)
    b.eval("__click('#wfBack')")
    check("Back returns to step 5", b.eval("__step()") == 5)
    b.eval("__click('#wfRunSel')"); b.eval("__idle()", timeout_ms=900_000)
    chips = b.eval("__chips()")
    check("Run selected (drawn closed loop) completes", chips.get("motion") == "done" or chips.get("full") == "done", json.dumps(chips))

    # --- drawn open tree
    b.eval("__click('#wfChange');__click('.wfChoice[data-def=drawOpen]');1")
    b.eval("sketchNodes=[{x:0,y:0,type:'fixed'},{x:90,y:30,type:'revolute'},{x:170,y:10,type:'revolute'},{x:150,y:90,type:'revolute'}];sketchEdges=[[0,1],[1,2],[1,3]];1")
    b.eval("__click('.wfStep[data-step=\"1\"]');__click('#wfNext')")
    check("drawn open tree builds on Next", b.eval("__step()") == 2 and b.eval("links.length") == 3, f"links {b.eval('links.length')}")

    # --- preset closed: four-bar, Run all, stale chips, CAD download with studies
    b.eval("__click('#wfChange');__click('.wfChoice[data-def=closed]');preset.value='Four-Bar';loadPreset();__click('.wfStep[data-step=\"1\"]');1")
    for _ in range(4): b.eval("__click('#wfNext')")
    check("four-bar reaches step 5", b.eval("__step()") == 5)
    b.eval("__click('#wfRunAll')"); ok = b.eval("__idle()", timeout_ms=1_800_000)
    chips = b.eval("__chips()")
    applicable = b.eval("[...document.querySelectorAll('#wfStudyList [data-study]')].filter(c=>!c.disabled).map(c=>c.dataset.study)")
    notdone = [k for k in applicable if k != "ga" and chips.get(k) != "done"]
    check("Run all completes every applicable study", ok and not notdone, f"not done: {notdone}; {b.eval('flowStatus.textContent')}")
    b.eval("links[1].L=links[1].L+5;renderAll();invalidateResults();1")
    chips = b.eval("__chips()")
    check("editing a link marks results out of date", all(chips.get(k) == "out of date" for k in applicable if k != "ga"), json.dumps(chips))
    b.eval("__click('#wfRunAll')"); b.eval("__idle()", timeout_ms=1_800_000)
    b.eval("__flush()")
    b.eval("__click('#wfRunAllSw')"); b.eval("__idle()", timeout_ms=1_800_000); time.sleep(0.5)
    files = b.eval("__flush()")
    msx = [k for k in files if k.endswith(".msx.json")]
    check("Run all + SOLIDWORKS (standalone) downloads the exchange file", len(msx) == 1, json.dumps(list(files)))
    if msx and files[msx[0]].get("text"):
        x = json.loads(files[msx[0]]["text"])
        check("exchange carries Studio results for SOLIDWORKS", all(k in x.get("verification", {}) for k in ("motion", "structural", "workspace", "tolerance")))
        check("exchange lists the requested SOLIDWORKS studies", sorted(x.get("requestedStudies", [])) == ["motion", "structural", "tolerance", "workspace"], str(x.get("requestedStudies")))
    b.eval("__click('.wfStep[data-step=\"6\"]');1")
    b.eval("__click('#wfBuild')"); time.sleep(0.5)
    files = b.eval("__flush()")
    check("Build CAD only downloads an exchange file", any(k.endswith(".msx.json") for k in files), json.dumps(list(files)))
    b.eval("__click('#wfExport')"); time.sleep(4)
    last = b.eval("document.getElementById('wfLog').textContent.trim().split('\\n').pop()")
    import re
    m = re.search(r"(\d+) file\(s\) (downloaded|saved)", last or "")
    check("Export results writes the result files", m and int(m.group(1)) >= 5, last)

    # --- preset open: 2R, single study button
    b.eval("__click('#wfChange');__click('.wfChoice[data-def=open]');preset.value='2R planar';loadPreset();__click('.wfStep[data-step=\"5\"]');1")
    b.eval("__click('#wfStudyList [data-run=workspace]')"); b.eval("__idle()", timeout_ms=900_000)
    check("single study button (2R workspace) runs", b.eval("__chips()").get("workspace") == "done")
    b.eval("__click('#wfStudyList [data-run=wrench]')"); b.eval("__idle()", timeout_ms=900_000)
    check("wrench reconstruction runs for a 2-drive arm", b.eval("__chips()").get("wrench") == "done")

    # --- loop that cannot assemble over the whole range: SOLIDWORKS studies blocked, CAD-only allowed
    b.eval("""__click('#wfChange');__click('.wfChoice[data-def=closed]');preset.value='Four-Bar';loadPreset();
      Object.assign(links[0],{L:80});Object.assign(links[1],{L:60});Object.assign(links[2],{L:70});Object.assign(links[3],{L:100});
      for(const [k,v] of [['qmin',0],['qmax',270]]){const e=document.getElementById(k);e.value=v;e.dispatchEvent(new Event('change'));}
      renderAll();__click('.wfStep[data-step=\"5\"]');1""")
    b.eval("__click('#wfStudyList [data-run=motion]')"); b.eval("__idle()", timeout_ms=900_000)
    b.eval("__flush()")
    b.eval("__click('#wfStudyList [data-runsw=motion]')"); b.eval("__idle()", timeout_ms=900_000); time.sleep(0.5)
    files = b.eval("__flush()"); msg = b.eval("__msg()")
    check("non-assemblable range: SOLIDWORKS studies blocked with an explanation", not any(k.endswith(".msx.json") for k in files) and "cannot assemble" in msg, msg[:200])
    b.eval("__click('.wfStep[data-step=\"6\"]');__click('#wfBuild')"); time.sleep(1.5)
    got = b.eval("__flush()")
    check("non-assemblable range: CAD-only export still allowed", any(k.endswith(".msx.json") for k in got),
          f"captured: {list(got)} | msg: {b.eval('__msg()')[:200]} | status: {b.eval('statusBox.textContent')[:200]} | log: {b.eval('document.getElementById(`wfLog`).textContent.slice(-300)')}")

    # --- classic mode and back
    b.eval("__click('#wfModeBtn')")
    check("classic mode shows all panels", not b.eval("document.body.classList.contains('wfGuided')"))
    b.eval("__click('#wfModeBtn')")
    check("guided mode restored", b.eval("document.body.classList.contains('wfGuided')"))

    errs = [e for e in b.eval("__errors") if "ResizeObserver loop" not in e]  # a benign browser notice, not a page error
    check("no uncaught page errors", not errs, "; ".join(errs)[:400])
finally:
    b.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed.")
sys.exit(1 if failed else 0)
