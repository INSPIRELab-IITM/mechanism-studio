// ===== Guided workflow (Mechanism Studio + SOLIDWORKS add-in) =====
// A step-by-step layer over the existing Studio page. It reuses every existing control and solver: cards are shown per step,
// not rebuilt, so the classic all-panels layout and all file formats (project .json, exchange .msx.json) are unchanged.
//   1 Define  2 Links & materials  3 Motion & loads  4 Target & GA  5 Studies  6 CAD & SOLIDWORKS
// Every step has "Build CAD"; studies run in Studio only ("Run") or in Studio and then SOLIDWORKS ("Run + SOLIDWORKS").
// Without SOLIDWORKS (browser), the SOLIDWORKS actions download the exchange file with the requested studies recorded; the
// task pane's "Build from file…" then builds it and offers to run them.
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const host = (typeof swHost !== 'undefined' && swHost) ? swHost : null;
  const store = {
    get(k, d) { try { const v = localStorage.getItem('ms.' + k); return v === null ? d : v; } catch { return d; } },
    set(k, v) { try { localStorage.setItem('ms.' + k, v); } catch { } }
  };

  // ------------------------------------------------------------------ styles
  const css = `
  .wfBar{position:sticky;top:-14px;z-index:20;background:var(--bg,#eef2f7);padding:8px 0 6px;margin:-4px 0 8px}
  .wfModes{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:var(--muted);margin-bottom:6px}
  .wfModes button{font-size:11px;padding:3px 8px}
  .wfSteps{display:grid;grid-template-columns:repeat(6,1fr);gap:4px;counter-reset:wf}
  .wfStep{border:1px solid var(--bdr);background:var(--panel);border-radius:9px;padding:6px 4px;text-align:center;cursor:pointer;font-size:11px;line-height:1.2;color:var(--muted);position:relative}
  .wfStep b{display:block;font-size:14px;color:var(--txt)}
  .wfStep.active{border-color:var(--blue);box-shadow:0 0 0 2px color-mix(in srgb,var(--blue) 25%,transparent);color:var(--txt)}
  .wfStep.done b::after{content:" ✓";color:#16a34a;font-size:11px}
  .wfStep.optional::before{content:"optional";position:absolute;top:-7px;left:50%;transform:translateX(-50%);font-size:8px;background:var(--panel);padding:0 3px;color:var(--muted)}
  body.wfGuided .left>.card,body.wfGuided .left>.quickHelp,body.wfGuided .left>.sub{display:none}
  body.wfGuided .left>.card.wfShow{display:block}
  .wfCardSw{margin-left:auto;display:flex;gap:4px;align-items:flex-start}
  .card .head{display:flex}
  .wfChoices{display:grid;grid-template-columns:1fr 1fr;gap:8px}
  .wfChoice{border:1px solid var(--bdr);border-radius:10px;padding:10px;cursor:pointer;background:var(--panel2)}
  .wfChoice:hover{border-color:var(--blue)}
  .wfChoice.active{border-color:var(--blue);background:color-mix(in srgb,var(--blue) 10%,var(--panel))}
  .wfChoice b{display:block;margin-bottom:3px}
  .wfChoice span{font-size:11px;color:var(--muted)}
  .wfNav{display:flex;justify-content:space-between;gap:8px;margin-top:10px}
  .wfStudy{display:grid;grid-template-columns:auto 1fr auto;gap:8px;align-items:center;border:1px solid var(--bdr);border-radius:9px;padding:8px;margin:6px 0;background:var(--panel2)}
  .wfStudy .t{font-weight:700;font-size:13px}.wfStudy .d{font-size:11px;color:var(--muted)}
  .wfStudy .btns{display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end}
  .wfChip{display:inline-block;font-size:10px;border-radius:999px;padding:1px 7px;margin-left:6px;border:1px solid var(--bdr);color:var(--muted);vertical-align:middle}
  .wfChip.done{background:#dcfce7;color:#166534;border-color:#86efac}.wfChip.stale{background:#fef3c7;color:#92400e;border-color:#fcd34d}
  .wfChip.sw{background:#dbeafe;color:#1e3a8a;border-color:#93c5fd}.wfChip.na{opacity:.6}
  .wfFoot{position:sticky;bottom:-14px;z-index:20;background:var(--bg,#eef2f7);padding:8px 0;margin-top:10px;border-top:1px solid var(--bdr);display:flex;gap:6px;flex-wrap:wrap}
  .wfFoot .btn{flex:1 1 auto}
  #wfLog{max-height:220px;overflow:auto;white-space:pre-wrap;font-size:11px;background:var(--panel2);border:1px solid var(--bdr);border-radius:8px;padding:8px;margin:6px 0}
  .wfSwTable{width:100%;border-collapse:collapse;font-size:12px}.wfSwTable td,.wfSwTable th{border-bottom:1px solid var(--bdr);padding:4px;text-align:left;vertical-align:top}
  .wfPill{font-size:10px;padding:1px 6px;border-radius:999px;background:var(--panel2);border:1px solid var(--bdr);margin-left:4px}
  .wfMsg{flex:1 1 100%;font-size:12px;line-height:1.35;padding:7px 9px;border-radius:8px;background:#fff7ed;border:1px solid #fdba74;color:#7c2d12}
  .wfMsg.ok{background:#f0fdf4;border-color:#86efac;color:#14532d}
  .wfCheck{border:1px dashed var(--bdr);border-radius:9px;padding:8px 10px;margin:0 0 10px;font-size:12px;background:var(--panel2)}
  .wfCheck div{margin:2px 0}.wfCheck .ok::before{content:"✓ ";color:#16a34a;font-weight:700}.wfCheck .todo::before{content:"○ ";color:#b45309;font-weight:700}
  .wfCollapsed .wfChoice:not(.active){display:none}.wfCollapsed .wfChoices{grid-template-columns:1fr}
  .wfChange{font-size:11px;margin-top:6px;display:none}.wfCollapsed .wfChange{display:block}
  .wfProfile{border:1px solid var(--bdr);border-radius:9px;padding:6px 8px;margin:6px 0;background:var(--panel)}
  .wfProfileHead{font-size:12px;display:flex;flex-wrap:wrap;gap:4px;align-items:baseline}.wfProfileHead span{color:var(--muted);font-size:11px}
  .wfProfileDiff{margin-left:auto}
  .wfFolders{border:1px solid var(--bdr);border-radius:9px;padding:6px 8px;margin:8px 0;background:var(--panel2)}
  .wfFolders>div{display:flex;align-items:center;gap:6px;margin:3px 0;font-size:12px}
  .wfFolders>div>span{width:62px;color:var(--muted);flex:none}.wfFolders code{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px;direction:rtl;text-align:left}
  .wfChecks{display:flex;flex-wrap:wrap;gap:6px 14px;margin:4px 0 10px}
  .wfChecks label{display:inline-flex!important;align-items:center;gap:5px;font-size:12px;width:auto!important;margin:0;color:var(--txt)}
  .wfChecks input{width:auto!important;margin:0}
  /* guided layout refinements */
  @media(min-width:1101px){body.wfGuided .app{grid-template-columns:minmax(330px,380px) minmax(300px,1fr) minmax(360px,1fr)}}
  body.wfGuided .left>.eyebrow,body.wfGuided .left>h1{display:none}
  .wfStep{font-size:10.5px}.wfStep b{font-size:13px}
  .wfChoice{padding:8px}.wfChoice b{font-size:12.5px}.wfChoice span{font-size:10.5px;line-height:1.3;display:block}
  .wfCardSw .btn{padding:3px 7px;font-size:10.5px;white-space:nowrap}
  .wfStudy{grid-template-columns:auto 1fr;grid-template-areas:"c t" ". b";row-gap:6px}
  .wfStudy>input{grid-area:c;margin-top:2px}.wfStudy>div:nth-child(2){grid-area:t}.wfStudy .btns{grid-area:b;justify-content:flex-start}
  .wfStudy .t{display:flex;flex-wrap:wrap;align-items:center;gap:4px}.wfChip{margin-left:0}
  .wfStudy .d{margin-top:2px;line-height:1.35}
  `;
  document.head.insertAdjacentHTML('beforeend', '<style id="wfStyle">' + css + '</style>');

  // ------------------------------------------------------------------ existing cards
  // Studio rearranges its own cards at start-up, so cards are found by the controls they contain.
  const left = document.querySelector('aside.left');
  const cards = [...left.querySelectorAll(':scope > .card')];
  const cardOf = id => { const e = $(id); return e ? e.closest('.card') : null; };
  const defCard = cardOf('family'), sketchCard = $('sketchCard'), studioMotionCard = $('motionCard') || cardOf('qmin'),
        loadsCard = cardOf('payload'), settingsCard = cardOf('mcN'), targetCard = cardOf('targetMode'), gaCard = cardOf('pop');
  const swCard = $('swCard');

  const newCard = (num, title, hint, html) => {
    const c = document.createElement('div');
    c.className = 'card';
    c.innerHTML = `<div class="head"><div class="num">${num}</div><div><div class="tt">${title}</div><div class="hh">${hint}</div></div></div><div class="body">${html}</div>`;
    return c;
  };

  // Step 1: how to define the mechanism.
  const chooser = newCard('1', 'How do you want to define the mechanism?', 'Pick a starting point. You can change any dimension afterwards.', `
    <div class="wfChoices">
      <div class="wfChoice" data-def="open"><b>Preset · open chain</b><span>2R or 3R planar arm with independent joint drives.</span></div>
      <div class="wfChoice" data-def="closed"><b>Preset · closed loop</b><span>Four-bar, slider-crank or the ABDE/BCFG RCM.</span></div>
      <div class="wfChoice" data-def="drawOpen"><b>Draw · open tree</b><span>Sketch straight links into a parent–child tree.</span></div>
      <div class="wfChoice" data-def="drawClosed"><b>Draw · closed loops</b><span>Sketch a linkage graph; mark ground pivots.</span></div>
      <div class="wfChoice" data-def="project"><b>Open saved project</b><span>Continue from a Studio project file (.json).</span></div>
      <div class="wfChoice" data-def="exchangeHelp"><b>Already have a CAD export?</b><span>Use “Build from file…” in the SOLIDWORKS task pane.</span></div>
    </div><a href="#" class="wfChange" id="wfChange">Change how the mechanism is defined</a>`);
  left.insertBefore(chooser, defCard);

  // Step 2: links & materials helper (the full table is in the middle panel).
  const linksCard = newCard('2', 'Links & materials', 'Edit every link in the table on the right (length, section, material, shape, joint type, actuation). Quick settings for all links:', `
    <div class="row"><label for="wfMat">Material for all links</label><select id="wfMat">${Object.keys(MATERIALS).map(m => `<option>${m}</option>`).join('')}</select></div>
    <div class="row"><label>Section B × H (mm)</label><div style="display:flex;gap:6px"><input id="wfB" type="number" min="0.1" step="0.5" value="10" style="width:70px"><input id="wfH" type="number" min="0.1" step="0.5" value="5" style="width:70px"></div></div>
    <div class="btnbar"><button class="btn secondary" id="wfApplyMat">Apply material</button><button class="btn secondary" id="wfApplySec">Apply section</button><button class="btn secondary" onclick="showPanel('topology',document.querySelector('.tab'))">Show link table</button></div>
    <div class="hh" id="wfLinkSummary"></div>`);
  left.insertBefore(linksCard, (sketchCard || defCard).nextSibling);

  // Step 3 uses Studio's Motion and Loads cards; drive specs are in the Actuators tab.
  const tabBtn = name => [...document.querySelectorAll('.tab')].find(t => t.textContent.trim() === name);
  if (studioMotionCard) {
    studioMotionCard.querySelector('.body').insertAdjacentHTML('beforeend', '<div class="btnbar"><button class="btn secondary small" data-wf-act>Per-drive speed, limits and ratings (Actuators table)</button></div>');
    studioMotionCard.querySelector('[data-wf-act]').onclick = () => showPanel('actPanel', tabBtn('Actuators'));
  }

  // Step 4: target and GA live in the Optimize tab (middle); this card guides through them.
  const optCard = newCard('4', 'Target & optimization (optional)', 'Set an end-effector requirement and GA design variables in the Optimize panel on the right. Skip this step to analyse the current design.', `
    <div class="btnbar"><button class="btn secondary" id="wfOpenOpt">Open Optimize panel</button><button class="btn secondary" id="wfInspect">Inspect objective</button></div>
    <div class="hh" id="wfGaState"></div>`);
  left.insertBefore(optCard, (loadsCard || studioMotionCard || linksCard).nextSibling);
  optCard.querySelector('#wfOpenOpt').onclick = () => showPanel('optimizationPanel', tabBtn('Optimize'));
  optCard.querySelector('#wfInspect').onclick = () => { try { inspectObjective(); } catch (e) { notifyStudio(e.message); } showPanel('optimizationPanel', tabBtn('Optimize')); };

  // Step 5: studies.
  const STUDIES = [
    { id: 'motion', title: 'Kinematics & inverse dynamics', desc: 'Positions, velocities, accelerations, drive efforts, power and energy over the motion.', run: () => evaluateMotion(), sw: ['motion'], has: () => lastRows.length > 0 },
    { id: 'full', title: 'Structural, sensitivity & Monte Carlo', desc: 'Evaluate all: beam stresses and safety factors, tolerance sensitivity and Monte Carlo (includes the motion study).', run: () => evaluateAll(), sw: ['motion', 'structural', 'tolerance'], has: () => !!lastEval },
    { id: 'workspace', title: 'Independent workspace', desc: 'Reachable end-effector points over the drive ranges.', run: () => sampleWorkspace(), sw: ['workspace'], has: () => typeof reachablePoints !== 'undefined' && reachablePoints.length > 0 },
    { id: 'method', title: 'Method verification', desc: 'Euler–Lagrange vs virtual-work efforts and mechanical advantage (Studio check).', run: async () => { await ensureMotion(); await runMethodCheck(); }, sw: [], has: () => typeof methodRows !== 'undefined' && methodRows.length > 0 },
    { id: 'trajectory', title: 'Trajectory uncertainty', desc: 'Tolerance effect along the whole trajectory (Studio; SOLIDWORKS checks the reference pose in the tolerance study).', run: async () => { await ensureMotion(); await runTrajectoryUncertainty(); }, sw: [], has: () => typeof trajectoryRows !== 'undefined' && trajectoryRows.length > 0 },
    { id: 'wrench', title: 'Force / wrench reconstruction', desc: 'Task-space force capacity (mechanisms with 2 or 3 drives).', run: async () => { await ensureMotion(); runWrench(); }, sw: [], has: () => typeof wrenchRows !== 'undefined' && wrenchRows.length > 0, applies: () => { try { const n = activeActs().length; return n === 2 || n === 3; } catch { return false; } } },
    { id: 'ga', title: 'GA optimization', desc: 'Optimizes the selected design variables (step 4). Changes the geometry; build CAD afterwards to get the optimized model.', run: () => runGA(), sw: [], has: () => typeof lastGA !== 'undefined' && !!lastGA, applies: () => !!document.querySelector('[data-opt]:checked'), optional: true }
  ];
  const studyState = {}; // id → 'done' | 'stale'
  const studiesCard = newCard('5', 'Studies', 'Choose the studies to run. “Run” uses the Studio solver only; “+ SOLIDWORKS” also builds the CAD model and repeats the study in SOLIDWORKS (Motion, Simulation) for comparison.', `
    <div id="wfStudyList"></div>
    <div class="row"><label><input type="checkbox" id="wfIncludeGa"> Include GA in “Run all”</label></div>
    <div class="btnbar"><button class="btn good" id="wfRunSel">Run selected</button><button class="btn secondary" id="wfRunAll">Run all studies</button><button class="btn secondary" id="wfRunAllSw">Run all + SOLIDWORKS</button></div>`);
  left.insertBefore(studiesCard, optCard.nextSibling);

  // Step 6: CAD & SOLIDWORKS (the existing export card moves here, plus SOLIDWORKS study choices and the job log).
  const cadCard = newCard('6', 'CAD & SOLIDWORKS', host ? 'Connected to SOLIDWORKS. Build the CAD model now, or build and repeat studies in SOLIDWORKS.' : 'Standalone (no SOLIDWORKS): CAD actions download the exchange file (.msx.json). Open it in SOLIDWORKS with “Build from file…” in the Mechanism Studio task pane; requested studies run there.', `
    <div class="hh" style="margin-bottom:4px">Repeat in SOLIDWORKS (run the matching Studio study first):</div>
    <div class="wfChecks">
      <label><input type="checkbox" class="wfSwStep" value="motion" checked> Motion</label>
      <label><input type="checkbox" class="wfSwStep" value="workspace"> Workspace</label>
      <label><input type="checkbox" class="wfSwStep" value="structural"> Structural (FEA)</label>
      <label><input type="checkbox" class="wfSwStep" value="tolerance"> Tolerance</label></div>
    <div class="btnbar"><button class="btn good" id="wfBuild">${host ? 'Build CAD in SOLIDWORKS' : 'Download exchange file'}</button><button class="btn secondary" id="wfBuildVerify">${host ? 'Build + run selected in SOLIDWORKS' : 'Download with requested studies'}</button></div>
    <div class="wfFolders">
      ${host ? `<div><span>CAD model</span><code id="wfCadRoot">…</code><button class="btn secondary small" id="wfCadChange">Change</button><button class="btn secondary small" id="wfCadOpen">Open</button></div>` : ''}
      <div><span>Results</span><code id="wfResRoot">${host ? '…' : 'Downloads folder'}</code><button class="btn secondary small" id="wfResChange">${host ? 'Change' : 'Choose folder'}</button>${host ? '<button class="btn secondary small" id="wfResOpen">Open</button>' : ''}</div>
      <div class="hh">${host ? 'One CAD model per design: building the same design again reuses it; a changed design is rebuilt in place. Plots and results go to the results destination (one subfolder per mechanism).' : 'Results are written to the chosen folder (Chrome/Edge) or downloaded.'}</div>
    </div>
    <div class="btnbar"><button class="btn secondary" id="wfExport">Export results (Studio + SOLIDWORKS) to destination</button></div>
    <div id="wfSwResult"></div>
    <div class="hh">SOLIDWORKS log</div><div id="wfLog">${host ? 'Ready.' : 'Standalone mode.'}</div>`);
  left.insertBefore(cadCard, studiesCard.nextSibling);
  if (swCard) cadCard.querySelector('.body').append(swCard);

  // Plain-language labels for the tolerance / uncertainty settings (same inputs, same ids).
  if (settingsCard) {
    const tt = settingsCard.querySelector('.tt'), hh = settingsCard.querySelector('.head .hh');
    if (tt) tt.textContent = 'Tolerance & uncertainty settings';
    if (hh) hh.textContent = 'Used by the tolerance studies (sensitivity, Monte Carlo, trajectory uncertainty): how manufacturing errors and joint play move the end effector. They do not change the nominal motion results.';
    const relabel = (id, text, tip) => {
      const e = $(id); if (!e) return;
      const lab = e.closest('.row')?.querySelector('label');
      if (lab && text) lab.textContent = text;
      if (tip) { e.title = tip; e.setAttribute('aria-label', tip); }
    };
    relabel('mcN', 'Monte Carlo trials / link length tolerance ± (mm)', 'Number of random design variants in the Monte Carlo study (more = smoother statistics, slower).');
    relabel('tol', null, 'Each link length may be off by up to ± this many millimetres.');
    relabel('tolPose', 'Check tolerances at input (blank = end of range)', 'Input angle or position at which the end-effector error is measured. Avoid singular poses.');
    relabel('clearanceTol', 'Pin clearance, radial play (mm)', 'How far each pin may sit off-centre in its hole. 0 = perfect pins. (Not reproducible in CAD.)');
    relabel('forceDirection', 'Force-capacity direction (° from +X)', 'Direction in which the force-capacity check reports how much force the drives can push at the end effector.');
    relabel('angleTol', 'Fixed-angle tolerance ± (°)', 'Tolerance on fixed angles between links, e.g. the bend angle of a bent link.');
    relabel('mcSeed', 'Random seed (same seed = same variants)', 'Starting value of the random generator: keep it for repeatable results, change it for a different random set.');
  }

  // Card badges follow the step numbers.
  [[defCard, '1'], [sketchCard, '1b'], [studioMotionCard, '3'], [loadsCard, '3b'], [settingsCard, '5b'], [targetCard, '4a'], [gaCard, '4b']]
    .forEach(([c, n]) => { const e = c && c.querySelector('.num'); if (e) e.textContent = n; });

  // ------------------------------------------------------------------ steps
  const STEPS = [
    { n: 1, name: 'Define', cards: () => [chooser, defCard].concat(currentPreset === 'Custom drawn' || (typeof sketchNodes !== 'undefined' && sketchNodes.length) ? [sketchCard] : []), tab: 'topology', sw: ['motion'] },
    { n: 2, name: 'Links', cards: () => [linksCard], tab: 'topology', sw: ['motion'] },
    { n: 3, name: 'Motion', cards: () => [studioMotionCard, loadsCard], tab: 'actPanel', sw: ['motion'] },
    { n: 4, name: 'Target', cards: () => [optCard], tab: 'optimizationPanel', sw: ['motion'], optional: true },
    { n: 5, name: 'Studies', cards: () => [studiesCard, settingsCard], tab: 'analysisPanel', sw: null },
    { n: 6, name: 'CAD', cards: () => [cadCard], tab: 'analysisPanel', sw: null }
  ];
  let step = 1;
  const bar = document.createElement('div');
  bar.className = 'wfBar';
  bar.innerHTML = `<div class="wfModes"><span id="wfModeText"></span><span><button class="btn secondary small" id="wfModeBtn"></button> <button class="btn secondary small" onclick="showPanel('helpPanel',document.querySelector('[onclick*=helpPanel]'))">Guide</button></span></div>
    <div class="wfSteps">${STEPS.map(s => `<div class="wfStep${s.optional ? ' optional' : ''}" data-step="${s.n}"><b>${s.n}</b>${s.name}</div>`).join('')}</div>`;
  left.insertBefore(bar, left.firstChild);

  const foot = document.createElement('div');
  foot.className = 'wfFoot';
  foot.innerHTML = `<div id="wfMsg" class="wfMsg" hidden></div><button class="btn secondary" id="wfBack">◀ Back</button><button class="btn secondary" id="wfFootRun">Run motion</button>
    <button class="btn secondary" id="wfFootCad">${host ? 'Build CAD' : 'Download CAD file'}</button><button class="btn good" id="wfNext">Next ▶</button>`;
  left.append(foot);

  // A "Build CAD" button on every step card.
  for (const c of [chooser, defCard, sketchCard, linksCard, studioMotionCard, loadsCard, optCard, targetCard, gaCard, studiesCard]) {
    if (!c) continue;
    const h = c.querySelector('.head');
    const b = document.createElement('div');
    b.className = 'wfCardSw';
    b.innerHTML = `<button class="btn secondary small" title="${host ? 'Build the SOLIDWORKS parts and assembly from the current design' : 'Download the exchange file for SOLIDWORKS (Build from file… in the task pane)'}">⬈ CAD</button>`;
    b.querySelector('button').onclick = () => cad([]);
    h.append(b);
  }

  function guided() { return document.body.classList.contains('wfGuided'); }
  function setMode(g) {
    document.body.classList.toggle('wfGuided', g);
    store.set('guided', g ? '1' : '0');
    $('wfModeText').textContent = g ? 'Guided workflow' : 'All panels (classic)';
    $('wfModeBtn').textContent = g ? 'Show all panels' : 'Guided workflow';
    bar.querySelector('.wfSteps').style.display = g ? '' : 'none';
    foot.style.display = g ? '' : 'none';
    for (const c of [chooser, linksCard, optCard, studiesCard, cadCard]) c.style.display = g ? '' : (c === studiesCard || c === cadCard ? 'block' : 'none');
    go(step);
  }

  function go(n) {
    if (n !== step) showMsg('');
    step = Math.max(1, Math.min(6, n));
    updateChecklist();
    const s = STEPS[step - 1];
    if (guided()) {
      cards.concat([chooser, linksCard, optCard, studiesCard, cadCard]).forEach(c => c && c.classList.remove('wfShow'));
      s.cards().forEach(c => c && c.classList.add('wfShow'));
      const tab = [...document.querySelectorAll('.tab')].find(t => (t.getAttribute('onclick') || '').includes(`'${s.tab}'`));
      if (tab) showPanel(s.tab, tab);
      left.scrollTop = 0;
    }
    bar.querySelectorAll('.wfStep').forEach(e => e.classList.toggle('active', +e.dataset.step === step));
    $('wfBack').disabled = step === 1;
    $('wfNext').textContent = step === 6 ? 'Done' : 'Next ▶';
    $('wfFootRun').textContent = step === 5 ? 'Run selected' : step >= 6 ? 'Run all studies' : 'Run motion';
    refresh();
  }

  bar.querySelectorAll('.wfStep').forEach(e => e.onclick = () => go(+e.dataset.step));
  $('wfBack').onclick = () => go(step - 1);
  $('wfNext').onclick = () => {
    if (step === 1 && isSketching()) {
      // A drawn sketch is built on Next (same as the sketch card's "Build model"); errors stay on this step.
      try { if (typeof finishStroke === 'function') finishStroke(); } catch { }
      buildLinksFromSketch();
      if (!links.length || currentPreset === 'Custom drawn') { updateChecklist(); return; }
      showMsg('Model built from your sketch: ' + links.length + ' links.', true);
    }
    if (step === 1 && !links.length) { showMsg(currentPreset === 'Custom drawn' ? 'Draw at least one link on the viewer first (click to place joints).' : 'Choose a mechanism first.'); return; }
    go(step + 1);
  };
  $('wfModeBtn').onclick = () => setMode(!guided());
  $('wfFootRun').onclick = () => step === 5 ? runList(selected(), false) : step >= 6 ? runAll(false) : runList(['motion'], false);
  $('wfFootCad').onclick = () => cad([]);

  // ------------------------------------------------------------------ messages next to the step buttons
  function showMsg(text, ok) {
    const m = $('wfMsg');
    if (!m) return;
    m.textContent = text;
    m.classList.toggle('ok', !!ok);
    m.hidden = !text;
  }
  // Studio reports problems in the middle status line; in guided mode they are also shown next to Back/Next.
  if (typeof notifyStudio === 'function') {
    const origNotify = notifyStudio;
    notifyStudio = function (message) { origNotify(message); if (guided()) showMsg(String(message)); };
  }

  // ------------------------------------------------------------------ drawing checklist (custom mechanisms)
  const isSketching = () => currentPreset === 'Custom drawn';
  const check = document.createElement('div');
  check.className = 'wfCheck';
  check.id = 'wfCheck';
  if (sketchCard) sketchCard.querySelector('.body').prepend(check);
  function updateChecklist() {
    if (!sketchCard) return;
    check.hidden = !isSketching();
    if (!isSketching()) return;
    const closedLoop = family.value === 'Closed-loop';
    const nodes = sketchNodes.length, edges = sketchEdges.length, fixed = sketchNodes.filter(n => n.type === 'fixed').length;
    const items = [
      [edges >= (closedLoop ? 3 : 1), `Draw links: click on the viewer to place joints (${nodes} joints, ${edges} links so far). Use “Finish chain” to start a new chain.`],
    ];
    if (closedLoop) {
      items.push([edges >= nodes && edges > 0, `Close at least one loop (links ≥ joints: ${edges} ≥ ${nodes}).`]);
      items.push([fixed >= 2, `Mark ground pivots: right-click a joint twice (revolute → prismatic → fixed). Fixed: ${fixed}, need at least 2.`]);
      items.push([true, 'Set the driven link (Drive edge) and the end-effector node below.']);
    } else items.push([true, 'The first joint you click is the base; the first link is driven, the others are held (edit actuation later in the link table).']);
    items.push([false, 'Press “Build model” in this card — or just press Next.']);
    check.innerHTML = '<b>To build your mechanism</b>' + items.map(([ok, t]) => `<div class="${ok ? 'ok' : 'todo'}">${t}</div>`).join('');
  }
  const cv = $('canvas');
  if (cv) for (const e of ['click', 'contextmenu', 'dblclick', 'mouseup']) cv.addEventListener(e, () => setTimeout(() => { updateChecklist(); refresh(); }, 0));

  // ------------------------------------------------------------------ step 1: definition choice
  $('wfChange').onclick = e => { e.preventDefault(); chooser.classList.remove('wfCollapsed'); };
  chooser.querySelectorAll('.wfChoice').forEach(ch => ch.onclick = () => {
    const d = ch.dataset.def;
    chooser.querySelectorAll('.wfChoice').forEach(o => o.classList.toggle('active', o === ch));
    if (d === 'project') { $('projectFile').click(); return; }
    if (d === 'exchangeHelp') { notifyStudio(host ? 'In the task pane toolbar above, use “Build from file…” to build an existing .msx.json exchange file.' : 'Open SOLIDWORKS, then use “Build from file…” in the Mechanism Studio task pane with your .msx.json file.'); return; }
    family.value = d === 'open' || d === 'drawOpen' ? 'Open-loop' : 'Closed-loop';
    updatePresetList();
    if (d === 'drawOpen' || d === 'drawClosed') { preset.value = 'Custom drawn'; loadPreset(); sketchMode.value = 'line'; showMsg('Draw links on the viewer (right), following the checklist in the sketch card. Press Next when done.', true); }
    chooser.classList.add('wfCollapsed');
    go(1);
    if ((d === 'drawOpen' || d === 'drawClosed') && sketchCard) setTimeout(() => sketchCard.scrollIntoView({ block: 'start', behavior: 'smooth' }), 50);
  });

  // ------------------------------------------------------------------ step 2 helpers
  $('wfApplyMat').onclick = () => { const m = $('wfMat').value; links.forEach(l => { if (l.joint !== 'fixed' || true) l.material = m; }); renderAll(); invalidateResults(); notifyStudio('Material ' + m + ' applied to all links.'); };
  $('wfApplySec').onclick = () => { const B = +$('wfB').value, H = +$('wfH').value; if (!(B > 0 && H > 0)) return; links.forEach(l => { l.B = B; l.H = H; }); renderAll(); invalidateResults(); notifyStudio(`Section ${B} × ${H} mm applied to all links.`); };

  // ------------------------------------------------------------------ studies
  function renderStudies() {
    const list = $('wfStudyList');
    const sel = new Set(JSON.parse(store.get('studies', '["motion","full","workspace"]')));
    list.innerHTML = '';
    for (const s of STUDIES) {
      const ok = !s.applies || s.applies();
      const st = studyState[s.id] || (s.has() ? 'done' : '');
      const row = document.createElement('div');
      row.className = 'wfStudy';
      row.innerHTML = `<input type="checkbox" ${sel.has(s.id) && ok ? 'checked' : ''} ${ok ? '' : 'disabled'} data-study="${s.id}">
        <div><div class="t">${s.title}<span class="wfChip ${st}">${st === 'done' ? 'done' : st === 'stale' ? 'out of date' : 'not run'}</span>${s.sw.length ? '<span class="wfChip sw">SOLIDWORKS</span>' : '<span class="wfChip na">Studio only</span>'}</div><div class="d">${s.desc}${ok ? '' : ' — not applicable to this mechanism' + (s.id === 'ga' ? ' (select design variables in step 4)' : '')}</div></div>
        <div class="btns"><button class="btn secondary small" data-run="${s.id}" ${ok ? '' : 'disabled'}>Run</button>${s.sw.length ? `<button class="btn secondary small" data-runsw="${s.id}" ${ok ? '' : 'disabled'}>+ SOLIDWORKS</button>` : ''}</div>`;
      list.append(row);
    }
    list.querySelectorAll('[data-study]').forEach(c => c.onchange = () => store.set('studies', JSON.stringify(selected())));
    list.querySelectorAll('[data-run]').forEach(b => b.onclick = () => runList([b.dataset.run], false));
    list.querySelectorAll('[data-runsw]').forEach(b => b.onclick = () => runList([b.dataset.runsw], true));
  }
  const selected = () => [...document.querySelectorAll('#wfStudyList [data-study]:checked')].map(c => c.dataset.study);

  async function ensureMotion() { if (!lastRows.length || studyState.motion === 'stale') await evaluateMotion(); }

  let busy = false;
  async function runList(ids, withSw) {
    if (busy || taskRunning) return;
    ids = ids.filter(id => { const s = STUDIES.find(q => q.id === id); return s && (!s.applies || s.applies()); });
    if (!ids.length) { notifyStudio('Select at least one applicable study.'); return; }
    if (!links.length) { notifyStudio('Define a mechanism first (step 1).'); go(1); return; }
    // "full" includes the motion study; GA first (it changes the geometry the other studies use).
    if (ids.includes('full')) ids = ids.filter(i => i !== 'motion');
    ids.sort((a, b) => (a === 'ga' ? -1 : b === 'ga' ? 1 : 0));
    busy = true; taskRunning = true; cancelRequested = false;
    lockTaskControls(); cancelTask.hidden = false; cancelTask.disabled = false; cancelTask.textContent = 'Cancel'; taskProgress.hidden = false;
    const t0 = performance.now(), done = [];
    try {
      for (const id of ids) {
        const s = STUDIES.find(q => q.id === id);
        flowStatus.textContent = `Running ${s.title} (${done.length + 1}/${ids.length})…`;
        taskProgress.value = done.length / ids.length;
        await new Promise(r => setTimeout(r, 20));
        await s.run();
        if (cancelRequested) throw Error('Cancelled');
        studyState[id] = 'done';
        if (id === 'full') studyState.motion = 'done';
        if (id === 'ga') for (const k of Object.keys(studyState)) if (k !== 'ga') studyState[k] = 'stale';
        done.push(s.title);
      }
      flowStatus.textContent = `${done.join(', ')} complete • ${((performance.now() - t0) / 1000).toFixed(2)} s` + (withSw ? ' — sending to SOLIDWORKS…' : '');
    } catch (e) {
      console.error(e);
      flowStatus.textContent = (cancelRequested ? 'Cancelled' : 'Failed: ' + e.message) + (done.length ? ` (completed: ${done.join(', ')})` : '');
      withSw = false;
    } finally {
      taskRunning = false; busy = false; cancelRequested = false; cancelTask.hidden = true; taskProgress.hidden = true;
      document.querySelectorAll('[data-task-disabled]').forEach(el => { el.disabled = false; delete el.dataset.taskDisabled; });
      try { draw(); } catch { }
      refresh();
    }
    if (withSw) {
      const steps = [...new Set(ids.flatMap(id => STUDIES.find(q => q.id === id).sw))];
      cad(steps);
    }
  }

  async function runAll(withSw) {
    const ids = STUDIES.filter(s => (!s.applies || s.applies()) && (s.id !== 'ga' || $('wfIncludeGa').checked)).map(s => s.id);
    await runList(ids, withSw);
  }
  $('wfRunSel').onclick = () => runList(selected(), false);
  $('wfRunAll').onclick = () => runAll(false);
  $('wfRunAllSw').onclick = () => runAll(true);

  // Results go stale when inputs change (Studio's own invalidateResults).
  if (typeof invalidateResults === 'function') {
    const orig = invalidateResults;
    invalidateResults = function () { const r = orig.apply(this, arguments); for (const k of Object.keys(studyState)) studyState[k] = 'stale'; refresh(); return r; };
  }

  // ------------------------------------------------------------------ CAD / SOLIDWORKS
  function log(s) { const el = $('wfLog'); if (!el) return; el.textContent += (el.textContent ? '\n' : '') + s; el.scrollTop = el.scrollHeight; }

  // Build CAD now (steps = []) or build and repeat the given studies in SOLIDWORKS.
  function cad(steps) {
    let x;
    try {
      x = swCollect();
      x.requestedStudies = steps;
    } catch (e) { notifyStudio('CAD export failed: ' + e.message); return; }
    const missing = steps.filter(s => (s === 'workspace' && !(x.verification && x.verification.workspace)) || ((s === 'structural' || s === 'tolerance') && !(x.verification && (s === 'structural' ? x.verification.structural : x.verification.tolerance))) || (s === 'motion' && !(x.verification && x.verification.motion)));
    if (missing.length) { notifyStudio('Run the Studio study first for: ' + missing.join(', ') + ' (step 5).'); go(5); return; }
    const gap = x.verification && x.verification.motion && x.verification.motion.incomplete;
    if (steps.length && gap) {
      notifyStudio(`The mechanism cannot assemble over the whole input range (${gap.valid} of ${gap.planned} samples; continuous from ${gap.continuousFrom} to ${gap.continuousTo}). ` +
        `Narrow the input range in step 3 before running studies in SOLIDWORKS. “Build CAD only” still works.`);
      return;
    }
    if (host) {
      host.postMessage({ type: 'build', exchange: x, verify: steps });
      log(`[${new Date().toLocaleTimeString()}] Sent ${x.name} to SOLIDWORKS` + (steps.length ? ' with studies: ' + steps.join(', ') : ' (CAD only)'));
      go(6);
    } else {
      downloadProject(x, `${x.name}.msx.json`);
      log(`[${new Date().toLocaleTimeString()}] Downloaded ${x.name}.msx.json` + (steps.length ? ` — requested SOLIDWORKS studies: ${steps.join(', ')}` : '') + '. In SOLIDWORKS: Mechanism Studio task pane → Build from file…');
      notifyStudio(`Exchange file downloaded. Open it in SOLIDWORKS with “Build from file…”` + (steps.length ? ' — the requested studies will be offered there.' : '.'));
    }
  }
  $('wfBuild').onclick = () => cad([]);
  $('wfBuildVerify').onclick = () => cad([...document.querySelectorAll('.wfSwStep:checked')].map(c => c.value));
  const tb = document.querySelector('#taskToolbar .btnbar');
  if (tb) {
    const swBtn = [...tb.querySelectorAll('button')].find(b => b.textContent.trim() === 'SolidWorks');
    if (swBtn) swBtn.onclick = () => { if (!guided()) setMode(true); go(6); };
    const all = document.createElement('button');
    all.className = 'btn secondary'; all.textContent = 'Run all + SOLIDWORKS'; all.onclick = () => runAll(true);
    tb.insertBefore(all, $('cancelTask'));
  }

  const fmt3 = v => (v === null || v === undefined || !isFinite(v)) ? '—' : (+v).toPrecision(3);
  function showVerify(r) {
    const rows = [];
    const bad = r.disagreements || [];
    rows.push(['Verdict', bad.length ? 'DISAGREE' : 'agree', bad.length ? bad.join('; ') : 'Studio and SOLIDWORKS agree within the acceptance limits (see docs/TECHNICAL.md).']);
    const ran = s => s.ok ? 'solved' : 'FAILED';
    if (r.motion) {
      rows.push(['Motion', ran(r.motion), r.motion.message]);
      (r.motion.quantities || []).forEach(q => rows.push(['', q.name, `max diff ${fmt3(q.maxDiff)} ${q.unit || ''}` + (isFinite(q.maxDiffPercentOfPeak) ? ` (${(+q.maxDiffPercentOfPeak).toFixed(3)} % of peak)` : '')]));
    }
    if (r.workspace) rows.push(['Workspace', ran(r.workspace), r.workspace.message]);
    if (r.structural) {
      rows.push(['Structural', ran(r.structural), r.structural.message]);
      (r.structural.parts || []).forEach(p => rows.push(['', p.part, p.error ? p.error : `Studio ${fmt3(p.studioPeakMPa)} MPa (SF ${fmt3(p.studioMinFactorOfSafety)}) · FEA bar ${fmt3(p.feaMaxVonMisesAwayFromPadsMPa)} MPa (FoS ${fmt3(p.feaFactorOfSafetyAwayFromPads)}) · sections within ${fmt3(p.maxStationDiffPercent)} %`]));
    }
    if (r.tolerance) rows.push(['Tolerance', ran(r.tolerance), r.tolerance.message]);
    const charts = (r.motion && r.motion.profiles || []).map(profileChart).join('');
    $('wfSwResult').innerHTML = `<table class="wfSwTable"><tr><th>Study</th><th></th><th>SOLIDWORKS vs Studio</th></tr>${rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${String(r[2] || '').replace(/</g, '&lt;')}</td></tr>`).join('')}</table>` +
      (charts ? `<div class="hh" style="margin-top:10px">Profiles over the motion — <span style="color:#086da9">━ Studio</span> · <span style="color:#e76b15">╍ SOLIDWORKS</span></div>${charts}` : '');
  }

  // One quantity over the motion period: Studio (solid) and SOLIDWORKS (dashed) on the same axes.
  function profileChart(p) {
    const W = 330, H = 130, L = 46, R = 8, T = 8, B = 22;
    const t = p.time, s = p.studio, w = p.solidworks, all = s.concat(w).filter(v => v !== null && isFinite(v));
    if (!t.length || !all.length) return '';
    let lo = Math.min(...all), hi = Math.max(...all);
    if (hi - lo < 1e-12) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
    const t0 = t[0], t1 = t[t.length - 1] || 1;
    const X = v => L + (v - t0) / (t1 - t0 || 1) * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
    const path = ys => { let d = '', pen = false; ys.forEach((v, i) => { if (v === null || !isFinite(v)) { pen = false; return; } d += (pen ? 'L' : 'M') + X(t[i]).toFixed(1) + ' ' + Y(v).toFixed(1); pen = true; }); return d; };
    let maxDiff = 0, peak = 0;
    s.forEach((v, i) => { if (v !== null && w[i] !== null) { maxDiff = Math.max(maxDiff, Math.abs(v - w[i])); peak = Math.max(peak, Math.abs(v)); } });
    const f = v => Math.abs(v) >= 1000 || (Math.abs(v) < 0.01 && v !== 0) ? v.toExponential(2) : v.toPrecision(4);
    const ticks = [lo + pad, (lo + hi) / 2, hi - pad];
    return `<div class="wfProfile"><div class="wfProfileHead"><b>${p.label}</b> <span>(${p.unit})</span><span class="wfProfileDiff">max diff ${f(maxDiff)} ${p.unit}${peak > 0 ? ` · ${(100 * maxDiff / peak).toFixed(3)} % of peak` : ''}</span></div>
      <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${p.label}">
        <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="none" stroke="var(--bdr)"/>
        ${ticks.map(v => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bdr)" stroke-dasharray="2 3"/><text x="${L - 4}" y="${Y(v) + 3}" font-size="9" text-anchor="end" fill="var(--muted)">${f(v)}</text>`).join('')}
        <text x="${L}" y="${H - 6}" font-size="9" fill="var(--muted)">${f(t0)} s</text><text x="${W - R}" y="${H - 6}" font-size="9" text-anchor="end" fill="var(--muted)">${f(t1)} s</text>
        <path d="${path(s)}" fill="none" stroke="#086da9" stroke-width="2"/>
        <path d="${path(w)}" fill="none" stroke="#e76b15" stroke-width="1.6" stroke-dasharray="5 3"/>
      </svg></div>`;
  }
  window.wfShowVerifyReport = showVerify; // also used to display a saved verification_report.json

  // ------------------------------------------------------------------ results destination
  const origClick = HTMLAnchorElement.prototype.click;
  const b64 = buf => { let s = '', u = new Uint8Array(buf); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); };
  const mechName = () => { try { return (document.getElementById('swName').value || currentPreset || 'Mechanism').replace(/[^A-Za-z0-9_-]+/g, '_'); } catch { return 'Mechanism'; } };
  let dirHandle = null; // standalone: folder chosen with the File System Access API

  // Runs Studio export functions and captures the files they would download.
  async function capture(fn) {
    const files = [], pending = [], prevClick = HTMLAnchorElement.prototype.click;  // restore whatever was installed, not only the page-load original
    HTMLAnchorElement.prototype.click = function () {
      const name = this.download || 'file', href = this.href || '';
      if (href.startsWith('data:')) files.push({ name, data: href.split(',')[1] });
      else if (href) pending.push(fetch(href).then(r => r.arrayBuffer()).then(buf => files.push({ name, data: b64(buf) })));
    };
    try { fn(); } catch (e) { console.warn(e); } finally { HTMLAnchorElement.prototype.click = prevClick; }
    await Promise.all(pending);
    return files;
  }

  // Studio's results: result tables (CSV), chart images (PNG) and the project.
  async function studioFiles() {
    const active = document.querySelector('.panel.active')?.id, activeTab = document.querySelector('.tab.active');
    showPanel('chartsPanel', [...document.querySelectorAll('.tab')].find(t => (t.getAttribute('onclick') || '').includes("'chartsPanel'")));
    await new Promise(r => setTimeout(r, 60));
    try { if (lastRows.length) drawAllCharts(lastRows, mcErrors); } catch { }
    const files = await capture(() => {
      if (lastRows.length) exportCSV();
      if (typeof reachablePoints !== 'undefined' && reachablePoints.length) exportWorkspace();
      const csv = (name, rows) => { if (Array.isArray(rows) && rows.length) saveNewCSV(name, rows); };
      if (typeof methodRows !== 'undefined') csv('method_verification.csv', methodRows);
      if (typeof trajectoryRows !== 'undefined') csv('trajectory_uncertainty.csv', trajectoryRows);
      if (typeof trajectoryTrials !== 'undefined') csv('trajectory_trials.csv', trajectoryTrials);
      if (typeof wrenchRows !== 'undefined') csv('force_wrench_reconstruction.csv', wrenchRows);
      if (lastRows.length) for (const [id, n] of [['chartWorkspace', 'workspace_plot'], ['chartVelocity', 'velocity_profile'], ['chartAcceleration', 'acceleration_profile'], ['chartTorque', 'torque_profile'],
        ['chartPower', 'power_profile'], ['chartJacobian', 'jacobian_condition'], ['chartSafety', 'safety_factor'], ['chartMC', 'monte_carlo_histogram'], ['chartReachable', 'sampled_workspace']])
        if (document.getElementById(id)) exportChartPNG(id, n);
    });
    try { files.push({ name: 'project.json', data: btoa(unescape(encodeURIComponent(JSON.stringify(projectSnapshot(true), null, 1)))) }); } catch { }
    if (active) showPanel(active, activeTab);
    return files;
  }

  // The SOLIDWORKS comparison charts (Studio vs SOLIDWORKS profiles) as PNG images.
  async function profileImages() {
    const cs = getComputedStyle(document.documentElement), out = [];
    const svgs = [...document.querySelectorAll('#wfSwResult .wfProfile svg')];
    for (const [i, svg] of svgs.entries()) {
      let src = new XMLSerializer().serializeToString(svg).replace(/var\((--[a-z0-9]+)\)/gi, (_, v) => cs.getPropertyValue(v).trim() || '#999');
      if (!src.includes('xmlns=')) src = src.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
      const vb = svg.viewBox.baseVal, scale = 3, img = new Image();
      await new Promise(r => { img.onload = r; img.onerror = r; img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(src); });
      const top = 28, c = document.createElement('canvas'); c.width = vb.width * scale; c.height = (vb.height + top) * scale;
      const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.scale(scale, scale);
      const box = svg.closest('.wfProfile'), head = box.querySelector('.wfProfileHead');
      g.fillStyle = '#182b40'; g.font = 'bold 9px sans-serif'; g.fillText(head.querySelector('b').textContent + ' (' + (head.children[1]?.textContent || '').replace(/[()]/g, '') + ')', 4, 10);
      g.font = '8px sans-serif'; g.fillStyle = '#086da9'; g.fillText('━ Studio', 4, 22);
      g.fillStyle = '#e76b15'; g.fillText('╍ SOLIDWORKS', 46, 22);
      g.fillStyle = '#63758b'; g.fillText(head.querySelector('.wfProfileDiff').textContent, 118, 22);
      g.drawImage(img, 0, top, vb.width, vb.height);
      const name = (svg.getAttribute('aria-label') || 'profile_' + i).replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '').toLowerCase();
      out.push({ name: 'solidworks_vs_studio_' + name + '.png', data: c.toDataURL('image/png').split(',')[1] });
    }
    return out;
  }

  async function saveFiles(files, mech) {
    if (!files.length) { log('Nothing to export yet: run a study first.'); return; }
    if (host) { host.postMessage({ type: 'saveFiles', mechanism: mech, files }); return; }
    if (dirHandle) {
      try {
        const sub = await dirHandle.getDirectoryHandle(mech, { create: true });
        for (const f of files) {
          const h = await sub.getFileHandle(f.name, { create: true }), w = await h.createWritable();
          await w.write(Uint8Array.from(atob(f.data), ch => ch.charCodeAt(0))); await w.close();
        }
        log(`${files.length} file(s) saved to ${dirHandle.name}/${mech}`);
        return;
      } catch (e) { log('Could not write to the chosen folder (' + e.message + '); downloading instead.'); }
    }
    for (const f of files) {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([Uint8Array.from(atob(f.data), ch => ch.charCodeAt(0))]));
      a.download = mech + '_' + f.name;
      origClick.call(a);
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    }
    log(`${files.length} file(s) downloaded.`);
  }

  async function exportResults() {
    const mech = mechName();
    log('Exporting results for ' + mech + '…');
    const files = (await studioFiles()).concat(await profileImages());
    await saveFiles(files, mech);
  }
  $('wfExport').onclick = () => exportResults();
  window.wfCollectResults = async () => (await studioFiles()).concat(await profileImages()); // the files Export results writes
  $('wfResChange').onclick = async () => {
    if (host) { host.postMessage({ type: 'chooseFolder', which: 'results' }); return; }
    if (window.showDirectoryPicker) {
      try { dirHandle = await window.showDirectoryPicker({ mode: 'readwrite' }); $('wfResRoot').textContent = dirHandle.name + ' (one subfolder per mechanism)'; } catch { }
    } else notifyStudio('This browser cannot write to a chosen folder; results will be downloaded.');
  };
  if (host) {
    $('wfResOpen').onclick = () => host.postMessage({ type: 'openFolder', which: 'results', mechanism: mechName() });
    $('wfCadChange').onclick = () => host.postMessage({ type: 'chooseFolder', which: 'cad' });
    $('wfCadOpen').onclick = () => host.postMessage({ type: 'openFolder', which: 'cad', mechanism: mechName() });
  }

  if (host) host.addEventListener('message', e => {
    const d = e.data;
    if (!d) return;
    if (d.type === 'status') log(d.text);
    else if (d.type === 'settings') { $('wfCadRoot').textContent = d.cadRoot; $('wfResRoot').textContent = d.resultsRoot; }
    else if (d.type === 'buildReport' && d.report) log(d.report.reused ? 'CAD model unchanged — reused: ' + d.report.assemblyPath : (d.report.ok ? 'CAD built: ' : 'CAD build problem: ') + (d.report.assemblyPath || d.report.message || ''));
    else if (d.type === 'verifyReport' && d.report) {
      log('SOLIDWORKS studies finished. Reports: ' + (d.report.resultsFolder || ''));
      showVerify(d.report); go(6);
      // The comparison charts join the reports in the results destination.
      profileImages().then(files => { if (files.length) saveFiles(files, d.report.mechanism || mechName()); });
    }
  });

  // ------------------------------------------------------------------ refresh
  function refresh() {
    bar.querySelectorAll('.wfStep').forEach(e => {
      const n = +e.dataset.step;
      e.classList.toggle('done', n === 1 ? links.length > 0 : n === 5 ? STUDIES.some(s => studyState[s.id] === 'done' || s.has()) : n < step);
    });
    const sum = $('wfLinkSummary');
    if (sum) try { sum.textContent = links.length ? `${links.length} links · ${activeActs().length} driven joint(s) · ${[...new Set(links.map(l => l.material))].join(', ')}` : 'No mechanism yet.'; } catch { sum.textContent = ''; }
    const gs = $('wfGaState');
    if (gs) { const n = document.querySelectorAll('[data-opt]:checked').length; gs.textContent = n ? `${n} design variable(s) selected: run the GA in step 5 (or “Run GA” in the Optimize panel).` : 'No GA design variables selected, so the GA study stays off.'; }
    if (step === 5 || !guided()) renderStudies();
  }

  // Keep step 1 in sync when the mechanism changes (presets, sketches, loaded projects).
  for (const fn of ['loadPreset', 'buildLinksFromSketch', 'applyProject']) {
    if (typeof window[fn] !== 'function') continue;
    const orig = window[fn];
    window[fn] = function () { const r = orig.apply(this, arguments); for (const k of Object.keys(studyState)) delete studyState[k]; setTimeout(() => { if (step === 1 || fn !== 'loadPreset') go(step); }, 0); return r; };
  }

  renderStudies();
  setMode(store.get('guided', '1') === '1');
})();
