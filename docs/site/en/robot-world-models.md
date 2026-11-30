# Robot world models: from action prediction to trustworthy training environments

**TL;DR: robot world models now support policy evaluation, synthetic training data and policy optimization. To judge an environment, ask whether actions change the predicted outcome, where the policy's state comes from, how rewards are produced, and whether an improved policy still works in an independent environment.** Cosmos, Uranus, GE-Sim and Ctrl-World belong in this research landscape, with their different interfaces and evidence preserved.

Consider picking up a cloth. Give a model the same initial image, then compare “close the gripper after contact” with “close it after moving away.” A useful environment must predict the different consequences and return observations to the policy. Continuous video is only the first test. A policy optimized in those predictions must then be evaluated independently. This example describes a testable question, not a cloth experiment completed by DexLab.

Sources were checked on **2026-11-30**. This is a research synthesis, not a model release or a DexLab reproduction result. The [evidence catalogue](robot-world-model-catalogue.md) records individual works, pinned versions, official resources and limitations. The [Uranus backend page](uranus-backend.md) retains its engineering status; inclusion here does not establish integration.

## Scope and selection

The survey follows four questions in robot manipulation: action-conditioned prediction, continuous policy–environment interaction, learning from predicted experience, and independent validation. Discovery follows citation chains, WorldArena / WMBench, official model indexes and repositories, and existing reading records. Similar names are deduplicated by paper identity; initial preprint dates are kept separate from conference or journal publication.

General games, driving and camera-navigation models are background unless they expose a relevant robot interface. Scene reconstruction with numerical physics, simulator-driven generative rendering, learned dynamics and joint video–action policies are separate categories. Comprehensive coverage means covering these questions and the documented search scope, not every paper containing “world model.”

