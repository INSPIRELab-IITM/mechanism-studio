"""Textbook benchmarks for Mechanism Studio, independent of both Studio's code and SOLIDWORKS.

    python -I analytic_benchmarks.py <folder of *.msx.json exported by Studio> [--out report.md]

Each exchange file carries Studio's own results (verification.motion and verification.structural). This script recomputes
them from first principles, using only the geometry, masses, drives and loads in the same file:

* Kinematics in closed form: serial arms by summing link vectors; four-bar loops by circle intersection (the
  Freudenstein construction); slider-crank by the triangle relation x = r cos(t) + sqrt(l^2 - (r sin(t) - e)^2).
* Inverse dynamics by the principle of virtual work: tau_k = sum_b [m_b (a_b - g) . dp_b/dq_k + I_b alpha_b dphi_b/dq_k]
  + m_payload (a_ee - g) . dp_ee/dq_k - F_ext . dp_ee/dq_k, with I_b = m (L^2 + B^2)/12 for a rectangular bar.
  Jacobians and their derivatives come from central differences of the closed-form positions.
* Internal forces of open (serial) arms from a free body of everything beyond a section: the force and moment the
  inner side applies to the outer side, which balance the outer bodies' inertia, gravity and the external load.

Closed-loop internal forces depend on joint reactions and are checked against SOLIDWORKS Simulation instead."""
import json, math, pathlib, sys

H1, H2 = 1e-6, 1e-4  # finite-difference steps (rad or m) for first and second derivatives
FORCE_GENERAL = False  # --general: use the general constraint solver even where a closed form exists


def rows_of(x):
    m = x["verification"]["motion"]
    return m["columns"], [r if isinstance(r, list) else r["value"] for r in m["rows"]]


def sub(a, b): return (a[0] - b[0], a[1] - b[1])
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def mul(a, s): return (a[0] * s, a[1] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1]
def cross(a, b): return a[0] * b[1] - a[1] * b[0]
def rot(v, d): c, s = math.cos(d), math.sin(d); return (c * v[0] - s * v[1], s * v[0] + c * v[1])
def mm(p): return (p[0] / 1000.0, p[1] / 1000.0)
def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi


def bar_props(seg):
    L, B, m = seg["length"] / 1000.0, seg["width"] / 1000.0, seg["massKg"]
    if (seg.get("shape") or "rect") == "disk":
        return m, 0.5 * m * L * L
    return m, m * (L * L + B * B) / 12.0


def axial_model(seg, materials):
    """A segment along its own axis (x from end a, metres): uniform bar mass per length, plus point lumps (mass, x, own
    Izz) for joint-bore eyes (semicircle of radius B/2 beyond an end, centroid 4R/(3 pi) out) and bores (negative mass at
    the bore). Without eyes/bores: the bar alone, mass = the exported massKg."""
    L, B = seg["length"] / 1000.0, seg["width"] / 1000.0
    eyes, bores = seg.get("eyes") or [False, False], seg.get("bores") or []
    if not any(eyes) and not bores:
        return {"L": L, "B": B, "mpl": seg["massKg"] / L, "lumps": []}
    rho = (materials or {}).get(seg.get("material"), {}).get("density", 2700.0)
    H = seg["thickness"] / 1000.0; R = B / 2; h = 4 * R / (3 * math.pi); me = rho * H * math.pi * R * R / 2
    lumps = []
    if eyes[0]: lumps.append((me, -h, me * R * R / 2 - me * h * h))
    if eyes[1]: lumps.append((me, L + h, me * R * R / 2 - me * h * h))
    a = seg["a"]
    for bo in bores:
        r = bo["d"] / 2000.0; mb = rho * H * math.pi * r * r
        lumps.append((-mb, math.dist(a, bo["p"]) / 1000.0, -mb * r * r / 2))
    return {"L": L, "B": B, "mpl": rho * B * H, "lumps": lumps}


