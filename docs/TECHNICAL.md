# Technical reference

This page covers how Mechanism Studio designs are turned into SOLIDWORKS models, how each analysis is repeated in SOLIDWORKS, the exchange-file format, the command-line tools, and known SOLIDWORKS API behaviour. See the [README](../README.md) for an overview and quick start.

## From Studio design to SOLIDWORKS model

| Studio | SOLIDWORKS |
|---|---|
| Rigid body (link, or fixed-angle group such as RCM ABC / BEG / FGHK) | One part, modelled in assembly coordinates and inserted at the origin |
| Studio link | One solid body: an L × B × H prism between joint centres, so mass and inertia match Studio's model, including the overlap at shared joints |
| Ground | Fixed part (ground links, guide, and base pads at ground pivots) |
| Revolute joint | Coincident mate between the two parts' `Pin_Jn` reference axes |
| Prismatic joint | Coincident mate between `Slide_Jn` axes |
| Passive open-chain joint (held at its table value in Studio) | Extra `Lock_Jn` axis mate; delete it to free the joint |
| Planar motion | Each part's Front plane coincident with the assembly Front plane; bodies are stacked in Z layers for clarity |
| Material | Custom `MechanismStudio.sldmat` with Studio's densities and moduli, written to `%LOCALAPPDATA%\MechanismStudio\Materials` and added once to Tools › Options › File Locations › Material Databases. Each assignment is checked by part mass; if the custom material is rejected, the closest SOLIDWORKS library material is used and reported |
| Payload | Steel cylinder on the end-effector axis with the Studio payload mass |
| Driven joint | Rotary: a 2 mm × 0.5 mm drive-marker boss whose circular edge locates the motor. Linear: a 4 × 1 × 0.5 mm bar along the slide. Mass effect below 0.1 % |

Each build folder contains:
* the parts and the assembly;
* `build_report.json`, with SOLIDWORKS mass versus Studio mass for every part, the mate count, warnings, and the time for each build stage;
* `SolidWorks_Motion_Setup.txt`, with manual motion-study steps;
* the exchange file;
* `studio_reference.csv`.

Builds made by the command-line test runner (default mode) pass a reopen check; the task pane does not run it. All assemblies are opened together, and any mate in error, or a fixed component away from the origin, fails the build.

**Exchange file check.** Before anything is built, `Exchange.Validate` checks the file and refuses it with every problem listed: each segment's length must match its end points (within 0.001 mm), lengths, widths and thicknesses positive, masses finite and not negative, materials present with positive density and modulus, bores narrower than the bar, unique body and joint ids, a ground body, joints between two different existing bodies with a known type and (prismatic) a unit direction, drives on existing joints with a known kind and finite values, the end effector on an existing body, and finite gravity, external force, payload mass and duration.

## Studio analyses repeated in SOLIDWORKS

When the exchange file is written with results, `Studio/sw_verification.js` adds a `verification` block. It holds Studio's results for every analysis that has a SOLIDWORKS counterpart, computed with Studio's own solvers, so it covers presets and custom-drawn mechanisms alike. `src/VerificationSuite.cs` runs the SOLIDWORKS side.

| Studio analysis | SOLIDWORKS | Compared |
|---|---|---|
| Kinematics and inverse dynamics (any number of drives; rotary and linear; open chains with held joints; closed loops) | **Motion Analysis** study *Studio verification* (`src/MotionStudySetup.cs`): one motor per drive, relative to its parent body; constant speed, or an expression motor for accelerating drives. Gravity, the external force at the payload, 100 frames/s | every drive's coordinate, rate and effort; end-effector position, speed and acceleration; mechanical power and energy (`motion_comparison.csv`, `motion_report.json`) |
| Independent workspace | Open chains: a *Workspace check* study whose spline motors visit Studio's sampled joint values in turn. Closed loops: the input sweep of the motion study | end-effector position at every checked point (`workspace_comparison.csv`) |
| Structural screening (stress, safety factor). The exported sections are always kineto-static, whatever Studio's display mode, because the FEA loads come from Motion reactions | **Simulation** linear static FEA of every moving part at the pose where Studio's stress for that part peaks (`src/StructuralStudySetup.cs`). Loads are the Motion joint reactions and motor efforts plus gravity, with inertia relief | membrane and bending stress across every Studio section at least 1.5 × the part's largest width from every load point and segment end, fitted from nodal stresses; von Mises peak and factor of safety in the bar and at the pin pads (`Structural/structural_*.csv`) |
| Tolerance sensitivity and Monte Carlo | Each geometry variant (one tolerance at a time, then Monte Carlo trials of Studio's random stream, geometry components only, to fill 12 variants in all (`--tolerance-max`); Studio's own statistics use all `mcN` trials) is built as its own CAD model and driven to the reference input by Motion. Encoder and backlash offsets are read from the nominal motion | tip shift from nominal, SOLIDWORKS vs Studio (`tolerance_comparison.csv`) |

