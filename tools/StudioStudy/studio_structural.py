"""Exports Mechanism Studio's closed-loop beam section forces for every pose of a saved project.

    python -I studio_structural.py <project.json> <out.json> [static|kineto]

For each valid pose and each Studio segment: endpoints (m, pose coordinates), section width B and
thickness H (m), and stations [x (m from p), N (axial, N), M (bending, N·m), V (shear, N)] computed with
exactly the same load model as Studio's structural screening (closedStructural)."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from cdp import Browser

project, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
mode = sys.argv[3] if len(sys.argv) > 3 else "kineto"
page = (pathlib.Path(__file__).resolve().parents[2] / "Studio" / "index.html").as_uri()

STATIONS = r"""
window.__stations=function(steps){
 const g=[val('gx'),val('gy',-9.81)],kin=methodValue('structLoadMode','static')==='kineto';
 const rows=kin?lastRows:lastRows.map(r=>({...r,bodies:r.bodies.map(b=>({...b,acc:[0,0],vel:[0,0],al:0,w:0})),tip:{...r.tip,a:[0,0],v:[0,0],w:0}}));
 return rows.map((r,ri)=>{let rec=pinReactions(r);if(!rec)return {q:r.q,segments:null};
  return {q:r.q,segments:r.bodies.map((b,i)=>{
   let l=b.l,prop=shapeMassProps(l),[p,end]=b.seg,L=Vnorm(Vsub(end,p)),u=Vunit(Vsub(end,p)),v=Vperp(u),B=prop.B,H=prop.H,A=B*H,I=H*B**3/12;
   let aAt=x=>Vadd(b.acc,Vadd(Vmul(v,b.al*(x-L/2)),Vmul(u,-b.w*b.w*(x-L/2)))),line=x=>Vmul(Vsub(g,aAt(x)),b.mass/L),w0=line(0),dw=Vmul(Vsub(line(L),w0),1/L);
   let pointLoads=[...rec.entries[i],...rec.loads[i]].map(z=>({x:Vdot(Vsub(z.p,p),u),f:z.f})),moments=rec.couples[i].map(z=>({x:Vdot(Vsub(z.p,p),u),m:z.m}));
   let distributedCouple=-(b.Izz-b.mass*L*L/12)*b.al/L,dx=L/steps,st=[],peak=0;
   for(let k=0;k<=steps;k++){let x=k*dx,force=Vadd(Vmul(w0,x),Vmul(dw,x*x/2)),moment=distributedCouple*x-Vdot(w0,v)*x*x/2-Vdot(dw,v)*x*x*x/6;
    for(let z of moments)if(z.x<=x+1e-10)moment+=z.m;for(let z of pointLoads){if(z.x<=x+1e-10){force=Vadd(force,z.f);moment+=(z.x-x)*Vdot(z.f,v);}}
    let N=Vdot(force,u),V=Vdot(force,v);peak=Math.max(peak,Math.abs(N)/A+Math.abs(moment)*B/(2*I));st.push([x,N,moment,V]);}
   return {name:b.name,shape:l.shape||'rect',material:l.material,p,end,B,H,peakStressPa:peak,stations:st};})};});};
'ok'"""

b = Browser(page)
try:
    b.eval(STATIONS)
    p = json.loads(project.read_text(encoding="utf-8-sig"))
    b.eval(f"(()=>{{applyProject({json.dumps(p)});structLoadMode.value='{mode}';return 1;}})()")
    b.eval("(async()=>{taskRunning=true;try{await evaluateAll();}finally{taskRunning=false;}return 1;})()", timeout_ms=600000)
    res = b.eval(r"""(()=>({preset:currentPreset,mode:methodValue('structLoadMode','static'),qmin:val('qmin'),qmax:val('qmax'),
        omega:val('omega'),samples:val('qsteps'),
        studioSummary:lastEval.st.map(s=>({link:s.link,stress:s.stress,sf:s.sf,valid:s.valid})),
        material:Object.fromEntries(Object.entries(MATERIALS)),poses:__stations(80)}))()""")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res), encoding="utf-8")
    poses = res["poses"]
    print(f"{res['preset']} ({res['mode']}): {len(poses)} poses, {sum(1 for x in poses if x['segments'])} with reactions")
    # Self-check: the exported stations reproduce Studio's own peak stresses.
    for s in res["studioSummary"]:
        mine = max((seg["peakStressPa"] for pose in poses if pose["segments"] for seg in pose["segments"] if s["link"] == seg["name"] or s["link"].startswith(seg["name"] + " (")), default=float("nan"))
        print(f"  {s['link']:<12} Studio peak {s['stress']/1e6:8.4f} MPa   stations peak {mine/1e6:8.4f} MPa   SF {s['sf']:.2f}")
finally:
    b.close()