class Body:
    """A rigid body made of bar segments (with joint-bore eyes and bores where the exchange has them); the pose map turns
    its exchange (start-pose) coordinates into the current pose."""
    def __init__(self, spec, materials=None):
        self.id, self.name = spec["id"], spec["name"]
        segs = spec["segments"]
        items = []  # (mass, start-pose position in m, own Izz)
        for s in segs:
            ax = s["_ax"] = axial_model(s, materials)
            a, b = mm(s["a"]), mm(s["b"]); u = mul(sub(b, a), 1 / ax["L"])
            if (s.get("shape") or "rect") == "disk" and not ax["lumps"]:
                m, i = bar_props(s); items.append((m, mul(add(a, b), 0.5), i)); continue
            mb = ax["mpl"] * ax["L"]
            items.append((mb, mul(add(a, b), 0.5), bar_props({**s, "massKg": mb})[1]))  # through bar_props so mutation_tests can alter it
            for m, xx, i in ax["lumps"]: items.append((m, add(a, mul(u, xx)), i))
        self.m = sum(m for m, _, _ in items)
        self.c0 = mul(sum_vec([mul(p, m) for m, p, _ in items]), 1 / self.m)
        self.I = sum(i + m * dot(sub(p, self.c0), sub(p, self.c0)) for m, p, i in items)
        self.segs = segs


def sum_vec(vs):
    out = (0.0, 0.0)
    for v in vs: out = add(out, v)
    return out


# ---------------------------------------------------------------- closed-form position models
# Each model maps generalized coordinates q (list) to {body id: (origin0, origin, rotation)} so that a start-pose point r0 of
# that body is at origin + R(rotation)(r0 - origin0).

def serial_model(x):
    bodies = [b for b in x["bodies"] if not b["ground"]]
    drives = x["drives"]
    if len(drives) != len(bodies) or any(d["kind"] != "rotary" for d in drives): return None
    order = [next(b for b in bodies if b["id"] == d["moving"]) for d in drives]
    if any(len(b["segments"]) != 1 for b in order): return None
    p0 = [mm(order[0]["segments"][0]["a"])] + [mm(b["segments"][0]["b"]) for b in order]
    L = [math.dist(p0[i], p0[i + 1]) for i in range(len(order))]
    th0 = [math.atan2(p0[i + 1][1] - p0[i][1], p0[i + 1][0] - p0[i][0]) for i in range(len(order))]
    start = [d["start"] for d in drives]
    # Check the convention (first angle absolute, the others relative) against the start pose.
    if abs(wrap(sum(start[:1]) - th0[0])) > 1e-6 or any(abs(wrap(sum(start[:i + 1]) - th0[i])) > 1e-6 for i in range(len(order))):
        return None

    def pose(q, ref=None):
        out, p, phi = {}, p0[0], 0.0
        for i, b in enumerate(order):
            phi += q[i]
            out[b["id"]] = (p0[i], p, phi - th0[i])
            p = add(p, (L[i] * math.cos(phi), L[i] * math.sin(phi)))
        return out, None
    return pose, [b["id"] for b in order]


def circle_hit(P, r1, Q, r2, ref):
    d = math.dist(P, Q)
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    if r1 * r1 - a * a < -1e-9 * r1 * r1: raise ValueError("loop cannot close at this input")
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    u = mul(sub(Q, P), 1 / d)
    base = add(P, mul(u, a))
    c1, c2 = add(base, mul((-u[1], u[0]), h)), add(base, mul((u[1], -u[0]), h))
    return c1 if math.dist(c1, ref) <= math.dist(c2, ref) else c2


