// ===== SolidWorks verification export (Mechanism Studio SOLIDWORKS add-in) =====
// Loaded by index.html (<script src="sw_verification.js">). When the exchange file is written with results,
// swExchange() also writes `verification`: everything SOLIDWORKS needs to repeat Studio's analyses for ANY mechanism
// (presets and custom drawn): the full motion table, beam section forces at every pose, deflections, the sampled
// workspace, and tolerance variants (perturbed designs as their own exchange files with Studio's expected tip position).
(function () {
  const R = (x, n = 9) => (Number.isFinite(x) ? +x.toFixed(n) : null);

  function driveSigns() {
    // Closed-loop exchange drives carry Studio's sign convention for the RCM (see swExchange).
    return motionPlan().d.map(() => (closed() && currentPreset === 'Double-Parallelogram RCM' && !suppliedRCM ? -1 : 1));
  }

  function motionTable() {
    const d = motionPlan().d, n = d.length, cols = ['time_s', 'primary_input'];
    for (let k = 1; k <= n; k++) cols.push(`q${k}`, `qd${k}`, `qdd${k}`, `effort${k}`);
    cols.push('ee_x_mm', 'ee_y_mm', 'ee_vx_mm_s', 'ee_vy_mm_s', 'ee_ax_mm_s2', 'ee_ay_mm_s2', 'ee_speed_mm_s', 'power_W', 'abs_power_W');
    const rows = lastRows.map(r => {
      const o = [R(r.t), R(r.q)];
      for (let k = 0; k < n; k++) o.push(R((r.jointCoords || [])[k], 12), R((r.jointRates || [])[k], 12), R((r.jointAccels || [])[k], 12), R((r.jointTorques || [])[k], 12));
      o.push(R(r.ex, 6), R(r.ey, 6), R(r.vx, 6), R(r.vy, 6), R(r.ax, 6), R(r.ay, 6), R(r.speed, 6), R(r.power, 9), R(r.absPower, 9));
      return o;
    });
    return {
      columns: cols, rows, signs: driveSigns(),
      drives: d.map(({ i, l }) => ({ link: i, name: l.name, type: l.joint === 'prismatic' && !closed() ? 'linear' : 'rotary', unit: l.joint === 'prismatic' && !closed() ? 'm' : 'rad' })),
      energyJ: R(lastEval ? lastEval.energy : NaN, 9)
    };
  }

  // Beam section forces with exactly Studio's load models (closedStructural / structuralOriginal), at steps+1 stations.
  function closedSegments(r, g, steps) {
    const rec = pinReactions(r);
    if (!rec) return null;
    return r.bodies.map((b, i) => {
      const l = b.l, prop = shapeMassProps(l), [p, end] = b.seg, L = Vnorm(Vsub(end, p)), u = Vunit(Vsub(end, p)), v = Vperp(u), B = prop.B, H = prop.H;
      const skip = (currentPreset === 'Slider-Crank' && b.index === 2) || l.shape === 'disk' || !(L > 0);
      // Bar mass as a line load, eyes and bores (joint bores) as point lumps, acceleration about the centre of mass xc.
      const xc = prop.comFrac * L, aAt = x => Vadd(b.acc, Vadd(Vmul(v, b.al * (x - xc)), Vmul(u, -b.w * b.w * (x - xc)))), line = x => Vmul(Vsub(g, aAt(x)), prop.barMass / L), w0 = line(0), dw = Vmul(Vsub(line(L), w0), 1 / L);
      const pointLoads = [...rec.entries[i], ...rec.loads[i]].map(z => ({ x: Vdot(Vsub(z.p, p), u), f: z.f })).concat(prop.lumps.map(z => ({ x: z.x, f: Vmul(Vsub(g, aAt(z.x)), z.m) }))), moments = rec.couples[i].map(z => ({ x: Vdot(Vsub(z.p, p), u), m: z.m }));
      const dc = -(b.Izz - beamModelIzz(prop, L)) * b.al / L, A = B * H, I = H * B ** 3 / 12, st = [];
      let peak = 0;
      for (let k = 0; k <= steps; k++) {
        const x = k * L / steps;
        let force = Vadd(Vmul(w0, x), Vmul(dw, x * x / 2)), moment = dc * x - Vdot(w0, v) * x * x / 2 - Vdot(dw, v) * x * x * x / 6;
        for (const z of moments) if (z.x <= x + 1e-10) moment += z.m;
        for (const z of pointLoads) if (z.x <= x + 1e-10) { force = Vadd(force, z.f); moment += (z.x - x) * Vdot(z.f, v); }
        const N = Vdot(force, u), V = Vdot(force, v);
        peak = Math.max(peak, Math.abs(N) / A + Math.abs(moment) * B / (2 * I));
        st.push([R(x, 9), R(N, 9), R(moment, 12), R(V, 9)]);
      }
      return { name: b.name, skip, p: p.map(x => R(x, 9)), end: end.map(x => R(x, 9)), B, H, peakStressPa: R(peak, 3), stations: st };
    });
  }

  function openSegments(r, g, steps) {
    const F = [val('fx'), val('fy')], payloadMass = val('payload');
    return r.bodies.map(b => {
      const l = b.l, prop = shapeMassProps(l), L = prop.L, B = prop.B, H = prop.H, A = B * H, I = H * B ** 3 / 12;
      const [p, tip] = b.seg, u = Vunit(Vsub(tip, p)), normal = Vperp(u), own = Vmul(Vsub(g, b.acc), b.mass);
      const skip = l.shape === 'disk' || !(I > 0 && A > 0);
      let Fd = [0, 0], Md = 0;
      for (const other of r.bodies) {
        if (other.index === b.index || !other.anc.some(x => x.i === b.index)) continue;
        const load = Vmul(Vsub(g, other.acc), other.mass);
        Fd = Vadd(Fd, load); Md += Vcross(Vsub(other.com, tip), load) - other.Izz * other.al;
      }
      if (r.tip.anc.some(x => x.i === b.index)) { const load = Vadd(Vmul(Vsub(g, r.tip.a), payloadMass), F); Fd = Vadd(Fd, load); Md += Vcross(Vsub(r.tip.p, tip), load); }
      // Exact loads outboard of the section at x. The bar (uniform, mass per length mu) has acceleration
      // a(s) = a0 + alpha (s - xc) n - w^2 (s - xc) u, linear in s, so its part [x, L] carries mu d (g - a(c)) with
      // d = L - x and c its centre; its moment about the section is the integral of (s - x) n.(g - a(s)) mu ds plus the
      // cross-section's own rotational inertia, -alpha d (I_bar - m_bar L^2/12)/L. Eyes and bores (joint bores) are point
      // lumps at their own acceleration with their own -I alpha. (Until 2026-12 the bar load was spread uniformly with
      // the acceleration of the bar centre and the whole body's Izz: exact at the root, x = 0, but up to ~3 % off in N
      // along accelerating links.)
      const xc = prop.comFrac * L, aAt = s => Vadd(b.acc, Vadd(Vmul(normal, b.al * (s - xc)), Vmul(u, -b.w * b.w * (s - xc))));
      const mu = prop.barMass / L, barIzz = prop.lumps.length ? prop.barMass * (L * L + B * B) / 12 : prop.Izz;
      const couple = (barIzz - prop.barMass * L * L / 12) / L, gn = Vdot(Vsub(g, b.acc), normal), P = Vdot(Fd, normal), st = [];
      const lumpLoads = prop.lumps.map(z => ({ x: z.x, I: z.I || 0, f: Vmul(Vsub(g, aAt(z.x)), z.m) }));
      // Cantilever from the joint at p: loads outboard of the section at x (Studio evaluates x = 0, the root).
      for (let k = 0; k <= steps; k++) {
        const x = k * L / steps, d = L - x, outL = lumpLoads.filter(z => z.x > x + 1e-7); // a bore cut by the section (at a joint) counts as inboard
        const Mbar = mu * (gn * d * d / 2 - b.al * (d ** 3 / 3 + (x - xc) * d * d / 2)) - b.al * couple * d;
        const M = Mbar + outL.reduce((s, z) => s + Vdot(z.f, normal) * (z.x - x) - z.I * b.al, 0) + P * d + Md;
        const out = outL.reduce((s, z) => Vadd(s, z.f), Vadd(Vmul(Vsub(g, aAt((x + L) / 2)), mu * d), Fd));
        st.push([R(x, 9), R(Vdot(out, u), 9), R(M, 12), R(Vdot(out, normal), 9)]);
      }
      const peak = Math.abs(st[0][1]) / A + Math.abs(st[0][2]) * B / (2 * I);
      return { name: l.name, skip, p: p.map(x => R(x, 9)), end: tip.map(x => R(x, 9)), B, H, peakStressPa: R(peak, 3), stations: st };
    });
  }

  function sections(steps = 40) {
    // Always kineto-static: the add-in loads each FEA part with SOLIDWORKS Motion joint reactions, which include
    // inertia. (Quasi-static rows also left the dynamic motor torque in place, so pinReactions rejected every
    // closed-loop pose and the export carried no sections at all.) The Studio display setting only affects `studio`.
    const g = [val('gx'), val('gy', -9.81)], uiKin = methodValue('structLoadMode', 'static') === 'kineto';
    const rows = lastRows;
    const st = (lastEval && lastEval.st) || [];
    const deflOf = (name, k) => { if (!uiKin) return null; const s = st.find(o => o.link === name || String(o.link).startsWith(name + ' (')); return s && s.deflProfile ? R(s.deflProfile[k], 9) : null; };
    return {
      model: closed() ? 'closed' : 'open', mode: 'kineto', studioDisplayMode: uiKin ? 'kineto' : 'static', units: { x: 'm', N: 'N', M: 'N*m', V: 'N', p: 'm', B: 'm', H: 'm', stress: 'Pa', deflection: 'mm' },
      studio: st.map(s => ({ link: s.link, stressPa: R(s.stress, 3), deflectionMm: R(s.defl, 9), safetyFactor: R(s.sf, 6), bendingPa: R(s.bending, 3), axialPa: R(s.axial, 3) })),
      poses: rows.map((r, k) => {
        const segs = closed() ? closedSegments(r, g, steps) : openSegments(r, g, steps);
        if (segs) for (const s of segs) s.deflectionMm = deflOf(s.name, k);
        return { t: R(r.t), q: R(r.q), segments: segs };
      })
    };
  }

  function workspace() {
    if (typeof reachablePoints === 'undefined' || !reachablePoints.length) return null;
    const acts = activeActs();
    return {
      columns: [...acts.map(({ i, l }) => 'joint' + (i + 1) + '_' + (l.joint === 'prismatic' && !closed() ? 'mm' : 'deg')), 'ee_x_mm', 'ee_y_mm'],
      drives: acts.map(({ i, l }) => ({ link: i, name: l.name, unit: l.joint === 'prismatic' && !closed() ? 'mm' : 'deg' })),
      rows: reachablePoints.map(p => [...p.q.map(x => R(x, 9)), R(p.ex, 6), R(p.ey, 6)])
    };
  }

  // Tolerance variants. Geometry tolerances become perturbed designs (their own exchange files) with Studio's tip
  // position at the reference input; drive offsets are checked on the nominal motion; pin clearances exist only inside
  // Studio's solver and are listed as not reproducible in CAD.
  function tolerance(base, nMc) {
    const specs = uncertaintySpecs(), q = toleranceReference(), plan = motionPlan(), nominal = cloneLinks();
    const tRef = plan.timeFor ? plan.timeFor(q) : NaN, ref = geometryAt(q);
    const out = {
      referenceInput: R(q), referenceTime: R(tRef), nominalEe: ref ? ref.ee.map(x => R(x, 6)) : null,
      specs: specs.map(s => ({ label: s.label, kind: s.kind, tol: s.tol, unit: s.unit, cad: s.kind === 'geometry' ? 'perturbed design' : s.kind === 'drive' ? 'input offset' : 'not reproducible in CAD' })),
      sensitivity: (lastEval && lastEval.sens ? lastEval.sens : []).map(s => ({ param: s.param, dx: R(s.dx, 9), dy: R(s.dy, 9), errMm: R(s.err, 9) })),
      monteCarlo: lastEval && lastEval.mc ? { seed: lastEval.mc.seed, mean: R(lastEval.mc.mean, 9), max: R(lastEval.mc.max, 9), p95: R(lastEval.mc.p95, 9), n: lastEval.mc.errors.length } : null,
      variants: []
    };
    const variant = (kind, label, values) => {
      restoreLinks(nominal);
      specs.forEach((s, k) => { if (s.kind === 'geometry' && values[k]) links[s.i][s.k] += values[k]; });
      try {
        if (suppliedRCM && jLocked) deriveJ();
        const m = geometryAt(q);
        if (!m) return;
        const x = base({ pose: 'start', includeResults: false, name: 'tol_' + out.variants.length });
        out.variants.push({ kind, label, values: values.map(v => R(v, 9)), expectedEe: m.ee.map(v => R(v, 6)), exchange: x });
      } catch (e) { out.variants.push({ kind, label, values: values.map(v => R(v, 9)), error: String(e.message || e) }); }
      finally { restoreLinks(nominal); }
    };
    try {
      specs.forEach((s, k) => { if (s.kind === 'geometry' && s.tol > 0) variant('one-at-a-time', s.label + ' +' + s.tol, specs.map((_, i) => (i === k ? s.tol : 0))); });
      // Same random stream as Studio's Monte Carlo (seed), geometry components only.
      const random = seededRandom(readSeed('mcSeed'));
      for (let t = 0; t < nMc; t++) {
        const disks = {};
        const values = specs.map(p => { if (p.kind !== 'clearance') return (random() * 2 - 1) * p.tol; if (!disks[p.i]) { const th = 2 * Math.PI * random(), r = p.tol * Math.sqrt(random()); disks[p.i] = [r * Math.cos(th), r * Math.sin(th)]; } return disks[p.i][p.axis]; });
        variant('monte-carlo', 'trial ' + (t + 1), specs.map((s, k) => (s.kind === 'geometry' ? values[k] : 0)));
      }
      // Input offsets (encoder resolution, backlash) on the primary drive of a closed loop: tip at q ± tol.
      if (closed()) specs.forEach(s => {
        if (s.kind !== 'drive' || !(s.tol > 0)) return;
        for (const sg of [1, -1]) { const m = geometryAt(q + sg * s.tol); if (m) out.variants.push({ kind: 'input-offset', label: s.label + (sg > 0 ? ' +' : ' -') + s.tol, inputOffset: sg * s.tol, expectedEe: m.ee.map(v => R(v, 6)) }); }
      });
    } finally { restoreLinks(nominal); }
    return out;
  }

  const base = swExchange;
  window.swVerification = function (opts = {}) {
    const v = { version: 1, created: new Date().toISOString() };
    if (!lastRows.length) return v;
    v.motion = motionTable();
    try { v.structural = sections(opts.stations || 40); } catch (e) { v.structuralError = String(e.message || e); }
    v.workspace = workspace();
    try { v.tolerance = tolerance(base, opts.monteCarloVariants ?? 10); } catch (e) { v.toleranceError = String(e.message || e); }
    return v;
  };
  swExchange = function (opts = {}) {
    const x = base(opts);
    if (opts.includeResults && opts.verification !== false) x.verification = window.swVerification(opts);
    // Samples where the loop cannot assemble are left out of Studio's results. If the remaining samples do not form one
    // continuous run from the start, the real mechanism (and SOLIDWORKS Motion) cannot follow the requested motion.
    const mt = x.verification && x.verification.motion, planned = x.motion && x.motion.samples;
    if (mt && planned && mt.rows.length && mt.rows.length < planned) {
      const qs = mt.rows.map(r => r[1]), step = (x.motion.primaryEnd - x.motion.primaryStart) / Math.max(planned - 1, 1);
      let k = 0;
      while (k + 1 < qs.length && Math.abs(qs[k + 1] - qs[k]) <= 1.5 * Math.abs(step) + 1e-9) k++;
      const unit = (x.pose && x.pose.primaryUnit) || '';
      mt.incomplete = { valid: mt.rows.length, planned, continuousFrom: qs[0], continuousTo: qs[k] };
      x.warnings.push(`Only ${mt.rows.length} of ${planned} motion samples can be assembled; the mechanism moves continuously only from ${R(qs[0], 3)}${unit} to ${R(qs[k], 3)}${unit}. ` +
        `Limit the input range to that span before running SOLIDWORKS studies (the CAD model itself is fine).`);
    }
    return x;
  };
})();
