# Historical experiment retests

## 2026-11-30 · Rigid contact

Scenes, loading, timesteps and acceptance criteria follow the original protocols. The native CPU engines are MuJoCo 4.0.1 and SuperDex 1.0.1 FP64. Contact-response runs retain the original UniLab 1.3.3 / UniSim 1.7.12 task wrappers. The results below come from independent rescoring of native trajectories.

| Task | Tested version | Retest result |
| --- | --- | --- |
| Static normal-load response | MuJoCo 4.0.1, SuperDex 1.0.1 | 7/12 static passes. On five shared cases MuJoCo passed 2/5 and SuperDex passed 3/5 |
| Transient response | MuJoCo 4.0.1, SuperDex 1.0.1 | 3/9 joint passes. The low-impedance MuJoCo configuration passed at all three steps |
| Mass and size transfer | MuJoCo 4.0.1, SuperDex 1.0.1 | 1/30 static and 0/30 joint passes |
| Response repeatability and cost | MuJoCo 4.0.1, SuperDex 1.0.1 | Nine repeats for each of three configurations. 9/27 joint passes |
| SuperDex damping ablation | SuperDex 1.0.1 | 1/6 static, 1/6 transient and 0/6 joint passes |
| Two-sphere elastic impact | MuJoCo 4.0.1 | 18 cases. 18/18 pass the final-state tolerances |
| Two-sphere contact stiffness | MuJoCo 4.0.1 | 18 new runs, nine reused. 24/27 final-state passes, 2/27 joint final-state and overlap passes |
| Two-sphere contact phase | MuJoCo 4.0.1 | 27 new runs, nine reused. 30/36 final-state passes, 14/36 joint final-state and overlap passes |

A joint response pass requires both the original static and transient checks. The three transfer configurations use fixed settings under new masses and sizes, with the original synthetic stiffness and damping targets. The retest reproduced the original zero joint passes and retains indentation, force plateaus and transient errors for each case. Eight historical PhysX static and transient cases await retesting on their Isaac Sim worker path.

Across the three impact cohorts, the 63 new runs exactly match the historical trajectory file and model XML SHA256 hashes. The independent discrete-update audit recomputed both one-step and complete rollouts for 54 of those trajectories, passing 54/54 on both. The original overlap, stiffness and contact-phase findings therefore apply to the reproduced trajectories.

(incline-retest)=
## RaiSim 2.19.0 incline

The 2.18.1 cohort's nine scored cases and one collision-disabled control were repeated. Static and nominal zero-friction cases each passed 3/3. Frictional sliding passed 0/3. The total is 6/9, and the disabled-collision control was rejected as expected. All ten state files and all ten contact files match the 2.18.1 SHA256 hashes. [Frozen comparison](incline-latest.md) · [RaiSim release](https://github.com/raisimTech/raisim2Lib/releases/tag/v2.19.0)