def closed_model(x):
    """Single-loop four-bar (4 revolute) or slider-crank (3 revolute + 1 prismatic), driven at a ground pivot."""
    J = {j["id"]: j for j in x["joints"]}
    ground = next(b["id"] for b in x["bodies"] if b["ground"])
    moving = [b for b in x["bodies"] if not b["ground"]]
    if len(x["drives"]) != 1 or len(moving) != 3 or len(J) != 4: return None
    d = x["drives"][0]
    crank = d["moving"]
    jd = J[d["joint"]]
    O2 = mm(jd["p"])
    other = lambda j, b: j["b"] if j["a"] == b else j["a"]
    jB = next(j for j in J.values() if j is not jd and crank in (j["a"], j["b"]))
    coupler = other(jB, crank)
    B0 = mm(jB["p"])
    rest = [j for j in J.values() if j is not jd and j is not jB]
    jg = next(j for j in rest if ground in (j["a"], j["b"]))
    jC = next(j for j in rest if j is not jg)
    third = other(jg, ground)
    C0 = mm(jC["p"])
    th0 = math.atan2(B0[1] - O2[1], B0[0] - O2[0])
    r, l = math.dist(O2, B0), math.dist(B0, C0)
    if jg["type"] == "revolute" and jC["type"] == "revolute":
        O4 = mm(jg["p"]); k = math.dist(O4, C0)

        def pose(q, ref):
            B = add(O2, (r * math.cos(q[0]), r * math.sin(q[0])))
            C = circle_hit(B, l, O4, k, ref or C0)
            ang = lambda P, Q, P0, Q0: wrap(math.atan2(Q[1] - P[1], Q[0] - P[0]) - math.atan2(Q0[1] - P0[1], Q0[0] - P0[0]))
            return {crank: (O2, O2, q[0] - th0), coupler: (B0, B, ang(B, C, B0, C0)), third: (O4, O4, ang(O4, C, O4, C0))}, C
        return pose, [crank]
    if jg["type"] == "prismatic":
        u = jg["dir"]; n = math.hypot(*u); u = (u[0] / n, u[1] / n)
        # Slider point C moves on the line C0 + s u; |C - B| = l.
        def pose(q, ref):
            B = add(O2, (r * math.cos(q[0]), r * math.sin(q[0])))
            w = sub(C0, B); bq = dot(w, u); cq = dot(w, w) - l * l
            disc = math.sqrt(max(bq * bq - cq, 0.0))
            cands = [add(C0, mul(u, s)) for s in (-bq + disc, -bq - disc)]
            C = min(cands, key=lambda P: math.dist(P, ref or C0))
            ang = wrap(math.atan2(C[1] - B[1], C[0] - B[0]) - math.atan2(C0[1] - B0[1], C0[0] - B0[0]))
            return {crank: (O2, O2, q[0] - th0), coupler: (B0, B, ang), third: (C0, C, 0.0)}, C
        return pose, [crank]
    return None


# ---------------------------------------------------------------- general planar constraint solver (any topology)
# Absolute coordinates z = (tx, ty, phi) per moving body: a start-pose point r0 of the body is at R(phi) r0 + t (ground:
# identity). Built only from the exchange file's joints and drives, with no knowledge of how Studio models the mechanism:
#   revolute  T_a(p) - T_b(p) = 0                       (2 equations; held/locked joints add phi_b - phi_a = 0)
#   prismatic phi_a - phi_b = 0 and n_a . (T_b(p) - T_a(p)) = 0, slide s = u_a . (T_b(p) - T_a(p))
#   drive     rotary: phi_moving - phi_relativeTo = q - q0; linear: s = q - q0 (metres)
# Solved by Newton-Raphson (least squares, so redundant but consistent loops such as parallelograms are accepted).

