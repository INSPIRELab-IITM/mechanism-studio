# Mechanism Studio: definitions reference

**Scope.** This page defines every term, input, analysis output, file field and workflow step of Mechanism Studio, the browser-based planar mechanism design tool in `Studio/`. It is written from the code: `Studio/index.html` (geometry, solvers, analyses, project and exchange export), `Studio/workflow.js` (guided workflow) and `Studio/sw_verification.js` (the `verification` section of the exchange file). Default values are the values the code sets, not values suggested in help text. Where the code and `docs/TECHNICAL.md` disagree, this page follows the code; the differences are listed at the end. The SOLIDWORKS add-in (`src/*.cs`) is described only where Studio output feeds it. For the verification evidence itself, see `docs/VERIFICATION.md`.

## Contents

1. [Coordinate frames, units and sign conventions](#1-coordinate-frames-units-and-sign-conventions)
2. [Mechanism definition](#2-mechanism-definition)
3. [Input fields](#3-input-fields)
4. [Analyses and outputs](#4-analyses-and-outputs)
5. [Exported and saved files](#5-exported-and-saved-files)
6. [Guided workflow](#6-guided-workflow)
7. [Glossary](#7-glossary)
8. [Discrepancies found](#8-discrepancies-found)

---

## 1. Coordinate frames, units and sign conventions

### 1.1 World frame

* The world origin (0, 0) is the base. +X points right, +Y points up.
* All motion is planar. There is no Z motion; out-of-plane thickness H only enters mass and section properties.
* Positive rotation is counterclockwise (CCW).
* The orientation (yaw) of the end effector is:
  * open tree: the absolute angle of the last link in the table;
  * four-bar: the angle of the coupler, from B to C;
  * slider-crank: 0;
  * RCM: the direction of the tool shaft;
  * custom closed graph: the direction from the other node of the end-effector edge to the end-effector node.

### 1.2 Joint coordinates

| Situation | Coordinate | Meaning |
|---|---|---|
| Open tree, revolute joint | angle (°) | Angle of the link relative to its parent link. For a link attached to World, relative to +X. |
| Open tree, prismatic joint | offset (mm) | Translation of the joint along the parent link's direction, measured from the parent's tip. |
| Open tree, fixed joint | angle (°) | Fixed relative angle; no motion. |
| Four-bar, slider-crank | crank angle (°) | Absolute angle of the crank from +X. |
| RCM (ABDE/BCFG) | AB angle (°) | Absolute angle of link AB from +X. |
| Custom closed graph | drive-edge angle (°) | Absolute angle of the drive edge, from its ground node to its moving node. |

The *primary input* is the coordinate of the first driven joint (the first link in table order whose actuation is Servo or Motor and whose joint is not fixed). Its sweep is set by From/To/Samples. In closed loops the primary input is always rotary, even when the loop contains a slider.

### 1.3 Units

| Quantity | UI (input and display) | Internal (dynamics) |
|---|---|---|
| Length, position | mm | m |
| Angle | ° | rad |
| Rotary rate, acceleration | rad/s, rad/s² | rad/s, rad/s² |
| Linear (prismatic) rate, acceleration | mm/s, mm/s² | m/s, m/s² |
| Mass | kg | kg |
| Force | N | N |
| Rotary effort | N·m | N·m |
| Linear effort | N | N |
| Inertia Izz | kg·m² | kg·m² |
| Stress | MPa (tables) | Pa |
| End-effector velocity, acceleration | mm/s, mm/s² | m/s, m/s² |
| Task Jacobian `J` | mm per rad (rotary drive), mm per m (linear drive) | m per rad, m per m |
| Gravity | m/s² | m/s² |
| Energy | J | J |
| Power | W | W |

Linear units (mm, mm/s) apply to a prismatic drive only in open trees. In closed loops the drive is the crank, so units are always °, rad/s, rad/s², N·m.

### 1.4 Sign conventions

* **Drive effort (joint torque or force).** The signed generalized effort the drive must apply, along its own positive coordinate, to produce the prescribed motion. Positive torque acts CCW on the driven (child) link. Positive linear force acts along the joint's positive direction.
* **Mechanical power.** P = Σ τᵢ q̇ᵢ. Positive: the drives supply energy. Negative: braking or back-driving.
* **External force (Fx, Fy).** Applied **to** the mechanism at the end effector, in world axes.
* **Reconstructed wrench** (wrench reconstruction study). Exerted **by** the mechanism on the environment, opposite to the external-force convention.
* **Gravity (gx, gy).** The gravitational acceleration vector. Default (0, −9.81) m/s², that is, downward.
* **Direction of rotation (Motion card).** "Counterclockwise (+)" = +1, "Clockwise (−)" = −1. It sets the sign of ω and of the range when *Apply RPM to q range* is used.
* **Signed vs absolute effort display.** Display only. Charts can show |τ|. Stored values and the CSV keep the sign; the CSV also has an absolute column.

---

## 2. Mechanism definition

### 2.1 Topology families

| Family | Meaning | Mechanisms offered |
|---|---|---|
| Open-loop | A connected tree of links, rooted at World. Every link has one parent. | 3R planar, 2R planar, Custom drawn |
| Closed-loop | One or more geometric cycles. One independent rotary drive at the first link. | Four-bar linkage, Slider-crank linkage, RCM — ABDE / BCFG, Custom drawn |

At start-up the family is Open-loop and the first preset in the list, **3R planar**, is loaded.

### 2.2 Presets

Values below are set by `loadPreset()`. Every link not listed with other values uses the link defaults of §2.5 (B = 10 mm, H = 5 mm, Aluminium, rectangle).

**3R planar** (three independently driven revolute joints)

| Link | L (mm) | Angle (°) | Actuation | Command ω (rad/s) |
|---|---|---|---|---|
| L1 (parent World) | 100 | 30 | Servo (primary) | from Motion card |
| L2 (parent L1) | 80 | 45 | Servo | 0.5 |
| L3 (parent L2) | 60 | −20 | Servo | 0.5 |

Range −120° to 120°, 91 samples.

**2R planar**

| Link | L (mm) | Angle (°) | Actuation | Command ω (rad/s) |
|---|---|---|---|---|
| L1 | 100 | 30 | Servo (primary) | from Motion card |
| L2 | 80 | 45 | Servo | 0.8 |

Range −120° to 120°, 91 samples.

**Four-bar linkage**

| Link | L (mm) | Notes |
|---|---|---|
| Crank | 40 | Servo, primary. Angle 45° is used only for the preview pose. |
| Coupler | 120 | |
| Rocker | 90 | |
| Ground | 100 | Joint fixed. Pivots at A = (0, 0) and D = (Ground L, 0). |

Range 0° to 360°, 121 samples. Assembly branch: *Four-bar branch* (upper by default). End effector: pin C (coupler–rocker joint).

**Slider-crank linkage**

| Link | L (mm) | B × H (mm) | Joint | Notes |
|---|---|---|---|---|
| Crank | 100 | 20 × 10 | revolute | Servo, primary. Rated speed 2.513274 rad/s. |
| Connecting Rod | 250 | 20 × 10 | revolute | |
| Slider | 50 | 20 × 10 | prismatic | Block centred on pin C. |
| Ground Guide | 300 | 12 × 12 | fixed | Guide along the X axis. |

The preset calls *Apply RPM to q range* with 24 rpm for 5 s: range 0° to 720°, 181 samples, ω = 2.513274 rad/s, α = 0. End effector: slider pin C on the X axis. Crank pivot A at the origin.

**RCM — ABDE / BCFG** (remote centre of motion; internal name `Double-Parallelogram RCM`, flag `suppliedRCM`)

Two parallelograms ABDE and BCFG. Bent rigid bodies ABC and FGH. G–H–K is one straight tool shaft. J is the intersection of the shaft line GK with the extended AD baseline. The target remote centre is (−BG, 0).

| Row | Name | L (mm) | Angle (°) | Notes |
|---|---|---|---|---|
| 1 | AB | 150 | 15 | Servo, primary. Input is the absolute AB angle. |
| 2 | AD | 78.5 | — | Ground spacing (joint "fixed"). D = (−AD, 0). |
| 3 | BC / angle_ABC | 46.5 | 336.5 | Reflex angle ABC. |
| 4 | BG | 483.45 | — | Fixed-angle part of body BEG. |
| 5 | GH / angle_FGH | 90 | derived | With J locked: ∠FGH = (∠ABC − 180) mod 360 = 156.5°. |
| 6 | HJ (derived) | derived | — | Read-only. Locked: \|AB − GH\| = 60 mm. Display shows the live HJ distance. |
| 7 | HK (shaft extension) | 230 | 180 (locked) | GH and HK share one axis. |

Range 15° to 140°, 91 samples. This range avoids the flat configurations at 0°, 156.5° and 180° of the default geometry. End effector: shaft tip K. *Keep J at the fixed remote centre* (checkbox `jLock`, default on) derives ∠FGH from ∠ABC so that J stays at (−BG, 0). *Align J to RCM* reapplies this.

The code also contains a second RCM variant (`fixedRCM()`, input 180° − q, shaft angle from `alignedShaftAngle()`). The preset list does not offer it.

**Custom drawn**: see §2.3.

### 2.3 Sketch mode (Custom drawn)

Choosing *Custom drawn* empties the link table, sets the range to −90° to 90° (91 samples) and opens the *Sketch-to-mechanism* card.

| Sketch mode | Action on the viewer |
|---|---|
| Off / pan | Drag to pan. |
| Draw straight links | Click to place joints. Clicking an existing node connects to it. Each click after the first adds a link from the previous node. |
| Add joint node | Adds an unconnected node. |
| Move node | Drag a node. |
| Connect parent → child | Click two nodes to add a link between them. |
| Delete node | Removes a node and its links. |
| Draw EE path | Adds target-path points (see §3.4). |

* Points snap to the *Snap grid* (default 10 mm).
* Right-click or double-click on a node cycles its type: revolute → prismatic → fixed.
* *Finish chain* ends the current chain; the next click starts a new one.
* *Undo* reverses the last sketch edit (up to 40 levels).
* *Build model* (or Next in the guided workflow) converts the sketch.

**Open tree from a sketch** (`buildLinksFromSketch`, family Open-loop):

* The sketch must be connected and a tree: links = nodes − 1.
* Node 1 (the first node placed) is the base, at its sketched position. Links are created breadth-first from it and named S1, S2, …
* Each link's angle is its direction relative to its parent link.
* Every joint becomes revolute. Node types are ignored.
* The first link is Servo (primary); all others are passive (held).
* The range becomes (first link angle) ± 45°, 91 samples. Internal preset name: `Custom Parent-Child Tree`.

**Closed graph from a sketch** (`graphBuild`, family Closed-loop):

* Up to 40 nodes.
* At least 2 nodes must be fixed (ground pivots). Prismatic nodes are refused.
* Cycles = links − nodes + 1 must be at least 1.
* *Drive edge #* (default 1) selects the driving link. It must join a fixed node to a moving node.
* *Output node #* (default 0 = last moving node) selects the end effector.
* Links are named `E<k> (J<a>–J<b>)`. A link between two ground nodes gets joint "fixed"; all others are revolute. Link 1 (the drive edge) is Servo.
* Coordinates are shifted so the drive's ground node is the origin.
* The range becomes q0 ± 30°, 91 samples, where q0 is the sketched drive angle. Internal preset name: `Custom Multi-loop`.
* *Load two-loop example* sketches a six-node, seven-link two-loop graph with ground nodes 1, 4 and 6, drive edge 1 and output node 5.

### 2.4 Joints, drives, ground and end effector

| Term | Definition |
|---|---|
| Revolute joint | Pin joint. The child rotates relative to its parent about the joint point. |
| Prismatic joint | Slide joint. In an open tree, the child translates along the parent link's direction. In the slider-crank, the slider translates along X. |
| Fixed joint | No relative motion. In an open tree, the link is rigidly attached to its parent at the table angle. A fixed link attached to World is part of ground. |
| Driven joint (drive, actuator) | A joint whose actuation is *Servo* or *Motor* and whose joint type is not fixed. Servo and Motor are treated identically: both prescribe the motion. Motor or controller dynamics are not simulated. |
| Passive joint | Actuation *No*. In an open tree a passive joint is **held** at its table value during the motion; it is not a free-swinging joint. In a closed loop, passive joints follow loop closure. |
| Held (locked) joint | A passive open-tree joint. Exported with `locked: true` and a `lockPoint`; the add-in adds an extra Lock axis mate. |
| Primary drive | The first driven joint. Its range is From/To; its rate is the Motion card's command. |
| Secondary drive | Any other driven joint (open trees only). It starts at its table angle or offset and moves with its own command velocity and acceleration over the same time. |
| Ground | The fixed base. Open tree: World plus any fixed links attached to it. Four-bar: the Ground link. Slider-crank: the guide and the crank pivot. RCM: AD. Custom graph: the fixed nodes and links between them. |
| End effector (EE) | The output point. Open tree: the tip of the **last link in the table**. Four-bar: pin C. Slider-crank: slider pin C. RCM: shaft tip K. Custom graph: the output node. Payload and external force act here. |

Closed-loop mechanisms accept exactly one drive, and it must be link 1 (`drivers()`).

### 2.5 Links: geometry, shape and material

Each link row has these properties. Defaults are from `makeLink()`.

| Property | Symbol | Unit | Default | Meaning |
|---|---|---|---|---|
| Parent | — | — | previous link (link 1: World) | Link this one is attached to (open trees). |
| Name | — | — | `L<i>` | Label. |
| Length | L | mm | 80 | Distance between joint centres. For a disk: the radius. |
| Width | B | mm | 10 | In-plane width of the section. Bending depth. |
| Thickness | H | mm | 5 | Out-of-plane thickness. |
| Angle / offset | — | ° or mm | 0 | Joint coordinate (§1.2). Initial value for secondary drives; held value for passive joints. |
| Material | — | — | Aluminium | One of the materials below. |
| Shape | — | — | Rectangle (`rect`) | Rectangle, Circular (`disk`), Hollow box (`hollowBoxOpen`). |
| Wall | t | mm | 2 | Wall thickness; used by Hollow box only. |
| Joint | — | — | revolute | revolute, prismatic, fixed. |
| Driven? | — | — | No (`passive`) | No, Servo, Motor. |

**Materials** (`MATERIALS`). Approximate properties; verify for engineering use.

| Key | Display | Density ρ (kg/m³) | Elastic modulus E (GPa) | Yield strength (MPa) |
|---|---|---|---|---|
| Aluminium | Aluminium | 2700 | 70 | 250 |
| Steel | Steel | 7850 | 200 | 350 |
| PLA | PLA | 1020 | 2.0 | 48 |
| ABS | ABS | 1040 | 2.2 | 40 |
| CarbonFiber | Carbon fiber | 1600 | 120 | 600 |

**Shapes and mass properties** (`shapeMassProps`). L, B, H, t in metres.

| Shape | Mass m | Izz about centre of mass | Notes |
|---|---|---|---|
| Rectangle | ρLBH | m(L² + B²)/12 | Joint bores may modify this (§4.4). |
| Circular (disk) | ρπL²H | ½mL² | L is the radius; B unused. No structural results. |
| Hollow box (open) | ρ(LBH − LᵢBᵢHᵢ) | [m_out(L² + B²) − m_in(Lᵢ² + Bᵢ²)]/12 | Lᵢ = L − 2t, Bᵢ = B − 2t, Hᵢ = H − t (one open face). |

Non-rectangular shapes are exported to CAD as rectangular bars with a warning.

### 2.6 Loads

| Load | Definition | Unit | Default |
|---|---|---|---|
| Payload | Point mass at the end effector. No rotational inertia. | kg | 0.05 |
| External force (Fx, Fy) | Constant force applied to the mechanism at the end effector, world axes. | N | (2, 0) |
| Gravity (gx, gy) | Uniform gravitational acceleration. Any direction. | m/s² | (0, −9.81) |

*Reset loads* restores these defaults.

### 2.7 Prescribed motion

The motion is prescribed, not simulated (`motionPlan`).

* Primary drive: q(t) = q_start + ω t + ½ α t², from From to To. The time of a sample is the smallest t ≥ 0 that reaches it with the velocity still pointing toward the end. If the motion would stop or reverse first, it is an error.
* Secondary drive k: q_k(t) = q_k0 + v_k t + ½ a_k t², with q_k0 its table value.
* If every command velocity and acceleration is zero, the sweep is static: every sample has t = 0 and zero rates.
* Duration = time to reach To.
* Sample i (of n): q_i = From + (To − From)·i/(n − 1).

*Apply RPM to q range* sets ω = dir·rpm·2π/60, α = 0, range 0 to dir·rpm·6·duration degrees, and samples = max(3, round(|rpm·6·duration|/4) + 1). It refuses a prismatic primary drive in an open tree.

---

## 3. Input fields

Ids are HTML element ids. "Card" names are the titles after start-up rearrangement (`setupStudio`, `setupMethods`, `setupWrench`, `setupSolidWorks`, `workflow.js`). Fields marked **P** are saved in project files (`projectFields`).

### 3.1 Mechanism definition card (guided step 1)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| family | 1. Topology | Open-loop or Closed-loop. | — | Open-loop | no (saved as `family`) |
| preset | 2. Mechanism | Preset or Custom drawn. | — | 3R planar | no (saved as `choice`) |
| jLock | Keep J at the fixed remote centre | RCM only: derive ∠FGH so J stays at (−BG, 0). | — | on | P |
| fourbarBranch | Four-bar branch | Assembly branch: `upper` (Upper / above ground) or `lower` (Lower / crossed). Upper and lower are the side of the oriented line B→D. | — | upper | P |

### 3.2 Sketch-to-mechanism card (step 1, Custom drawn)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| sketchMode | Sketch mode | See §2.3. | — | Off / pan (Draw straight links when Custom drawn is chosen) | no |
| graphDriver | Drive edge # | Sketch edge number of the grounded drive link (closed graphs). | — | 1 | P |
| graphEE | Output node # (0 = last moving) | End-effector node of a closed graph. | — | 0 | P |
| grid | Snap grid (mm) | Grid snapping interval. | mm | 10 | P |

### 3.3 Link, joint and material table (Topology tab, step 2)

Columns: # · Parent · Name · Length L · Width B · Thickness H · Angle / offset · Material · Shape · Wall · Joint · Driven? · delete. Defaults are in §2.5. The table has four views: Geometry, Joints & drives, Section & material, All fields. In closed-loop presets, Parent, Joint, Driven? and delete are disabled. For a custom graph the table shows only L, B, H and material; shape is always rect.

Step 2 also offers quick settings for all links:

| Id | Label | Meaning | Unit | Default |
|---|---|---|---|---|
| wfMat | Material for all links | Applied by *Apply material*. | — | Aluminium |
| wfB, wfH | Section B × H (mm) | Applied to every link by *Apply section*. | mm | 10, 5 |

### 3.4 End-effector requirement card (Optimize tab, card A; step 4)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| targetMode | Requirement | `point`, `velocity`, `equation` (Path equation), `drawing` (Drawn path), `combined`. | — | point | P |
| tx, ty | Target X, Y (mm) | Target point. | mm | 150, 100 | P |
| tvx, tvy | Target Vx, Vy (mm/s) | Target EE velocity components. Blank = ignored. | mm/s | blank | P |
| tw | Target angular velocity (°/s) | Target EE angular velocity. Blank = ignored. | °/s | blank | P |
| tyaw | Target orientation (°) | Target EE yaw. Blank = ignored. | ° | blank | P |
| pathEq | Path y=f(x) | Target path expression in x (mm). Allowed: numbers, `x`, `PI`, `E`, `+ − * / ^ **`, parentheses, `sin cos tan abs sqrt exp log pow min max` (optional `Math.` prefix). User code is never executed. | mm | `40*Math.sin(x/40)` | P |
| pathXmin, pathXmax | Path X domain (mm) | Domain of the equation path, sampled at 51 points. | mm | −150, 150 | P |
| pathDirection | Path matching | `either` (Either traversal direction) or `ordered` (Prescribed direction). | — | either | P |

*Draw target path* switches the viewer to path mode; *Finish path* or Esc returns to pan.

### 3.5 Genetic algorithm card (Optimize tab, card B; step 4)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| pop | Population | Candidates per generation, integer 4–300. | — | 15 | P |
| gen | Generations | Evolutionary iterations, integer 1–500. | — | 7 | P |
| gaCrossover | Crossover | `blend` (BLX-α, α = 0.5) or `average` (parent averaging). | — | blend | P |
| mutRate | Mutation probability | Probability that a child is mutated, 0–1. | — | 0.25 | P |
| mutScale | Mutation scale | Mutation amplitude as a fraction of each variable's range. | — | 0.08 | P |
| gaSeed | GA random seed | Integer 0–4294967295. | — | 42 | P |
| gaRefine | Local refinement after GA | Run bounded Nelder–Mead from the GA's best design. | — | on | no |
| weight1 | w1 path / point | Weight of the path/point error. | per mm | 1 | P |
| weight2 | w2 velocity | Weight of the velocity error. | per (mm/s, °/s) | 1 | P |
| weight3 | w3 orientation | Weight of the orientation error. | per ° | 1 | P |
| weight4 | w4 workspace | Weight of the rectangular-workspace violation. | per mm | 0 | P |
| weight5 | w5 loop closure | Weight of the loop-closure residual. | per mm | 1 | P |
| weight6 | w6 collision | Weight of the projected collision penalty. | per mm | 0 | P |
| weight7 | w7 geometric / joint constraints | Weight of joint-limit and RCM constraint terms. | mixed | 1 | P |
| normTerms | Dimensionless terms | Divide each objective term by its reference scale before weighting (§4.14). With it on, the weights w1–w7 are unitless. Weights are always normalised to sum to 1. | — | on | P |
| wsXmin, wsXmax, wsYmin, wsYmax | X min / max, Y min / max | Optional rectangular EE workspace. All four needed. | mm | blank | P |
| data-opt, data-min, data-max (per row) | Use / Min / Max | Design-variable selection and bounds (§4.15). | mm or ° | off; lengths 0.5× to 1.5× current (≥ 0.001 / 0.002 mm); angles current ± 30° | saved as `opt` |

### 3.6 Motion card (step 3)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| qmin | From | First primary input. | ° or mm | preset (HTML 0) | P |
| qmax | To | Last primary input. | ° or mm | preset (HTML 180) | P |
| qsteps | Samples | Number of samples including both ends, 3–2000. | — | preset (HTML 91) | P |
| omega | Command (first box) | Primary initial velocity. | rad/s or mm/s | 0.5 (slider-crank 2.513274) | P |
| alpha | Command (second box) | Primary constant acceleration. | rad/s² or mm/s² | 0 | P |
| motorRPM | Input RPM | Used only by *Apply RPM to q range*. | rpm | 0.5·60/(2π) ≈ 4.775 (slider-crank 24) | P |
| simTime | Duration (s) | Used only by *Apply RPM to q range*. | s | 5 | P |
| rotDirection | Direction | +1 Counterclockwise, −1 Clockwise. | — | +1 | P |
| cmdSpeed (per secondary drive) | `<link> — Command velocity` | Secondary drive initial velocity. Shown under *Secondary drives*. | rad/s or mm/s | 3R: 0.5; 2R: 0.8; otherwise 0 | in `links` |
| cmdAccel (per secondary drive) | `<link> — Command acceleration` | Secondary drive acceleration. | rad/s² or mm/s² | 0 | in `links` |

*Reset primary command* restores ω, α, rpm, duration and direction to the preset defaults without changing the range.

### 3.7 Loads card (step 3)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| payload | Payload kg | Point mass at the EE. Must be ≥ 0. | kg | 0.05 | P |
| fx, fy | Force Fx, Fy (N) | External force on the mechanism at the EE. | N | 2, 0 | P |
| gx, gy | Gravity gx, gy (m/s²) | Gravity vector. | m/s² | 0, −9.81 | P |

### 3.8 Actuators tab (driven joint actuator specs)

One block per driven joint. Values are stored on the link. Defaults come from `makeLink()`, which copies the *New-link actuator defaults* card.

| Key | Label | Meaning | Unit | Default |
|---|---|---|---|---|
| tau | Rated effort | Motor-side rated torque or force. | N·m or N | 0.5 |
| speed | Rated speed | Motor-side rated speed. | rad/s or mm/s | 0.5 (slider-crank crank 2.513274) |
| accel | Rated acceleration | Motor-side rated acceleration. 0 = not specified. | rad/s² or mm/s² | 0 |
| gear | Reduction ratio | Motor-to-output ratio. | — | 1 |
| eff | Efficiency (0–1) | Drive efficiency. | — | 0.85 |
| res | Resolution | Output-side encoder step. | ° or mm | 0.1 |
| backlash | Backlash | Output-side lost-motion span. | ° or mm | 0.2 |
| qLo, qHi | Min / Max position | Joint limits. Used by workspace sampling and the GA constraint term. Blank = none. | ° or mm | blank |

*New-link actuator defaults* card (Actuators tab):

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| motorTau | Default effort | Rated effort for new links. | N·m or N | 0.5 | P |
| efficiency | Default efficiency | Efficiency for new links. | — | 0.85 | P |
| resolution | Resolution | Encoder step for new links. | ° or mm | 0.1 | P |
| backlash | Backlash | Backlash for new links. | ° or mm | 0.2 | P |

### 3.9 Analysis settings card ("Tolerance & uncertainty settings" in the guided workflow; step 5)

| Id | Label (guided label) | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| mcN | MC samples (Monte Carlo trials) | Monte Carlo trial count. Clamped to 1–10 000. | — | 1000 | P |
| tol | Length tolerance (link length tolerance ±) | Half-width of the uniform length tolerance. Also the offset tolerance of prismatic open-tree joints and of RCM independent sides. | mm | 0.1 | P |
| tolPose | Tolerance reference input (Check tolerances at input) | Primary input at which tip error is measured. Blank = To. Must lie in the range. | ° or mm | blank | P |
| clearanceTol | Joint radial clearance (Pin clearance, radial play) | Radius of the disk in which each pin centre may lie. | mm | 0 | P |
| forceDirection | Force capacity direction (° from +X) | Direction for the directional force capacity and transmission gains. | ° | 0 | P |
| angleTol | Angle tolerance (Fixed-angle tolerance ±) | Half-width of the uniform tolerance on link angles. | ° | 0.1 | P |
| mcSeed | Monte Carlo seed (Random seed) | Integer 0–4294967295. Same seed gives the same trials. | — | 42 | P |

### 3.10 Charts tab

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| torqueDisplay | Actuator effort display | `signed` or `absolute`. Display only. | — | signed | P |
| workspaceN | Samples per joint | Independent workspace samples per drive, 2–100; total ≤ 20 000. | — | 15 | P |

### 3.11 Methodology verification card (Evaluation tab)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| derivativeMode | Closed-loop derivatives | `analytic` (analytical / implicit constraint derivatives) or `numeric` (numerical reference, central differences). | — | analytic | P |
| structLoadMode | Structural loading | `static` (quasi-static, excludes inertia) or `kineto` (kineto-static, includes inertia). | — | static | P |
| pinDia | Pin hole diameter (mm) | Pin hole diameter d for the pin-hole check. Blank or 0: 40 % of each bar's width. With joint bores on, the bore diameter (required). | mm | blank | P |
| jointBores | Joint bores (eye ends) | Model eye ends and bores at revolute joints (§4.4). | — | off | P |
| pinKt | Pin-hole Kt | Net-section stress concentration factor at pin holes. Values below 1 are raised to 1. | — | 3 | P |
| uncertaintyMode | Uncertainty scope | `trajectory` (every pose) or `reference` (the tolerance reference pose only). | — | trajectory | P |

### 3.12 Wrench reconstruction card (Evaluation tab)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| wrenchEffort | Signed additional joint-side effort vector | Comma-separated, one value per drive in actuator order. Effort available beyond what the motion needs. | N·m or N | blank | no |

### 3.13 SolidWorks export card (Evaluation tab; moved into step 6)

| Id | Label | Meaning | Unit | Default | P |
|---|---|---|---|---|---|
| swName | Model name | Exchange file and model name. Blank = preset name. Characters outside `A–Z a–z 0–9 _ -` become `_`. | — | blank | no |
| swPose | Assembly pose | `start` (Motion start, From value) or `preview` (current viewer pose). | — | start | no |
| swLayerGap | Layer gap (mm) | Z gap between stacked bodies in CAD. | mm | 1 | no |
| swMarker | Drive marker diameter (mm) | Diameter of the drive-marker boss. Height is fixed at 0.5 mm. | mm | 2 | no |
| swResults | Include Studio results | Write `studioReference` and `verification`. | — | on | no |

### 3.14 Guided workflow controls (workflow.js)

| Id / class | Label | Meaning | Default |
|---|---|---|---|
| wfStudyList checkboxes | (one per study) | Studies run by *Run selected*. Stored in browser storage `ms.studies`. | Kinematics & inverse dynamics; Structural, sensitivity & Monte Carlo; Independent workspace |
| wfIncludeGa | Include GA in "Run all" | Adds the GA to *Run all studies*. | off |
| `.wfSwStep` | Repeat in SOLIDWORKS: Motion / Workspace / Structural (FEA) / Tolerance | Studies to request with *Build + run selected in SOLIDWORKS* (or *Download with requested studies*). | Motion only |

Viewer pose sliders (`poseRange<i>`, `poseNumber<i>`) are preview only. They never change analysis inputs.

---

## 4. Analyses and outputs

### 4.1 Overview

| Analysis | Run by | Function | Main output |
|---|---|---|---|
| Kinematics and inverse dynamics | *Motion only* / *Kinematics + dynamics only* / study `motion` | `evaluateMotion` → `inverseAt` | `lastRows` (one row per valid sample), charts, metrics |
| Full evaluation | *Evaluate all* / study `full` | `evaluateAll` | adds structural screening, sensitivity, Monte Carlo (`lastEval`) |
| Independent workspace | *Sample workspace* / study `workspace` | `sampleWorkspace` | `reachablePoints` |
| Euler–Lagrange method check | *Verify Euler–Lagrange & transmission* / study `method` | `runMethodCheck` | `methodRows` |
| Trajectory uncertainty | *Run uncertainty study* / study `trajectory` | `runTrajectoryUncertainty` | `trajectoryRows`, `trajectoryTrials` |
| Wrench reconstruction | *Reconstruct force / wrench* / study `wrench` | `runWrench` | `wrenchRows` |
| GA synthesis + Nelder–Mead | *Run GA* / study `ga` | `runGA` | new geometry, `lastGA` |

A sample whose closure or derivatives fail is excluded and counted as invalid. It is never replaced by an interpolated value.

### 4.2 Kinematics (positions)

| Mechanism | Method | Function |
|---|---|---|
| Open tree (presets and drawn) | Closed-form recursive forward kinematics from World along the parent tree. | `treeState` |
| Four-bar | Closed form: C is the intersection of the circle about B (radius coupler) and the circle about D (radius rocker), on the selected branch. No solution if the circles do not meet. | `solveFourBar` |
| Slider-crank | Closed form: B = r(cos q, sin q); C = (B_x + √(l² − B_y²), 0). No solution if l² < B_y². | `solveSliderCrank` |
| RCM | Closed form from the parallelogram relations DE = AB, CF = BG, FG = BC and the fixed angles. | `solveRCM` |
| Custom closed graph | Newton–Raphson constraint solver (below). | `solveGraph`, `graphNewton` |

**Newton–Raphson constraint solver (custom graphs).**

* Unknowns: x, y of every node that is neither ground nor the drive's moving node. The drive node is placed from the input angle.
* Residuals: rᵢ = |p_b − p_a| − Lᵢ for every link except the drive link (mm).
* Step: Gauss–Newton on JᵀJ Δ = −Jᵀr, with 1e−10 added to the diagonal. Backtracking line search halves the step down to 1/128 until the squared residual falls.
* Converged when max |rᵢ| < 1e−8 mm. Then the constraint Jacobian must have full column rank (pivot tolerance 1e−7), otherwise the pose is rejected as singular or under-constrained.
* At most 60 iterations.
* Continuation: from the nearest already-solved input on the same side of q0, in steps of at most 4°. More than 720 steps is an error ("Input range too large").
* Solutions are cached per input (cache cleared after 4000 entries or on any length change).

**Loop residual.** Four-bar: the larger error of |BC| − coupler and |CD| − rocker. Custom graph: final max |rᵢ|. Closed-form solvers: 0. Shown in the CSV as `loop_residual_mm`.

**Four-bar transmission angle.** μ = angle at C between CB and CD; reported as min(μ, 180° − μ). A sample with μ < 0.1° is flagged singular.

**RCM diagnostics.** J error = |J − (−BG, 0)|. Shaft-line error (`rcmDrift`) = perpendicular distance from the nominal centre to the shaft line. Segment error = how far J lies outside segment G–K, as a fraction of GH + HK (0 inside). CF–BG clearance = B_y − C_y.

### 4.3 Velocity and acceleration

| Mechanism | Method |
|---|---|
| Open tree | Exact recursion: ω and α add along revolute joints; prismatic joints add sliding, Coriolis (2v ω) and centripetal terms. |
| Closed loop, `analytic` (default) | Four-bar and slider-crank: solve the differentiated loop equations. RCM: rigid rotation of each parallelogram member. Custom graph: implicit differentiation of the bar constraints (exact least-squares solve, rejected if inconsistent). |
| Closed loop, `numeric` | Central differences of the position solution with h = 0.025° (first and second derivatives). |

For each body and the EE the solver builds the velocity Jacobian J (∂position/∂q, ∂angle/∂q). Then v = J q̇ and a = J q̈ + J̇ q̇ (closed loops: a = J q̈ + (∂J/∂q) q̇²).

Outputs per sample (EE): position (mm), velocity vx, vy (mm/s), speed |v| (mm/s), acceleration ax, ay (mm/s²), |a|, yaw (°), angular velocity.

**Jacobian metrics** (`jacMetrics`, J is the 2 × n EE translational Jacobian in mm per unit input):

| Drives | Metric | Definition |
|---|---|---|
| 1 | Velocity gain | \|J\| (mm/rad, or mm/m for a linear drive). Singular if < 1e−6. |
| ≥ 2 | Singular values s₁ ≥ s₂ | of J. |
| ≥ 2 | Condition number κ | s₁/s₂ (∞ if s₂ ≤ 1e−9). |
| ≥ 2 | Manipulability | s₁·s₂. |
| ≥ 2 | Isotropy | s₂/s₁. |
| Mixed rotary and linear drives | — | Not reported (units differ). |

### 4.4 Mass model and joint bores

Without joint bores each link is the shape of §2.5 with its centre of mass at mid-length: `comFrac` = 0.5.

**Joint bores** (`jointBores` on, rectangular links only; `shapeMassProps` → `applyBoreFeatures`). The layout comes from the exchange export (`segmentBoreFeatures`), so the mass model and the CAD use the same features:

* **Eye.** A link end that sits on a revolute joint of its body gets a semicircular eye of radius R = B/2.
  * Mass m_e = ρHπR²/2.
  * Centroid h = 4R/(3π) beyond the joint (x = −h at the start end, x = L + h at the far end).
  * Own inertia about its centroid: m_e R²/2 − m_e h².
* **Bore.** Every revolute joint on the segment centreline gets a through hole of diameter d = `pinDia`, radius r = d/2.
  * Modelled as negative mass m_b = −ρHπr² at the joint position x = fL.
  * Own inertia about its centre: −ρHπr²·r²/2.
  * This includes joints part-way along a link (RCM BG) and the slider block's pin.
* **Bar.** m_bar = ρLBH at x = L/2, own inertia m_bar(L² + B²)/12.

Then, with all items k (bar, eyes, bores):

* m = Σ m_k
* x_c = Σ m_k x_k / m, and **comFrac** = x_c / L
* Izz = Σ [I_k + m_k (x_k − x_c)²], about the centre of mass.

The eyes and bores are kept as point "lumps" for the beam models. If d ≥ B the features are not applied and a note is recorded. A ground pad gets a bore if it sits on a revolute joint and d is smaller than the pad size.

All three dynamics solvers (open tree, closed analytic, closed numeric) place each link's centre of mass at `comFrac` along it.

### 4.5 Inverse dynamics

Prescribed-motion inverse dynamics by virtual work (`inverseAt`), in SI. For drive i:

τᵢ = Σ_bodies [ m J_vᵢ · (a − g) + Izz J_ωᵢ α ] + m_p J_tip,ᵢ · (a_tip − g) − J_tip,ᵢ · F

where J_vᵢ is the column of the body's centre-of-mass velocity Jacobian, J_ωᵢ its angular column, m_p the payload and F the external force. Equivalently τ = M(q) q̈ + C(q, q̇) q̇ + G(q) − Q.

| Output | Definition | Unit |
|---|---|---|
| `jointTorques` (effort) | τ per drive | N·m or N |
| Mass matrix M | Mᵢⱼ = Σ (m J_vᵢ·J_vⱼ + Izz J_ωᵢ J_ωⱼ), payload included | SI |
| Gravity effort G | Gᵢ = −Σ m J_vᵢ · g | SI |
| External generalized effort Q | Qᵢ = J_tip,ᵢ · F | SI |
| Velocity-bias effort (CSV) | τ + Q − G − M q̈ | SI |
| Power | P = Σ τᵢ q̇ᵢ | W |
| Absolute power | Σ \|τᵢ q̇ᵢ\| | W |
| Mechanical energy throughput | ∫ Σ\|τᵢ q̇ᵢ\| dt over the motion | J |
| Estimated positive-drive input energy | ∫ Σ max(0, τᵢ q̇ᵢ)/ηᵢ dt | J |
| Encoder error | Σ \|J_k\|·res_k (per sample, `resErr`) | mm |
| Backlash error | Σ \|J_k\|·backlash_k (`backlashErr`) | mm |

The two energies are reported only when every sample is valid and the motion has non-zero duration (the input energy also needs 0 < η ≤ 1 for every drive). Integration is trapezoidal with each sample interval subdivided into 8 and the dynamics re-evaluated at the sub-points (`refinedIntegral`). Energy is mechanical, not electrical consumption.

**Actuator margin dashboard.** For each drive, output-side requirement vs rating:

* Effort limit = τ_rated · gear · η.
* Speed limit = rated speed / gear.
* Acceleration limit = rated acceleration / gear.
* Margin = 100 (limit − required)/limit, with required = peak |value| over the motion. Positive: reserve. Negative: rating exceeded. A zero or missing rating gives "Limit not specified".

**Directional force capacity** (`forceCapacity`). For the direction u at `forceDirection`, the extra force f along u that keeps every drive within τ_rated·gear·η, given τ_new = τ − (J_k·u) f. The report gives the minimum sampled upper bound. Torque only; not a structural rating.

**Transmission gains** (Methodology card). Tangential gain (single drive) = 1000/|J| (N per N·m). Directional gain per drive = 1/|J_k·u| (N per N·m, or N per N). Ideal, without ratings.

### 4.6 Structural screening (beam model)

Run by *Evaluate all*. Linear-elastic beam screening of every moving bar. Not FEA, not certification.

**Load mode** (`structLoadMode`):

* **Quasi-static** (default): accelerations and angular velocities and accelerations set to zero; drive efforts τ = G − Q. Loads: gravity, payload weight, external force.
* **Kineto-static**: the full inertial loads of the motion (d'Alembert forces m(g − a) and couples −Izz α) are included.

**Section** (rectangle): A = BH, I = HB³/12 (bending in the plane of motion), c = B/2. Hollow box: subtract Bᵢ = B − 2t, Hᵢ = H − t: A −= BᵢHᵢ, I −= HᵢBᵢ³/12. Disk links are skipped. The slider block is skipped.

**Stress**: σ = |N|/A + |M|·c/I (axial plus bending, absolute values added).

**Open trees** (`structuralOriginal`), equivalent cantilever from the link's root joint:

* Loads outboard of the link: all descendant bodies m(g − a) and −Izz α, and payload + F if the EE is outboard.
* The bar's own mass as a uniform load at the bar-centre acceleration; eyes and bores as point loads at their own accelerations.
* Stress evaluated at the root: M_root = W_b L/2 + Σ f_n x + P L + M_d − Izz α; N from the outboard resultant along the link.
* Tip deflection: |W_b L³/8 + Σ point-load terms + P L³/3 + (M_d − Izz α) L²/2| / (E I).
* Pin force: |own load + outboard load| at the root joint (revolute joints), assigned to the link and its parent.

**Closed loops** (`closedStructural`):

* Joint reactions from planar Newton–Euler equilibrium of every body, solved as one square linear system (`pinReactions`). Unknowns: two force components per pin, the drive couple, and for the slider a normal force and couple. RCM fixed-angle assemblies also carry internal moments.
* A pose is used only if the solution is unique, the residual is ≤ 1e−7·(1 + max load), and the solved drive torque matches the inverse-dynamics torque. Each row reports "(valid/total reaction poses)".
* Each bar is a beam between its end points. Bar mass is a linearly varying line load m(g − a(x))/L. Pin reactions, the EE load, eyes and bores are point loads. Couples are point moments.
* Rotational inertia not carried by the line mass and lumps is a uniform distributed couple −(Izz − I_beam)α/L, with I_beam from `beamModelIzz`.
* N, V, M are integrated in 80 steps. Deflection: curvature −M/(EI) integrated twice (trapezoidal), relative to the chord between the ends; the RCM shaft HK is measured from its root.

**Outputs** (Evaluation tab, *Preliminary beam structural screening*):

| Column | Definition | Unit |
|---|---|---|
| Mass | m (with bores if on) | kg |
| COM x, y | Centre-of-mass position at the last pose | mm |
| Izz | About the centre of mass | kg·m² |
| Stress | Peak σ over poses | MPa |
| Defl | Peak deflection over poses | mm |
| Bar SF | min over poses of yield/σ. Bar only; excludes joints. | — |
| Pin force | Largest resultant pin force on the link over poses | N |
| Pin-hole SF | See below | — |

**Pin-hole check** (`pinCheck`; not part of the beam model). At the link's peak pin force F, with t = H and d = `pinDia` (blank or 0: d = 0.4 B):

* bearing stress σ_b = F/(d·t);
* net-section stress σ_n = Kt·F/((B − d)·t), Kt = max(1, `pinKt`), default 3;
* pin-hole SF = yield / max(σ_b, σ_n).

If d ≥ B the SF is 0. Only for rectangular links.

The *Min safety factor* metric is the minimum of every bar SF and pin-hole SF. The *Minimum structural safety factor* chart plots, per pose, the minimum bar SF over links.

### 4.7 Independent workspace

`sampleWorkspace`. Each drive is sampled independently on a uniform grid of n points (n = `workspaceN`, default 15), n^d ≤ 20 000 combinations.

* Bounds: primary drive From–To; other drives the viewer slider bounds (±180°, or ±max(100, L) mm for prismatic); a drive's qLo/qHi override either.
* A combination is feasible if the position solves. Closed loops have one drive, so this is a 1-D sweep.
* Output: feasible EE points, count of feasible/total, and the convex-hull area (mm²) of the points. Not collision-checked; not the exact reachable area.

**Commanded trajectory convex-hull area** (metric) is the convex hull of the commanded EE path.

### 4.8 Tolerance parameters

`uncertaintySpecs` builds the parameter list used by sensitivity, Monte Carlo and trajectory uncertainty.

| Kind | Parameters | Tolerance (half-width) |
|---|---|---|
| geometry | Every link length, except ground links of a custom graph, the slider-crank guide and RCM HJ. | `tol` (mm) |
| geometry | Open tree: every link angle except the primary drive's (prismatic: offset). RCM: ∠ABC and ∠FGH. | `angleTol` (°); prismatic offset `tol` (mm) |
| drive | Per drive: encoder and backlash. | res/2 and backlash/2 (output units) |
| rcmSide | RCM: DE, BE, FG, CF lengths varied independently of their opposite sides. | `tol` (mm) |
| clearance | Per pin, x and y: open tree every non-fixed joint; four-bar pins A–D; slider-crank pins A–C; RCM pins A, D, E, B, C, F, G; custom graph both ends of every non-ground link. | radius `clearanceTol` (mm) |

Perturbed geometry is solved at the same primary input as the nominal (`uncertainGeometry`). RCM uses rigid-body closure of the compound bodies with pin offsets and side mismatches (`rcmClearancePose`, Newton with line search).

### 4.9 Sensitivity

At the reference input q_ref (`tolPose`, blank = To):

* central difference with h = 0.001 (lengths: min(0.001, L/10)) in the parameter's unit;
* ∂x/∂p, ∂y/∂p (mm per unit); |∂EE/∂p| = √((∂x/∂p)² + (∂y/∂p)²);
* Error = |∂EE/∂p| · tolerance (mm).

The table is sorted by Error. *Worst tolerance effect* (metric) is the largest Error.

### 4.10 Monte Carlo

`monteCarloReference`, run by *Evaluate all*.

* Trials N = `mcN` (default 1000), clamped to 1–10 000.
* Random stream: `seededRandom(mcSeed)` (a 32-bit mulberry-type generator), seed default 42.
* Each non-clearance parameter: uniform on [−tol, +tol].
* Each pin's clearance offset: uniform over the disk of radius c (angle 2πU, radius c√U); x and y share one draw.
* Tip error of a trial = |EE_perturbed − EE_nominal| at q_ref (mm). Trials that do not assemble are excluded and counted as invalid.

Statistics (`monteCarloStats`), over the n valid trials:

| Statistic | Definition |
|---|---|
| Mean | Σeᵢ/n |
| Std | sample standard deviation (n − 1) |
| RMS | √(Σeᵢ²/n) |
| 95th percentile | sorted e at index ⌊0.95 (n − 1)⌋ |
| Max | largest e |
| 95 % CI of the mean | mean ± 1.96·std/√n |
| 95 % CI of the 95th percentile | order statistics at indices round(0.95n − 1 ± 1.96√(0.0475 n)) |

The Evaluation text recommends about 1000 trials when fewer than 600 are valid (mean and 95th percentile then within about ±5 %).

### 4.11 Trajectory uncertainty

`runTrajectoryUncertainty`. Uses the same tolerance settings and seed.

* Scope `trajectory`: every nominal pose (all samples must be valid). Scope `reference`: q_ref only.
* Per pose, from central-difference sensitivities sᵢ (mm per unit) and tolerances tᵢ:
  * worst-case bound = Σ sᵢ tᵢ (mm);
  * linearized RMS = √(Σ (sᵢtᵢ)²/3) for uniform parameters; a clearance term uses /4 (disk variance r²/4 per axis).
* Monte Carlo: N trials. One set of perturbations per trial, held fixed across all poses (drive offsets included). Per pose: mean, std, 95th percentile, max tip error. Per trial: max and RMS tip error, change in hull area of the path, and RCM diagnostics (perpendicular shaft error to the nominal J, baseline-intersection offset and drift).

### 4.12 Euler–Lagrange method check

`runMethodCheck` / `explicitEL`. An independent second computation of the efforts.

* ∂M/∂q_k by central differences of the mass matrix, step 1e−5 (SI coordinate units).
* Christoffel matrix: Cᵢⱼ = Σ_k ½ (∂Mᵢⱼ/∂q_k + ∂Mᵢ_k/∂qⱼ − ∂Mⱼ_k/∂qᵢ) q̇_k.
* τ_EL = M q̈ + C q̇ + G − Q.
* Reported per pose: C, τ_EL, the virtual-work τ, `EL_max_difference` = maxᵢ |τ_EL,ᵢ − τᵢ| (SI), closure residual, transmission gains.

### 4.13 Wrench reconstruction

`runWrench` / `wrenchAt`. Only for 2 or 3 drives (square task Jacobian).

* Solves Jᵀ w = τ_add, with τ_add the entered effort vector. 2 drives: w = (Fx, Fy). 3 drives: w = (Fx, Fy, Mz), with the angular column scaled by 0.1 m for conditioning.
* Condition estimate: ∞-norm of the scaled matrix times ∞-norm of its inverse; poses above 1e8 are excluded as ill-conditioned.
* Outputs per pose: Fx, Fy (N), Mz (N·m), |F|, direction (°), condition, residual, and *within ratings* = every |τ_motion + τ_add| ≤ τ_rated·gear·η.
* w is the wrench exerted by the mechanism. It is not the maximum force capacity.

### 4.14 Objective function (targets)

`objectiveTerms`. Evaluated over all n samples of the current motion (kinematics and velocities only).

F = w1·Ê_path + w2·Ê_vel + w3·Ê_orient + w4·Ê_ws + w5·Ê_loop + w6·Ê_coll + w7·Ê_constr

**Weights.** The entered weights (blank = 1, negative = 0) are divided by their sum, so the wᵢ used always sum to 1. This rescales F by a constant and does not change which design wins.

**Dimensionless terms** (checkbox `normTerms`, on by default). Each term Ê is the error E below divided by a reference scale:

| Scale | Value | Divides |
|---|---|---|
| L_ref | Sum of link lengths (ground links of a closed mechanism excluded) | E_path, E_ws, E_loop, E_coll, RCM J error, prismatic joint-limit violation |
| V_ref | Target speed √(tvx² + tvy²) if set; else ω·L_ref (rotary primary drive) or the commanded speed (linear); 1 if that is zero | Δvx, Δvy |
| W_ref | Target angular rate \|tw\| if set; else ω in °/s (rotary primary drive), 1 for a linear one or if zero | Δω |
| 180° | Fixed | E_orient, revolute joint-limit violation |

The RCM clearance and segment penalties are already dimensionless and are not divided. During a GA run the scales are taken once from the starting design and held fixed for every candidate and the Nelder–Mead step, so a candidate cannot lower its score by growing its links. With the box off, Ê = E (native units, the behaviour before 2026-12-15); a project saved before then loads with the box off, so it reproduces its earlier GA result.

| Term | Definition | Unit |
|---|---|---|
| E_path | Point mode: distance from (tx, ty) to the EE at the **matched input** q* (below). Path modes: path error. Combined: both added. | mm |
| Path error | EE path and target path each resampled to 90 points by arc length; mean point-to-point distance. `either`: the smaller of forward and reversed target order. | mm |
| E_vel | At the matched input q* in point/combined mode (else the last sample): √(Δvx² + Δvy² + Δω²), blank components omitted. Mixed mm/s and °/s. | mixed |
| E_orient | \|wrap(yaw − tyaw)\| at the matched input q* (point/combined; else the last sample), if tyaw is set. | ° |
| E_ws | Mean over samples of the EE's distance outside the X and Y bounds (summed per axis). | mm |
| E_loop | Mean \|loop residual\|. | mm |
| E_coll | Mean over samples of Σ max(0, (Bₖ + Bₗ)/2 − distance between link centrelines), for non-adjacent links (slider-crank guide excluded). Projected planar check. | mm |
| E_constr | Mean joint-limit violation (qLo/qHi). RCM: plus (max(0, 1 − CF–BG clearance))² + 10⁵·(segment error)² per sample, plus RMS(J error) + 0.5·max(J error). | mixed |

**Matched input q\* (point and combined modes).** Start from the sample k nearest to (tx, ty); then Gauss–Newton on the input q, restricted to [q_(k−1), q_(k+1)], using the exact kinematics: q ← q − (p(q) − t)·p′/|p′|², with p′ = dp/dq = (tip velocity)/(input rate), one kinematics evaluation per step (finite difference only if the input is not moving); at most 8 steps; a step is kept only if it reduces the distance. Reasoning: matching only at the analysis samples made a design that meets the target state one sample early or late an isolated local minimum (errors of whole sample steps); a continuous q* turns these into one smooth valley. The result is never worse than the nearest sample, and costs no measurable GA time (VERIFICATION.md §3.4).

Hard feasibility (candidate rejected regardless of weights): any sample that does not assemble; RCM with J locked and J error > 1e−6 mm or segment error > 1e−9. Rejected candidates score ∞ (1e12 in `objective()`). *Inspect objective* prints, per term, the raw value, its scale, the dimensionless value and the weighted contribution, plus the entered and normalised weights.

### 4.15 GA synthesis and Nelder–Mead refinement

`runGA`. Design variables are chosen in the Optimize table (`paramList`):

| Mechanism | Variables offered |
|---|---|
| Open tree | Every link length; every link angle or offset except the primary drive's. |
| Four-bar | Crank, coupler, rocker lengths and ground pivot spacing. |
| Slider-crank | Crank radius, connecting rod length, slider body length. |
| Custom graph | Every non-ground link length. |
| RCM | AB, AD, BC, BG, GH, HK lengths; ∠ABC; ∠FGH only when J is unlocked. |

**GA** (stochastic, no global-optimum guarantee):

1. Initial population: P candidates uniform in the bounds (seed `gaSeed`). Candidate 0 is the current design if it lies within the bounds.
2. Each candidate is scored with F (§4.14). With J locked, the RCM geometry is re-derived for each candidate.
3. Generations 0 … G are scored (G + 1 evaluations of the population).
4. Elite: the best max(2, ⌊P/5⌋) are kept.
5. Children: two random elites; BLX-α (x_min − α d + U(1 + 2α) d, α = 0.5, clamped to bounds) or the average per variable.
6. Mutation: with probability `mutRate`, every variable of the child moves by U(−1, 1)·`mutScale`·(max − min), clamped.

**Nelder–Mead refinement** (default on):

* Starts from the GA best. Initial simplex: each variable stepped by 5 % of its range (inward at a bound).
* Reflection −1, expansion −2, contraction ±0.5, shrink 0.5. Points clamped to bounds; same objective and feasibility rules.
* Stops after max(200, 80 n) evaluations or when the simplex size (relative to each range) is below 1e−10.

The winner is applied only if it is feasible and its motion evaluates; otherwise the original geometry is restored. The report gives evaluations, rejected candidates, terms, initial → optimized values, the seed, the refinement gain and a *BOUND WARNING* for variables within 1e−6 of a bound. *Revert last GA geometry* restores the selected variables. *Save GA starting project* saves the pre-GA project for exact reproduction.

### 4.16 Evaluation metrics (Evaluation tab)

| Id | Label | Definition | Unit |
|---|---|---|---|
| mWs | Commanded trajectory convex-hull area | Convex hull of EE samples. | mm² |
| mPath | Target position / path error | Point error (point mode) or path error. | mm |
| mTau | Peak primary effort | max \|τ₁\|. | N·m or N |
| mSF | Min safety factor (bars and pin holes) — mode | Min bar SF and pin-hole SF (Evaluate all). | — |
| mCond | Min transmission angle / Min velocity gain / Max condition | Four-bar: min μ (°). One drive: min gain (mm/rad). Several: max κ. | varies |
| mManip | Manipulability | Mean s₁s₂ over samples (several drives). | — |
| mEnergy | Mechanical energy throughput | ∫Σ\|τq̇\|dt. | J |
| mMC | Mean tolerance error | Monte Carlo mean tip error. | mm |
| mRCM | Max J (RCM) error / Nominal shaft error | RCM only. | mm |
| mSens | Worst tolerance effect | Largest sensitivity Error. | mm |

---

## 5. Exported and saved files

### 5.1 Exchange file (`<name>.msx.json`)

Written by `swExchange()` (index.html) and extended by `sw_verification.js`. Produced by *Download exchange file*, the guided CAD buttons, or sent to the add-in in SOLIDWORKS.

**Top level**

| Field | Content | Unit |
|---|---|---|
| `schema` | `"mechanism-studio.solidworks-exchange"` | — |
| `version` | 1 | — |
| `created` | ISO time | — |
| `name` | Model name (sanitized) | — |
| `preset` | Internal preset name, e.g. `Four-Bar`, `Double-Parallelogram RCM`, `Custom Multi-loop`, `Custom Parent-Child Tree`, `3R planar` | — |
| `family` | `Open-loop` or `Closed-loop` | — |
| `units` | `{length:"mm", mass:"kg", angle:"rad", time:"s"}` | — |
| `pose` | `{mode, primaryInput, primaryUnit}`: export pose (`start` or `preview`) and the primary input in **UI units** (° or mm) | ° or mm |
| `materials` | Map name → `{density, elasticModulus, yieldStrength}`. Steel is always included (payload). | kg/m³, Pa, Pa |
| `bodies` | Rigid bodies (below) | — |
| `joints` | Joints (below) | — |
| `drives` | Drives (below) | — |
| `endEffector` | `{body, p}` | p in mm |
| `payload` | `{massKg}` | kg |
| `gravity` | [gx, gy] | m/s² |
| `externalForce` | [Fx, Fy] | N |
| `motion` | `{duration, samples, primaryStart, primaryEnd}`; start and end in **UI units** | s, —, ° or mm |
| `build` | `{layerGapMm, driveMarkerDiameterMm, driveMarkerHeightMm: 0.5}` plus `jointBores: true, boreDiameterMm` when bores are on | mm |
| `warnings` | Text warnings (shape substitution, locked joints, mobility count, bores, incomplete motion) | — |
| `studioReference` | `{columns, rows}` summary table, or null without results | see below |
| `verification` | Full Studio results (§5.2), only when results are included | — |
| `requestedStudies` | SOLIDWORKS studies to run after *Build from file…* (`motion`, `workspace`, `structural`, `tolerance`); set by the guided workflow | — |

**Body** (`bodies[]`)

| Field | Content |
|---|---|
| `id` | Open tree: `ground`, `L<i>` (a fixed link merges into its parent's body). Four-bar: `Crank`, `Coupler`, `Rocker`, `ground`. Slider-crank: `Crank`, `Rod`, `Slider`, `ground`. RCM: `ABC`, `DE`, `BEG`, `CF`, `FGHK`, `ground` (AD). Custom graph: `E<k>`, `ground`. |
| `name` | Display name. |
| `ground` | true for the fixed body. |
| `segments` | One per link segment (below). |
| `pads` | Ground pads at ground pivots (below). |
| `expectedMassKg` | Studio mass of the body (sum of segment masses; 0 for ground). |

**Segment** (`bodies[].segments[]`)

| Field | Content | Unit |
|---|---|---|
| `label` | Link name (RCM: AB, DE, BE, BC, BG, CF, FG, GH, HK) | — |
| `a`, `b` | End points (joint centres) at the export pose | mm |
| `length` | \|b − a\| | mm |
| `width` | B | mm |
| `thickness` | H | mm |
| `material` | Material key | — |
| `shape` | `rect`, `disk` or `hollowBoxOpen` | — |
| `massKg` | Studio mass of the segment (`shapeMassProps`) | kg |
| `eyes` | [eye at a, eye at b], booleans. Only with joint bores. | — |
| `bores` | List of `{p, d}`: bore centre and diameter. Only with joint bores. | mm |

**Pad** (`bodies[].pads[]`): `{p, size, thickness, bore?}`. A square ground block at a ground pivot that has no ground segment. Open tree: size max(12, 3B) mm, thickness H of the attached link. Slider-crank: one pad at A, size max(12, 3B_crank), thickness of the guide. Custom graph: size 12 mm. `bore` is the bore diameter (mm), with joint bores on, at a revolute joint, when d < size.

**Joint** (`joints[]`)

| Field | Content |
|---|---|
| `id` | `J1`, `J2`, … |
| `type` | `revolute` or `prismatic` |
| `a`, `b` | Body ids. Open tree: parent, child. Closed loops: ground first where present. |
| `p` | Joint point (mm) |
| `dir` | Unit slide direction (prismatic), else null |
| `locked` | true for a passive (held) open-tree joint |
| `lockPoint` | Point for the add-in's Lock mate: the child's tip (revolute) or the joint point (prismatic), mm; else null |

Closed loops other than the slider-crank get a revolute joint wherever segment end points of different bodies coincide. The slider-crank joints are explicit (A, B, C revolute; slider–ground prismatic along X). A planar mobility count 3(bodies − 1) − 2·joints ≠ 1 adds a warning (parallelograms are expected to give one).

**Drive** (`drives[]`)

| Field | Content | Unit |
|---|---|---|
| `joint` | Joint id | — |
| `kind` | `rotary` or `linear` | — |
| `speed` | Initial velocity | rad/s or m/s |
| `accel` | Constant acceleration | rad/s² or m/s² |
| `start` | Coordinate at the export pose. Open tree: the drive's joint coordinate. Closed loop: absolute angle of the first segment. | rad or m |
| `moving`, `relativeTo` | Body ids | — |
| `name` | Link name | — |

**studioReference**: columns `time_s`, `primary_input` (UI units), `drive<k>_effort_SI`, `ee_x_mm`, `ee_y_mm`, `ee_speed_mm_s`; one row per valid sample.

### 5.2 Verification section (`verification`)

Built by `window.swVerification()` when the exchange file includes results. Empty except for `version` and `created` if no motion has been run.

| Field | Content |
|---|---|
| `version`, `created` | 1; ISO time |
| `motion` | Full motion table (below) |
| `structural` | Beam section forces at every pose (below); `structuralError` if it failed |
| `workspace` | Sampled workspace, or null if not sampled |
| `tolerance` | Tolerance variants (below); `toleranceError` if it failed |

**motion**

* `columns`: `time_s`, `primary_input`, then per drive k: `q<k>`, `qd<k>`, `qdd<k>`, `effort<k>`, then `ee_x_mm`, `ee_y_mm`, `ee_vx_mm_s`, `ee_vy_mm_s`, `ee_ax_mm_s2`, `ee_ay_mm_s2`, `ee_speed_mm_s`, `power_W`, `abs_power_W`. Drive coordinates are SI (rad or m).
* `rows`: one per valid sample.
* `signs`: per drive, +1 (−1 only for the unlisted fixed-RCM variant).
* `drives`: `{link, name, type: rotary|linear, unit: rad|m}`.
* `energyJ`: mechanical energy throughput (null unless *Evaluate all* was run).
* `incomplete` (added by the exchange wrapper): `{valid, planned, continuousFrom, continuousTo}` when some samples do not assemble. The add-in then refuses SOLIDWORKS studies; the guided workflow refuses to request them.

**structural**

* `model`: `open` or `closed`. `mode`: always `kineto` (SOLIDWORKS loads come from Motion reactions, which include inertia). `studioDisplayMode`: the UI setting.
* `units`: x, p, B, H in m; N, V in N; M in N·m; stress in Pa; deflection in mm.
* `studio[]`: Studio's table values per link: `stressPa`, `deflectionMm`, `safetyFactor`, `bendingPa`, `axialPa`.
* `poses[]`: `{t, q, segments[]}`. Each segment: `name`, `skip` (disk, slider block, zero section), `p`, `end`, `B`, `H`, `peakStressPa`, `stations` = 41 rows `[x, N, M, V]` (40 intervals), `deflectionMm` (kineto UI mode only).
* Closed loops use the same load model as §4.6. Open trees give the cantilever section forces at every station (loads outboard of x; a bore at the section counts as inboard).

**workspace**: `columns` (`joint<i>_deg` or `_mm`, `ee_x_mm`, `ee_y_mm`), `drives`, `rows`.

**tolerance**

| Field | Content |
|---|---|
| `referenceInput`, `referenceTime` | q_ref (UI units) and its time (s) |
| `nominalEe` | Nominal EE at q_ref (mm) |
| `specs[]` | `{label, kind, tol, unit, cad}`; `cad` = `perturbed design` (geometry), `input offset` (drive), `not reproducible in CAD` (clearance, rcmSide) |
| `sensitivity[]` | `{param, dx, dy, errMm}` |
| `monteCarlo` | `{seed, mean, max, p95, n}` from Studio's Monte Carlo |
| `variants[]` | `one-at-a-time`: each geometry tolerance at +tol. `monte-carlo`: the first 10 trials of the same random stream, geometry components only. `input-offset` (closed loops): q_ref ± each drive tolerance. Each with `values`, `expectedEe` (mm), and for geometry variants a complete perturbed `exchange` file. |

### 5.3 Results exports

| File | Produced by | Content |
|---|---|---|
| `mechanism_analysis.csv` (prefixed `supplied_rcm_` or `3r_planar_` for those presets) | *Export CSV* / *CSV* | One row per requested sample (`valid` = 0 rows kept, empty). Columns: sample, valid, primary_input, input_unit, time_s, ee_x/y_mm, yaw_deg, vx/vy_mm_s, ax/ay_mm_s2, signed/absolute_power_W, loop_residual_mm, transmission_angle_deg, RCM columns, jacobian_condition, velocity_gain, singular, mass matrix / gravity / velocity-bias / external effort (SI, JSON), ee_angular_velocity_deg_s, additional_force_direction_deg, additional_force_upper_N, estimated_positive_drive_power_W, per drive position/velocity/acceleration/effort/absolute effort/power, per link angle, angular velocity and acceleration (°, °/s, °/s²). |
| `sampled_workspace.csv` | *Export points CSV* | Drive values and EE x, y. |
| `method_verification.csv` | *Export verification CSV* | `methodRows` (§4.12). |
| `trajectory_uncertainty.csv` | *Export pose uncertainty* | Per pose: bounds, RMS, MC mean/std/p95/max, sensitivities. |
| `trajectory_trials.csv` | *Export trial statistics* | Per trial statistics. |
| `force_wrench_reconstruction.csv` | *Export reconstruction CSV* | `wrenchRows` (§4.13). |
| Chart PNGs | *Export PNG* | `workspace_plot`, `velocity_profile`, `acceleration_profile`, `torque_profile`, `power_profile`, `jacobian_condition`, `safety_factor`, `monte_carlo_histogram`; `joint_<i>_effort.png`; `mechanism_pose.png` (viewer). |

**Export results (Studio + SOLIDWORKS)** in step 6 collects the CSVs and PNGs above, `sampled_workspace.png`, `project.json`, and `solidworks_vs_studio_<quantity>.png` comparison charts. In SOLIDWORKS they go to the results folder (one subfolder per mechanism). In a browser they go to a chosen folder (File System Access API) or are downloaded as `<mechanism>_<file>`.

### 5.4 Project file (`mechanism-studio-project.json`)

Written by *Save project* (`projectSnapshot`), read by *Load project* (`validateProject`, `applyProject`).

| Field | Content |
|---|---|
| `schema` | `"mechanism-studio-project"` |
| `version` | 1 |
| `family` | `Open-loop` or `Closed-loop` |
| `choice` | Preset option value: `3R planar`, `2R planar`, `Four-Bar`, `Slider-Crank`, `RCM supplied`, `Custom drawn` |
| `links` | Link rows (§2.5 properties plus actuator keys of §3.8). At most 100. |
| `lock` | J lock state (boolean) |
| `graph` | Custom closed graph `{points, edges, ground, free, ee, eeEdge, q0, loops}` or null |
| `nodes`, `edges`, `path` | Sketch nodes `{x, y, type}`, sketch edges, target path points |
| `fields` | Every `projectFields` input (strings; checkboxes as booleans) |
| `opt` | Design-variable rows `{key, on, min, max}` |
| `archive` | Last GA `{data, report, undo}` or null |

Loading validates every field, restores the settings and geometry, and clears results. Analyses must be run again. *Save GA starting project* writes the same format as `mechanism-studio-ga-start.json`.

---

## 6. Guided workflow

`workflow.js` adds a step bar over the existing page. It reuses Studio's cards and functions; file formats are unchanged. *Show all panels* switches to the classic layout; the choice is stored (`ms.guided`, default guided).

### 6.1 Steps

| Step | Name | Cards shown | Middle tab | What it does |
|---|---|---|---|---|
| 1 | Define | "How do you want to define the mechanism?", Mechanism definition, Sketch card (Custom drawn) | Topology | Six choices: Preset · open chain; Preset · closed loop; Draw · open tree; Draw · closed loops; Open saved project; Already have a CAD export? (points to *Build from file…*). A checklist guides drawing. *Next* builds a sketch; it refuses to continue without links. |
| 2 | Links | Links & materials | Topology | Link table; apply one material or section to all links. |
| 3 | Motion | Motion, Loads | Actuators | Range, commands, secondary drives, payload, force, gravity. |
| 4 | Target (optional) | Target & optimization | Optimize | Target and GA variables; *Inspect objective*. Skip to analyse the current design. |
| 5 | Studies | Studies, Tolerance & uncertainty settings | Evaluation | Run studies (below). |
| 6 | CAD | CAD & SOLIDWORKS (contains the SolidWorks export card) | Evaluation | Build CAD or download the exchange file; request SOLIDWORKS studies; export results; SOLIDWORKS log and comparison table. |

Every step card has a *⬈ CAD* button (build CAD now, no studies). The footer has Back, a run button (*Run motion* in steps 1–4, *Run selected* in step 5, *Run all studies* in step 6), *Build CAD* / *Download CAD file*, and Next (Done in step 6).

Step markers: step 1 is done when links exist; step 5 is done when any study is done; other steps are done when they are before the current step.

### 6.2 Studies (step 5)

| Id | Title | Runs | SOLIDWORKS counterpart | Applies to |
|---|---|---|---|---|
| motion | Kinematics & inverse dynamics | `evaluateMotion` | motion | all |
| full | Structural, sensitivity & Monte Carlo | `evaluateAll` (includes motion) | motion, structural, tolerance | all |
| workspace | Independent workspace | `sampleWorkspace` | workspace | all |
| method | Method verification | `runMethodCheck` (runs motion first if needed) | Studio only | all |
| trajectory | Trajectory uncertainty | `runTrajectoryUncertainty` | Studio only | all |
| wrench | Force / wrench reconstruction | `runWrench` | Studio only | 2 or 3 drives |
| ga | GA optimization (optional) | `runGA` | Studio only | at least one design variable selected |

*Run* runs in Studio. *+ SOLIDWORKS* runs in Studio, then builds the CAD model and requests the counterpart studies. *Run all studies* runs every applicable study (GA only if *Include GA in "Run all"*). When `full` is selected, `motion` is dropped (it is included). GA always runs first, because it changes the geometry.

### 6.3 Status and "out of date" logic

Each study shows a chip: **done**, **out of date**, or **not run**.

* A study becomes **done** when it completes in the workflow, or when its results exist (`has()`), for example after running it from the classic panels.
* Running `full` also marks `motion` done.
* Running the GA marks every other study **out of date**, because the geometry changed.
* Any change that calls Studio's `invalidateResults()` (geometry, materials, loads, motion, structural mode, joint bores, pin diameter with bores on, and most other design inputs) marks every study **out of date**. The results themselves are cleared.
* Loading a preset, building a sketch or loading a project clears all study states (**not run**).
* Changing only tolerance settings (`tol`, `mcN`, `tolPose`, `clearanceTol`, `angleTol`, `mcSeed`, `resolution`, `backlash`, `pinDia` without bores, `pinKt`) keeps the motion results. Studio shows a "tolerance settings changed" notice instead, and clears the trajectory uncertainty. These changes do not set the workflow chip to out of date.
* Actuator ratings (`tau`, `speed`, `accel`, `gear`, `eff`) refresh the dashboard without invalidating results.
* Target, GA and display settings do not invalidate results.

### 6.4 CAD and SOLIDWORKS (step 6)

* The exchange file is built with `swCollect()` and `requestedStudies` set to the chosen studies.
* A requested study is refused until its Studio results exist (motion, workspace, structural, tolerance sections of `verification`).
* Requests are refused when `verification.motion.incomplete` is set; *Build CAD only* still works.
* In SOLIDWORKS the file is posted to the add-in (`{type:'build', exchange, verify}`). Standalone, it is downloaded and opened later with *Build from file…*.
* The add-in reuses an unchanged CAD model (same design fingerprint) and rebuilds a changed one.
* The comparison table shows a verdict (*agree* or *DISAGREE* against the add-in's acceptance limits), per-study status, per-quantity maximum differences, and Studio-vs-SOLIDWORKS profile charts.

---

## 7. Glossary

| Term | Definition |
|---|---|
| Acceptance limit | The largest Studio–SOLIDWORKS difference the add-in accepts for a quantity (see `docs/TECHNICAL.md`). Exceeding one gives DISAGREE. |
| Backlash | Output-side lost-motion span of a drive. Tolerance model: uniform ±backlash/2. |
| Bar SF | Yield strength divided by the peak beam stress of a bar. Excludes joints. |
| Body | A rigid body in the exchange file: one or more link segments that move together (a fixed-angle group or a link with fixed children). |
| Bore | A through hole of the pin diameter at a revolute joint (joint bores on). Modelled as negative mass. |
| BLX-α | Blend crossover: a child value drawn uniformly from the parents' interval extended by α times its width on each side (α = 0.5). |
| Closed loop | A mechanism with at least one geometric cycle; one independent drive. |
| comFrac | Centre-of-mass position as a fraction of the link length from its start point. 0.5 without joint bores. |
| Condition number κ | s₁/s₂ of the EE Jacobian. High κ means near loss of rank (near singularity). |
| Convex-hull area | Area of the smallest convex polygon around a set of EE points. An approximation of workspace size. |
| Design fingerprint (design hash) | Computed by the add-in (`CadCache.DesignHash`): the first 8 bytes, in hex, of SHA-256 over a builder version string plus the exchange file without `verification`, `requestedStudies`, `studioReference` and `warnings`. Same design ⇒ same fingerprint. Stored as `design.hash` in the CAD folder and as `designHash` in `verification_report.json`; the manufacturing release requires all to match. Bore fields are omitted when bores are off, so older designs keep their fingerprint. |
| Directional force capacity | Extra EE force in a chosen direction the drives can carry within their ratings. Torque-only. |
| Drive (actuator) | A joint with prescribed motion (Servo or Motor). |
| Effort | Generalized drive force: torque (N·m) for rotary, force (N) for linear. Signed. |
| Encoder resolution | Output-side step of a drive's position sensor. Tolerance model: uniform ±res/2. |
| End effector (EE) | The output point (§2.4). |
| Euler–Lagrange check | Second computation of drive efforts from M, C (Christoffel) and G, compared with the virtual-work result. |
| Exchange file | `.msx.json`; the Studio-to-SOLIDWORKS design and results file (§5.1). |
| Eye (eye end) | Semicircular end of radius B/2 on a link end at a revolute joint (joint bores on). |
| Held joint | A passive open-tree joint kept at its table value. Same as *locked* in the exchange file. |
| Inverse dynamics (prescribed motion) | Efforts computed from a given motion. No forward integration of the equations of motion. |
| Kineto-static | Static equilibrium that includes d'Alembert inertia forces and couples of the motion. Structural load mode `kineto`. |
| Kt | Net-section stress concentration factor in the pin-hole check. Default 3 (open hole). |
| Loop residual (closure) | Remaining error in loop-closure constraints at a solved pose (mm). |
| Manipulability | s₁·s₂ of the EE Jacobian. Unit-dependent. |
| Mechanical energy throughput | ∫Σ\|τq̇\|dt. Not electrical energy. |
| Monte Carlo | Repeated random sampling of all tolerances; reports statistics of the tip error. |
| Nelder–Mead | Derivative-free simplex search; used here, bounded, to refine the GA result. |
| Open tree (open loop) | A mechanism whose links form a tree from World; each driven joint has its own coordinate. |
| Pad | A ground block at a ground pivot in the exchange file. |
| Passive joint | A joint without a drive (actuation *No*). |
| Pin-hole SF | Yield strength divided by the larger of bearing and Kt-scaled net-section stress at the peak pin force. |
| Primary drive | The first driven joint; its range defines the sweep. |
| Quasi-static | Static equilibrium without inertia: accelerations set to zero. Structural load mode `static` (default). |
| RCM | Remote centre of motion: the tool shaft line passes through a fixed point J = (−BG, 0) for every input. |
| Reference input (tolerance) | Primary input at which tolerance effects are measured (`tolPose`, default To). |
| Segment | One straight bar between two joint centres in the exchange file. |
| Sensitivity | Change of EE position per unit change of one parameter (central difference). |
| Singular pose | A pose where the EE Jacobian loses rank (gain or s₂ below 1e−6) or, for the four-bar, μ < 0.1°. |
| Stale / out of date | A study whose inputs changed after it ran (§6.3). |
| Studio | The browser application (`Studio/index.html`). |
| Transmission angle μ | Four-bar: acute angle between coupler and rocker at C. Small values mean poor force transmission. |
| Validation | Checking whether the model matches the physical mechanism. Not covered by Studio or the add-in; requires physical tests. |
| Velocity gain | \|J\| for a single drive: EE speed per unit input rate (mm/rad). |
| Verification | Checking whether the model's equations are solved correctly (ASME V&V 10/20). Here: Studio results against SOLIDWORKS Motion and Simulation, and against independent calculations, for the same ideal model. |
| Virtual work | The method used for drive efforts: inertial, gravity and external loads projected through the Jacobians. |
| Wrench reconstruction | Solving Jᵀw = τ for the EE force (and moment) a given extra drive effort produces. |

---

## 8. Discrepancies found

Differences between the code and `docs/TECHNICAL.md` (or the in-app Guide text). This page follows the code. Items 1–5 were corrected in TECHNICAL.md on 2026-12-15; items 6–10 are still open.

1. **Exchange units.** TECHNICAL.md gives the exchange-file units as mm, kg, rad, s. In the code, `pose.primaryInput`, `motion.primaryStart` and `motion.primaryEnd` are in UI units (° for rotary, mm for open-chain linear drives). Linear drive `speed`, `accel` and `start` are in m/s, m/s² and m, not mm. `verification.structural` uses m, N, N·m and Pa; `verification.workspace` uses ° or mm.
2. **Drive field name.** TECHNICAL.md lists drive "acceleration"; the field is `accel`.
3. **Structural load mode in the comparison.** TECHNICAL.md lists the SOLIDWORKS structural comparison as "quasi-static or kineto-static". The exported section forces are always kineto-static (`mode: "kineto"`), whatever the UI setting, because SOLIDWORKS loads come from Motion reactions. Studio's on-screen default is quasi-static; the UI mode only changes `studioDisplayMode` and the `studio[]` summary values.
4. **Monte Carlo variants.** TECHNICAL.md says SOLIDWORKS builds "Monte Carlo trials with Studio's random stream". Only the first 10 trials (`monteCarloVariants` default 10) are exported as CAD variants, with geometry components only; Studio's own statistics use `mcN` trials (default 1000).
5. **Pin hole diameter "required".** TECHNICAL.md says the pin hole diameter is required with joint bores on. The code does not block: with bores on and no diameter, the exchange file is written without bores plus a warning, and the mass model shows a note. Without bores, a blank diameter means 40 % of the bar width in the pin-hole check (not mentioned in TECHNICAL.md).
6. **Sketch node types.** The in-app Guide says right-click or double-click cycles revolute → prismatic → fixed for drawn mechanisms. Open-tree sketches ignore node types (every joint becomes revolute), and closed-graph sketches refuse prismatic nodes.
7. **Start-up preset.** The script initialises `currentPreset = '2R planar'`, but start-up loads the first list entry, **3R planar**. The HTML defaults for From/To/Samples (0/180/91) and ω (2.513274) are overwritten by the preset at start-up.
8. **Unreachable RCM variant.** The code keeps a second RCM model (`fixedRCM()`, input 180° − q, drive sign −1 in the exchange and verification tables). The preset list offers only "RCM — ABDE / BCFG", so this path, and the −1 entry of `motion.signs`, cannot be reached from the UI. TECHNICAL.md does not mention it.
9. **Tolerance changes and the workflow chips.** The workflow states that results go stale when inputs change. Tolerance-only inputs do not call `invalidateResults()`, so the study chips stay *done* while Studio shows its own "tolerance settings changed" notice.
10. **`gaRefine` not saved (code note).** The *Local refinement after GA* checkbox is not in `projectFields`. A saved project does not record whether refinement was used, and a loaded project runs with whatever the checkbox currently shows (on by default). The GA report does state whether refinement ran.