In the three frictional sliding cases, the cube begins at rest and accumulates angular impulse from contact as it starts sliding. Rotation first crosses the 0.01 rad limit at 0.055–0.056 s. Speed and position subsequently diverge from the translational reference, and peak rotation reaches 0.8337–0.8346 rad. The identical state and contact records carry over the original contact chronology. The precise mechanism of the contact distribution remains unresolved. [Case-level measurements and diagnosis](https://github.com/huangkiki/Dexlab/issues/431)

(chaos-floor-control)=
## Chaos box drop · floor collision switch

Unreal Editor 5.8.4 and 5.7.1 ran the same automation test. The box began at rest with its center 100 cm above the floor. Each setting ran for 480 world ticks at 1/240 s. Both versions scored **2/2**.

| Floor setting | Native readback | At 2.000 s |
| --- | --- | --- |
| Collision enabled | Both versions recorded the first `Hit` at tick 103 (0.4292 s). Vertical speed changed from −416.50 cm/s to +1.81 cm/s in 5.8.4 and +2.13 cm/s in 5.7.1. | The center settled at 10.000 cm with zero vertical velocity. Both recorded 22 `Hit` events. |
| Collision disabled | The center crossed the floor at tick 108 (0.4500 s). Both versions recorded zero `Hit` events. | Both had a center height of −1,864.09 cm and a vertical speed of −1,960.01 cm/s. |

The disabled trajectories match at all 480 ticks. With collision enabled, the maximum center-height difference was 0.0162 mm and the maximum vertical-speed difference was 0.434 cm/s. The first impact stops the fall in both builds and the floor supports the box. With collision disabled, gravity keeps accelerating the box downward. The 5.8.4 run completed headlessly with verified editor and Chaos binaries and a private NetCore rebuild. [Scene and debugger exercise](chaos-learning/box-contact.md)

(pinch-and-friction)=
## Guided jaw loading and planar sliding

| Task | Tested version | Retest outcome |
| --- | --- | --- |
| Guided-jaw load | MuJoCo 4.0.1 | Three passes, nine physical failures and six invalid records across 18 cases |
| Planar sliding and friction | MuJoCo 4.0.1, SuperDex 1.0.1 FP64 | Both configurations passed 8/8 on the shared sliding and control cases |

The guided-jaw criteria cover sustained bilateral contact, hold displacement, speed and impulse consistency. The original analysis distinguishes intermittent contact under low squeeze, creep under high squeeze, and impulse inconsistencies in borderline cases. [Original guided-jaw protocol and case analysis](https://github.com/huangkiki/Dexlab/blob/main/docs/pinch-load-results.md) · [Planar friction protocol](https://github.com/huangkiki/Dexlab/blob/main/demos/contact-benchmark/FRICTION_RESPONSE.md)

### Genesis block grasp and release
Genesis 1.5.0 / Quadrants 1.4.0 through UniSim 1.7.12 ran all 16 force-limit cases on CPU FP64. Each case used the original four-second action, 0.5 ms timestep, 64 g cube and acceptance criteria. Outcomes matched the archived native Genesis 1.4.3 configuration case by case. **Both configurations passed 7/13 grasps. All 3 open-gripper controls correctly left the cube on the table.**

The table still carried part of the cube's 0.628 N weight as the gripper rose in the six low-cap cases. The readings below are at 1.10 s, with separate runs for the left and right offsets. In all six cases, the hold-window minimum center height was about 20.0 mm, under the 60 mm requirement. The hold check first failed at the start of its scoring window at 2.00 s.

| Initial lateral offset | Per-finger cap | Upward pad support | Upward table support |
| --- | ---: | ---: | ---: |
| Centered | 0.2 N | 0.200 N | 0.428 N |
| 2 mm left or right | 0.2 N | 0.119 N each | 0.509 N each |
| Centered, left or right | 0.4 N | 0.400 N each | 0.228 N each |

In all seven grasps using caps of 0.8 or 10 N, the cube center stayed at least 83.7 mm high during the hold and the release passed. As with weakly pinching a block on a table with chopsticks, the table carried the weight the pads could not support. These are simulated forces and the actuator cap is a setting. More cases between 0.4 and 0.8 N at the same initial positions would locate the transition more closely. [Original protocol, archived results and force readbacks](https://github.com/huangkiki/Dexlab/blob/main/docs/force-limit-results.md)

(wuji-hold-release)=
## Wuji two-finger hold and release

Both runs used MuJoCo 4.0.1. The fixed-wrist hand closes on the synthetic sphere and the preparation force is removed at 1.0 s. Both runs sustain bilateral contact throughout the two-second hold. With point contact, displacement first crosses 2 mm at 1.3595 s while sphere speed is 12.00 mm/s. Peak displacement reaches 2.734 mm. With torsional contact, peak displacement is 1.025 mm and hold and subsequent release both pass. [Original task and control definitions](wuji-contact-report.md)

All three negative controls on the torsional configuration lost the sphere as expected. Independent linear and angular momentum checks passed and final resource receipts are complete. The preparation force ends at 1.000 s and the formal hold window starts at 1.200 s.

| Negative control | Readback after removing the preparation force | First exceeds 50 mm/s | First exceeds 2 mm |
| --- | --- | ---: | ---: |
| Open fingers | Neither pad touches the sphere. Upward contact force is zero | 1.0055 s | 1.020 s |
| Sphere contacts disabled | Both fingers close on schedule. The sphere's collision masks disable contact, and upward contact force is zero | 1.0055 s | 1.020 s |
| Nominal zero friction | Both pads touch at support removal. Upward contact force peaks at 0.160 N against a sphere weight of 0.196 N. The last bilateral force is measured at 1.0405 s | 1.016 s | 1.032 s |

The zero-friction control reads back the engine's numerical friction floor of 1e-5. The sphere slips down while both pads are still in contact, then separates. Like a smooth bead between two fingers, it needs enough upward contact force to support its weight. These measurements apply to the fixed wrist and synthetic sphere. Each sphere fell before the commanded release and earned no release credit.

Both single-finger unloading controls passed independent acceptance after fresh runs in the same MuJoCo 4.0.1 configuration. Each held the sphere before the command to unload one finger at 3.200 s. Index force fell below 0.02 N at 3.3345 s and the sphere crossed 2 mm at 3.3545 s. For the thumb those times were 3.3490 s and 3.3645 s. In both controls the sphere moved after support on the unloaded side fell, as expected for the drop.

## 2026-11-30 · Tofu halving

DexLab CPU TLMPM source `140970f` replayed five cases. Full cut, half timestep and finer grid each produced two pieces with 50% of the mass each. Following the one-sided probe impulse at 2.4 s the relative displacements were 3.221, 4.187 and 2.863 mm.

The partial-cut blade entered the block and stopped at mid-depth. The transfer graph retained one component, and the probe produced 0.166 mm of relative displacement. The uncut blade stayed clear throughout, the material reaction was zero, and one component remained with 0.147 mm of relative displacement after the probe. The original scorer rejects both controls as completed halving. These displacements apply to the synthetic material and the fixed probe load.

(tofu-sequential-retest)=
## Two tofu cuts · Fine-grid full cut

DexLab CPU TLMPM `ee45965` replayed the original five-second action on a 5 mm grid at two timesteps. Both runs produced two pieces after the first cut and three after the second. Each final piece had one-third of the mass. **The current and archived source `0c5edcd` each passed 2/2 matched runs.**

| Timestep | Relative motion after the one-sided probe | Peak proxy overlap |
| --- | ---: | ---: |
| 0.25 ms | 2.398 mm | 0.194 mm |
| 0.125 ms | 2.939 mm | 0.044 mm |

Both runs exceeded the 1 mm independent-motion threshold. Each saved-state SHA256 matches its archive and all 21 original time-series arrays match element by element. The new traces also record blade yaw.

The uncut control replayed the same five seconds with the blade edge fixed at 36.0 mm above the board. Peak blade reaction was zero and no particles were labelled for cutting. A one-sided probe at 4.20 s produced 0.234 mm of relative displacement while the block remained one connected piece. Both versions were rejected by the full-cut criteria, as expected. The saved state and all 21 shared trace channels match the archive.

The shallow-cut control formed two pieces after the first cut. During the second stroke, the first material reaction appeared at 2.6765 s. The blade edge stopped 12.0 mm above the board at 3.3028 s, and the material remained in two pieces. The probe produced 0.717 mm of relative motion, below the 1 mm threshold. Both versions were rejected by the full-cut criteria. Their saved states and all 21 shared trace channels match. The fine-grid banana regression also passed, forming two, three, then four pieces with 2.350 mm of relative probe motion. Its source and both raw artifact hashes match the current finer-grid run in the banana series below, so it counts once. Eight channels differ from the archived run, with a maximum change of about 1.93×10⁻¹⁷ m in proxy overlap. Both releases passed. [Original five-case cohort and criteria](tofu-comparison.md)

(tofu-crossed-scoring-retest)=
## Crossed shallow tofu cuts

DexLab CPU TLMPM `ee45965` used the original 5 mm grid and 4.2-second action at both timesteps. Both sources scored **2/2**. The block started as one piece and its base stayed connected after both incisions.

| Timestep | Incision depths | Maximum proxy overlap |
| --- | ---: | ---: |
| 0.25 ms | 5.977 / 5.967 mm | 0.182 mm |
| 0.125 ms | 5.966 / 5.964 mm | 0.044 mm |

Each saved state hash and all 22 shared time series match the corresponding archive from source `5599c59`.

The uncut control kept the blade edge at least 42 mm above the board throughout both motions. Material reaction stayed at zero, no particles were marked as cut, and the block remained in one piece. Both sources rejected it as a completed scoring task.

With the original 7.5 mm grid and the two full cuts, the regression formed two pieces and then three. A one-sided impulse produced 2.799 mm of relative motion, above the 1 mm threshold. The archived and current scores both passed, with the same saved state hash and 22 shared arrays. [Original protocol and evidence](tofu-scoring.md)

(banana-three-cut-retest)=
## Three sequential banana cuts · Standard, half timestep and finer grid

DexLab CPU TLMPM `b85979b` retained the original 7.0 s action. Standard, half-timestep and finer-grid runs all produced two, three, then four connected components and passed the original checks.

| Configuration | Grid | Timestep | Relative displacement after the probe | Peak geometric overlap |
| --- | ---: | ---: | ---: | ---: |
| Standard | 6 mm | 0.25 ms | 3.807 mm | 0.754 mm |
| Half timestep | 6 mm | 0.125 ms | 4.034 mm | 0.531 mm |
| Finer grid | 5 mm | 0.25 ms | 2.350 mm | 1.145 mm |

With the grid fixed, halving the timestep reduced peak overlap by 0.223 mm. With the timestep fixed, refining the grid increased peak overlap by 0.391 mm. These measurements apply to the specified synthetic material and load.

The four-piece task rejected both negative controls as intended. In the **uncut control**, the blade edge stayed 36 mm above the board through all three commands. Material reaction stayed at zero and cutting was inactive. The material remained connected, with 0.464 mm relative motion after the probe impulse at 6.20 s, below the 1 mm independent-motion threshold. In the **shallow third cut**, the first two cuts made two and then three pieces. The third cut first recorded material reaction at 4.851 s. The edge stayed at least 12.0 mm above the board. The material below the third cut stayed connected, leaving three pieces and 0.740 mm relative motion after the probe. As with a groove in a soft block, material under the groove can still transmit force. The recorded mechanical components and probe motion determine these outcomes. [Original protocol and historical controls](banana-cutting.md)

The same batch reran the tofu split as a regression control. It produced two pieces with 50% of the mass each and 3.221 mm of relative displacement after the one-sided probe. The state and physics-record hashes match the earlier standard tofu case exactly. The two runs cover one distinct case.

(cut-push-retest)=
## Last cut and direct push · Tofu and banana

DexLab CPU TLMPM `ee45965` reran both materials on two timesteps. The knife moved the target piece after the last cut without adding cut labels during the push. Both sources scored **4/4** on the elastic cases.

| Material | Timestep | Final pieces | Relative push | Blade impulse in the push direction |
| --- | ---: | ---: | ---: | ---: |
| Tofu | 0.25 ms | 3 | 10.906 mm | 0.094646 N·s |
| Tofu | 0.125 ms | 3 | 11.043 mm | 0.091680 N·s |
| Banana | 0.25 ms | 4 | 10.209 mm | 0.021000 N·s |
| Banana | 0.125 ms | 4 | 10.629 mm | 0.020038 N·s |

Both tofu cases and the banana half step match the historical `052d193` state hash and all 22 shared time series. The standard banana's state hash differs. Its blade-position samples differ by at most 1.73×10⁻¹⁷ m and material-force components by 2.74×10⁻¹⁴ N. Its original score still passes.

### No lateral push · Three controls

These controls keep the cut and withdrawal sequence. After the last cut, the lateral command stays fixed at −15 mm for tofu and +30 mm for banana. The blade lifts and withdraws without moving the command sideways. The first solved lateral reaction during withdrawal was opposite the intended push direction in both runs. Neither accumulated the required positive impulse.

| Control | Start of withdrawal | Pieces | Relative motion | Blade impulse in the push direction |
| --- | ---: | ---: | ---: | ---: |
| Standard tofu, no push | 3.30 s | 3 | −0.240 mm | −0.004750 N·s |
| Standard banana, no push | 5.30 s | 4 | −0.247 mm | −0.018299 N·s |

The minus sign indicates movement or net impulse opposite the specified push. Both controls kept their pieces but missed the 1 mm relative-motion and 0.001 N·s signed-impulse checks. Both releases rejected them as expected. The tofu archive matched the state hash and all 22 shared time series. The banana's state hash differs and the largest blade-position and material-force differences were 1.73×10⁻¹⁷ m and 2.74×10⁻¹⁴ N.

The half-step tofu control also fixed its lateral target after 3.30 s. Its first measured lateral reaction was −0.00163 N at 3.300125 s. It formed three pieces, with −0.236 mm of relative motion and −0.002326 N·s of signed impulse. It was rejected by the same two push checks. The saved state and all 22 shared series match the archive.

### Viscous tofu · Short probe and full runs

The original short probe at 5 Pa·s integrated all 4,000 steps. At 1.0 s the first cut was still in progress, the block had one connected component and the prescribed push at 3.3 s had not begun. Independent checks found a positive minimum Jacobian of 0.9656, momentum balance and 0.162 mJ of constitutive viscous dissipation. The saved state and 23 shared time series match the archived probe.

Both six-second cases passed and formed three pieces. Each source scored **2/2**.

| Timestep | Relative push | Blade impulse in the push direction | Viscous dissipation |
| --- | ---: | ---: | ---: |
| 0.25 ms | 10.905 mm | 0.095026 N·s | 0.171 mJ |
| 0.125 ms | 11.001 mm | 0.092625 N·s | 0.136 mJ |

Both saved states and all 23 shared time series match the archives.

The half-step viscous control matched the push case across 10 recorded state and force channels through the last cut at 3.30 s. The blade then lifted with its lateral target fixed at −15 mm. At 3.300125 s the lateral reaction first exceeded 10 μN in magnitude, with a signed value of −0.00075 N. The material still formed three pieces. Relative motion was −0.240 mm and net impulse in the prescribed direction was −0.001006 N·s. Both missed the original push thresholds. The saved state and all 23 shared series match the historical control.

An independent calculation verified dissipation in all four viscous recordings. The blade was clear and exerted zero force between 5.40 and 6.00 s. A smaller timestep reduced peak-to-peak lateral movement of the left piece’s center, and adding viscosity at the same timestep reduced it further. The three results at the original 20 Hz display sampling were 0.199 → 0.071 → 0.038 mm for these material settings. [Original task and criteria](cut-push.md)

(banana-force-retest)=
## Single banana cut · Force across 20 particle samples

DexLab CPU TLMPM `16236ef` reran the original 20 particle samples. All 20 passed the force-channel, momentum, material-then-board contact and cut progression checks. The samples have distinct hashes.

Before the blade reached the board, the individual material-force peaks averaged **0.8469 ± 0.1511 N**. Averaging the 20 curves at each time gave a peak of **0.6661 N**. Individual curves can peak at different times, so these statistics answer different questions. All six published force and impulse statistics reproduced exactly.

The four one-factor sensitivity cases passed the numerical-record and cutting checks. Pre-board force-curve normalized RMSE versus the original seed-zero sample was **0.621** for half the timestep, **0.219** for twice the timestep, **0.153** for half the normal scale and **0.387** for twice the normal scale. All four values reproduced exactly. Halving the timestep changed the curve most in this comparison.

The 64× case completed all 16,000 steps with 47,488 particles. At 0.235 s the knife met the material. By 0.431 s the command had reached board height while the edge was still 3.25 mm above the board. At 0.500 s the edge was still 0.065 mm above it. The material pushed up with 4.119 N while the actuator pushed down with 4.110 N, and the board applied zero force throughout. The earliest baseline knife–board contact was at 0.445 s. The refined case reproduced the archived 4.3059 N material peak, 0.60183 N·s impulse and 2.051 normalized curve error. Both sources score **24/25**. Changing the grid, sampling and step together leaves the cause of the altered material force unresolved. The new replay also used seven checkpoint windows against the original four-window limit. [Original force protocol and curves](banana-force.md)

(libero-goal-retest)=
## LIBERO object placement · Final native goal

MuJoCo 4.0.1 and robosuite 1.4.0 replayed all 50 official demonstrations for each of the ten basket placement tasks below. Independent rescoring checked the initial state, actions, control clock and goal records. The last two columns use only demonstrations that could be matched to original MuJoCo 2.3.7 raw records. MuJoCo 4.0.1 passed 483/500 in total. On 499 shared demonstrations, the two releases scored **482/499** and **494/499**, respectively. One cream-cheese demonstration lacks a matching archived raw record.

| Task | Full 4.0.1 replay | Matched on 4.0.1 | Matched on 2.3.7 |
| --- | ---: | ---: | ---: |
| Place cream cheese in the basket | 50/50 | 49/49 | 49/49 |
| Place the alphabet-soup can in the basket | 50/50 | 50/50 | 49/50 |
| Place the BBQ-sauce bottle in the basket | 48/50 | 48/50 | 49/50 |
| Place the salad-dressing bottle in the basket | 48/50 | 48/50 | 49/50 |
| Place the ketchup bottle in the basket | 45/50 | 45/50 | 48/50 |
| Place the tomato-sauce bottle in the basket | 48/50 | 48/50 | 50/50 |
| Place butter in the basket | 50/50 | 50/50 | 50/50 |
| Place the milk carton in the basket | 48/50 | 48/50 | 50/50 |
| Place chocolate pudding in the basket | 50/50 | 50/50 | 50/50 |
| Place the orange juice carton in the basket | 46/50 | 46/50 | 50/50 |

For chocolate pudding, workers for `demo_24` and `demo_26` timed out after saving the initial trajectory files. Both completed when replayed one at a time. All trajectory arrays and goal records matched the original attempts. Each demonstration counts once.

Alphabet-soup `demo_29` changed its final outcome. The second close command is recorded at the 4.200 s control boundary. In 2.3.7 the can briefly leaves the floor and rises only about 14 mm. At 4.700 s, the fingers' combined upward force is about **0.069 N** against a can weight of **0.499 N**. The floor supports the can again at 4.730 s. By 4.900 s both fingers have separated, and the can ends about 499 mm from the basket. On 4.0.1 the 4.524 s force sample showed no floor contact. At 4.700 s the fingers supplied 0.560 N upward against a weight of 0.527 N. The same actions lifted the can about 209 mm and reached the goal at 8.750 s.

Three BBQ-sauce outcomes changed at different stages. Pose and command times denote control-step endpoints. The `demo_31` contact forces come from the archived native substeps on 2.3.7.

| Demonstration and failing version | First observable failure and task consequence |
| --- | --- |
| `demo_0` · 4.0.1 | During approach at 2.408 s, the right fingertip applied 13.7 N downward with a sideways component. The floor supplied 14.5 N upward. By 2.55 s, before closing, the new bottle had shifted 13.4 mm and the old one 2.6 mm. After closing at 3.00 s, the new bottle rose at most 5.7 mm and ended 376 mm from the basket. |
| `demo_31` · 2.3.7 | Before the first close, at 2.65 s the gripper body pressed down on the bottle with 37.4 N and the floor supplied 37.6 N of upward force. Neither pad had a recorded contact on that step. The first close at 2.75 s had contact from one pad. By the second close the bottle had shifted 41.5 mm, and no pad contact appeared at the checked epochs from 4.70 to 5.15 s. The bottle's center then dropped about 38 mm, and it finished 378 mm from the basket center. On 4.0.1 the same demonstration raised it about 198 mm and first reached the goal at 7.80 s. |
| `demo_35` · 4.0.1 | After the second close at 4.65 s, the bottle rose about 225 mm with the hand. At 6.586 s only the right finger touched, supplying 0.114 N upward against a weight of 0.236 N. All finger contact ended at 6.588 s, and the bottle hit the floor at 6.798 s, before the 7.65 s opening command. It finished 188 mm from the basket. Jaw gap, bottle orientation and contact locations would identify the first cause of slip before separation. |

For salad dressing, one demonstration failed on both releases and one failed on 4.0.1 alone.

| Demonstration and failing version | First observable failure and task consequence |
| --- | --- |
| `demo_25` · Both versions | After the first close at 2.70 s, the bottle did not rise with the hand. Both briefly carried it after the second close at 4.95 s. The old version lost all finger contact by 5.65 s and regained floor support at 5.80 s. It ended 212 mm from the basket. The new version lifted it about 162 mm. At 6.346 s only the left fingertip touched, supplying 0.199 N upward against a weight of 0.441 N. It separated at 6.348 s and reached the floor at 6.530 s, before the 8.25 s opening command. It ended 156 mm away. Actual finger positions and bottle orientation would locate the geometry change before separation. |
| `demo_46` · 4.0.1 | Both versions raised the bottle about 228 mm, with a close command active through the end. The old run had both fingers in contact at 5.35 s, lost them by 5.40 s, and reached the goal at 5.60 s. The new run had bilateral contact for 496 of 500 substeps between 5.15 and 6.15 s. In its final force sample the fingers supplied 0.459 N upward against a weight of 0.441 N. The bottle descended with the hand and ended about 105 mm higher than on the old run, with the goal false. |

Six ketchup demonstrations failed on at least one version. Poses use the 20 Hz control records and forces come from native substeps on both versions. The new force capture reproduced the recorded trajectory and goal. From the same input model file, the runtimes reported bottle weights of 0.484 N on 4.0.1 and 0.477 N on 2.3.7. Distances are horizontal center-to-center offsets. The native containment predicate determines success.

| Demonstration and failing version | First observable deviation and task consequence |
| --- | --- |
| `demo_3` · 4.0.1 | Both versions lifted the bottle about 17 cm after closing. At 6.50 s the new bottle was squeezed between the gripper and basket, which applied 71.5 N downward and 72.0 N upward respectively. The old run reached the goal at that time. The new run issued the open command at 7.00 s and still had gripper and fingertip contacts at the final force sample at 7.048 s. The bottle was 211 mm high at the end and the goal was false. Basket contact points and measured finger positions would locate the obstruction. |
| `demo_10` · 4.0.1 | During approach at 2.610 s, the gripper body pressed down with 16.6 N and the floor applied 16.9 N upward. At the 3.20 s close boundary, the new bottle had shifted 26.8 mm and the old one 8.8 mm. The new bottle had intermittent finger contact and rose at most 6.6 mm. The floor supported it at 4.198 s and it ended 551 mm from the basket. The old run also had downward gripper-body contact during approach, then gained bilateral support at 3.75 s and passed. |
| `demo_17` · 4.0.1 | Neither release sustained the first lift. At 2.40 s the old gripper body applied 54.5 N downward and the floor supplied 55.0 N upward. The new bottle had shifted 6.4 mm and the old one 0.9 mm. Both lifted after closing again at 5.90 s. At 9.40 s the new bottle was 53 mm from the basket center and the old one 27 mm. The new bottle met the basket at 9.854 s and was supported by the basket alone at 10.146 s. When the old run reached the goal at 10.95 s, the new bottle still had basket support and the goal was false. It ended 79 mm away. Contact locations and bottle orientation would identify where it rested. |
| `demo_20` · Both versions | Neither sustained the first lift after closing at 2.85 s. After the second close, the old bottle rose 127 mm, lost pad contact by 5.85 s, and was back on the floor at 6.05 s. The new run carried it on the third grasp and contacted the basket while still squeezed at 11.90 s. It opened at 12.00 s and all contacts disappeared from 12.160 s onward. The original action ended 40 ms later with the bottle 206 mm high and the goal false. Bottle orientation and velocity at release would show whether it was moving toward the containment region. |
| `demo_29` · 2.3.7 | Both bottles had shifted about 14 mm by the first close. On the old retry at 4.70 s, the right pad applied 117.4 N downward and the floor supplied 118.0 N upward. Neither pad made contact at 5.10 s and the bottle finished 549 mm from the basket. The new retry had bilateral fingertip contact at 4.70 s and the 4.972 s sample showed no floor support. The fingers supplied 0.546 N upward at 5.10 s. The bottle then reached the goal at 9.55 s. |
| `demo_46` · 4.0.1 | Both bottles had shifted about 18 mm at the first close at 3.00 s. The new bottle rose 96 mm and then fell. At the 7.50 s retry, the new gripper body applied 73.5 N downward against 74.0 N of floor support, then lifted the bottle. At 11.05 s the new bottle was 100 mm from the basket and the old one 37 mm. After opening, the new bottle contacted only the basket at 11.922 s and the floor at 12.314 s. It missed the goal and ended 208 mm away. Aligning object orientation and contacts from regrasp to placement would explain the growing offset. |

The two current tomato-sauce failures occurred during approach and placement. Force observations come from native substeps and the current observation-only replay reproduced the original trajectory and goal flags.

| Demonstration | First observable deviation on 4.0.1 and task consequence |
| --- | --- |
| `demo_21` | During approach, the gripper body was already pressing down with 36.7 N at 3.100 s while the floor pushed up with 37.2 N. At the 3.35 s close, the bottle was still loaded against the floor and had no sustained bilateral grip. By 3.75 s it had shifted sideways 15.9 mm and risen only 2.8 mm. At 4.000 s only the floor supported it. The bottle ended 361 mm from the basket. On 2.3.7 the two pads supplied 0.574 N upward at 3.60 s and the bottle reached the goal at 6.60 s. Contact locations and the approach path would identify what first put the bottle under the gripper body. |
| `demo_24` | Neither run sustained the first lift. Both lifted the bottle by about 19 cm after retrying at 4.85 s. In 4.0.1 it met the basket at 8.402 s, before the 8.50 s open command, with an upward force of 49.2 N from the basket. Contact persisted after opening. At 9.448 s the basket and right finger still supported the bottle with 0.472 N and 0.129 N upward, against a 0.534 N bottle weight. Its center ended at 175.8 mm with the goal false. On 2.3.7 the pads detached and the goal was first met at 8.90 s. Bottle orientation and the basket contact coordinates would identify where the bottle caught. |

All scores here use final goals. The new force data come from replays with verified original trajectories and goals. Force timestamps are native solve times. [Original workflow and held-out physics scores](libero-workflow.md)

The two milk regressions occurred at different points in the replay. Pose and command times are control-step endpoints. Native forces come from both versions. Observation-only reruns on 4.0.1 preserved the complete trajectories and goal flags.

| Demonstration | First measured deviation and consequence |
| --- | --- |
| `demo_18` | Both runs lifted the carton about 199 mm. At the 6.75 s open command, the carton was about 156 mm high on both runs. In 2.3.7 both fingers had separated by 7.00 s and the carton reached the goal at 7.10 s. In 4.0.1 the left tip re-established contact at 6.992 s and kept supporting the carton, with 0.670 N upward at 7.20 s against a weight of 0.672 N. The carton rose another 44.9 mm after the open command and ended 7.4 mm from the basket center horizontally with the goal false. Finger position and contact locations would show how the carton stayed on the tip. |
| `demo_38` | After the first close at 2.65 s, the newer carton rose 83.5 mm by the 3.75 s open command. The archived carton was still floor-supported with 0.564 N upward. On 4.0.1 both pads had separated at 3.996 s and the carton regained floor contact at 4.086 s. During the next approach, the left finger pushed down with 76.9 N and the floor supported 77.7 N at 4.20 s. By the second close at 4.55 s the carton had shifted 80.9 mm. Both pads never re-established support in the measured retry window. The carton ended 553 mm from the basket. On 2.3.7 the second grasp reached the goal at 9.15 s. Contact positions and carton orientation would show how the offset changed the retry. |

The four orange juice regressions occurred during approach, reacquisition and placement. Pose and command times are control-step endpoints. Forces come from native substeps in both versions. The observation-only 4.0.1 replays reproduced the complete original trajectories and goals.

| Demonstration | First measured deviation and consequence |
| --- | --- |
| `demo_7` | Both runs first reached the basket goal. On 4.0.1, the goal became true at 6.15 s. The carton was still between the fingers and the basket at the 6.35 s open command. By 6.690 s only one tip was touching, supplying 0.695 N upward against a carton weight of 0.664 N. The carton rose about 18 mm after opening and the goal turned false by 6.70 s. On 2.3.7 the carton detached, descended about 22 mm and stayed in the basket. Tip position and contact location would show where the carton caught. |
| `demo_22` | The first close at 2.55 s produced downward and sideways force from the left finger. At 2.552 s its downward force was 28.2 N and the floor pushed up with 28.5 N. The carton kept moving sideways on floor support after the finger separated, shifting 47.4 mm by 3.15 s and 98.2 mm by 3.40 s. The archived carton had shifted only 7.2 mm by opening. The new second grasp carried the displaced carton and met the basket at 7.770 s. It was still 77.9 mm from the basket center at the 9.65 s open command, then rested against the basket with the final goal false. Contact coordinates and carton orientation would locate where it caught. |
| `demo_38` | During approach on 4.0.1 the right finger contacted the carton at 2.150 s. At 2.164 s it pushed down with 125.5 N against 126.5 N from the floor. The hand stayed about 138–139 mm high from 2.20 s. At the 2.70 s close command, contact was still on the right only and the carton never rose more than 1.1 mm. It ended 366 mm from the basket. On 2.3.7 the hand continued descending despite early contact and passed. Measured joint positions and actuator forces would explain the different descent under contact. |
| `demo_40` | Both versions lifted the carton after regrasping at 4.60 s. In 4.0.1, the basket first pushed up at 7.142 s, at 161.7 N against fingers pressing down by 158.0 N. The hand then descended only 4.7 mm until opening at 7.60 s, versus about 53 mm on 2.3.7. The old carton entered at 7.90 s. On 4.0.1 the fingers detached at about 8.00 s and the basket supported the carton at 8.448 s with about its 0.664 N weight. It finished about 141 mm high with the goal false. Carton orientation and contact location would identify where it rested on the basket. |

(cloth-development-retest)=
## Cloth extension, sag and sphere drape · Development retest

MuJoCo 4.0.1, SuperDex 1.0.1 FP64 and five Newton Physics 1.8.0 configurations ran the same three development cases at a 0.5 ms timestep. All 21 trajectories were complete and independently rescored. Extension passed 7/7, sag 6/7 and sphere drape 0/7. Newton used Warp 1.19.0. Each engine retained its original nominal material settings. Held-out cases and the PhysX cloth path still await retesting. [Original cloth experiments](cloth-comparison.md)

In the drape, the cloth starts 49 mm above the ball's collision envelope. Gravity accelerates the cloth until its triangles enter that envelope. Each configuration first failed the **1.5 mm sphere penetration limit**. The self-crossing audit samples at 100 Hz.

| Configuration | First penetration beyond limit (s) | Peak penetration (mm) | First sampled self-crossing (s) |
| --- | ---: | ---: | ---: |
| MuJoCo | 0.1025 | 3.682 | 0.180 |
| SuperDex | 0.1015 | 3.914 | 0.180 |
| Newton XPBD | 0.1050 | 7.302 | — |
| Newton VBD | 0.1050 | 8.547 | — |
| Newton SemiImplicit | 0.1165 | 31.806 | 0.190 |
| Newton Featherstone | 0.1165 | 9.004 | 0.190 |
| Newton Style3D | 0.1130 | 8.594 | — |

At the first failure, the deepest triangle had vertices inside the collision envelope in both MuJoCo and SuperDex. In SemiImplicit and Featherstone, the closest vertex of the deepest triangle was still 2.78 mm outside. A card can touch a ball through its middle while every corner clears the surface. The measured quantities here are triangle and vertex distances. Both runs later developed self-crossings. SemiImplicit also reached the native particle speed limit at 1.584 s. XPBD, VBD and Style3D retained 6.83–7.63 mm of penetration at the final frame with zero sampled self-crossings. Resolving the cause requires aligning native contact positions, normal forces and velocities around the first failing frame.

Newton VBD was the sole sag failure. Gravity folded the hanging cloth around its fixed edge. A nonadjacent triangle crossing first appeared in the sampled states at 0.930 s. The audit found 23 crossing frames while fixed-edge displacement stayed below 0.013 µm. The first observed failure is in cloth self-contact. Distinguishing missed contact candidates from residual intersection after the solve requires native contact pairs and forces near those triangles.

(cloth-grasp-runtime)=
### Robot cloth grasp · Compatibility of the archived settings

The MuJoCo 3.14.0 robot grasp used the discrete integrator with flex-edge damping of 0.002. MuJoCo 4.0.1 rejected the combination before the first step in both the box-table baseline and the convex-mesh compliance configuration. The official changelog confirms that this combination was removed. The archived score remains available. A different integrator or damping setup requires separate qualification. [Original robot grasp protocol](https://github.com/huangkiki/Dexlab/blob/main/demos/cloth-folding/SETTLING.md) · [Official MuJoCo change](https://mujoco.readthedocs.io/en/4.0.1/changelog.html)

(rss-wiping-retest)=
## Sponge wiping · Three matched latch comparisons

SuperDex 1.0.1 FP32 replayed all three pairs with the same compiled model, wiping actions and acceptance as the archived 1.0.0 FP32 runs. Both used Newton Physics 1.6.0, MuJoCo Warp 3.12.0 and Warp 1.18.0. With the simulated latch enabled, a set of sponge material points is attached during carry and wiping.

| Repeat | Simulated latch | 1.0.1 cleaned / return error | 1.0.0 cleaned / return error | Original criteria, both releases |
| --- | --- | ---: | ---: | --- |
| 01 | On | 95.9% / 0.064 mm | 95.5% / 0.046 mm | Pass |
| 01 | Off | 42.0% / 431.6 mm | 39.9% / 435.8 mm | Fail |
| 02 | On | 95.5% / 0.089 mm | 95.9% / 0.059 mm | Pass |
| 02 | Off | 41.6% / 432.6 mm | 41.2% / 430.6 mm | Fail |
| 03 | On | 95.5% / 0.091 mm | 95.5% / 0.044 mm | Pass |
| 03 | Off | 38.3% / 431.3 mm | 40.3% / 425.9 mm | Fail |

In all six no-latch runs, the sponge first shifted relative to the pads during closed-grip carry. Each cell below lists 1.0.1 followed by 1.0.0. At the 10 mm crossing, the two pad normal forces were approximately 8.46–8.49 N and 8.77–8.81 N. The wiping bar had registered zero force up to that point. The sponge shifted further after bar loading began, then lost contact with both pads.

| Repeat | Slip at wipe entry | First crossing of 10 mm | Both pads lose contact |
| --- | ---: | ---: | ---: |
| 01 | 8.6 / 8.4 mm | 15.283 / 15.417 s | 21.200 / 21.183 s |
| 02 | 8.9 / 8.7 mm | 15.083 / 15.200 s | 21.233 / 21.217 s |
| 03 | 8.8 / 8.7 mm | 15.183 / 15.183 s | 21.217 / 21.217 s |

All six missed the 90% cleaning and 20 mm return thresholds. Material-point velocities, contact distribution and tangential forces would distinguish in-plane shear from local sponge deformation during the measured pre-load slip. **Both releases passed 3/3 with the latch.** [Original comparisons and criteria](rss-wiping.md)

### Newton 1.8.0 and MuJoCo Warp 3.17.0

The newer stack ran all three pairs with SuperDex 1.0.1 FP32 and the original scene, controller and frozen meshes. **Assistance passed 3/3. All three runs without assistance failed.**

| Repeat | With latch, cleaned / return error | Without latch, cleaned / return error |
| --- | ---: | ---: |
| 01 | 95.5% / 0.056 mm | 47.3% / 432.0 mm |
| 02 | 95.5% / 0.088 mm | 39.5% / 436.8 mm |
| 03 | 95.5% / 0.048 mm | 44.4% / 435.6 mm |

The sponge shifted during carry in all three no-latch runs. At the start of wiping it had already slipped 8.4–8.7 mm. The slip passed 10 mm at 15.217, 15.583 and 15.200 s respectively, with about 8.47–8.50 N and 8.78–8.81 N of pad normal force and zero load on the bar. After the bar came into contact, slide grew during the wipe. Both pads lost contact by 21.217, 21.333 and 21.217 s respectively. The next press missed the sponge, and all three runs failed the cleaning and return checks. Pad contact locations, tangential loads and deformation would distinguish the contributions to the early slip.

The six runs share a compiled model. Compared with Newton 1.6.0, mass and inertia changed only for the two YAM bases fixed to the world. Their mass rose from 0.3175 kg to 0.4709 kg each. The other 448 compiled arrays, initial and settled sponge particles and tracked patch indices match the old stack. All three software configurations passed the same three assisted runs.

(apple-stem-retest)=
## Apple-stem grasp · 14-second standard scene

MuJoCo 4.0.1 and SuperDex 1.0.1 FP64 both passed the standard scene. In each run, both finger pads supported the stem throughout the 11–14 s hold. MuJoCo recorded 0.121 mm peak penetration and 0.251 mm peak wrist-relative displacement during the hold. SuperDex recorded 0.452 mm and 0.040 mm, respectively. The scene and grasp objective were shared. Each engine retained its drive and contact settings, with timesteps of 0.5 and 2 ms, respectively. <a href="experiments.html#apple-replays">Original grasp evidence and replays</a>

All ten paired perturbations are complete. SuperDex 1.0.1 FP64 scored **10/10** and MuJoCo 4.0.1 scored **9/10** under the original 14-second grasp and hold criteria. The separate PhysX path is pending.

| Case | Apple mass | Initial horizontal offsets and yaw | Minimum hold clearance, MuJoCo / SuperDex |
| --- | ---: | --- | ---: |
| `regression-000` | 181.5 g | −2.10 mm, −0.34 mm, −4.02° | 125.7 / 115.4 mm |
| `regression-001` | 216.5 g | −3.37 mm, +0.27 mm, −6.27° | 122.8 / 115.1 mm |
| `regression-002` | 184.9 g | −3.01 mm, +4.32 mm, +7.39° | 124.5 / 115.3 mm |
| `regression-003` | 169.9 g | −0.50 mm, −0.25 mm, +4.09° | 126.3 / 115.5 mm |
| `regression-004` | 218.5 g | −1.42 mm, +2.16 mm, +7.59° | 125.4 / 115.0 mm |
| `regression-005` | 198.0 g | +1.03 mm, +0.39 mm, +3.06° | 125.2 / 115.2 mm |
| `regression-006` | 170.0 g | −3.59 mm, −2.75 mm, +3.80° | 125.9 / 115.6 mm |
| `regression-007` | 183.0 g | −4.70 mm, +3.23 mm, +1.30° | 124.7 / 115.4 mm |
| `regression-008` | 193.4 g | +0.84 mm, +1.66 mm, −3.01° | 123.7 / 115.2 mm |
| `regression-009` | 220.7 g | +1.67 mm, −4.02 mm, +2.73° | −0.093 / 115.2 mm |

Both MuJoCo pads touched the stem by 5.509 s in `regression-009`. At 6.00 s the pads each exerted about 10 N in total, but their vertical forces largely cancelled. The pair pushed down with a net 0.320 N and the table supplied 2.49 N against an apple weight of 2.165 N. The lift command began at 7.00 s. At 7.1345 s table force briefly reached zero and the hand supplied 2.39 N upward. At 7.140 s index-pad force reached zero and table support returned. Both pads were off the stem by the 7.20 s sample. Clearance peaked at only 0.291 mm during closing and lifting, and the table carried the full weight throughout the hold.

On SuperDex, both pads exceeded 0.1 N continuously from 5.430 s to the end. During lift at 7.20 s the hand supplied 2.091 N upward and the table supplied 0.066 N. The apple reached 70 mm clearance at 8.750 s, then stayed above 115 mm throughout the hold with a mean hand support of 2.165 N. To explain why the MuJoCo index pad lost its contact, the next comparison would track pad orientation and tangential slip against the moving stem near 7.140 s. Each configuration kept its frozen timestep and drive settings.

### Three MuJoCo timesteps

Both stacks used the same 14-second standard task, 200 g apple, action parameters and scoring thresholds. Each passing timestep is worth one point. MuJoCo 4.0.1 scored **3/3**, and the archived MuJoCo 3.11.0 stack scored **2/3**. Supporting package versions also differ between the two runs.

| Timestep (ms) | MuJoCo 4.0.1 · Peak penetration | MuJoCo 3.11.0 · Peak penetration |
| --- | --- | --- |
| 0.5 | Pass / 0.121 mm | Pass / 0.159 mm |
| 0.25 | Pass / 0.163 mm | Fail / 1.152 mm |
| 0.125 | Pass / 0.102 mm | Pass / 0.180 mm |

The archived 0.25 ms run completed the grasp and held the apple. Peak overlap between the finger pad and apple collision geometry reached 1.152 mm, exceeding the 1 mm limit and costing that timestep its point. The archive gives the peak and check results. Per-step contact distances from the old run are needed to identify the first crossing and the pad involved. In 4.0.1, the middle timestep recorded the highest penetration of the three, and all three stayed below the limit. [Archived scores by timestep](https://github.com/huangkiki/Dexlab/blob/main/demos/apple-stem-grasp/evidence/benchmark/timestep-v1.json)

### Three SuperDex timesteps

SuperDex 1.0.1 and the archived 1.0.0 ran the same standard scene using CPU FP64. Both scored **3/3** across 2, 1 and 0.5 ms. On 1.0.1, peak penetrations were about **0.4523, 0.4517 and 0.4520 mm**, respectively. Both pads supported the stem throughout the 11–14 s hold on all three runs.

At the shared **0.5 ms** timestep, MuJoCo 4.0.1 and SuperDex 1.0.1 both passed the original criteria. Each engine retained its own contact and drive settings. [Archived scores by timestep](https://github.com/huangkiki/Dexlab/blob/main/demos/apple-stem-grasp/evidence/benchmark/timestep-v1.json)

(bumi-fixed-actor-retest)=
## Bumi motion imitation · Fixed policy

Both RaiSim releases used CPU FP64 physics, the same MuJoCo policy weights from update 10,000, and the same six reference clips, resets and termination rule. Version 2.19.0 completed **5/6**, and 2.16.0 completed **4/6**. Mean body position error across the six clips was 57.1 and 58.1 mm respectively, measured over the frames each run reached. The ranking uses completed clips.

In the 2.19.0 fall-and-get-up clip, the policy began driving the robot from the reference start. Between 0.62 and 0.68 s, trunk height fell from 44.4 to 38.7 cm. Its height error rose from 18.6 to 24.3 cm, and the maximum limb height error increased from 27.1 to 39.4 cm. The termination score rose from 0.428 at 0.66 s to **0.682** on the next step, crossing **0.5** and ending the clip at 0.68 s, or 0.404% of the reference. The combined height errors were enough to trigger termination while individually below their scales of 25 and 40 cm. The tilt term contributed less than 0.001. Identifying what drove the pose away from the reference requires aligning foot contacts, joint targets and measured joint response before the deviation.

The same-policy replay reproduced both first terminations on 2.16.0. In fall-and-get-up, the trunk dropped from 42.7 to 37.9 cm between 0.58 and 0.62 s. Its height error reached **25.1 cm** and the score reached **0.621**, ending the clip at 0.369%. In fight, the trunk dropped from 43.2 to 31.8 cm between 196.22 and 196.50 s. Its height error reached **25.1 cm** and the score reached **0.569**, ending the clip at 80.237%. Trunk height was the largest term at both terminations. Per-foot contacts and joint tracking over these intervals would identify what caused the trunk to drop.

The archived first RaiSim 2.16.0 evaluation scored 5/6. The two current runs use the same actor file. The archived evaluation records a different file checksum. The ranking uses the paired current runs on both versions. [Archived first evaluation](https://github.com/huangkiki/Dexlab/blob/main/demos/raisim-bumi-mimic/evidence/baseline.json)

The original report covers continued training through update 15,000. [Reference motions, historical training and termination criteria](https://github.com/huangkiki/Dexlab/blob/main/demos/raisim-bumi-mimic/README.md)

(amp-lift-modern-probe)=
## AMP box lift · MjLab 1.6.1 native probes

Both probes completed 10 control steps and 40 physics substeps with MuJoCo and MuJoCo Warp 3.11.0. They used the same policy checkpoint and initial state, and the randomized model arrays matched exactly. A compatibility shim supplied the original collision-mask defaults explicitly.

At the first 0.020 s control endpoint, one foot-contact force component in the critic observation differed by 1.287×10⁻⁵ after its signed log transform, above the original 10⁻⁵ tolerance. The raw-force difference obtained by undoing this transform was about 0.000134 N. At 0.040 s the right wrist-roll velocity differed by 1.812×10⁻⁵ rad/s. The first out-of-tolerance executed command began at 0.080 s. The parity check failed and the 60-second cases still have no score. A fresh repeat with recording disabled exceeded the same threshold in the same foot-force component at 0.020 s, with a difference of 1.383×10⁻⁵. Both comparisons had exactly matching initial state and effective model arrays. The unrecorded runtime itself missed the repeatability gate. Comparing ordered foot contact pairs and impulses at the 5 ms substeps would locate where the difference first accumulated. [Original AMP probes and criteria](amp-lift.md) · [MjLab 1.6.1 dependencies](https://pypi.org/pypi/mjlab/1.6.1/json)

(retest-runtime-readiness)=
## Retests awaiting runtime qualification

- **Formal cloth cases.** The formal 105-case run requires observed solver settings and independent task qualification on the new release. All seven development drape configurations exceeded the original 1.5 mm penetration limit. Historical scores remain available for the held-out cases. [Cloth development retest](#cloth-development-retest)
- **AMP box lift.** The latest MjLab release still pins the MuJoCo and MuJoCo Warp 3.11 series. The short probes completed, and the unrecorded repeat also missed the parity tolerance. [Native probe](#amp-lift-modern-probe) · [MuJoCo Warp 4.0.1 dependency metadata](https://pypi.org/pypi/mujoco-warp/4.0.1/json)
- **PhysX tasks through Isaac Sim.** The incline already has an independent native PhysX 5.9.1 retest. The historical indentation, apple-stem grasp and cloth paths use Isaac Sim. The base Isaac Sim 6.2 components are installed. Startup stops at the NVIDIA software license prompt. Native readback verification is still pending for the Isaac Sim 6.2 and Isaac Lab 3.0 combination. Isaac Lab 3.0 changes the quaternion ordering used for poses. [Native incline](incline-latest.md) · [Isaac Lab 3.0 compatibility changes](https://github.com/isaac-sim/IsaacLab/releases/tag/v3.0.0)

<a href="experiments.html#tasks-deformables">Cloth development ranks</a> · <a href="experiments.html#tasks-rigid-contact">Rigid-contact ranks</a> · <a href="experience.html#normal-response">Original response protocols and analysis</a> · [Historical impact reports](results.md) · [Per-case scores, inputs and record hashes](https://github.com/huangkiki/Dexlab/blob/main/docs/evidence/history-retests/case-results.json)