class GeneralModel:
    def __init__(self, x):
        import numpy as np
        self.np = np
        self.ids = [b["id"] for b in x["bodies"] if not b["ground"]]
        self.ground = next((b["id"] for b in x["bodies"] if b["ground"]), "ground")
        self.col = {bid: 3 * i for i, bid in enumerate(self.ids)}
        self.n = 3 * len(self.ids)
        self.joints = {j["id"]: j for j in x["joints"]}
        self.rows = []  # (kind, data)
        for j in x["joints"]:
            p = mm(j["p"])
            if j["type"] == "revolute":
                self.rows += [("rev", (j["a"], j["b"], p, 0)), ("rev", (j["a"], j["b"], p, 1))]
                if j.get("locked"): self.rows.append(("ang", (j["a"], j["b"])))
            elif j["type"] == "prismatic":
                u = j["dir"]; nu = math.hypot(*u); u = (u[0] / nu, u[1] / nu)
                self.rows += [("ang", (j["a"], j["b"])), ("perp", (j["a"], j["b"], p, u))]
            else:
                raise ValueError("joint type " + j["type"])
        self.drive_rows = []
        for d in x["drives"]:
            j = self.joints[d["joint"]]
            self.drive_rows.append(len(self.rows))
            if d["kind"] == "rotary":
                self.rows.append(("drive_rot", (d["relativeTo"], d["moving"], d["start"])))
            else:
                u = j["dir"]; nu = math.hypot(*u); u = (u[0] / nu, u[1] / nu)
                a, b = (j["a"], j["b"]) if j["b"] == d["moving"] else (j["b"], j["a"])
                self.rows.append(("drive_lin", (a, b, mm(j["p"]), u, d["start"])))
        self.z0 = [0.0] * self.n

    def _T(self, z, bid):
        if bid == self.ground or bid not in self.col: return (0.0, 0.0, 0.0)
        k = self.col[bid]; return (z[k], z[k + 1], z[k + 2])

    def residual_and_jacobian(self, z, q):
        np = self.np
        F = np.zeros(len(self.rows)); J = np.zeros((len(self.rows), self.n))
        def pt(bid, p):
            tx, ty, ph = self._T(z, bid); r = rot(p, ph); return (r[0] + tx, r[1] + ty), r
        def put(i, bid, gx, gy, gphi):
            if bid in self.col:
                k = self.col[bid]; J[i, k] += gx; J[i, k + 1] += gy; J[i, k + 2] += gphi
        qi = 0
        for i, (kind, d) in enumerate(self.rows):
            if kind == "rev":
                a, b, p, c = d
                Pa, ra = pt(a, p); Pb, rb = pt(b, p)
                F[i] = Pa[c] - Pb[c]
                # d(R r)/dphi = perp(R r) = (-ry, rx)
                put(i, a, 1.0 if c == 0 else 0.0, 1.0 if c == 1 else 0.0, -ra[1] if c == 0 else ra[0])
                put(i, b, -1.0 if c == 0 else 0.0, -1.0 if c == 1 else 0.0, rb[1] if c == 0 else -rb[0])
            elif kind == "ang":
                a, b = d
                F[i] = self._T(z, b)[2] - self._T(z, a)[2]
                put(i, b, 0, 0, 1.0); put(i, a, 0, 0, -1.0)
            elif kind in ("perp", "drive_lin"):
                a, b, p, u = d[:4]
                Pa, ra = pt(a, p); Pb, rb = pt(b, p)
                pha = self._T(z, a)[2]
                ua = rot(u, pha); na = (-ua[1], ua[0])
                w = sub(Pb, Pa)
                axis = na if kind == "perp" else ua
                dax = (-axis[1], axis[0])  # d(axis)/dphi_a
                val = dot(axis, w)
                if kind == "drive_lin":
                    k = self.drive_rows.index(i); val -= (q[k] - d[4])
                F[i] = val
                put(i, b, axis[0], axis[1], dot(axis, (-rb[1], rb[0])))
                put(i, a, -axis[0], -axis[1], dot(dax, w) - dot(axis, (-ra[1], ra[0])))
            elif kind == "drive_rot":
                rel, mov, q0 = d
                k = self.drive_rows.index(i)
                F[i] = self._T(z, mov)[2] - self._T(z, rel)[2] - (q[k] - q0)
                put(i, mov, 0, 0, 1.0); put(i, rel, 0, 0, -1.0)
        return F, J

    def solve(self, q, guess):
        np = self.np
        z = np.array(guess if guess is not None else self.z0, dtype=float)
        for it in range(60):
            F, J = self.residual_and_jacobian(z, q)
            if np.max(np.abs(F)) < 1e-15 and it > 0: break
            dz = np.linalg.lstsq(J, -F, rcond=None)[0]
            z += dz
            if np.max(np.abs(dz)) < 1e-16: break
        F, _ = self.residual_and_jacobian(z, q)
        if np.max(np.abs(F)) > 1e-10: raise ValueError("constraints cannot be satisfied at this input (residual %.3g m)" % np.max(np.abs(F)))
        return z

    def pose(self, q, ref):
        z = self.solve(q, ref)
        out = {bid: ((0.0, 0.0), (z[self.col[bid]], z[self.col[bid] + 1]), z[self.col[bid] + 2]) for bid in self.ids}
        return out, list(z)


def general_model(x):
    try:
        g = GeneralModel(x)
    except (ValueError, KeyError) as e:
        return None
    return g.pose, list(range(len(x["drives"]))), g