### How loads reach the FEA

* **Which part a reaction acts on:** Motion plots a mate reaction without saying which of the two components it acts on. That is found from force equilibrium of every part (residual reported). Moment equilibrium gives each motor torque's sign.
* **Motor pairing:** each motor is matched to its drive through the component that owns its location edge.
* **Load pads:** every load point gets a 1 mm pin stub above and below the bar. The stubs also fuse the part's per-segment bodies into one solid. Loads are applied as remote loads (direct transfer) at the joint centre.
* **Load points off the material:** a lock pin at the child's tip, or a slide reaction beyond the guide, is moved onto the part with the equivalent moment. A held joint therefore acts as Studio's clamp.
* **Slide moments:** the moment a slide carries into the sliding part follows from that part's equilibrium (no fitted reaction-point offset is used). SOLIDWORKS reports slide reaction torque about an undocumented point.
* **Checks judged in the verdict:** force-equilibrium residual, each part's FEA load balance, the moment residual with the FEA loads, and every part's force balance at every result frame (`structural_balance.csv`), each within 1 %; every part must have at least one compared section.
* **Overlapping segments:** collinear segments of one body that overlap (RCM: BE inside BG) are compared as one cross-section, because Studio models two full bars there.
* **Skipped bodies:** non-beam bodies in Studio's model, such as a slider block, are not analysed.

### Not reproducible in CAD

* **Pin clearances:** they exist only inside Studio's solver.
* **GA:** runs in Studio; SOLIDWORKS verifies the design it produces.
* **Euler–Lagrange method check and wrench reconstruction:** these are internal Studio checks.

## Manufacturing release

`src/ManufacturingRelease.cs` writes manufacturing files only for a design whose SOLIDWORKS verification passed. Use **Verify in SOLIDWORKS → Release for manufacturing (last build)** in the task pane, or `--release` in the test runner.

**The gate.** The release is refused, and the reasons are written to `release_blocked.json`, unless all of these hold:

* the verification report (`verification_report.json`) carries the same design fingerprint as the exchange file and the CAD folder's `design.hash`. Reports from before this check have no fingerprint and are refused;
* every required study ran to completion in that one report. The default is motion and structural; `--require` changes the set;
* no comparison in the report exceeded its acceptance limit;
* every CAD part's mass is within 0.5 % of Studio's mass model, every expected mate was added and none failed;
* the exchange file carries a `verification` block;
* every part's FEA factor of safety, away from the load pads, reaches the minimum (default 1.0; `--min-fos`).

Each verification run rewrites the report with only the studies it ran. Run the required studies together (**All analyses**, or `--verify-all`), not one at a time.

