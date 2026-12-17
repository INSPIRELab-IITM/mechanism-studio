# Verification of Mechanism Studio and the SOLIDWORKS add-in

## What this document shows, and what it does not

In standard engineering usage (ASME V&V 10 and V&V 20):

* **verification** asks whether the equations of the model are solved correctly;
* **validation** asks whether the model matches the physical mechanism.

**This document covers verification only.** Every comparison below is between ideal models of the same design:

* Studio's rigid-body and beam models;
* SOLIDWORKS Motion (rigid-body dynamics) and SOLIDWORKS Simulation (linear-elastic FEA);
* independent textbook and constraint-solver calculations written for this purpose.

None includes friction, joint play, link flexibility, motor dynamics or manufacturing variation beyond the stated tolerance model. **No physical measurements have been made yet**, so nothing here shows that Studio predicts a real mechanism's torques, stresses or accuracy. That needs experiments (see *Open items*).

The work has three layers:

1. **Code verification against independent solvers** that share no code with Studio:
   * closed-form kinematics;
   * a general constraint solver;
   * two different dynamics formulations;
   * free-body section forces;
   * a Monte Carlo reference.
2. **Cross-verification against commercial software:**
   * SOLIDWORKS Motion and Simulation, run automatically on CAD models built from Studio's export;
   * pass/fail acceptance limits for every comparison.
3. **Checks on the checks:**
   * mutation tests that inject realistic errors and confirm they are caught;
   * a held-out set of designs, run once with the final build;
   * solver-setting and mesh convergence studies.

Software: SOLIDWORKS 2025 SP5 (Motion, Simulation), Microsoft Edge (headless) for Studio, Python 3.10 with numpy 1.23. All scripts are in `tools/`, and the command lines are in `docs/TECHNICAL.md`. Random designs use fixed seeds (1 for the development set, 7 for the held-out set).

## 1. Acceptance limits

A SOLIDWORKS comparison passes only if every quantity is within these limits (`Acceptance` in `src/VerificationSuite.cs`). Otherwise it is reported as **DISAGREE** in the task pane, in the guided workflow and in the runner's summary.

| Quantity | Limit |
|---|---|
| Drive coordinates | 1e-4 rad or 0.01 mm |
| Drive speeds, efforts, power, end-effector speed, energy | 0.5 % of peak |
| End-effector acceleration | 1 % of peak |
| End-effector position, workspace points | 0.05 mm |
| FEA section stress vs Studio's beam stress | 5 % |
| FEA load equilibrium residual; each part's FEA load set; moment residual with the FEA loads; every part's force balance at every result frame | 1 % each |
| Every compared part has at least one compared section | — |
| Tolerance-variant tip shift | 0.001 mm |