def newton_euler_efforts(x, gm, bodies, ee, q, base, acc, ref):
    """Drive efforts as Lagrange multipliers of the drive constraints: each body's Newton-Euler equations,
    m (a_c - g) = sum of joint reactions, I alpha + (c - t) x m (a_c - g) = moments of the reactions, written in absolute
    coordinates and solved for all joint reactions at once. Independent of the virtual-work route used above."""
    np = gm.np
    z = gm.solve(q, ref)
    _, J = gm.residual_and_jacobian(z, q)
    g = tuple(x["gravity"]); Fx = tuple(x.get("externalForce") or (0, 0)); mp = (x.get("payload") or {}).get("massKg", 0.0)
    rhs = np.zeros(gm.n)
    idx = {b.id: i for i, b in enumerate(bodies)}
    for bid in gm.ids:
        i = idx[bid]; b = bodies[i]; k = gm.col[bid]
        c = (base[3 * i], base[3 * i + 1]); a = (acc[3 * i], acc[3 * i + 1]); al = acc[3 * i + 2]
        t = (z[k], z[k + 1])
        f = mul(sub(a, g), b.m)
        rhs[k] += f[0]; rhs[k + 1] += f[1]; rhs[k + 2] += b.I * al + cross(sub(c, t), f)
    e = 3 * len(bodies)
    pe, ae = (base[e], base[e + 1]), (acc[e], acc[e + 1])
    k = gm.col[ee[0]]; t = (z[k], z[k + 1])
    f = sub(mul(sub(ae, g), mp), Fx)
    rhs[k] += f[0]; rhs[k + 1] += f[1]; rhs[k + 2] += cross(sub(pe, t), f)
    lam, *_ = np.linalg.lstsq(J.T, rhs, rcond=None)
    resid = float(np.max(np.abs(J.T @ lam - rhs)))
    return [float(lam[r]) for r in gm.drive_rows], resid


def rcm_drift(gm, x, rows, ci, n):
    """Remote-centre check: the shaft line (segment labelled HK) must pass through one fixed point at every pose."""
    np = gm.np
    body = next((b for b in x["bodies"] if any("HK" in s["label"] for s in b["segments"])), None)
    if body is None: return None
    seg = next(s for s in body["segments"] if "HK" in s["label"])
    lines, ref = [], None
    for r in rows:
        q = [r[ci["q%d" % (k + 1)]] for k in range(n)]
        z = gm.solve(q, ref); ref = list(z); kk = gm.col[body["id"]]
        P = add(rot(mm(seg["a"]), z[kk + 2]), (z[kk], z[kk + 1])); Q = add(rot(mm(seg["b"]), z[kk + 2]), (z[kk], z[kk + 1]))
        u = mul(sub(Q, P), 1 / math.dist(P, Q)); lines.append((P, (-u[1], u[0])))
    A = np.array([nv for _, nv in lines]); bvec = np.array([dot(nv, P) for P, nv in lines])
    c = np.linalg.lstsq(A, bvec, rcond=None)[0]
    return float(np.max(np.abs(A @ c - bvec))) * 1000, (c[0] * 1000, c[1] * 1000)


# ---------------------------------------------------------------- kinematics by differentiation of the closed form

def place(frame, r0):
    o0, o, d = frame
    return add(o, rot(sub(r0, o0), d))


def evaluate(pose, bodies, ee, q, qd, qdd, ref):
    """Positions, velocities and accelerations of every body's centre of mass and angle, and of the end-effector."""
    n = len(q)
    def snap(qq):
        fr, _ = pose(qq, ref)
        vals = []
        for b in bodies: vals += list(place(fr[b.id], b.c0)) + [fr[b.id][2]]
        vals += list(place(fr[ee[0]], ee[1]))
        return vals
    base = snap(q)
    def shifted(k, h):
        qq = list(q); qq[k] += h; return qq
    def diff(a, b): return [((u - v + math.pi) % (2 * math.pi) - math.pi) if i % 3 == 2 and i < 3 * len(bodies) else u - v for i, (u, v) in enumerate(zip(a, b))]
    J = []
    for k in range(n):
        J.append([v / (2 * H1) for v in diff(snap(shifted(k, H1)), snap(shifted(k, -H1)))])
    Hs = {}
    for k in range(n):
        for j in range(k, n):
            def at(a, b):
                qq = list(q); qq[k] += a; qq[j] += b; return snap(qq)
            pp, pm, mp_, mm_ = at(H2, H2), at(H2, -H2), at(-H2, H2), at(-H2, -H2)
            Hs[(k, j)] = [(a - b - c + d) / (4 * H2 * H2) for a, b, c, d in zip(diff(pp, base), diff(pm, base), diff(mp_, base), diff(mm_, base))]
    vel = [sum(J[k][i] * qd[k] for k in range(n)) for i in range(len(base))]
    acc = [sum(J[k][i] * qdd[k] for k in range(n)) + sum(Hs[(k, j)][i] * qd[k] * qd[j] * (1 if k == j else 2) for k in range(n) for j in range(k, n)) for i in range(len(base))]
    _, refnew = pose(q, ref)
    return base, vel, acc, J, refnew


