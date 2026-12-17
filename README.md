# Mechanism Studio

A single platform to define a planar mechanism and to analyse its kinematics, dynamics, structure, workspace and tolerances. Analysis happens in one framework, without repetitive CAD modelling while the concept is still changing.

**Mechanism Studio** (`Studio/index.html`) is a self-contained web application that runs fully offline in any modern browser, with no installation or server.

* Define mechanisms from presets or by drawing them, then optimize them with a genetic algorithm.
* Evaluate kinematics, inverse dynamics, power and energy, beam stresses and safety factors, workspace, sensitivity, Monte Carlo tolerance, trajectory uncertainty and force capacity.
* Export any design as a `.msx.json` exchange file, with Studio's own results embedded, for building and verifying it in CAD.

This repository contains the platform, its documentation, the verification tools and example designs, so that the results in [docs/VERIFICATION.md](docs/VERIFICATION.md) can be reproduced. The SOLIDWORKS add-in that builds the CAD assembly and repeats the studies in SOLIDWORKS Motion and Simulation is not part of this repository. The documentation still describes it, because the SOLIDWORKS comparisons are part of the verification record.

![Guided workflow: studies](docs/images/studies.png)

## Features

* **Mechanism definition:**
  * presets: 2R and 3R planar arms, four-bar, slider-crank, double-parallelogram remote-centre-of-motion (RCM) mechanism;
  * custom open trees and closed multi-loop linkages drawn on a sketch canvas;
  * revolute and prismatic joints, several independent drives, held (locked) passive joints;
  * optional joint bores (eye ends) in the mass, dynamics and beam models.
* **Guided workflow:** Define → Links & materials → Motion & loads → Target & GA (optional) → Studies → CAD export. A classic all-panels view is also available.
* **Studies:**
  * kinematics and inverse dynamics (drive efforts, power, energy);
  * structural beam screening, quasi-static or kineto-static;
  * independent workspace sampling;
  * tolerance sensitivity and Monte Carlo;
  * trajectory uncertainty;
  * Euler–Lagrange method verification;
  * force/wrench reconstruction;
  * GA dimensional synthesis with path, point, velocity, orientation, workspace and constraint objectives (normalised weights, dimensionless terms, Nelder–Mead refinement).
* **Offline and file-based:** projects save as `.json`; designs export as `.msx.json` exchange files (format in [docs/TECHNICAL.md](docs/TECHNICAL.md)).

## Quick start

1. Download or clone this repository.
2. Open `Studio/index.html` in Chrome, Edge or Firefox. Keep `sw_verification.js` and `workflow.js` in the same folder.
3. Follow the steps on the left: pick a mechanism (or draw one), edit links, set motion and loads, then run the studies.
4. Results appear in the *Charts* and *Evaluation* tabs and can be exported as CSV and PNG. **Save project** stores the design.

![Define a mechanism](docs/images/define.png)

## Reproducing the verification

The tools in `tools/` drive Studio headlessly through Microsoft Edge (Chrome DevTools Protocol). They need Python 3.10 or later (standard library only) and Microsoft Edge on Windows. Run them from their own folder with `python -I`:

| Tool | What it checks |
|---|---|
| `tools/Benchmarks/random_designs.py <out> [--n 8] [--seed 1] [--sketches 1] [--bores 4] [--kineto 1]` | exports random and sketched designs, with Studio's results, as `.msx.json` files |
| `tools/Benchmarks/analytic_benchmarks.py <folder of .msx.json> [--out report.md]` | an independent solver (closed forms, a general constraint solver, Newton–Euler and Lagrange dynamics, beam sections) against Studio's embedded results; limit 0.05 % of peak |
| `tools/Benchmarks/mutation_tests.py <folder> [--out report.md]` | that the benchmark catches deliberately wrong physics |
| `tools/Benchmarks/mc_check.py <folder> [--out report.md]` | Studio's tolerance Monte Carlo against an independent reimplementation |
| `tools/Benchmarks/ga_check.py [--seeds 5]` | GA and refinement reach reachable targets (point, coupler point) and report unreachable ones |
| `tools/Benchmarks/ga_mixed_check.py [--seeds 20]` | GA with combined position, velocity and orientation targets |
| `tools/Benchmarks/studio_ui_test.py` | the user interface end to end |
| `tools/StudioStudy/run_all.py [out] [--only names]` | exports the catalogue mechanisms with all studies |

`sw_mutants.py` and the `--verify-all` steps mentioned in the documentation need the SOLIDWORKS add-in, which is not included.

## Documentation

* [docs/DEFINITIONS.md](docs/DEFINITIONS.md): every input, model and formula used by Studio.
* [docs/VERIFICATION.md](docs/VERIFICATION.md): code and solution verification: agreement with independent solvers and with SOLIDWORKS, mutation tests, held-out designs, and the limits of what has been shown.
* [docs/TECHNICAL.md](docs/TECHNICAL.md): the exchange-file format and how designs map to CAD and are verified there.
* The **Guide** tab inside Studio documents every input and result.

## Status

* Results describe ideal rigid-body and linear-elastic models. They have been verified against independent solvers and SOLIDWORKS, not yet validated against physical measurements (friction, joint play, flexibility).

## Licence and trademarks

MIT licence (see `LICENSE`). SOLIDWORKS is a trademark of Dassault Systèmes SolidWorks Corporation; this project is independent and not affiliated with or endorsed by Dassault Systèmes.