**The release.** It goes to `<output>\<design fingerprint>\` (the task pane uses `<results>\Manufacturing` as the output) and contains:

* one STEP file per part. The drive and end-effector marker features are suppressed in the exported copy; the CAD model keeps them. The payload stand-in cylinder is not exported;
* a copy of the verification report;
* `release_manifest.json`, which records:
  * the fingerprint, time, add-in version and required studies;
  * the SHA-256 of the report and of every file;
  * each part's mass and material;
  * each part's joint centres and bores.

The release adds no geometry: the exported part is the verified part.

**Limit.** Fits, bearings, fasteners and slide guides are not modelled. Without joint bores (below), the parts are plain bars that end at the joint centres, and the release warns that a hole drilled there would be an open notch.

## Joint bores (eye ends)

Studio's **Joint bores (eye ends)** setting (Methodology verification card, next to **Pin hole diameter**) models the real joint holes. Every part of the chain uses the same geometry, so the verified parts are the parts that are made.

**Geometry.** For each rectangular link segment:

* a semicircular eye of radius B/2 replaces the straight end wherever the end sits on a revolute joint of that body;
* a through bore of the pin hole diameter d sits at every revolute joint on the segment's centreline. That includes joints partway along a link, such as the RCM's BG, and a slider block's centre pin.

Ground pads at revolute joints get the bore too. Prismatic joints get none. A link narrower than d is exported without bores, with a warning. Set the pin hole diameter when the setting is on: without it, the exchange file is written without bores and with a warning. With the setting off, a blank pin hole diameter means 40 % of each bar's width in the pin-hole check.

**Studio's mass model** (`shapeMassProps`, `applyBoreFeatures`). Each link is the bar (L × B × H) plus point items along its axis:

* each eye: mass ρHπR²/2, centroid 4R/(3π) beyond the joint;
* each bore: mass −ρHπr², at the joint.

This gives the mass, the centre of mass as a fraction of the link (`comFrac`, no longer always ½) and Izz about the centre of mass. All three dynamics solvers place the centre of mass at `comFrac`.

**Beam models.** In the closed-loop and cantilever beam models, and in the section forces exported for the FEA comparison, the bar's mass is a line load. Eyes and bores are point loads at their positions. The remaining rotational inertia is carried as the distributed couple.

**Exchange file.**

* `segment.eyes` is [end A, end B];
* `segment.bores` is a list of {p, d};
* `pad.bore` is the diameter;
* `build.jointBores` and `build.boreDiameterMm` record the setting.

All of these are omitted when the setting is off, so designs without bores export byte-for-byte as before and keep their design fingerprint.

**CAD build.** Each segment is one sketch: straight sides, an arc at each eye end and the bore circles, extruded as one body.

**FEA.** The pin-stub load pads are widened to halfway between the bore and the eye's edge, so each joint load enters the eye around the hole, as a pin head or washer would. The FEA sections are compared away from the joints. The stress at the bore itself is covered by Studio's analytical pin-hole check, which uses the same diameter.

**Independent check.** `--inertia` rebuilds each part's mass, centre of mass and Izz from the exported eyes and bores (a separate C# implementation) and compares them with SOLIDWORKS.

## Command-line tools

### Studio in headless Edge (`tools/StudioStudy`, Python standard library only)

| Script | Purpose |
|---|---|
| `run_all.py [out] [--only a,b] [--project p.json ...]` | Runs every Studio analysis for a built-in catalogue of mechanisms and writes the Studio exports and an exchange file with the verification block for each. The catalogue: the 2R, 3R, four-bar, slider-crank and RCM presets; a custom open tree; a custom R-P-R arm with a linear drive; Studio's custom two-loop graph; a hand-drawn four-bar. `--project` adds saved Studio projects |
| `rcm_study.py [out]` | Example design study: GA on the RCM tool length, then every analysis |
| `studio_structural.py <project> <out.json>` | Exports Studio's beam section forces for a saved project |
| `cdp.py` | Minimal Chrome DevTools Protocol client used by the scripts |

### Independent benchmarks and Studio tests (`tools/Benchmarks`, Python; numpy for the solver, Monte Carlo and mutation scripts)

| Script | Purpose |
|---|---|
| `analytic_benchmarks.py <folder of *.msx.json> [--general] [--out report.md]` | Recomputes Studio's results with no Studio or SOLIDWORKS code. Kinematics: closed form where one exists (serial arms, four-bar by circle intersection, slider-crank), otherwise a general planar constraint solver (Newton–Raphson in absolute body coordinates, built only from the exchange file's joints and drives; `--general` uses it everywhere). Efforts two ways: virtual work, and Newton–Euler with all joint reactions as Lagrange multipliers. Internal forces of serial arms from a free body beyond each section. RCM: checks that the shaft line passes through one fixed point. Reports maximum and RMS differences |
| `mutation_tests.py <folder> [--out report.md]` | Injects modelling errors (inertia, mass, lengths, a joint position, gravity, payload, force, Studio's efforts) and reports whether the benchmark detects each, at the 0.05 % pass limit and at 10× the design's numerical noise, with the smallest detectable size |
| `sw_mutants.py <exchange file> <out>` | Writes deliberately wrong copies of an exchange file (mass model, a joint position, gravity, payload, drive speed) plus an unmutated control, for an end-to-end `--verify-all` test of the SOLIDWORKS acceptance limits |
| `mc_check.py <folder> [--out report.md]` | Checks Studio's Monte Carlo mean and 95th percentile against 400 000 trials of the stated tolerance model (linearised with the exchange file's sensitivities) and reports how many trials give ±5 % |
| `random_designs.py <out> [--n 8] [--seed 1] [--sketches k] [--heavy 1] [--only a,b]` | Generates random designs (lengths, sections, materials, speeds, accelerations, ranges, branch, payload, force, gravity direction) and edge cases, runs Studio on each and writes their exchange files. `--sketches k` adds k each of randomised drawn two-loop six-bars, drawn four-bars and drawn open trees; `--heavy 1` adds two heavily loaded designs |
| `studio_ui_test.py` | Clicks through the guided workflow in headless Edge: every definition route, Next/Back, single studies, Run all, stale results, CAD and results export, classic mode, and the block on SOLIDWORKS studies for ranges that cannot be assembled. Fails on any uncaught page error |
| `ga_check.py [--seeds 5] [--no-refine] [--out report.md]` | Runs the GA (with or without the Nelder–Mead refinement) on reachable point targets and a straight-line path target, with several seeds, and reports the spread of final errors |

### SOLIDWORKS test runner (`tools/TestRunner`)

```
dotnet build tools\TestRunner\TestRunner.csproj -c Release
MechanismStudio.TestRunner.exe [--samples <folder|file>] [--out <folder>] [--runs N] [--mass-tol 0.5] [--visible] [--keep-open] [--no-reopen] [--motion]
MechanismStudio.TestRunner.exe --verify-all <folder of *.msx.json> [--out <folder>] [--skip workspace,structural,tolerance] [--workspace-points 60] [--tolerance-max 12]
MechanismStudio.TestRunner.exe --workspace <build folder>
MechanismStudio.TestRunner.exe --tolerance <build folder>
MechanismStudio.TestRunner.exe --inertia <folder of build folders>
MechanismStudio.TestRunner.exe --quit-idle
MechanismStudio.TestRunner.exe --release <build folder> [--results <folder with verification_report.json>] [--release-out <folder>] [--require motion,structural] [--min-fos 1] [--dry-run]
```

* **`--release`:** runs the manufacturing-release gate (see *Manufacturing release*). With `--dry-run` it checks the gate without starting SOLIDWORKS. Exit code 0 means released (or, with `--dry-run`, that the gate passed); 1 means blocked.

* **Solver settings** (with `--verify-all`), for convergence checks:
  * `--frame-rate N`: SOLIDWORKS Motion frames per second (default 100). For motions shorter than 2 s the add-in raises it automatically towards 200 frames, capped at 300 frames/s (so motions shorter than about 0.67 s get fewer; 0.25 s gives 76). This applies to the main motion study, not to the workspace or tolerance solves. Keep it at 300 or below. At 400 frames/s, SOLIDWORKS silently returned 63 frames instead of 980. The add-in now flags a run as DISAGREE when fewer than 90 % of the requested frames come back (`framesRequested`/`framesReturned` in `motion_report.json`).
  * `--max-step s`: Motion integrator maximum step (default 0.001 s; 0 restores SOLIDWORKS' own default of one frame).
  * `--motion-tol e`: Motion integrator error tolerance (default 1e-5).
  * `--element-size mm`: Simulation element size (default 1.25 mm).
* **`--inertia`:** compares every built part's SOLIDWORKS mass, centre of mass and in-plane inertia Izz with Studio's rigid-body model; writes `inertia_check.csv`. Pass limits: mass 0.5 %, centre of mass 0.1 mm, Izz 1 %; exit code 1 if any part is outside them or missing.
* **`--quit-idle [--started-after "yyyy-MM-dd HH:mm:ss"]`:** quits a SOLIDWORKS session left behind by a runner, but only if it has no documents open and is either hidden or was started after the given time (so by the runner, not by you).

* **Default mode:** builds every exchange file and checks mates and mass (pass: every mate added, every part within 0.5 % of Studio's mass). The reopen check holds all assemblies open together, so keep `--runs` low.
* **`--verify-all`:** builds each mechanism and runs all four SOLIDWORKS studies. It restarts SOLIDWORKS between mechanisms when the runner started it, and writes `verification_summary.csv`. On machines with limited memory, run it on a few mechanisms at a time.
* **Acceptance limits** (`Acceptance` in `src/VerificationSuite.cs`). A comparison that exceeds one is reported as DISAGREE, in the task pane and in the summary's `agreement` column, and the runner fails:

| Quantity | Limit |
|---|---|
| CAD part mass vs Studio's mass model | 0.5 % |
| Drive coordinates | 1e-4 rad or 0.01 mm |
| Drive speeds, efforts, power, end-effector speed, energy | 0.5 % of peak |
| End-effector acceleration | 1 % of peak |
| End-effector position, workspace points | 0.05 mm |
| FEA section stress vs Studio's beam stress | 5 % |
| FEA load equilibrium residual | 1 % |
| Tolerance-variant tip shift | 0.001 mm |

  These are about 10× the largest differences seen on correct models, and well below differences that matter in design.
* **Exit code:** 0 only if everything passes.

## Exchange file (`*.msx.json`)

* **Schema:** `mechanism-studio.solidworks-exchange`, version 1. Units: geometry in mm, mass in kg, angles in rad, time in s, with these exceptions (`docs/DEFINITIONS.md` lists every field):
  * `pose.primaryInput`, `motion.primaryStart` and `motion.primaryEnd` are in the UI's units (° for rotary drives, mm for open-chain linear drives);
  * linear drives' `speed`, `accel` and `start` are in m/s, m/s² and m;
  * `verification.structural` is in m, N, N·m and Pa; `verification.workspace` in ° or mm.
* **Contents:**
  * bodies: segments with width, thickness, material and Studio mass;
  * joints: type, the two bodies, point, prismatic direction, lock point;
  * drives: `joint`, `kind`, `speed`, `accel`, `start`, `moving` and `relativeTo` bodies;
  * end-effector, payload, gravity, external force, motion duration, build options.
* **Optional:**
  * `studioReference`: a summary result table;
  * `verification`: the full Studio results used for the SOLIDWORKS comparison;
  * `requestedStudies`: SOLIDWORKS studies to run after **Build from file…**.

Examples are in `samples/`.

## Known SOLIDWORKS API behaviour (SOLIDWORKS 2025)

These were found while validating the add-in and are handled in the code:

**Materials and part geometry**
* `Body2.SetMaterialProperty` returns 1 on success. A database display name instead of a `.sldmat` path silently clears the material.
* `MassProperty.Volume` is not reliably in m³, so materials are judged by part mass.
* Sketching in hidden part documents crashes SOLIDWORKS (`RPC_E_SERVERFAULT`), so parts are built visible with the feature tree paused.
* `Create3PointCornerRectangle` misplaced a corner on an inclined bar, so bars are drawn as four lines.
* `InsertSplitLineProject` and `InsertCombineFeature` fail silently on these parts.

**Assemblies**
* `AddComponent4` places the bounding-box centre, not the origin, so components are reset to identity transforms.
* SOLIDWORKS keeps one document per file name in memory, so part names carry a per-build ID.

**Motion studies**
* Results plots need `DispatchWrapper[]` entities. A component must be given as one of its faces. `ANGULAR_DISP` is wrapped to ±180° and must be unwrapped.
* `CreateFeature` can return an earlier motor when a study has several, so new motors are found by comparing feature lists.
* Motors created right after `DeleteMotionStudy` fail, and renaming a study breaks its plots.
* Constant-speed motor values and spline data are SI. Spline data is laid out as `[t0…tn, v0…vn]`.
* Function (expression) motors, used for accelerating drives, are read in document units: deg/s for rotary motors. SI values moved the drive 180/π too little. The trial solve also corrects any other fixed unit ratio.
* Gravity with both X and Y components uses a direction reference: a `GravityDir` axis drawn from the origin along g in the ground part (`ReverseDirection = false`).
* Results plots inserted for reading are deleted again, because long sessions otherwise exhaust SOLIDWORKS.
* The integrator's default maximum step is one frame (0.01 s at 100 frames/s). That gave up to 2 % torque error on fast designs, so the add-in sets 1 ms.
* Results are read at frames. Comparisons interpolate them with cubic polynomials and differentiate with five-point stencils. Linear interpolation alone produced false differences of about a·Δt²/8 (0.1 mm at 8.6 m/s²).

**Simulation**
* `AddRemoteLoad` needs a plain `object[]`.
* Study names may not contain `.` or `=`.
* Results come back as `Single`/`Int32` arrays.
* `GetLinearizedStressValues` is unusable, so section stresses are computed from nodal stresses.

**Units and directions**
* Torque plots are in N·mm in a millimetre document.
* Y-axis gravity needs `ReverseDirection = true` to act along −Y.

## Limits

* Non-rectangular Studio link shapes (disk, open box) are built as rectangular bars, with a warning.
* Parallelogram mechanisms have redundant mates in 3D; SOLIDWORKS Motion reports and handles them.
* If the custom material library is rejected, a fixed name map picks a SOLIDWORKS library material (for example carbon fibre maps to plain carbon steel) and the part mass is checked; it is not a search for the closest density. Ground parts get no material and no mass check. Aluminium is exact; library steel is 7800 kg/m³ against Studio's 7850, and the payload is resized to keep its mass exact.
* External force without a payload is applied at a small end-effector marker boss (2 mm diameter, 0.5 mm high), which adds a few milligrams that Studio does not model.
* If some samples of the input range cannot be assembled, the exchange file carries a warning and `verification.motion.incomplete`; SOLIDWORKS studies are refused for it (the CAD model can still be built). Narrow the input range in Studio.