def efforts(x, bodies, base, acc, J, n):
    g = tuple(x["gravity"]); F = tuple(x.get("externalForce") or (0, 0)); mp = (x.get("payload") or {}).get("massKg", 0.0)
    e = 3 * len(bodies)
    tau = []
    for k in range(n):
        t = 0.0
        for i, b in enumerate(bodies):
            a = (acc[3 * i], acc[3 * i + 1]); Jp = (J[k][3 * i], J[k][3 * i + 1])
            t += b.m * dot(sub(a, g), Jp) + b.I * acc[3 * i + 2] * J[k][3 * i + 2]
        Je = (J[k][e], J[k][e + 1]); ae = (acc[e], acc[e + 1])
        t += mp * dot(sub(ae, g), Je) - dot(F, Je)
        tau.append(t)
    return tau


# ---------------------------------------------------------------- serial-arm internal forces (free body beyond a section)

def serial_sections(x, pose, order_ids, bodies, ee, pose_q, qd, qdd, stations_by_seg, static=False):
    """Returns {segment name: [(x, N, M, V)]} in the arm's own sign convention: N, V = force of the inner side on the
    outer side along / normal to the link (normal = axis rotated +90 deg), M = its moment about the section."""
    g = tuple(x["gravity"]); F = tuple(x.get("externalForce") or (0, 0)); mp = (x.get("payload") or {}).get("massKg", 0.0)
    base, vel, acc, J, _ = evaluate(pose, bodies, ee, pose_q, qd, qdd, None)
    if static:  # Studio's "static" load mode: gravity, payload weight and the external force only, no inertia
        vel = [0.0] * len(vel); acc = [0.0] * len(acc)
    fr, _ = pose(pose_q, None)
    idx = {b.id: i for i, b in enumerate(bodies)}
    e = 3 * len(bodies)
    pe, ae = (base[e], base[e + 1]), (acc[e], acc[e + 1])
    out = {}
    for k, bid in enumerate(order_ids):
        b = bodies[idx[bid]]; seg = b.segs[0]
        P = place(fr[bid], mm(seg["a"])); Q = place(fr[bid], mm(seg["b"]))
        L = math.dist(P, Q); u = mul(sub(Q, P), 1 / L); nrm = (-u[1], u[0])
        i = idx[bid]; c = (base[3 * i], base[3 * i + 1]); ac = (acc[3 * i], acc[3 * i + 1])
        w, al = vel[3 * i + 2], acc[3 * i + 2]
        Bw = seg["width"] / 1000.0
        ax = seg.get("_ax") or {"mpl": b.m / L, "lumps": []}
        res = []
        for s in stations_by_seg.get(seg["label"], stations_by_seg.get(b.name, [])):
            X = add(P, mul(u, s))
            # Outer part of this link: the bar from s to L, plus the eye and bore lumps beyond s (joint bores).
            parts = [(ax["mpl"] * (L - s), (s + L) / 2, ax["mpl"] * (L - s) * ((L - s) ** 2 + Bw * Bw) / 12.0)]
            parts += [(m, xx, i) for m, xx, i in ax["lumps"] if xx > s + 1e-7]  # a bore cut by the section counts as inboard (as Studio)
            Fp, Mp = (0.0, 0.0), 0.0
            for mo, xo, Io in parts:
                co = add(P, mul(u, xo)); rc = sub(co, c)
                ao = add(add(ac, mul((-rc[1], rc[0]), al)), mul(rc, -w * w))
                Fp = add(Fp, mul(sub(ao, g), mo)); Mp += cross(sub(co, X), mul(sub(ao, g), mo)) + Io * al
            for j in order_ids[k + 1:]:
                jb = bodies[idx[j]]; jj = idx[j]
                cj = (base[3 * jj], base[3 * jj + 1]); aj = (acc[3 * jj], acc[3 * jj + 1])
                Fp = add(Fp, mul(sub(aj, g), jb.m)); Mp += cross(sub(cj, X), mul(sub(aj, g), jb.m)) + jb.I * acc[3 * jj + 2]
            Fp = add(Fp, mul(sub(ae, g), mp)); Mp += cross(sub(pe, X), mul(sub(ae, g), mp))
            Fp = sub(Fp, F); Mp -= cross(sub(pe, X), F)
            res.append((s, dot(Fp, u), Mp, dot(Fp, nrm)))
        out[seg["label"]] = res
    return out