An important historical predecessor is [UniSim](https://arxiv.org/abs/2310.06114v3): in 2023 it already investigated an interactive generative environment and transferring policies trained in it to reality. WorldGym, EnerVerse-AC, IRASim, Ctrl-World, World4RL and WMPO subsequently explored evaluation, controllability and policy improvement. “Earlier world models could evaluate but could not train policies” is therefore not a valid field-wide history. This UniSim paper is distinct from the similarly named infrastructure used in DexLab.

## Compare interfaces before scores

An action-conditioned model can be written schematically as:

$$
\hat o_{t+1:t+K}\sim p_\phi(\cdot\mid o_0,\hat o_{1:t},a_{t+1:t+K},c).
$$

It answers “given this history and action sequence, what observations might follow?” Here $o_0$ is the initial observation, $\hat o$ generated history, $a$ actions, $K$ the prediction horizon, and $c$ camera, robot or instruction conditions. Predicting observations does not automatically return forces, object state or task success.

| Layer | Required information | Common ambiguity |
| --- | --- | --- |
| Action | Joint position, absolute end-effector pose, relative displacement, gripper, skeleton or contact trajectory; frame, units, frequency and interpolation | Equal dimensionality does not establish equal semantics |
| Observation | Initial images, history, calibration and robot description; RGB, depth, geometry or state output | MJCF / URDF may supply kinematics without running a contact solver |
| Proprioception | Command, kinematic derivation, network prediction or measurement | Returning the previous command as state is not measured dynamics |
| Reward and termination | Human labels, classifier, VLM or geometry; success, timeout and termination definitions | Visual completion, scorer approval and physical completion are different evidence |
| Reset and history | Images, random state, KV/VAE caches, language context and controller state | The same first frame does not guarantee the same hidden state |

**Uranus** conditions multi-view RGB on future joint positions, robot structure and cameras; it does not integrate torques into motion. **GE-Sim 2.0** also predicts proprioception and includes World Judge in the paper system. **PointWorld** predicts action-conditioned 3D point displacements. These representations expose different observables and should not share an undifferentiated “physical ground truth” label.

## Cosmos needs branch-level coverage

Cosmos is a family of foundations, post-trained models and workflows, not one leaderboard row.

| Branch | Actual role | Relationship to a robot training environment |
| --- | --- | --- |
| Cosmos-Predict2.5 robot/action-cond | Future video from observations and robot actions | Robot action conditioning must be evaluated separately from generic text/image video generation |
| Cosmos 3 Forward Dynamics | Observation/control-conditioned prediction within an omnimodal model | Record the conditioning configuration and post-trained checkpoint |
| Cosmos3-Nano-Sim-Bimanual | Stateful streaming prediction driven by robot or camera control | A direct Uranus peer; retain embodiment and adaptation restrictions |
| Cosmos Sim-Transfer / Transfer | RGB generation controlled by depth, segmentation and related spatial signals | An external simulator can own physical state in this hybrid route |
| Cosmos Policy / Cosmos3 Policy | Action generation, or joint future/value prediction for planning | A policy interface does not automatically expose an environment for arbitrary external policies |

[Interactive World Simulation with Cosmos](https://research.nvidia.com/labs/cosmos-lab/cosmos-simulation/) distinguishes action-driven simulation from spatially controlled visual transfer. Its November report measures a median **166 ms per eight-frame chunk** and **48.1 generated frames/s on one GB300** in the specified configuration; 30 fps playback is a different quantity. Retain model, resolution, views, concurrency, hardware and startup latency when comparing performance.

## From prediction to policy learning

### VLAW: real execution calibrates the model, imagined experience updates the policy

[Ctrl-World](https://arxiv.org/html/2510.10125v3) uses multi-view prediction, per-frame action conditioning and history retrieval for policy interaction, then filters successful imagined trajectories for policy fine-tuning. [VLAW](https://arxiv.org/html/2602.12063v2) additionally collects current-policy execution, adapts the world model using successes, failures and intermediate interactions, generates trajectories, filters them with an adapted reward model, and updates the VLA.

![VLAW real-data collection, model adaptation and policy update](https://arxiv.org/html/2602.12063v2/fig5-2.png)

*VLAW Figure 3, unmodified. Real data calibrates the world model; generated experience supplies additional policy data.*

The policy objective can be summarized schematically as weighted flow matching:

$$
\mathcal L(\theta)=\mathbb E_{(o,a)\sim D_{\rm real}\cup D_{\rm syn}}
\left[w(o,a)\mathcal L_{\rm FM}(\theta;o,a)\right].
$$

$D_{\rm real}$ and $D_{\rm syn}$ are real and generated execution data, $w$ encodes successful-trajectory filtering, and $\theta$ denotes policy parameters. This explains why learning from imagined outcomes need not mean PPO. VLAW uses filtered supervised updates and still needs online real data for calibration.

### Motus2: shared interfaces do not mean every component co-evolves

[Motus2](https://arxiv.org/html/2608.30237v2) exposes action, simulation and value interfaces in a shared system. A policy proposes actions, a simulation interface predicts consequences, and a value interface compares them. Training can update action parameters; execution can separately use Best-of-N planning. During its MBRL stage the video backbone and evaluator are frozen, so this is different from VLAW's alternating world-model adaptation.

![Motus2 policy, simulation and value interfaces](https://arxiv.org/html/2608.30237v2/motus2_overview.png)

*Motus2 Figure 1, unmodified. Shared representations should be interpreted alongside information flow and frozen parameters.*

Table 3 compares the same robot checkpoint in a $2\times2$ design, with 20 executions per condition on each of two tasks:

| Model-based policy update | Inference-time planning | Mean success reported by authors |
| --- | --- | --- |
| Off | Off | 65.0% |
| Off | On | 67.5% |
| On | Off | 72.5% |
| On | On | 75.0% |

This separates parameter updates from extra inference search. Two tasks and small samples do not establish a general self-improvement law.

### Different learning loops need different labels

| Route | Examples | What changes and what remains necessary |
| --- | --- | --- |
| Generate demonstrations, then supervised learning | Ctrl-World, Interactive World Simulator, DreamGen | Filtered or teleoperated generated data trains policies; action labels and independent deployment matter |
| RL in a learned visual environment | World-Gymnast, World4RL, WMPO, WoVR, BWM/RLinf | Interactive experience updates policies; reward validity and external evaluation remain separate dependencies |
| Bound imagination error | VLA-MBPO, LS-MBPO, HaWMPO | Short branches, latent residuals or reliability weighting; small prediction error does not guarantee correct action ranking |
| Alternate real and generated experience | VLAW, WorldSample, Rollback | Fresh real execution calibrates or constrains generated experience; count resets, labels and adaptation |
| Coding agent revises a control program | TensorOrbit release report | Grasp poses, thresholds and program logic change; distinguish this from neural-policy RL and gradient planning |

World4RL first appeared in September 2025 and WMPO in November 2025. Later publication dates do not change that chronology. TensorOrbit's official report demonstrates a coding-agent loop; it does not by itself establish a released PPO/GRPO implementation or a field-wide first.

[WoVR v3](https://arxiv.org/html/2602.13977v3) is a particularly relevant training route: KIR initializes generation from keyframes collected in the original environment, masked GRPO accumulates valid steps only up to first success and normalizes by valid trajectory length, and PACE adapts the model using new-policy execution. These address starting states, updates and distribution shift; reward masking does not eliminate dynamics errors. TensorOrbit instead uses Astra to revise control programs from failure observations. Its closest connection to Uranus is an action-driven visual environment, with an additional code-policy optimization workflow. Technical similarity does not establish website borrowing or provenance.

## Test action response separately from visual plausibility

[WorldEcho / WorldSync](https://arxiv.org/html/2608.24885v2) extends queries beyond expert demonstrations to perturbations, cross-state replay, policy actions and broader legal controls. WorldEcho reports both visual integrity and end-effector trajectory error. WorldSync uses action coverage, state-feature supervision and intervention-effect supervision to improve conditioning.

![WorldEcho action queries, visual integrity and trajectory alignment](https://arxiv.org/html/2608.24885v2/worldecho.png)

*WorldSync Figure 3, unmodified. This diagnoses action response and visual validity, not contact forces or complete object dynamics.*

Its intervention supervision compares two actions under a shared observation, instruction and noise, specifically at the diffusion noise endpoint $t=1$, where $x_1^A=x_1^B=\epsilon$:

$$
\mathcal L_{\rm IE}=\left\|(v_\phi^A-v_\phi^B)-(x_0^B-x_0^A)\right\|^2.
$$

$A,B$ denote action conditions, $v_\phi$ a diffusion-flow prediction and $x_0$ the corresponding clean video latent. The question is whether changing only the action changes the prediction in the expected way. This “velocity” is not a physical object's linear velocity. Trajectory metrics additionally inherit pose-estimation and time-alignment errors.

Related work includes MoReWorld's motion-region guidance, ABot-PhysWorld's physical preference alignment, ContactFlow's contact-trajectory conditioning and structured prediction in FlowDreamer / PHANTOM. Better conditioning, better-looking video and independently validated policy gains remain separate acceptance criteria.

## Structured states and native physics can coexist

[OrbiSim](https://arxiv.org/abs/2605.16395v2) separates asset-conditioned explicit dynamics from visual generation. [PointWorld](https://arxiv.org/abs/2601.03782v1) predicts 3D point flow from RGB-D and actions. Both expose more explicit motion representations than RGB alone, without automatically establishing accurate mechanical gradients or calibrated forces.

![OrbiSim asset-conditioned dynamics, visual generation and gradient paths](https://arxiv.org/html/2605.16395v2/Main_260926.png)

*OrbiSim v2 Figure 1, unmodified, illustrates the representation split; this audit pins v2.*

For explicit states, write $\hat s_{t+1}=F_\phi(\hat s_t,a_t,\xi)$ and $\hat o_t=G_\psi(\hat s_t,c)$, with asset or physical parameters $\xi$. State prediction and image generation can be checked independently. A differentiable path still needs three tests: accurate forward trajectories, derivatives matching independent perturbations, and improved external objectives after gradient updates.

Hybrid approaches retain numerical physics for state and use generative models for appearance. Cosmos Transfer and EmbodieDreamer belong in this separate category. Attribute their physical state to the system that computes it, and retain native solvers for force readback and controlled references.

## Compare prediction, evaluation, learning and physical outcomes separately

| Evidence layer | Information to retain | Insufficient inference |
| --- | --- | --- |
| Prediction and interaction | Paired initial states/actions, long-horizon state retention, action response and cost | Video similarity does not establish contact/material accuracy |
| Policy evaluation | Multiple policies/checkpoints, absolute task rates, false positives and false negatives | Correlation does not establish per-episode correctness |
| Model-based learning | Matched initialization/budget; training versus planning versus new data; independent execution | Improved internal reward does not establish external gains |
| Physical transfer | Tasks, layouts, trials, seeds, real-data budget and held-out split | Demonstration, partial progress and full success are different metrics |

The catalogue preserves consequential qualifications: WorldArena 2.0 v2 uses a fixed seed and periodic evaluation with budget-peak selection; some physical appendix numbers measure stage progress. World-Gymnast's WorldGym held-out split is separate from physical AutoEval. Other quantitative checks below retain the paper version and denominator rather than merging incompatible scores.

| Pinned source | Author-reported result and conditions | Consequential qualification |
| --- | --- | --- |
| [GE-Sim 2.0](https://arxiv.org/html/2605.27491v1) | Three physical tasks, reward-filtered BC mean 41.7% → 56.7% | Filtered synthetic-data supervision, not a PPO experiment |
| [VLAW v2](https://arxiv.org/html/2602.12063v2), Table 2 | Five-task mean 46.0% → 86.8%; matched FilteredBC2 is 75.2% | Two online real-data rounds; abstract +39.2pp versus table +40.8pp aggregation remains unresolved |
| [WoVR v3](https://arxiv.org/html/2602.13977v3), main tables | LIBERO one-trajectory SFT 40.5% → 69.5%; 30 physical trials/task, Franka mean 51.1% → 80.0%, Piper 15.5% → 28.9% | Do not substitute older RLinf-documentation numbers; LIBERO includes fresh native-environment data |
| [DexWAC](https://arxiv.org/html/2611.32654v1), §5.5 / Appendix E | Two physical tasks, 30 trials each: 50% vs 20%, 100% vs 70%; DexJoCo multi-seed RL mean 65.50% → 67.75% | Physical evaluation explicitly excludes subsequent policy improvement; its 75% mean does not establish physical gains from imagined RL |
| [OrbiSim v2](https://arxiv.org/html/2605.16395v2) | Physical CableLift final keypoint distance 17.5 ± 6.1 px, versus π0.5 at 62.2 ± 36.3 px | Pixel distance is neither success rate nor metric physical error; trial count is not explicit |
| [BWM](https://arxiv.org/abs/2607.29302v1), Table 7 | Reported hardware mean 71%, including Wipe at 58%, while text specifies 25 trials/task | For one batch of 25 binary trials, rates must be multiples of 4%; repeated-run averaging or another aggregation is not specified, so 58% requires clarification |

BWM's 0.908 correlation compares a fixed MOTIF policy across six tasks, not multiple policies' rankings. RLA-WM v2 selects the best checkpoint within each training seed before averaging to 59.7%, versus BC at 59.1%; selecting again across seeds yields 63.7%. Preserve best-checkpoint selection, means and budget together. This table is an evidence audit, not a cross-paper ranking.

Count foundation training, adaptation, rollout generation, reward inference, policy training, physical execution and resets. Report session latency, stable throughput, memory and concurrency separately. Speedups across different hardware, tasks and horizons should not be multiplied into one headline.

## Public code and full reproduction are different milestones

| Project | Public entry verified in this survey | Remaining boundary |
| --- | --- | --- |
| Cosmos | Branch model cards, code, weights and workflows | Audit embodiment, hardware and recipe per checkpoint |
| GE-Sim 2.0 | Video/proprioception inference, clients and models | The interface accepts RewardClient, but no reward model / World Judge is bundled |
| BWM | Inference, model definitions and weights | Training code is still a README release TODO |
| BWM / RLinf | Model-based PPO and external RoboTwin evaluation workflow | The current port has not reproduced the earlier prototype's PPO gains; policy state uses the previous joint command |
| VLA-MBPO | Model training/serving and policy optimization | Example weights do not represent the strongest paper checkpoint |
| OrbiSim / WorldSample | Papers, project descriptions and demonstrations | Record unreleased components rather than claiming local reproducibility |

These are source audits, not execution results. Future adapters must label commanded, predicted and measured state separately. A learned environment does not automatically supply hidden object state, contact forces or trustworthy reward.

## Adoption order for DexLab

This update adopts the research taxonomy, interface comparisons and evidence distinctions. It does not promote models to verified backends or change existing obligations in [current work](https://github.com/huangkiki/Dexlab/blob/main/docs/current-work.md).

1. **Freeze the interface and independent scorer.** Record action semantics, observation/state timing, state origin, reset/history, scorer inputs and model revision for one task with a qualified native reference.
2. **Compare fixed-action consequences.** Test effective actions, bounded perturbations and no-action controls from matched initial conditions. Preserve all attempts and visual-invalid outcomes; score robot motion, object response and task completion separately.
3. **Then test policy updates.** Match initial policy, data, generation budget and reward. Separate no update, extra planning and parameter training. Evaluate in independent conditions excluded from model adaptation, reporting native and physical outcomes separately.
4. **Consider two-sided adaptation last.** If new real execution updates the world model, use frozen comparison policies to detect evaluator drift before claiming co-evolution.

Priorities are Cosmos Sim / Uranus / GE-Sim 2.0 / BWM for environment interfaces; Ctrl-World / VLAW / Motus2 / WMPO / WoVR for learning mechanisms; WorldEcho / WorldArena 2.0 for evaluation; and OrbiSim / PointWorld for structured state and derivatives. Selection still depends on data, resources and an independent reference.

## Evidence and maintenance

The [bilingual evidence catalogue](robot-world-model-catalogue.md) records works, dates, pinned versions, mechanisms, result scope, official resources and release status. Paper, project and repository evidence are kept distinct. Unknown fields remain unknown; demonstrations do not replace counts, and missing evidence is not proof of failure.

This delivery covers literature/source research, bilingual documentation and research intake. It includes no model inference, training, paired backend experiment or physical-robot validation.
