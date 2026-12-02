# How does DMA use one controller to turn unfamiliar tools in hand?

DexMimicAnything (DMA) trains one in-hand tracking controller for the **Wuji Hand 2**. Given an object mesh and synchronized hand and object references, the same weights control the fingers through regrasping, translation, and rotation. The clearest result is a geometry ablation. **With 64 paired points and the same encoder, moving the samples from the whole object to the area around the hand raised tracking success on unseen objects from 41.4% to 69.7%.** A hammer and a screwdriver can look quite different as a whole while having similar surfaces under the fingers. [Paper, Table V](https://arxiv.org/html/2611.39288v1#S4.T5)

![Real-world tool use and the stages of the demonstrations shown by the DMA authors](https://arxiv.org/html/2611.39288v1/real_tasks.png)

*Figure 3 by Yang et al. In the nail-pulling row, follow the hammer as the hand changes its orientation before the claw engages the nail. The right panel shows teleoperation with a human supplying the live reference.* [Original figure](https://arxiv.org/html/2611.39288v1#S4.F3) · [Author demonstrations, sequential tool use](https://dexmimicanything.github.io/#level-3)

**Version and reproducibility.** Wuji Technology, arXiv:2611.39288v1. The paper and demonstrations are public. On 2026-12-02 the project page marked the dataset as forthcoming, and the official sources reviewed here did not provide links to runnable code, policy weights, or training data. These results are from the paper. DexLab has yet to run DMA. [Versioned paper](https://arxiv.org/abs/2611.39288v1) · [Author project page](https://dexmimicanything.github.io/)

## What does the tracking policy get from the demonstration?

When a person turns a bar in one hand, both the wrist and the bar have trajectories. A robot may reproduce the finger angles and still miss the contact needed to turn the bar. DMA drives the wrist with the reference. The controller reads finger angles, velocities, the previous action, and wrist-frame local geometry at 50 Hz. It receives next-frame reference joint angles, hand-link positions, and six reference object keypoints. Its output is a residual over the 20 reference finger-joint targets, which allows the fingers to correct the demonstrated motion in closed loop. Training and simulation evaluation use **MuJoCo Warp**. On hardware, a 7-DoF Tianji arm follows the wrist trajectory through IK and impedance control, with external motion capture supplying wrist and object poses. [Paper, §§III-A and IV-A](https://arxiv.org/html/2611.39288v1#S3.SS1)

DexEmpla organizes human demonstrations by translations and rotations about the three wrist-frame axes. Capture covers individual motions, sequential and simultaneous combinations, regrasping, pick-and-place, and different palm orientations relative to gravity. A Wuji Glove records 21 hand keypoints, and optical tracking records the wrist and the object. The synchronized streams are resampled at 50 Hz and retargeted to the robot hand. The training split contains **40.1 hours, 5,041 trajectories, and 34 objects**, mostly geometric primitives. Evaluation holds out 315 trajectories on training objects and another 120 trajectories on nine new objects, including tools such as a hammer and a light bulb. The authors manually checked the held-out motion combinations. [Paper, §III-B and Table II](https://arxiv.org/html/2611.39288v1#S3.T2) · [Author dataset demonstrations](https://dexmimicanything.github.io/#dataset)

![DMA reference collection, model-based training, and deployment](https://arxiv.org/html/2611.39288v1/figures/dma_overview_v23.png)

*Figure 2 by Yang et al. Look at the point-selection panel in the middle. The current hand and the reference hand each select a nearby surface region. The controller receives pairs that show where each chosen point is now and where it should be.* [Original figure](https://arxiv.org/html/2611.39288v1#S3.F2)

### Look at the surface around the hand

The authors presample 2,048 points on each mesh. The current and reference hands each supply 21 link positions as anchors. For each surface point, its best nearest-neighbor rank across these anchors determines its priority. The current hand selects 32 points, and the reference hand supplies another 32 from the remaining candidates. Each pair represents the **same object point** $b_i$ in two wrist coordinate frames. This lets the controller see the area it is holding and the area it is supposed to move toward after a regrasp. Point selection uses geometry and poses. [Paper, §III-C](https://arxiv.org/html/2611.39288v1#S3.SS3)

$$
p_{t,i}=T_{w,t}^{-1}\tilde T_{o,t}b_i,\qquad
\bar p_{t,i}=\bar T_{w,k_t}^{-1}\bar T_{o,k_t}b_i.
$$

Here $T_w$ and $T_o$ are the wrist and object poses. A bar denotes a reference and a tilde denotes a noisy observation. PointNet encodes the 64 current–target pairs. DMA builds on Dex4D's paired point representation. The Global64 ablation keeps the pair format, point budget, and encoder fixed, so Table V directly tests the effect of point selection on these held-out objects and references. [Paper, §§III-C and IV-D](https://arxiv.org/html/2611.39288v1#S4.SS4)

### Give object credit when the hand needs to support it

The authors release the object from rest at each reference pose, leaving environmental support in place, and wait 0.5 seconds. A displacement above the reference's 5–10 mm threshold or a rotation above 5° sets the support label $h_{k_t}=1$. The object reward also requires at least two fingers in contact, represented by $n_t^c$. Palm contact is excluded. The hand term supervises approach and withdrawal, while regularization penalizes rapid action changes and finger self-collisions. [Paper, §§III-B and III-D, and Appendix A](https://arxiv.org/html/2611.39288v1#S3.SS4)

$$
\chi_t=h_{k_t}\mathbb I[n^c_t\ge2],\qquad
r_t=\Delta t(\chi_t r^{\mathrm{obj}}_t+r^{\mathrm{hand}}_t-r^{\mathrm{reg}}_t).
$$

An object can already match its target pose while the table carries its weight. A contact-only reward can also credit an early touch or a finger that lingers after placement. The two conditions restrict object reward to the intended support window. Two contacts are sufficient for the reward gate. Testing sustained support requires observing the object after environmental support is removed. [Paper, §IV-D](https://arxiv.org/html/2611.39288v1#S4.SS4)

### Train through predicted contact and deploy the actor

DMA builds on SuperMimic's differentiable world model. It fits eight-step windows of simulator transitions, with inputs that include wrist-frame hand and object state, commanded finger targets, prescribed wrist motion, external wrenches, and an embedding for the training object. The model predicts new state and the probability $\hat c_t$ of at least two fingers touching. Actor updates backpropagate through 32 imagined steps, with a critic supplying the value beyond the horizon. A soft gate $h_{k_t}\hat c_t$ passes a gradient through the contact prediction. The world model and critic use object IDs during training. The deployed actor computes local point pairs from the observed pose and mesh, which lets it accept a new mesh without learning an ID. [Paper, §III-E and Appendix B](https://arxiv.org/html/2611.39288v1#S3.SS5)

Reset sampling favors one-second segments with historically low return. When the segment where an episode terminates has at least 20 visits and a smoothed failure rate of at least 90%, it can be removed as a reset start, up to 5% of all segments. The authors found instances with severe penetration already present in the retargeted initial state. Nearby feasible starts can still reach those segments. Because policy difficulty can also raise failure frequency, a replication needs the excluded reference list and geometry at reset to tell the two cases apart. [Paper, §§III-F and IV-D](https://arxiv.org/html/2611.39288v1#S3.SS6)

## What do the numbers measure?

| Comparison | New motion, seen objects (315 references) | Unseen objects (120 references) |
| --- | ---: | ---: |
| Retargeted replay | 0.0% | 0.0% |
| SPIDER, per-reference optimization | 9.7 ± 0.5% | 0.5 ± 0.5% |
| ConTrack-style specialist, per-reference training | 49.8 ± 1.0% | 32.7 ± 1.8% |
| SimToolReal, fine-tuned | 32.6 ± 1.3% | 9.5 ± 1.4% |
| DexTrack, retrained on DexEmpla | 14.2 ± 0.8% | 0.0 ± 0.0% |
| DMA, one shared policy | **80.4 ± 0.9%** | **69.7 ± 2.1%** |

Table III requires object errors within **50 mm** and **45°** at every reference frame and evaluates with dynamics randomization off. SimToolReal retains the KUKA–SHARPA embodiment and uses discrete waypoints. The mean errors for hand and object tracking cover interaction frames only until the rollout fails or ends. Open-loop retargeting has the lowest hand errors and zero full-reference successes. SPIDER has lower mean rotation errors than DMA and completes at most 9.7% and 0.5% in the two splits. The failure phase and completed fraction give the mean errors their context. [Paper, §IV-B and Table III](https://arxiv.org/html/2611.39288v1#S3.T3)

| Unseen-object ablation | Replacement | Full DMA |
| --- | ---: | ---: |
| Sample 64 points across the object | 41.4% | 69.7% |
| Give the actor only the object pose | 52.6% | 69.7% |
| Gate object reward on two-finger contact alone | 60.7% | 69.7% |
| Keep object reward always on | 64.9% | 69.7% |
| Sample resets by return and retain repeatedly failed starts | 65.1% | 69.7% |

Each data-size subset includes all 34 training objects. Unseen-object success rises from 11.4% at one hour of data to 69.7% at 40.1 hours. Using a training-object embedding in the world model instead of recomputing surface points at each predicted step produced 77.0% versus 75.6% on the combined evaluation, at 4.7 versus 7.0 training hours. In another comparison with fixed inputs, references, and seed, PPO used four H200s for about 18 hours to match the reported success rate, about 15 times the GPU-hours. Each number applies to its corresponding comparison in Figure 4. [Paper, §IV-D and Figure 4](https://arxiv.org/html/2611.39288v1#S4.F4)

**Hardware.** The authors ran six unseen-tool tasks, at 15 trials per task per mode. Success required every stage to finish without dropping the tool. Recorded references passed **64/90 (71.1%)** and live teleoperation passed **72/90 (80.0%)**. The teleoperator used a matching tool to supply live references and could adjust alignment. The hardware results establish controller transfer with a known mesh, tracked poses, and an externally supplied wrist reference. [Paper, §IV-C and Table IV](https://arxiv.org/html/2611.39288v1#S4.T4) · [Author hardware demonstrations](https://dexmimicanything.github.io/#demos)

## How far can the reported failures be traced?

| Condition and outcome | Earliest layer supported by the evidence |
| --- | --- |
| The paper reports low success of 30.0% and 49.5% for thin plates at 12 mm, a geometry at the tail of the training data. | The reported association is with geometry coverage. Individual first contacts and slip times are unavailable. A controlled test would record initial clearance, first touch, finger loads, and pose error to distinguish failure to establish a grip from later loss of support. |
| A long-bar pivot needs wrist motion and inertia to work together. The paper reports failures on these references. | The controller's authority ends at the fingers. Wrist speed, object angular velocity, and contact slip would reveal which state diverges first. A matched initial state with the prescribed wrist and a wrist allowed a small correction would test this constraint. |
| The T-handle wrench must engage a screw before tightening. The recorded and teleoperated modes passed 8/15 and 10/15. | The screw pose is absent from the controller observation and the authors point to alignment. Per-trial alignment, first contact, and tightening are unavailable. Measuring the relative tool and screw axes through engagement would distinguish entry misalignment from failure to turn after engagement. |

These are the published failure categories. The physical mechanisms require per-trial measurements to verify. [Paper, §§IV-B–D](https://arxiv.org/html/2611.39288v1#S4)

## What can DexLab test first?

DMA suggests a concrete addition to DexLab's in-hand evaluation. Take one saved Wuji sequence with a valid contact transition and a fixed wrist reference. Track whether the object is still supported by the table, which fingers touch it, whether the object holds or moves as intended, and when release occurs. Pair an independently verified success with a control that has comparably low pose error while the table still supports the object. If the control passes, inspect whether support is missing from the recorded observations or whether the scorer ignores it. [DexLab in-hand research](https://github.com/huangkiki/Dexlab/blob/main/docs/current-work.md) · [Discussion #302 on scoring semantics](https://github.com/huangkiki/Dexlab/discussions/302)

Revisit the tracker once official weights, meshes, references, and splits are available. The smallest matched training comparison changes only the selection of the 64 points, fixing objects, wrist references, encoder, seeds, and thresholds. Report completion, the order of contact events, and the first failing phase. A ranking that disappears across seeds or under tighter application tolerances would leave the case for changing DexLab's geometry representation unresolved.