# ---------------------------------------------------------------- driver

def run(path):
    x = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    name = x.get("name") or pathlib.Path(path).stem
    general = general_model(x)
    gm = general[2] if general else None
    built = None if FORCE_GENERAL else serial_model(x); kind = "serial arm (closed-form chain)"
    if built is None and not FORCE_GENERAL:
        built = closed_model(x); kind = "single closed loop (closed-form)"
    if built is None and general:
        built = general[:2]; kind = "general constraint solver (Newton-Raphson)"
    if built is None:
        return name, None, "no independent model for this topology - checked against SOLIDWORKS only"
    pose, coords = built
    bodies = [Body(b, x.get("materials")) for b in x["bodies"] if not b["ground"]]
    ee = (x["endEffector"]["body"], mm(x["endEffector"]["p"]))
    cols, rows = rows_of(x)
    ci = {c: i for i, c in enumerate(cols)}
    n = len(coords)
    worst = {}
    peaks = {}
    ref = None; gref = None; ne_resid = 0.0
    sq = {}
    for r in rows:
        q = [r[ci["q%d" % (k + 1)]] for k in range(n)]
        qd = [r[ci["qd%d" % (k + 1)]] for k in range(n)]
        qdd = [r[ci["qdd%d" % (k + 1)]] for k in range(n)]
        base, vel, acc, J, ref = evaluate(pose, bodies, ee, q, qd, qdd, ref)
        tau = efforts(x, bodies, base, acc, J, n)
        e = 3 * len(bodies)
        mine = {"ee_x_mm": base[e] * 1000, "ee_y_mm": base[e + 1] * 1000, "ee_vx_mm_s": vel[e] * 1000, "ee_vy_mm_s": vel[e + 1] * 1000,
                "ee_ax_mm_s2": acc[e] * 1000, "ee_ay_mm_s2": acc[e + 1] * 1000, "power_W": sum(t * v for t, v in zip(tau, qd))}
        for k in range(n): mine["effort%d" % (k + 1)] = tau[k]
        if gm is not None:
            gz = gm.solve(q, gref); gref = list(gz)
            lam, res = newton_euler_efforts(x, gm, bodies, ee, q, base, acc, gref)
            ne_resid = max(ne_resid, res)
            for k in range(n): mine["effort%d (Newton-Euler)" % (k + 1)] = lam[k]
        for c, v in mine.items():
            s = r[ci[c.split(" ")[0]]]
            worst[c] = max(worst.get(c, 0.0), abs(v - s)); peaks[c] = max(peaks.get(c, 0.0), abs(s))
            sq[c] = sq.get(c, 0.0) + (v - s) ** 2
    result = {"kind": kind, "rows": len(rows), "motion": {c: (worst[c], peaks[c], math.sqrt(sq[c] / len(rows))) for c in worst}, "neResidual": ne_resid}
    if gm is not None and "RCM" in (x.get("preset") or ""):
        result["rcm"] = rcm_drift(gm, x, rows, ci, n)
    st = x["verification"].get("structural")
    if st and kind.startswith("serial") and st.get("poses"):
        sw = {"N": [0, 0], "M": [0, 0], "V": [0, 0]}
        signs = {}
        count = 0
        for p in st["poses"]:
            r = min(rows, key=lambda rr: abs(rr[ci["time_s"]] - p["t"]))
            if abs(r[ci["time_s"]] - p["t"]) > 1e-9: continue
            q = [r[ci["q%d" % (k + 1)]] for k in range(n)]; qd = [r[ci["qd%d" % (k + 1)]] for k in range(n)]; qdd = [r[ci["qdd%d" % (k + 1)]] for k in range(n)]
            studio = {s["name"]: [tuple(map(float, t.split() if isinstance(t, str) else t)) for t in s["stations"]] for s in p["segments"] if not s.get("skip")}
            stations = {k2: [t[0] for t in v] for k2, v in studio.items()}
            mine = serial_sections(x, pose, coords, bodies, ee, q, qd, qdd, stations, static=st.get("mode") == "static")
            for seg, vals in mine.items():
                for (s, N, M, V), t in zip(vals, studio.get(seg, [])):
                    for j, (lab, v) in enumerate((("N", N), ("M", M), ("V", V))):
                        ref_v = t[j + 1]
                        if lab not in signs and abs(ref_v) > 1e-9: signs[lab] = 1 if v * ref_v >= 0 else -1
                        sgn = signs.get(lab, 1)
                        sw[lab][0] = max(sw[lab][0], abs(sgn * v - ref_v)); sw[lab][1] = max(sw[lab][1], abs(ref_v))
                    count += 1
        result["structural"] = {"stations": count, "mode": st.get("mode"), "signs": signs, **{k2: tuple(v) for k2, v in sw.items()}}
    return name, result, None