The CAD part mass (0.5 % of Studio's mass model) is a build check, not part of this verdict: the runner's build check and the manufacturing release apply it, and `--inertia` judges mass (0.5 %), centre of mass (0.1 mm) and Izz (1 %). The moment residual, the every-frame force balance and the per-part section count were reported but not judged before 2026-12-16.

The limits sit about 10× above the largest differences seen on correct models, and well below differences that matter in design. Before these limits existed, a study counted as passing when it *ran*, and a disagreement was visible only to someone reading the numbers.

The independent benchmarks use a stricter limit of **0.05 % of peak**. Section 6 explains how sensitive that is.

## 2. Catalogue mechanisms: Studio vs SOLIDWORKS

**Final run, 2026-12-11.** All 9 catalogue mechanisms were run through `--verify-all` with the final add-in (commit `1343b9c`), all four studies: motion, workspace, structural and tolerance (section 4). Every column of this table comes from that one build, under the current pose rule and acceptance rule. The open tree was run a second time on its own because SOLIDWORKS crashed during its structural study (an RPC server fault inside SOLIDWORKS; motion and workspace had already agreed). The rerun agreed on every study.

| Mechanism | CAD mass | Worst effort difference | End-effector position | Workspace (60 sampled points) | FEA sections, worst part | FEA force residual with inertia (without) | FEA moment residual with inertia (raw) | Verdict |
|---|---|---|---|---|---|---|---|---|
| Four-bar | 0.079 % | 0.0003 % | 0.00016 mm | 0.00016 mm | 0.4 % | 0.000 % (0.011 %) | 0.000 % (0.01 %) | AGREE |
| Slider-crank | 0.008 % | 0.0001 % | 0.000002 mm | 0.000002 mm | 0.8 % | 0.001 % (1.38 %) | 0.002 % (32.9 %) | AGREE |
| 2R planar arm | 0.039 % | 0.0012 % | 0.00017 mm | 0.000001 mm | 0.3 % | 0.000 % (0.151 %) | 0.000 % (0.117 %) | AGREE |
| 3R planar arm | 0.052 % | 0.0014 % | 0.00018 mm | 0.000001 mm | 0.3 % | 0.000 % (0.138 %) | 0.000 % (0.104 %) | AGREE |
| Custom open tree | 0.033 % | 0.0000 % | 0.00010 mm | 0.000001 mm | 1.9 % | 0.000 % (0.019 %) | 0.000 % (0.000 %) | AGREE |
| Custom R-P-R arm | 0.052 % | 0.0032 % | 0.00006 mm | 0.000001 mm | 0.2 % | 0.000 % (0.085 %) | 0.000 % (3.58 %) | AGREE |
| Custom four-bar (drawn) | 0.054 % | 0.0000 % | 0.00002 mm | 0.00002 mm | 1.8 % | 0.000 % (0.021 %) | 0.000 % (0.01 %) | AGREE |
| Custom two-loop | 0.056 % | 0.0000 % | 0.00002 mm | 0.00002 mm | 1.2 % | 0.000 % (0.010 %) | 0.000 % (0.021 %) | AGREE |
| RCM | 0.016 % | 0.0000 % | 0.00013 mm | 0.00013 mm | 1.4 % (BEG; all 5 moving bodies) | 0.000 % (0.007 %) | 0.000 % (0.015 %) | AGREE |

Every part's FEA load set also balanced, frame by frame (`structural_balance.csv`), to at most 0.012 %.

How to read the table (the notes below on the slider-crank, RCM and verdict rule describe the 2026-12-04 run and are kept for the record):

* **Verdicts were re-derived after a defect in the acceptance rule was fixed.** As run, the runner reported every mechanism as DISAGREE because the workspace rule compared the 60 points SOLIDWORKS is asked to check with all of Studio's points (100 to 3375). The 60-point sample is deliberate, so the rule was wrong, not the results (section 9). The verdicts above apply the corrected rule to the recorded numbers: every sampled point must be reached and lie within 0.05 mm.
* **Slider-crank: DISAGREE in the first run, AGREE after a correction to the check, not to the limit.**
  * **First run:** the FEA load set left 1.38 % of the joint loads unbalanced, above the 1 % limit, although the sections agreed (0.2 % and 0.8 %).
  * **The cause:** the residual check left out inertia, and the slider block is the one part with large linear acceleration.
  * **The correction:** the check now subtracts each part's m·a, with the centre-of-mass acceleration taken from SOLIDWORKS' own motion by a second difference. It also logs the old figure.
  * **Rerun:** with inertia the residual is 0.001 %; without it, still 1.38 %. This confirms the cause.
  * **The limit stayed at 1 %.**
* **RCM: completed in the rerun.** The first run was stopped by the operating system for low memory during the RCM's third FEA part. The rerun compared all 5 moving bodies:
  * ABC 0.2 %;
  * DE 0.1 %;
  * BEG 1.4 %;
  * CF 0.3 %;
  * FGHK 0.3 %.

  "9 parts" in the first write-up counted bar segments, not bodies.
* **Moment balance (reported, not judged).** Until 2026-12-11 the runner's moment residual was 32.9 % on the slider-crank and 3.6 % on the R-P-R arm. That figure (the "raw" column) used SOLIDWORKS' own slide reaction torque, which the FEA does not use, and left out inertia. The check now uses exactly the loads applied in the FEA, including the derived slide moments, with r × m·a and Izz·α: at most 0.002 % on every mechanism. That confirms the slide-moment derivation is consistent. It is still not an acceptance limit, because the force balance of each part already covers the loads the FEA applies.
* **Structural pose rule.** Every row uses the current rule: Studio's peak pose for a part, at least one frame from either end of the SOLIDWORKS results (section 5.2).
* **Effort differences.** "0.0000 %" means below 0.0005 % of peak. The absolute values are 1e-8 to 7e-5 N·m.

### 2.1 With joint bores (eye ends, 4 mm pins)

**Run 2026-12-11 to 2026-12-15, build `c762b8f`.** With the Studio setting *Joint bores (eye ends)* on, every revolute joint on a bar gets a semicircular eye end (radius B/2) and a pin bore of the pin diameter (4 mm here). Both are in Studio's mass model, all three dynamics solvers, both beam models and the exported section forces. The CAD build sketches the same eyes and bores, so the verified parts are the parts that will be manufactured. The 9 catalogue mechanisms were exported again with bores on and run through `--verify-all`, one mechanism per runner process (two batch runs had been stopped by the operating system for low memory).

| Mechanism | CAD mass | Worst effort difference | End-effector position | Workspace (60 sampled points) | FEA sections, worst part | FEA load balance | Tolerance variants | Verdict |
|---|---|---|---|---|---|---|---|---|
| Four-bar | 0.069 % | 0.0003 % | 0.00016 mm | 0.00016 mm | 0.5 % | 0.000 % | 16, ≤ 8e-7 mm | AGREE |
| Slider-crank | 0.007 % | 0.0001 % | 0.000002 mm | 0.000002 mm | 0.7 % | 0.001 % | 16, ≤ 3e-7 mm | AGREE |
| 2R planar arm | 0.038 % | 0.0012 % | 0.00017 mm | 0.000001 mm | 0.2 % | 0.000 % | 12, ≤ 8e-7 mm | AGREE |
| 3R planar arm | 0.050 % | 0.0014 % | 0.00018 mm | 0.000001 mm | 0.2 % | 0.000 % | 12, ≤ 1.2e-6 mm | AGREE |
| Custom open tree | 0.031 % | 0.0000 % | 0.00010 mm | 0.000001 mm | 2.5 % (L2, 0.035 MPa) | 0.000 % | 12, ≤ 2.3e-7 mm | AGREE |
| Custom R-P-R arm | 0.050 % | 0.0032 % | 0.00006 mm | 0.000001 mm | 0.3 % | 0.000 % | 12, ≤ 1.6e-6 mm | AGREE |
| Custom four-bar (drawn) | 0.049 % | 0.0000 % | 0.00002 mm | 0.00002 mm | 2.2 % (E3, 0.012 MPa) | 0.000 % | 16, ≤ 8.8e-7 mm | AGREE |
| Custom two-loop | 0.051 % | 0.0000 % | 0.00002 mm | 0.00002 mm | 1.5 % | 0.000 % | 16, ≤ 9.6e-7 mm | AGREE |
| RCM | 0.015 % | 0.0000 % | 0.00013 mm | 0.00013 mm | 1.5 % (BEG) | 0.000 % | 16, ≤ 4e-5 mm | AGREE |

* **CAD mass** is the worst of the mechanism's parts against Studio's eye-and-bore mass model (`--inertia`). Centre of mass agrees within 0.02 mm and Izz within 0.15 %. As before, the remaining difference is the drive-marker boss.
* **The bores change the results slightly, and Studio follows.** Energy changes by up to 1.6 % (slider-crank 1.781 → 1.809 J) and peak stresses by up to 1.9 % on the stressed parts (slider-crank crank 0.271 → 0.276 MPa; 3.5 % on the two-loop's E3 at 0.019 MPa). The Studio–SOLIDWORKS differences stay the same size as without bores.
* **The two largest FEA section differences** (2.5 %, 2.2 %) are on links stressed to 0.01–0.04 MPa, where the FEA's mesh noise is a larger share of the stress. Both are within the 5 % limit.
* **Independent benchmarks.** `analytic_benchmarks.py` models eyes and bores itself (`axial_model`) and agrees with Studio's bore exports within 0.05 % of peak on every quantity. Two Studio defects were found this way and fixed before the SOLIDWORKS run (section 9).
* **Bores off.** With the setting off, Studio's exports and results are identical to the run in the table above section 2.1.

**Rerun 2026-12-16 to 2026-12-17, add-in build `01602e5`.** The run was repeated after two changes:
* **Studio:** the exact serial-arm section loads (section 9).
* **Add-in:** the stricter verdict from the formulation review. A part with no compared section fails, and the moment residual and the force balance of every part at every result frame are judged at 1 %. `--inertia` now has pass limits (mass 0.5 %, centre of mass 0.1 mm, Izz 1 %).

The 9 catalogue mechanisms were exported fresh from the current Studio with 4 mm joint bores and run through `--verify-all`, one mechanism per runner process. All 9 **AGREE**, and every part passes `--inertia`:

| Mechanism | Worst effort | End effector | FEA sections, worst part | Force / moment residual | Worst every-frame force balance | Tolerance variants |
|---|---|---|---|---|---|---|
| Four-bar | 0.0003 % | 0.00016 mm | 0.47 % | 8e-6 % / 5e-5 % | 2.5e-4 % | 16, ≤ 8e-7 mm |
| 2R planar arm | 0.0012 % | 0.00017 mm | 0.21 % | 6e-5 % / 2.3e-4 % | 1.1e-3 % | 12, ≤ 7.7e-7 mm |
| 3R planar arm | 0.0014 % | 0.00018 mm | 0.19 % | 8e-5 % / 1.9e-4 % | 1.8e-3 % | 12, ≤ 1.2e-6 mm |
| Slider-crank | 0.0001 % | 0.000002 mm | 0.74 % | 6.3e-4 % / 2.0e-3 % | 1.3e-2 % | 16, ≤ 3.1e-7 mm |
| Custom open tree | 0.0000 % | 0.00010 mm | 2.45 % | 7e-6 % / 1.7e-4 % | 8.3e-4 % | 12, ≤ 1.1e-7 mm |
| Custom R-P-R arm | 0.0032 % | 0.00006 mm | 0.28 % | 1.5e-5 % / 5.4e-5 % | 3.7e-4 % | 12, ≤ 1.6e-6 mm |
| Custom four-bar (drawn) | 0.0000 % | 0.00002 mm | 2.23 % | 5e-6 % / 1.0e-5 % | 6.0e-4 % | 16, ≤ 8.8e-7 mm |
| Custom two-loop | 0.0000 % | 0.00002 mm | 2.76 % | 1.5e-6 % / 5.0e-6 % | 4.3e-5 % | 16, ≤ 9.6e-7 mm |
| RCM | 0.0000 % | 0.00013 mm | 1.50 % | 1.1e-6 % / 1.9e-4 % | 1.3e-4 % | 16, ≤ 4.0e-5 mm |

The checks judged for the first time are all far inside their 1 % limits. The worst every-frame force balance is 0.013 % (slider-crank, at the first and last frames), and the worst moment residual is 0.002 %. On the catalogue, the serial-arm section fix changed Studio's exported sections by at most 0.009 % (section 3.2), so the FEA section differences are the same as in the run above. The run was stopped twice by low memory (another 2 GB was held by background programs) and resumed per mechanism. No result was affected.

## 3. Independent solvers (no shared code)

Studio and SOLIDWORKS both start from Studio's exported geometry. An error in that geometry, or in Studio's mass model, would appear in both and still "agree". These checks avoid that.

### 3.1 Rigid-body properties of the CAD parts

`MechanismStudio.TestRunner --inertia` compares every built part with Studio's rigid-body model: each bar has mass m and Izz = m(L² + B²)/12 about its midpoint, combined by the parallel-axis theorem. All 30 moving parts of the 9 catalogue mechanisms agree:

* mass within 0.08 %;
* centre of mass within 0.02 mm;
* Izz within 0.22 %.

The differences come from the 2 mm drive-marker boss on driven links, which Studio does not model. This check catches mass and inertia errors directly. Section 6 shows why the motion comparisons alone cannot always do so.

### 3.2 Kinematics and dynamics

`tools/Benchmarks/analytic_benchmarks.py` rebuilds every mechanism from the exchange file only:

* **Kinematics**, by one of two routes:
  * *closed form* where one exists: serial arms by summing link vectors, four-bars by circle intersection, the slider-crank by its triangle relation;
  * otherwise a *general planar constraint solver*: Newton–Raphson in absolute body coordinates, assembled from the file's revolute, prismatic, locked-joint and drive constraints, and knowing nothing of how Studio models the mechanism. It covers every topology Studio can export, including multi-loop graphs and sketched trees.
* **Inverse dynamics**, by two independent formulations:
  * virtual work over the closed-form or solver Jacobians;
  * Newton–Euler equations of every body, solved for all joint reactions at once (the drive efforts are the Lagrange multipliers of the drive constraints).

  The two agree with each other to 1e-9 of peak, with equilibrium residuals below 2e-12.
* **Internal forces of serial arms:** from a free body of everything beyond each section.
* **RCM:** a check that the tool-shaft line passes through one fixed point at every pose.

Velocities and accelerations come from central differences of the positions. Differences are measured at every Studio sample. Results (worst over all samples and quantities):

| Set | Designs | Kinematics | Efforts (virtual work and Newton–Euler) | Section N, M, V (serial arms) |
|---|---|---|---|---|
| Catalogue | 9 | ≤ 0.0001 % of peak | ≤ 0.000003 % of peak | to rounding (N was ≤ 0.009 % before the 2026-12-16 fix) |
| Development random and edge set (seed 1) | 36 | ≤ 0.0013 % | ≤ 0.0013 % | to rounding |
| Held-out set (seed 7), run once | 33 | ≤ 0.0013 % | ≤ 0.0001 % | to rounding |
| Development set with 4 mm joint bores (seed 1, added 2026-12-16) | 36 | within 0.05 % | within 0.05 % | to rounding |

Rerun 2026-12-16 on the current build (all four sets re-exported, sections always kineto-static): every set within 0.05 % of peak and the section forces to rounding, after the serial-arm section fix in section 9. The first rerun had found section N up to 2.9 % off on accelerating 2R/3R designs.

Notes:

* **Axial force:** the 0.009 % difference in N that this table used to show came from Studio's uniform approximation of a bar's own inertia load along serial-arm links; the exact form (section 9) removes it.
* **Largest kinematic difference:** 0.0013 % occurs on the non-Grashof four-bar, at the edge of its assembly range.
* **RCM:** the shaft line passes within **6e-9 mm** of a fixed point at (−483.45, 0) mm over the whole motion.
* **Custom mechanisms:** the two-loop, open-tree, R-P-R and drawn four-bar mechanisms, and all 9 randomised sketched mechanisms in the held-out set, are now checked independently. Before this work they were checked against SOLIDWORKS only.

### 3.3 Monte Carlo tolerance statistics

`tools/Benchmarks/mc_check.py` draws 400 000 trials of Studio's stated tolerance model:

* every length, angle, encoder and backlash value uniform within ± its tolerance;
* each pin clearance uniform over a disk.

The tip error is linearised with the per-parameter sensitivities, each of which SOLIDWORKS confirms separately (section 4). From 20 000 resamples of N trials, it finds the range where Studio's N-trial mean and 95th percentile should fall (99 % interval).

| Mechanism | Studio mean (mm) | Expected range | Studio 95th percentile (mm) | Expected range | Trials for ±5 % (mean / 95th) |
|---|---|---|---|---|---|
| 2R arm | 0.190 | 0.187–0.204 | 0.375 | 0.372–0.420 | 460 / 886 |
| 3R arm | 0.164 | 0.156–0.169 | 0.313 | 0.293–0.326 | 393 / 701 |
| Custom open tree | 0.198 | 0.192–0.210 | 0.412 | 0.388–0.434 | 480 / 740 |
| Custom R-P-R | 0.316 | 0.310–0.339 | 0.644 | 0.618–0.684 | 460 / 589 |
| Four-bar | 0.166 | 0.162–0.180 | 0.383 | 0.355–0.404 | 603 / 1039 |
| Slider-crank | 0.066 | 0.063–0.071 | 0.152 | 0.147–0.162 | 766 / 603 |
| RCM | 2.429 | 2.331–2.599 | 5.409 | 5.276–6.058 | 691 / 1100 |
| Custom two-loop | 0.109 | 0.104–0.113 | 0.216 | 0.204–0.231 | 419 / 893 |
| Custom four-bar (drawn) | 0.082 | 0.078–0.084 | 0.136 | 0.131–0.142 | 259 / 341 |

Studio's results above use 1000 trials (the new default). With the old default of 100 trials the expected ranges were about 3× wider; Studio's 100-trial statistics also fell inside them.
* **Consistency:** all of Studio's statistics fall within the expected ranges.
* **Random and edge-case designs (2026-12-17):** Studio draws its trials from a seeded generator (mulberry32, default seed 42), so every design with the same parameter list gets the same random numbers. The samples of, say, all 2R arms are therefore not independent: one unlucky draw put several of them just below the expected 95th-percentile range together. `mc_check.py` now replays Studio's exact seeded draws on the linearised model whenever a statistic falls outside. It reproduces Studio's mean and 95th percentile to 3–4 digits, which shows that Studio samples the stated model correctly. These designs are reported as "PASS (seeded sample)". With other seeds the same designs fall inside the ranges. Results: catalogue 9/9 pass; held-out 33 pass + 1 seeded sample; dev 32 pass + 3 seeded sample + **1 fail**. The fail is `edge_fourbar_changepoint`, a four-bar placed deliberately at its change point, where the linearisation is not valid: Studio's nonlinear 95th percentile (5.20 mm) is 6.9 % above the linear replay of the same draws (4.87 mm), as expected where the sensitivity grows sharply near a singular position. A check that inflates Studio's reported statistics by 10 % is caught on every design (16/16).
* **Too few trials:** Studio's former default of **100 trials was too few** for a ±5 % estimate of the 95th percentile, which needs 340–1200. Studio now defaults to **1000 trials** and reports 95 % confidence intervals for the mean and the 95th percentile.

### 3.4 GA synthesis

`tools/Benchmarks/ga_check.py` runs the GA (population 30, 40 generations, 20 seeds per case). It does so with and without the new local refinement: a bounded Nelder–Mead polish of the GA's best design on the same objective, on by default.

| Case | Method | Best | Median | 90th percentile | Worst | Seeds below 0.1 mm |
|---|---|---|---|---|---|---|
| 2R arm, reachable point | GA only | 0.00002 mm | 0.053 mm | 0.54 mm | 0.70 mm | 12/20 |
| | GA + Nelder–Mead | 1e-12 mm | 5e-12 mm | 1e-11 mm | 1.5e-11 mm | 20/20 |
| 3R arm, reachable point | GA only | 0.0002 mm | 0.23 mm | 0.61 mm | 0.79 mm | 7/20 |
| | GA + Nelder–Mead | 1e-12 mm | 7e-11 mm | 3e-10 mm | 4e-10 mm | 20/20 |
| Four-bar, coupler point | GA only | 0.001 mm | 0.035 mm | 0.062 mm | 0.10 mm | 19/20 |
| | GA + Nelder–Mead | 6e-12 mm | 7e-11 mm | 4e-10 mm | 5e-10 mm | 20/20 |
| Four-bar, straight line y = 60 mm over 0–120° of crank | GA only | 8.10 mm | 8.59 mm | 9.45 mm | 11.6 mm | (no exact solution) |
| | GA + Nelder–Mead | 8.09 mm | 8.09 mm | 8.09 mm | 8.09 mm | (no exact solution) |

**Mixed objective (`tools/Benchmarks/ga_mixed_check.py`, 2026-12-16).** Position, velocity and orientation weighted 1/1/1 in "combined" mode, with the target taken from a reference design so an exact solution exists; 20 seeds, population 30 × 40 generations, with dimensionless terms on and off. Pass: position < 0.5 mm, velocity < 1 % of the target speed, orientation < 0.5°. The objective scales stayed locked at the starting design in every run.

The first run matched the target only at the analysis samples. The final position errors clustered at whole sample steps (2.37, 4.81 and 9.68 mm on the 2R arm): a design meeting the target state one sample early or late was an isolated local minimum. Studio now matches the point at a continuous input q* (DEFINITIONS.md §4.14):

| Case | Terms | Seeds passing, sample matching | Seeds passing, continuous q* | Position median (mm), continuous | Velocity median (% of target), continuous |
|---|---|---|---|---|---|
| 2R arm | dimensionless | 2/20 | **20/20** | 6e-10 | 8e-10 |
| 2R arm | native units | 7/20 | **20/20** | 6e-10 | 9e-10 |
| 3R arm | dimensionless | 10/20 | **20/20** | 1e-8 | 9e-9 |
| 3R arm | native units | 16/20 | 19/20 | 1e-8 | 2e-8 |
| Four-bar | dimensionless | 4/20 | 3/20 | 2.86 | 0.75 |
| Four-bar | native units | 1/20 | 2/20 | 1e-5 | 17.9 |

* **Four-bar:** 4 length variables against 5 target equations is a genuinely multimodal problem, and its failures are not sample offsets. With a larger budget (population 80 × 100 generations) dimensionless terms pass **17/20**; native units pass **0/20**, because in native units the velocity term is nearly ignored (median 9 % off). This is the case for keeping dimensionless terms as the default.
* **Studio's default budget (15 × 7, 10 seeds):** 2R and 3R pass 10/10 in both modes in under 1 s per run; the four-bar mixed problem needs the larger budget.
* **Cost:** the matching uses dp/dq = tip velocity / input rate, one kinematics call per Gauss–Newton step. Single-target GA runs: 2.66 s per run against 2.67 s before, all 20 pass, worst reachable-target error 2.7e-10 mm (was 3.8e-10).
* **Single-target cases (table above), rerun on this build:** unchanged or better (four-bar coupler point median 0, worst 3e-12 mm).

The straight-line target has no exact solution. GA alone ends anywhere between 8.1 and 11.6 mm mean deviation depending on the seed; with refinement, all 20 seeds reach the same 8.09 mm. This shows the result no longer depends on the seed. It does **not** show a global optimum, and Studio's GA report still says so. These are synthetic targets, not published benchmark problems.

### 3.5 Custom-drawn mechanisms through every analysis

On 2026-12-17 the four drawn catalogue mechanisms (open tree, RPR, closed four-bar, two-loop six-bar) and three copies of each with every moving sketch node shifted at random by up to ±8 mm (16 designs) were run headlessly through every Studio analysis: full analysis (kinematics, inverse dynamics, structural screening, sensitivity, Monte Carlo), independent workspace, Euler–Lagrange method check, trajectory uncertainty, wrench reconstruction (with entered efforts where it applies), CAD exchange export, project save and reload, and a short GA run followed by *Revert*.

* **15 designs:** every step completed. All 91 configurations assembled, the Euler–Lagrange residual was at most 9e-9 (SI), the RPR's wrench was reconstructed at 91/91 poses (residual 3e-16), and reloading the saved project reproduced every effort and end-effector position exactly. GA changed the design and *Revert* restored it exactly.
* **Exports:** the independent analytic benchmark (section 3.2) agrees with all 15 within 0.05 % of peak, and the SOLIDWORKS add-in's exchange-file check accepts all 15.
* **One perturbed two-loop design** reaches a toggle position at an input of about 26.7°. The transmission gain rises from about 60 mid-motion to 2434 at 26.8°, and no assembly exists below that. Studio marks the 10 configurations before 27.2° invalid. It then refuses trajectory uncertainty ("requires every nominal input pose to be valid") and the export at the start pose ("does not assemble at the export pose"), which is the correct behaviour.

## 4. Tolerance variants rebuilt in CAD

Each perturbed design is built as its own CAD model and driven by SOLIDWORKS Motion to the reference input. Its tip shift from the nominal SOLIDWORKS model is compared with Studio's tip shift for the same perturbation. Variants checked per mechanism:

* every link-length tolerance on its own;
* the first Monte Carlo trials, with Studio's random stream;
* encoder and backlash offsets (±), read from the nominal motion at the offset input.

Final run, 2026-12-11, with the same build as section 2. The results match the earlier run (commit `9002e7e`) to the digits shown. The four-bar and slider-crank now have 16 variants each, not 15.

| Mechanism | Variants | Tip shifts | SOLIDWORKS vs Studio |
|---|---|---|---|
| 2R planar arm | 12 | up to 0.20 mm | within 0.0000008 mm |
| Four-bar | 16 | up to 0.29 mm | within 0.0000008 mm |
| Slider-crank | 16 | up to 0.18 mm | within 0.0000003 mm (reference pose at a dead centre) |
| 3R planar arm | 12 | up to 0.22 mm | within 0.0000012 mm |
| Custom open tree | 12 | up to 0.19 mm | within 0.0000001 mm |
| Custom R-P-R arm | 12 | up to 0.23 mm | within 0.0000016 mm |
| Custom four-bar (drawn) | 16 | up to 0.10 mm | within 0.0000009 mm |
| Custom two-loop | 16 | up to 0.14 mm | within 0.000001 mm |
| RCM (ABDE/BCFG) | 16 | up to 0.30 mm | within 0.00004 mm |

All are within the 0.001 mm limit.

Not reproducible in CAD, so checked only through section 3.3:

* pin clearance, which exists only in Studio's solver;
* the RCM's independent length tolerances on DE, BE, FG and CF, which break the parallelogram constraints that the exported design carries.

## 5. Structural

The FEA compares membrane plus bending stress (from nodal stresses) with Studio's |N|/A + |M|·c/I. The sections compared are those at least 1.5 × the part's largest bar width away from every load point (joints, motor, force point, payload) and from segment ends, at the pose where Studio's stress for each part peaks.

### 5.1 Mesh convergence

| Element size | Crank sections | Coupler sections | Rocker sections | Peak pad stress (crank) |
|---|---|---|---|---|
| 2.5 mm | 0.5 % | 1.8 % | 0.4 % | 7.7 MPa |
| 1.25 mm (default) | 0.4 % | 0.4 % | 0.1 % | 12.9 MPa |
| 0.8 mm | 0.1 % | 0.4 % | 0.1 % | 17.2 MPa |

* **Section stresses:** these converge.
* **Pad stress:** the stress where joint loads enter keeps rising with refinement. This is the singular stress at a sharp load-introduction edge of the 1 mm pin stubs used to apply loads, not a converged design stress.

### 5.2 Heavily loaded designs

These held-out designs were built to put the bars near yield, because the catalogue mechanisms are lightly stressed:

* **heavy_2R:** a 2 kg payload on thin aluminium bars;
* **heavy_fourbar:** a 170 N load on the coupler of a thin aluminium four-bar;
* **sketch_twoloop_01:** a randomised drawn six-bar.

| Design | Part | Studio beam stress | FEA bar stress (away from joints) | Studio bar SF | FEA bar SF | Sections compared | Worst section difference |
|---|---|---|---|---|---|---|---|
| heavy_2R | L1 | 130.0 MPa | 127.9 MPa | 1.92 | 1.96 | 35 | 0.01 % |
| heavy_2R | L2 | 55.4 MPa | 53.0 MPa | 4.51 | 4.72 | 33 | 0.12 % |
| heavy_fourbar | Crank | 410.2 MPa | 357.0 MPa | 0.61 | 0.70 | 23 | 0.52 % |
| heavy_fourbar | Coupler | 13.2 MPa | 14.2 MPa | 19.0 | 17.6 | 33 | 0.01 % |
| heavy_fourbar | Rocker | 14.9 MPa | 16.2 MPa | 16.8 | 15.4 | 32 | 0.07 % |
| sketch_twoloop_01 | E1 | 3.84 MPa | 3.32 MPa | 65 | 75 | 21 | 0.4 % |
| sketch_twoloop_01 | E2 | 0.175 MPa | 0.180 MPa | 1426 | 1385 | 27 | 0.1 % |
| sketch_twoloop_01 | E3 | 0.256 MPa | 0.274 MPa | 975 | 912 | 21 | 0.8 % |
| sketch_twoloop_01 | E5 | 0.245 MPa | 0.254 MPa | 1021 | 986 | 27 | 0.1 % (was **247 %** before the fix below) |
| sketch_twoloop_01 | E6 | 0.191 MPa | 0.198 MPa | 1309 | 1265 | 21 | 0.1 % |

(heavy_2R and heavy_fourbar: rerun 2026-12-04, AGREE. sketch_twoloop_01: DISAGREE on 2026-12-04; rerun 2026-12-11 after the fix described below, AGREE. Every part's load set balances to 0.000 %. The force-equilibrium residual is 0.001 %, and the moment residual with the FEA loads and inertia is 0.002 %. Because the held-out set is meant to be run once, the 2026-12-04 result stays on record as a failure that the checks found.)

* **heavy_2R and heavy_fourbar:** the sections agree to 0.52 % or better, including a crank loaded past yield. Studio's beam SF there is 0.61. The FEA is linear elastic, so this compares the elastic stress field, not plastic behaviour. Studio's "Studio beam stress" is the peak including the joint ends. The FEA column excludes one bar width next to the pads, which is why it is lower.
* **sketch_twoloop_01, E5: a defect in the FEA loads, found by the new per-part check.**
  * **What the loads should be:** E5 is a two-force link with no payload, so its two joint loads should be nearly equal and opposite. Studio's beam model shows 0.25 MPa of almost pure tension.
  * **What the add-in applied:**
    * at the J7 end (E5–E6), (−6.53, −5.92) N, which matches E6's own J7 load exactly;
    * at the J6 end (E2–E5), (11.19, 2.59) N, where E5's balance needs about (6.5, 5.9) N.
  * **What that produced:** a 5.7 N net force (28 % of the applied loads). Inertia relief spread it along the bar as a distributed load, so the FEA shows compression and a parabolic mid-span bending moment where Studio has tension and almost no bending.
  * **Where it came from (found 2026-12-11): a defect in the add-in, not in SOLIDWORKS.**
    * **The defect:** this design has an external force (−4.53, 3.58) N at the end effector on E5, and no payload. With a payload, the force reaches the end-effector link through the payload mate's reaction. Without one, it acts on the link directly. The per-part FEA load assembly left it out.
    * **Why other checks missed it:** the global sign search and the new every-frame balance check include the force, so both balanced.
    * **The evidence:**
      * SOLIDWORKS' raw reaction series were exported (`structural_reactions.csv`). On all 75 frames, −J6 + J7 on E5 differs from zero by the same 5.71–5.75 N, which is the magnitude of the external force.
      * With the force included, E5 balances to 0.03 % or better at every frame and pose time (`structural_balance.csv`).
    * **The fix:** the external force is now applied to the end-effector part's FEA when there is no payload part.
    * **The result:** E5 now agrees to 0.1 %.
  * **Hypotheses that were wrong (recorded so they are not repeated):**
    * That J6's three-body joint gives wrong SOLIDWORKS reactions. The J5 and J6 reactions are consistent.
    * That too few output frames in this 0.25 s motion gave bad start-up reactions. At 300 frames/s, 75 frames, the same 5.7 N gap appeared on every frame.
  * **Other designs affected:** none of the earlier FEA results. Among the designs that went through FEA, only sketch_twoloop_01 has an external force without a payload. The catalogue designs carry their force through a payload part. Twenty other random and held-out designs have a force without a payload, but they were checked for motion only.
  * **What changed in the checks:** every FEA part's applied load set is now checked for its own balance, |ΣF + m(g − a)| / Σ|F|. A part above 1 % is reported as DISAGREE ("FEA load set unbalanced"). Before, inertia relief absorbed such an imbalance silently. This check is what exposed the defect.
* **Earlier result:** in the first run, the two closed-loop designs were not compared at all, yet the runner reported them as AGREE. Two defects combined (section 9):
  * **The export.** It used Studio's display setting (quasi-static) for the beam sections, but the FEA loads always come from SOLIDWORKS Motion and include inertia. In quasi-static mode it also kept the dynamic motor torque. Studio's own reaction solver therefore rejected every closed-loop pose, and the file carried no sections. The catalogue files were exported in kineto-static mode, so they were not affected.
  * **The acceptance rule.** It accepted a structural study in which no part was compared.

  Both are fixed. The export now always writes kineto-static sections, and the three files were exported again (`Benchmarks\heldout_sw_struct_v2`: 73/73, 91/91 and 31/31 poses with sections). A structural study with no compared part now fails. The table above is the rerun of those files.

### 5.3 Joints

* **What the comparison excludes:** it deliberately excludes 1.5 × the part's largest bar width next to each load point, which is where beam theory fails and where real parts usually fail.
* **What Studio reported before:** a single safety factor from the beam model, which could be read as the part's safety factor.
* **What Studio reports now:**
  * a **bar SF** (beam model, joints excluded);
  * the **peak pin force** on each link;
  * a **pin-hole SF**, the minimum over two checks at that force, each against yield:
    * bearing stress F/(d·t);
    * net-section stress Kt·F/((B − d)·t).

The pin diameter d (default 40 % of the bar width) and Kt (default 3, the open-hole value) can be set by the user. The overall figure shown is the minimum of the two SFs.

Limits of the joint check:

* **Not verified by FEA.** With joint bores on, the CAD parts carry the real bores (section 2.1), but the FEA still applies each joint load on a pad around the bore, not through a pin-and-hole contact model. So the pin-hole SF itself is not compared with FEA.
* **Kt for pin-loaded holes** can exceed 3, especially with clearance. Take Kt from Peterson's charts for the actual d/W and fit.
* **Driven joints:** torque transfer (keys, clamps, set screws) is not checked.

## 6. Do the checks catch errors? Mutation tests

### 6.1 Independent benchmarks

`tools/Benchmarks/mutation_tests.py` injects errors and reruns the benchmark. Each error is applied either to the benchmark's model, which is equivalent to Studio having that bug, or to Studio's results. "Detected" means the difference then exceeds the 0.05 % limit, or alternatively the noise limit: 10× the same design's unmutated difference. The smallest detectable size assumes a linear response.

| Mutation | Size | Catalogue: detected at 0.05 % / at noise limit | Development set: at 0.05 % / at noise limit | Smallest detectable at noise limit (median) |
|---|---|---|---|---|
| All lengths long | 1 % | 9/9 / 9/9 | 36/36 / 36/36 | 0.00004 % |
| One joint out of place | 0.1 mm | 5/9 / 9/9 | 34/36 / 36/36 | 0.00003 mm |
| Studio's efforts high | 0.2 % | 9/9 / 9/9 | 36/36 / 36/36 | 0.00004 % |
| Studio's efforts one sample late | all or nothing | 9/9 / 9/9 | 36/36 / 36/36 | |
| Gravity reversed | all or nothing | 9/9 / 9/9 | 28/28 / 28/28 | |
| Smaller gravity component dropped | all or nothing | n/a | 9/9 / 9/9 | |
| Payload ignored | all or nothing | 9/9 / 9/9 | 26/26 / 26/26 | |
| External force ignored | all or nothing | 9/9 / 9/9 | 36/36 / 36/36 | |
| First moving link heavier | 1 % | 2/9 / 9/9 | 5/36 / 31/36 | 0.003 % |
| Bar centroidal inertia low | 1 % | 0/9 / 1/9 | 1/36 / 27/36 | 0.18 % |

Three lessons:

* **The 0.05 % limit is loose.** It is about 1000× wider than the actual agreement (about 1e-7 % of peak), so the comparison could be made far stricter. The noise limit detects every geometry, load and timing error down to about 1e-4 of the injected size.
* **Some properties are physically invisible to a motion comparison.** A link turning at constant speed about a fixed pivot has no angular acceleration, so its rotational inertia does not affect any effort. In zero gravity, a link's mass may not either. The catalogue mechanisms run at constant drive speed, so they cannot reveal inertia errors at all; the development set, with accelerating drives, mostly can. Those properties are checked directly instead (section 3.1).
* **The checks are only as sensitive as the designs are varied.** This is why the development and held-out sets include accelerating drives, tilted gravity, payloads and forces.

### 6.2 End to end through SOLIDWORKS

`tools/Benchmarks/sw_mutants.py` writes deliberately wrong copies of the four-bar's exchange file. Each keeps Studio's results but changes the model SOLIDWORKS builds, as a bug in the export, the mass model or the CAD transfer would. `--verify-all` then ran each one:

| Copy | Injected error | Verdict | Largest exceedances |
|---|---|---|---|
| control | none | AGREE | effort 0.0003 %, end effector 0.00016 mm |
| gravity | gravity reversed | DISAGREE | effort and power 20.7 %, energy 16 % |
| joint | one joint built 0.5 mm out of place | DISAGREE | end effector 0.50 mm, effort 1.1 %, acceleration 1.3 % |
| load | payload mass doubled | DISAGREE | effort and power 6.7 % |
| speed | drive speed 1 % high | DISAGREE | drive angle 0.063 rad, end effector 4.5 mm, effort 8.9 % |
| mass | Studio's mass model 5 % high on the coupler | **build FAIL** (CAD mass 4.8 % off); motion AGREE | |

Every injected error made the run fail. The mass error shows why the CAD mass check matters. On this constant-speed four-bar, a 5 % heavier coupler changes the drive torque by less than the 0.5 % limit, so the motion comparison alone would have passed it.

Since 2026-12-16 the add-in also checks the exchange file's geometry when it loads it (`Exchange.Validate`, TECHNICAL.md). The *joint* copy moves the joint and the bar end points but keeps the stored bar lengths, so it is now refused at load ("length 100 mm but its end points are 100.5 mm apart") before any CAD is built. The other copies are consistent files that describe a different mechanism, and they still reach SOLIDWORKS and fail there as above. The load check was tested on 175 valid exports (all loaded) and 15 damaged copies with one defect each (all refused, each with its own message): segment length vs end points, zero width, negative mass, unknown material, bore wider than the bar, repeated body id, no ground, joint to a missing body or to itself, unknown joint type, drive on a missing joint, unknown drive kind, end effector on a missing body, zero density, negative payload.

## 7. Held-out designs

The held-out set uses a seed (7) that was never used while the tools were developed or tuned, and was run **once** with the final build, with no changes allowed afterwards. It has 36 designs; 33 were exported:

* 5 random designs each of 2R, 3R, four-bar and slider-crank;
* the 5 edge cases;
* **9 randomised sketched mechanisms:**
  * three six-bar two-loop graphs with every joint moved by up to 12 mm;
  * three drawn four-bars;
  * three drawn branching open trees with held joints;
* 2 heavily loaded designs.

Studio refused 2 edge cases with a clear message: a decelerating drive that stops before reaching the requested end angle. The non-Grashof four-bar exported with its incomplete-range warning and no SOLIDWORKS studies, as intended.

* **Independent solvers:** all 33 pass (section 3.2).
* **SOLIDWORKS:** a subset was chosen by a fixed rule before any results were seen: all sketched designs, both heavy designs, and the first random design of each type.

SOLIDWORKS Motion results (build, motion; 2026-12-04, final build, run once):

| Design | CAD mass | Worst effort | End-effector position | Worst rate (speed or acceleration) | Verdict |
|---|---|---|---|---|---|
| heavy_2R | 0.026 % | 0.0000 % | 0.0010 mm | 0.0000 % | AGREE |
| heavy_fourbar | 0.164 % | 0.0000 % | 0.00016 mm | 0.0000 % | AGREE |
| rand_2R_01 | 0.016 % | 0.0000 % | 0.00024 mm | 0.0000 % | AGREE |
| rand_3R_01 | 0.011 % | 0.001 % | 0.00031 mm | 0.002 % (power) | AGREE |
| rand_fourbar_01 | 0.018 % | 0.001 % | 0.00005 mm | 0.002 % | AGREE |
| rand_slider_01 | 0.028 % | 0.001 % | 0.00009 mm | 0.001 % | AGREE |
| sketch_fourbar_01 | 0.147 % | 0.004 % | 0.000002 mm | 0.003 % | AGREE |
| sketch_fourbar_02 | 0.131 % | 0.007 % | 0.000003 mm | 0.007 % | AGREE |
| sketch_fourbar_03 | 0.124 % | 0.044 % | 0.000004 mm | 0.043 % | AGREE |
| sketch_tree_01 | 0.042 % | 0.001 % | 0.00005 mm | 0.001 % | AGREE |
| sketch_tree_02 | 0.025 % | 0.0000 % | 0.00004 mm | 0.0000 % | AGREE |
| sketch_tree_03 | 0.042 % | 0.001 % | 0.00008 mm | 0.001 % | AGREE |
| sketch_twoloop_01 | 0.051 % | **0.614 %** | 0.0105 mm | **2.15 % speed, 1.57 % acceleration** | **DISAGREE** |
| sketch_twoloop_02 | 0.077 % | 0.012 % | 0.00002 mm | 0.010 % | AGREE |
| sketch_twoloop_03 | 0.050 % | 0.004 % | 0.00019 mm | 0.052 % | AGREE |

**14 of 15 agree.** All 15 build with every mate solved and CAD mass within 0.17 %.

**The failure (sketch_twoloop_01) is real by the pre-set rule and is not explained yet.**

* **The design:** its whole motion lasts 0.25 s (a fast drive over a 30–90° range), so SOLIDWORKS returns only 26 frames at 100 frames/s.
* **Where the difference is:** the largest speed difference (4.2 of 196 mm/s) occurs at t = 0, exactly on a frame, so interpolation between frames does not explain it. The end-effector speed drops from 60 to 9 mm/s within 8 ms, so a start-up transient in SOLIDWORKS' motor or integrator is the leading hypothesis.
* **What the difference is not:** positions agree to 0.01 mm, and the effort exceeds the 0.5 % limit only slightly.

The acceptance limits were not changed after this result.

**Diagnostic, run afterwards (it does not change the verdict of record).** The same design was rerun at 300 frames/s with a 0.25 ms maximum step. SOLIDWORKS returned 75 frames, and the motion agreed:

* effort 0.011 %;
* end-effector speed 0.11 %;
* acceleration 0.15 %;
* position 0.00017 mm.

The add-in computes end-effector speed and acceleration from five-point derivatives of the frame positions. With 26 frames in 0.25 s, the one-sided derivatives at the start are too coarse for a speed that falls from 60 to 9 mm/s in 8 ms. This is why the difference sat at t = 0 even though t = 0 is a frame. The cause was the read-out resolution, not either solver. The add-in now raises the frame rate of the main motion study for motions shorter than 2 s, aiming at 200 frames but capped at 300 frames/s, so a motion shorter than about 0.67 s gets fewer (this 0.25 s motion gets 76) (section 8).

## 8. SOLIDWORKS solver settings

The test design was the fastest development-set four-bar (ω = 2.6 rad/s, end-effector acceleration 8.6 m/s²), compared with linear read-out of SOLIDWORKS frame results:

| Frames per second | Torque difference |
|---|---|
| 50 | 3.5 % |
| 100 | 2.2 % |
| 200 | 0.39 % |
| 300 | 0.29 % |
| 400 or 500 | 15 % (identical results) |

A 100× tighter integrator error tolerance changed nothing. The cause was the integrator's maximum step, which SOLIDWORKS sets to one frame by default. The add-in now uses:

* 100 frames/s with a 1 ms maximum step;
* cubic interpolation of frame results;
* five-point derivatives.

Together these give 0.06 % torque, 0.002 mm position, 0.11 % speed and 0.19 % acceleration differences on that design.

**The ≥ 400 frames/s anomaly, explained.** The fast development four-bar (2.45 s of motion) was run again with SOLIDWORKS' default integrator step, and the result frames were logged:

| Frames per second requested | Frames returned | Frame step | Torque difference | End-effector position |
|---|---|---|---|---|
| 300 | 736 | 3.3 ms | 0.28 % | 0.0004 mm |
| 400 | **63** | **39.5 ms** | 11.2 % | 0.42 mm |

At 400 frames/s, SOLIDWORKS did not return 980 frames. It returned 63, about 25 frames/s, with no error or warning. The solved motion is not wrong: the drive angle agrees to 1e-6 rad in both runs. The read-out is simply 15× coarser than requested, and comparing Studio's 91 samples with 63 coarse frames produces the error. This matches the earlier observation that 400 and 500 frames/s gave *identical* results.

The add-in now records the frames requested and returned (`framesRequested`, `framesReturned` in `motion_report.json`). If SOLIDWORKS returns fewer than 90 % of them, the run is flagged DISAGREE ("SOLIDWORKS returned N of M requested result frames"), so the problem can no longer pass as a solver difference. Keep the frame rate at 300 frames/s or below.

**Short motions.** The add-in raises the frame rate so that every motion gets at least 200 result frames, up to 300 frames/s, and notes this in the report. On the 0.25 s held-out six-bar (section 7), the default settings now give 75 frames and agreement within 0.15 % (speed 0.11 %, acceleration 0.15 %, effort 0.011 %). Before, it had 26 frames and 2.2 % speed error. Motions of 2 s or more are unaffected.

## 9. Defects found by this work

| Found by | Defect | Effect | Status |
|---|---|---|---|
| Random designs in SOLIDWORKS | Accelerating drives: SOLIDWORKS reads motor expressions in deg/s | motor moved 1/57 of the command | fixed; 0.0007–0.002 % |
| Random designs in SOLIDWORKS | External force not applied when the payload is 0 kg | torque 98 % off | fixed; 0.0013 % |
| Random designs in SOLIDWORKS | Tilted gravity: only the larger component applied | torque 10 % off | fixed; 0.0001 % |
| Solver-setting study | Integrator step of one frame and linear read-out | up to 2.2 % torque, 0.1 mm position | fixed; ≤ 0.06 %, ≤ 0.005 mm |
| SOLIDWORKS energy comparison | Studio's energy integral used only its analysis samples | energy 5.8 % high on a fast arm | fixed; ≤ 0.22 % |
| Non-Grashof edge case | Export of a range that cannot be assembled carried no warning | SOLIDWORKS would follow a different motion | fixed; warning and studies refused |
| UI test | Results export restored the wrong download handler | later downloads could break | fixed |
| Critical review | SOLIDWORKS comparisons had no pass/fail limits | disagreements not flagged | fixed; acceptance limits (section 1) |
| Critical review | `--verify-all` did not fail on CAD mass mismatch | a mass-model error could pass | fixed |
| Critical review | Studio's safety factor excluded joints without saying so | possibly unsafe reading | fixed; bar SF and pin-hole SF (section 5.3) |
| Monte Carlo check | 100 trials by default | 95th percentile uncertain by up to ±20 % | default now 1000, with confidence intervals |
| GA check | Final precision depended on the seed (up to 0.79 mm) | unreliable synthesis | Nelder–Mead refinement; ≤ 5e-10 mm |
| Test tooling | Runner restarting SOLIDWORKS could attach to the closing process | later mechanisms not run in a fresh session | fixed |
| Final rerun | Workspace rule compared the deliberate 60-point sample with all of Studio's points | every mechanism falsely reported DISAGREE | fixed; rule now requires every sampled point reached and within 0.05 mm |
| Final rerun | Workspace max difference ignored unreachable (NaN) points | an unreachable point could pass silently | fixed; such points count as not reached |
| Held-out structural | Closed-loop export in quasi-static mode carried no beam sections (dynamic torque kept with static loads) | closed-loop FEA not compared | fixed; export always kineto-static, like the FEA loads |
| Held-out structural | A structural study with no part compared counted as agreement | vacuous AGREE | fixed; now DISAGREE |
| Frame-rate investigation | SOLIDWORKS returns far fewer frames than requested above ~300 frames/s, silently | 11–15 % apparent torque error | detected; run fails if < 90 % of frames are returned |
| Final rerun | FEA equilibrium residual ignored part inertia | slider-crank reported 1.38 % (limit 1 %) | fixed; m·a included, 0.001 % |
| Held-out structural | FEA load set of one part could be unbalanced; inertia relief absorbed it silently | E5 of a drawn six-bar: 247 % section error with no warning of the cause | detected; per-part load balance now judged (limit 1 %) |
| Investigation of that defect (2026-12-11) | External force left out of the end-effector part's FEA loads when there is no payload part (the motion study was fixed earlier, row 2; the FEA load assembly was not) | the 247 % above | fixed; E5 0.1 %, all parts balanced |
| Same investigation | Moment-equilibrium diagnostic left out inertia and used SOLIDWORKS' raw slide torque, which the FEA does not use | 32.9 % reported on the slider-crank | fixed; now uses the FEA's loads, r × m·a and Izz·α; raw figure kept for comparison |
| Final catalogue rerun (2026-12-11) | Slide-moment derivation assumed the slide mate lists the slider second; the current slider-crank export lists it first (slider, ground) | structural study of the slider-crank stopped ("key not present") | fixed; the slider is whichever side moves. Rerun: AGREE, sections within 0.8 % |
| Manufacturing release test | Build report left part file paths empty; manifest wrote NaN for the frame's mass | release could not find parts; invalid JSON | fixed |
| Held-out structural | Critical pose at the motion's first frame, where SOLIDWORKS reactions are least reliable | loads taken from the start-up frame | fixed; poses at least one frame from either end |
| Held-out motion | 26 frames for a 0.25 s motion; coarse derivatives at the start | speed 2.2 %, acceleration 1.6 % off | fixed; frame rate raised towards 200 frames per motion, capped at 300 frames/s (76 frames here) |
| Test tooling | Runner crashed when killing a SOLIDWORKS that was already exiting ("Access is denied") | rest of the batch skipped | fixed |
| Manufacturing release test | Release cut bores at joint centres, which lie on the bar's end face; without eye ends each bore was a half-circle notch, and the parts no longer matched the verified mass | crank −2.5 % mass vs the verified part | fixed in `c762b8f`; eyes and bores in the verified model, release cuts none (section 2.1) |
| Independent benchmark with bores | Lumped masses (eyes, bores) loaded with the body's centre-of-mass acceleration in the structural model | 2R section forces outside the 0.05 % benchmark limit | fixed; acceleration taken at each lump |
| Independent benchmark with bores | A bore exactly at a section counted as outboard of that section | 3R section force N off by 0.08 % | fixed; counted inboard |
| Add-in formulation review (2026-12-16) | A part with no compared section passed; moment residual and every-frame force balance reported but not judged; moment-sign search used the end frames; `design.hash` written for a build with failed mates; `--inertia` without limits; exchange geometry not checked | a weak or inconsistent comparison could pass | fixed (sections 1 and 6, TECHNICAL.md) |
| Mixed-objective GA test (2026-12-16) | Point target, velocity and orientation matched only at the analysis samples | GA stuck at whole-sample-step errors (2R mixed objective 2/20 seeds) | fixed; continuous matched input q* (DEFINITIONS §4.14); 2R and 3R 20/20 |
| Regression rerun (2026-12-16) | Serial-arm section profiles spread the bar's own load uniformly with the bar-centre acceleration and the whole body's Izz. Exact at the root (Studio's peak), not along the link. Hidden until `c762b8f` made the export always kineto-static | random 2R/3R designs with accelerating drives: section N up to 2.9 % and V up to 0.4 % of peak off the independent model (limit 0.05 %) | fixed; exact outboard integral of the linearly varying acceleration, lumps with their own inertia; all sets within 0.05 % |
| Same rerun | Studio's displayed root moment with joint bores counted the eye and bore inertia twice (whole-body Izz plus the lump point loads) | peak stress up to 0.04 % off | fixed; same exact formula as the export (0 % on 16 serial designs with and without bores) |
| Same rerun | Test tooling: after the benchmark's bar inertia moved inline (`c762b8f`), the "bar centroidal inertia low" mutation no longer changed anything | mutation silently undetectable (0/36) | fixed; detection restored to the recorded 27/36 |

## 10. Guided workflow (automated)

`tools/Benchmarks/studio_ui_test.py` clicks through the standalone guided workflow in headless Edge. **29 of 29 checks pass.** They cover:

* every way of defining a mechanism, including an empty sketch, which stays on step 1 with an explanation;
* Next and Back through all six steps;
* single studies, Run selected and Run all;
* "out of date" marks after an edit;
* CAD-only and Run all + SOLIDWORKS downloads, including `requestedStudies`;
* results export;
* the classic/guided toggle;
* the refusal of SOLIDWORKS studies for a range that cannot be assembled.

These are functional tests. They do not show that the workflow is easy to use.

### 10.1 Manufacturing release (SOLIDWORKS)

The verification-gated release (`docs/TECHNICAL.md`, *Manufacturing release*) was tested on the slider-crank on 2026-12-11. A fresh motion and structural verification agreed first.

| Case | Expected | Result |
|---|---|---|
| Report from before design fingerprints | blocked | blocked ("predates design fingerprints") |
| Minimum safety factor 1000 (the crank has 772) | blocked | blocked (crank below the minimum) |
| Tolerance required but not run | blocked | blocked |
| Passing report, defaults | released | 4 STEP files (frame, crank, rod, slider); payload stand-in not exported; drive marker suppressed in the export only, CAD file unchanged; SHA-256 of every file in the manifest |
| Joint bores | a bore at every revolute joint on a bar or pad | crank 2 bores (−2.5 % mass), rod 2 (−1.0 %), frame 1; slider block none (reported) |

The bores show that the manufactured parts differ from the verified ones. The crank loses 2.5 % of its mass, which is more than the 0.5 % mass limit. The release reports this for each part, but the dynamics were verified for solid joints.

**Since build `c762b8f` this gap is closed.** The release no longer cuts its own bores: with *Joint bores* on, the eyes and bores are already in Studio's model and in the verified CAD parts (section 2.1). The release test was repeated on the slider-crank built with bores: the verification gate passed and 4 STEP files were released (frame 1 bore, crank 2, rod 2, slider 1, all Ø4 mm). The released crank weighs 0.06181 kg, the verified CAD mass (Studio 0.06180 kg, 0.007 % apart; the difference is the drive-marker boss, which the export suppresses). The manifest notes that bores are to be machined to the pin or bearing fit.

## 11. Threats to validity

* **No physical validation.** All results compare ideal models. Friction, joint clearance under load, link flexibility, motor and controller dynamics, and manufacturing variation are absent.
* **Shared assumptions.** The independent scripts were written by the same project, after reading Studio's code. Conventions such as midpoint inertia, joint-torque sign and kineto-static load definitions could be misunderstood the same way in both. Mitigations:
  * a second dynamics formulation (Newton–Euler);
  * the general solver built only from the exchange file;
  * SOLIDWORKS as a third, external implementation.

  A check by someone outside the project, or against published worked examples, would reduce this further.
* **The reference software has its own error.** SOLIDWORKS' numerical error is estimated only through the solver-setting and mesh studies on one design each. The ≥ 400 frames/s behaviour is described in section 8.
* **Design coverage.** The sets cover the mechanism types Studio exports (serial and branching open chains, single- and two-loop closed chains, prismatic joints, the RCM). They do not cover:
  * mechanisms with more than two loops;
  * gear or cam pairs;
  * spatial mechanisms.
* **Structural coverage.**
  * Only the pose of peak Studio stress is compared for each part.
  * The joint check is analytical and not confirmed by contact FEA.
  * Two heavily loaded designs have been compared: an open arm and a four-bar. The others are lightly stressed.
  * Joint bores are verified only with *Joint bores* on (section 2.1); with it off, the verified parts have solid joints and no eyes. Only 4 mm pins have been run through SOLIDWORKS.
* **Self-assessment.** The tests, acceptance limits and design sets were chosen by the developers. The held-out set and the mutation tests reduce, but do not remove, the risk of tests shaped by known results.

## 12. Open items

SOLIDWORKS follow-ups:

* ~~J6 reaction in sketch_twoloop_01~~: resolved 2026-12-11. It was an add-in defect: a missing external force (section 5.2).
* ~~Slide reaction moment~~: the moment check now uses the FEA's own loads and inertia (section 2).
* ~~Bores in the verified model~~: done in `c762b8f` (section 2.1). Still open: pin-in-hole contact in the FEA, to check the pin-hole SF (section 5.3).
* **DXF profiles** for laser cutting, alongside the STEP release.

Other open items:

* **Physical experiment.** For example, a 3D-printed or aluminium four-bar with motor current or torque sensing and optical tracking of the coupler point, compared with Studio's efforts and path.
* **Usability study** of the guided workflow with target users.
* **Pin-and-hole contact FEA** for one design, to calibrate the pin-hole check.
* **Published benchmark problems:** for example, textbook worked examples or IFToMM benchmarks for dynamics and path synthesis.
* **Archived data:** archive the result CSVs and this report with a persistent identifier, for example a DOI, for publication.