def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args: i = args.index("--out"); out = pathlib.Path(args[i + 1]); del args[i:i + 2]
    folder = pathlib.Path(args[0])
    global FORCE_GENERAL
    if "--general" in args: FORCE_GENERAL = True; args.remove("--general")
    lines = ["| Mechanism | Model | Samples | Quantity | Studio peak | Largest difference | RMS difference | % of peak |", "|---|---|---|---|---|---|---|---|"]
    ok = True
    for f in sorted(folder.glob("*.msx.json")):
        try:
            name, res, skip = run(f)
        except ValueError as e:
            name, res, skip = f.name.replace(".msx.json", ""), None, f"FAILED: Studio reported motion where the closed-form loop cannot close ({e})"
            ok = False
        print("==", name)
        if res is None:
            print("   " + skip); lines.append(f"| {name} | {skip} | | | | | |"); continue
        print(f"   {res['kind']}, {res['rows']} samples; Newton-Euler equilibrium residual {res['neResidual']:.2g}")
        for c, (d, pk, rms) in res["motion"].items():
            pct = 100 * d / pk if pk > 0 else float("nan")
            print(f"   {c:<26} peak {pk:12.6g}  max diff {d:10.3g}  ({pct:.4f} % of peak)  RMS {rms:.3g}")
            lines.append(f"| {name} | {res['kind']} | {res['rows']} | {c} | {pk:.6g} | {d:.3g} | {rms:.3g} | {pct:.4f} |")
            if pct > 0.05: ok = False
        if res.get("rcm"):
            dmax, centre = res["rcm"]
            print(f"   remote centre ({centre[0]:.3f}, {centre[1]:.3f}) mm: shaft line passes within {dmax:.3g} mm of it at every pose")
            lines.append(f"| {name} | remote-centre property | {res['rows']} | shaft line to fixed centre | | {dmax:.3g} mm | | |")
            if dmax > 0.001: ok = False
        if "structural" in res:
            s = res["structural"]
            print(f"   internal forces at {s['stations']} stations (sign convention N{s['signs'].get('N', 1):+d} M{s['signs'].get('M', 1):+d} V{s['signs'].get('V', 1):+d})")
            for lab in ("N", "M", "V"):
                d, pk = s[lab]; pct = 100 * d / pk if pk > 0 else float("nan")
                print(f"   section {lab:<6} peak {pk:12.6g}  max diff {d:10.3g}  ({pct:.4f} % of peak)")
                lines.append(f"| {name} | free body beyond each section | {s['stations']} stations | section {lab} | {pk:.6g} | {d:.3g} | | {pct:.4f} |")
                if pct > 0.05: ok = False
    if out: out.write_text("\n".join(lines) + "\n", encoding="utf-8"); print("Report:", out)
    print("All benchmarks within 0.05 % of peak." if ok else "Some benchmark differences exceed 0.05 % of peak.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
