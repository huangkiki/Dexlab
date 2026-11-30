# Robot world model evidence catalogue

A pinned-source catalogue organized by research question. Read alongside the [research synthesis](robot-world-models.md). Categories describe the role compared here; a work may support other uses.

**Checked 2026-11-30 · 51 works**. [Download the bilingual source manifest](https://huangkiki.github.io/Dexlab/en/latest/_static/research/robot-world-models-catalogue.json).

These are literature and source findings, not DexLab inference, training or physical results. Code, weights, data and training recipes have separate release status. Commit links are provided only after an actual repository audit. Unknown dates are not inferred from identifier months.

## Action-conditioned video and environments

(cosmos25)=
### Cosmos-Predict2.5 · robot action conditioning

A shared foundation that belongs in the survey; robot claims must refer to its action-conditioned variant, rather than generic video scores.

**Pinned source**: [2511.00062v2](https://arxiv.org/html/2511.00062v2).
**First preprint / latest revision**: 2025-10-28 / 2026-02-24.

- **Input**: Initial video/image, text; robot post-training adds time-aligned action sequences
- **Output**: Future RGB video
- **Mechanism**: Flow-matching video foundation model; robot-domain action-conditioning post-training
- **Author-reported evidence**: Base model trained on 200M curated video clips. Robot action capability is a downstream recipe/checkpoint, distinct from generic text/image video generation.
- **Boundary**: Generic base-model video scores do not establish closed-loop robot policy evaluation or physically correct force/contact.
- **Release status**: Official code, pretrained weights, action-conditioned inference/training examples available; individual checkpoints have separate licenses.

Audited source commit: [`a2c298b0a3df`](https://github.com/nvidia-cosmos/cosmos-predict2.5/tree/a2c298b0a3df3778b973fe65e9e58877b292d8a7).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(cosmos3)=
### Cosmos 3

Separate the omnimodal architecture from the particular robot interface and the later Sim-Bimanual specialization.

**Pinned source**: [2606.02800v4](https://arxiv.org/html/2606.02800v4).
**First preprint / latest revision**: 2026-06-01 / 2026-06-23.

- **Input**: Flexible language/image/video/audio/action mixtures
- **Output**: Language, video, audio or actions depending on task and checkpoint
- **Mechanism**: Unified mixture-of-transformers; modality experts and shared attention; omnimodal pretraining and domain post-training
- **Author-reported evidence**: Extensive generation, embodied reasoning, forward/inverse dynamics and policy evaluations; see all 33 extracted numeric tables.
- **Boundary**: Family architecture does not mean every checkpoint exposes every action interface. Cosmos3 Sim is a later specialized streaming report/checkpoint and must be separate.
- **Release status**: Official model family and code index; release/access is checkpoint-specific.

Audited source commit: [`0eab578a8935`](https://github.com/NVIDIA/cosmos/tree/0eab578a8935e26aa41c2b7dc9f5ab00f790a037).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(cosmos-sim)=
### Cosmos3-Nano-Sim-Bimanual

A more direct Uranus peer than generic Cosmos video generation: action inputs and streaming visual feedback, with state, reward and task validity requiring separate evidence.

**Pinned source**: [official technical report 2026-11-04](https://research.nvidia.com/labs/cosmos-lab/cosmos-simulation/technical-report.pdf).
**First preprint / latest revision**: 2026-11-04 / 2026-11-04.

- **Input**: Initial RGB, initial-state language,59D masked unified action:9Dego+(24Dhand+1gripper)×2. Poses are3Dtranslation+6Drotation; hand has wrist9D+5fingertips×3D. Four per-RGB actions per latent,8RGB/chunk.
- **Output**: Streaming RGB chunks (8 decoded frames per chunk in timing experiment)
- **Mechanism**: Bidirectional adaptation → causal teacher forcing → causal consistency distillation → self-forcing DMD; stateful KV cache and streaming decoder
- **Author-reported evidence**: Official Nov4 report Table3: single GB300, 720 chunks across 3 runs, median166ms and P95 169ms per 8-frame chunk, throughput48.1fps with TAEHVSuper; playback30fps. Robot rollout fidelity is separately measured.
- **Boundary**: Bimanual learned visual dynamics and Sim-Transfer driven by an external simulator are distinct. Throughput does not prove force/contact accuracy or end-to-end RL transfer.
- **Release status**: Official technical report and Hugging Face nvidia/Cosmos3-Nano-Sim-Bimanual weights/model card; full family code index is public; training reproducibility must be assessed per branch.

Audited source commit: [`0eab578a8935`](https://github.com/NVIDIA/cosmos/tree/0eab578a8935e26aa41c2b7dc9f5ab00f790a037).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(unisim)=
### UniSim (2023)

A foundational action-conditioned visual simulator; distinguish it from unrelated projects named UniSim.

**Pinned source**: [2310.06114v3](https://arxiv.org/html/2310.06114v3).
**First preprint / latest revision**: 2023-10-09 / 2024-09-26.

- **Input**: Visual history with high-level language or low-level robot actions.
- **Output**: Interactive predicted RGB observations.
- **Mechanism**: A large conditional video diffusion simulator unifies heterogeneous interaction data and supports high-level planning and low-level policy RL in generated observations.
- **Author-reported evidence**: Google UniSim, fixed arXiv 2310.06114v3, was first submitted on 9 October 2023 and revised on 26 September 2024. The paper includes low-level RL in a generated simulator and reported zero-shot real transfer.
- **Boundary**: This Google work is distinct from unrelated simulator projects also named UniSim. It provides no explicit contact/conservation guarantee. Evaluation denominators should be checked per task before citing headline success rates.
- **Release status**: The official project and paper are public; complete training source and model release were not confirmed.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(irasim)=
### IRASim

A predecessor showing that fine-grained temporal action alignment predates the latest large world models.

**Pinned source**: [2406.14540v2; 2025-07-29](https://arxiv.org/html/2406.14540v2).
**First preprint / latest revision**: 2024-06-20 / 2025-07-29.

- **Input**: Initial RGB + fine-grained time-aligned robot action sequence
- **Output**: Future RGB video
- **Mechanism**: Action-conditioned video diffusion; precise per-frame action-video alignment
- **Author-reported evidence**: Push-T planning IoU .637→.961 with candidate selection. RT-1/Bridge7D delta pose+next gripper, LanguageTable2D, RoboNet5D; sample1+15frames or2+10frames.
- **Boundary**: Earlier cached HTML carried wrong canonical metadata. Verified arXiv abs identifies2406.14540v2 dated2025-07-29. Dataset-specific action spaces differ; released old README predates expanded ICCV experiments.
- **Release status**: Official Apache-2.0 training/evaluation/inference code, RT-1/Bridge/LanguageTable data and checkpoints released. New paper real-robot planning data/model not public in old README.

Audited source commit: [`c72b6dade6fc`](https://github.com/bytedance/IRASim/tree/c72b6dade6fcd65971e0aa8ab49ea39b15108c90).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(enerverse-ac)=
### EnerVerse-AC

An essential predecessor for spatial action projection and multi-view robotic world simulation.

**Pinned source**: [2505.09723v1](https://arxiv.org/html/2505.09723v1).
**First preprint / latest revision**: 2025-05-14 / 2025-05-14.

- **Input**: Initial multiview RGB, camera rays, projected future end-effector pose action maps
- **Output**: Future multiview RGB
- **Mechanism**: Spatial action projection; camera-ray conditions; sparse memory video diffusion for streaming closed-loop observation prediction
- **Author-reported evidence**: Official paper includes closed-loop robotic inference and action/multiview comparisons; all2tables and18figure entries preserved.
- **Boundary**: Action maps encode commanded kinematics, not physics solver states; visual and ranking evidence should be kept separate. Released weights are not the paper's multi-view/failure-inclusive training setting.
- **Release status**: Official released checkpoint is SINGLE-VIEW, trained only on public AgiBotWorld and explicitly excludes all failure trajectories because of commercial restrictions. Inference code and a separate minimal challenge training baseline are public. Repo data/code CC BY-NC-SA4.0.

Audited source commit: [`fffbdc364009`](https://github.com/AgibotTech/EnerVerse-AC/tree/fffbdc364009ba30080c837b79f125e8c7d2d2d1).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(vid2world)=
### Vid2World

Include it as the route from video generators to interactive models, with action and planning protocols stated per domain.

**Pinned source**: [2505.14357v3](https://arxiv.org/html/2505.14357v3).
**First preprint / latest revision**: 2025-05-20 / 2026-03-08.

- **Input**: Past observations and candidate action sequence
- **Output**: Future RGB observations and predicted outcomes for planning
- **Mechanism**: Convert pretrained video diffusion to interactive world model; action conditioning and diffusion adaptation; rollout-based planning
- **Author-reported evidence**: Paper spans robotic manipulation, navigation and game-like environments;6numeric tables and66equation entries preserved.
- **Boundary**: Cross-domain demonstrations differ in action space and objective; do not pool their task success or runtime figures into a robot simulator score.
- **Release status**: Training,inference,evaluation code and allRT1/CSGO/RECON+ablation checkpoints released. Official recipes use100ksteps for main domain models,4GPU launch examples;codeMIT.

Audited source commit: [`ae24077adbd0`](https://github.com/thuml/Vid2World/tree/ae24077adbd0783bc6e1b79f705d9b8fad5888ce).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(uranus)=
### Uranus

Compare interfaces, long rollouts, failure coverage and policy rankings; the paper itself shows substantial generalization gaps.

**Pinned source**: [2609.24815v3](https://arxiv.org/html/2609.24815v3).
**First preprint / latest revision**: 2026-09-21 / 2026-09-23.

- **Input**: Future joint positions, MJCF/URDF kinematics, calibrated cameras, reference RGB and recent RGB history
- **Output**: Multi-view future RGB; one latent step corresponds to four RGB timestamps
- **Mechanism**: 1.3B autoregressive flow model; projected skeleton + Plücker rays; causal self-forcing/DMD/PCM distillation; sliding KV cache
- **Author-reported evidence**: RoboTwin5 tasks ×9 policies ×15 episodes/task: rank correlation Pearson.98, MMRV.01 after task adaptation and failure data; human real-consistency train86% vs heldout58%, n50 each.
- **Boundary**: Joint-position-conditioned visuals do not integrate torques or provide contact forces. Task-adapted simulator policy ranking is not universal real-world physical correctness; single-session timing must not be equated to headline24fps.
- **Release status**: Inference SDK/code and weights released; complete training pipeline not established as released.

Audited source commit: [`7f9626cfe7a3`](https://github.com/D-Robotics-AI-Lab/Uranus-OSS/tree/7f9626cfe7a3f8c3b914703d533d7d674ee798ea).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(gesim2)=
### GE-Sim 2.0

Its state expert and task judge address missing simulator interfaces, but public evidence does not establish a fully reproducible RL stack.

**Pinned source**: [2605.27491v1](https://arxiv.org/html/2605.27491v1).
**First preprint / latest revision**: 2026-05-26 / 2026-05-26.

- **Input**: Three-view initial RGB, sparse memory, dual-arm14D end-effector pose/gripper commands
- **Output**: Three-view RGB +16D joint/gripper state; separate learned task judge
- **Mechanism**: Cosmos-Predict2-2B; raymaps+rendered pose maps; state flow-matching expert; event-supervised judge; few-step DMD2
- **Author-reported evidence**: 6-task mean closed-loop outcome accuracy .63 CtrlWorld →.81 GE-Sim2 with state; recall .25→.82. Three real tasks reward-filtered BC average41.7%→56.7%.
- **Boundary**: Published post-training proof is filtered BC, not a demonstrated PPO result. Public reward client has no bundled judge. Paper says25frames/2.3s abstract vs100frames/2.3s section; avoid unqualified fps.
- **Release status**: Public inference code and visual/state weights; README exposes pluggable reward client with none bundled; judge/training openness incomplete.

Audited source commit: [`508c60f1a737`](https://github.com/AgibotTech/GE-Sim-V2/tree/508c60f1a737a54ad2aaa974e63489c7f0c1b1a2).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(dreamdojo)=
### DreamDojo

The key is transferring interaction knowledge from action-free human videos, followed by costly robot-specific action alignment.

**Pinned source**: [2602.06949v1](https://arxiv.org/html/2602.06949v1).
**First preprint / latest revision**: 2026-02-06 / 2026-02-06.

- **Input**: Initial egocentric RGB + target-robot relative action sequence after embodiment adaptation
- **Output**: Future single-view RGB
- **Mechanism**: 44,711h human video pretraining; continuous latent action proxy; target-robot fine-tuning; temporal-consistency flow loss; self-forcing distillation
- **Author-reported evidence**: 2B/14B pretrained140k steps on256H100; robot post-train50k steps128H100; distilled2B10.81fps on1H100. Fruitpacking20scenes, 5fruits per scene; policy-rank r=.995, MMRV=.003.
- **Boundary**: Success scores often overestimate real outcomes; uncommon actions and nuanced failures remain weak; single-view model; ranking experiment is narrow.
- **Release status**: Official code covers latent-action training,pretraining,post-training,distillation and evaluation; all2B/14B pretrained/post-trained weights,GR1post-training and evaluation sets released.44k-hour human mixture not fully downloadable. CodeApache2.

Audited source commit: [`02f119b759d5`](https://github.com/NVIDIA/DreamDojo/tree/02f119b759d5c7f84a399fdeea3c6e82e7ed6cff).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(giga)=
### GigaWorld-1

Use it to anchor evaluation methodology: video quality and policy evaluator reliability are different quantities.

**Pinned source**: [2607.02642v1](https://arxiv.org/html/2607.02642v1).
**First preprint / latest revision**: 2026-07-02 / 2026-07-02.

- **Input**: Initial robot observations and aligned control sequence; evaluator protocol includes policy rollouts
- **Output**: Action-conditioned video and outcome-based evaluator metrics
- **Mechanism**: 12k+ hours pretraining and action adaptation; benchmark-driven study of7 models,4 action representations and long/OOD rollouts
- **Author-reported evidence**: 324,000 manually annotated simulated trajectories paired with real policy execution in benchmark analysis; author reports14.9% gain on core evaluator-alignment metric.
- **Boundary**: Benchmark aggregate does not mean324k independent real hardware trials. Visual fidelity is not a sufficient proxy for reliable policy rankings.
- **Release status**: Stage1 Nano/Pro weights,stage1+stage2 DMD2 training,inference and toy data public. WMBench partially public. Stage2 distilled weights,RLposttraining,other-domain recipes and optimized acceleration framework coming soon; codeApache2.

Audited source commit: [`0ad5e2b10424`](https://github.com/open-gigaai/giga-world-1/tree/0ad5e2b10424f6680f9836fd7055fb43d8e5855d).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(bwm)=
### BWM

A promising lower-cost data engine, with cost relative to a pretrained 5B backbone and an incomplete public training pipeline.

**Pinned source**: [2607.29302v1](https://arxiv.org/html/2607.29302v1).
**First preprint / latest revision**: 2026-07-31 / 2026-07-31.

- **Input**: Initial frame, rolling history,14D absolute dual-arm end-effector/gripper sequence
- **Output**: Future RGB chunks
- **Mechanism**: Wan2.2-TI2V-5B; per-frame cross-attention + temporal AdaLN actions; anchor/history prefix overwrite; future-only flow loss; replay/clip data engine
- **Author-reported evidence**: 32A800,12ksteps,929GPUh. WorldArena50tasks evaluator r=.978 across5policy levels; two-task synthetic data policy success94.5% vs realdata71.5%,100executions/task. Physical6tasks report71%mean vs realonly50.67%; evaluator failure-inclusive r=.908 andMAE14.67, success-only r=.158/MAE36.67.
- **Boundary**: Full PDF independently read after HTML truncation. Table7 says25trials/task but BWM wipe58% is incompatible with a single25-trial denominator;71% average is author-reported and needs clarification. Physical evaluator r=.908 is across6tasks for fixed policy, not across policy variants. Current README training code unchecked. The 58% versus 25-trial question assumes a single batch of binary trials; repeated-run averaging or another aggregation is not specified.
- **Release status**: Inference/model/weights public; complete training code TODO in audited README.

Audited source commit: [`cc0bc74ec248`](https://github.com/boundless-large-model/boundless-world-model/tree/cc0bc74ec24867975f1dd26939f3864343368367).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(abot)=
### ABot-PhysWorld

Physics alignment is a distinct training route, while preference scores do not substitute for measured contact and force accuracy.

**Pinned source**: [2603.23376v2](https://arxiv.org/html/2603.23376v2).
**First preprint / latest revision**: 2026-03-24 / 2026-03-27.

- **Input**: Initial RGB + robot action/embodiment conditions
- **Output**: Action-conditioned manipulation video
- **Mechanism**: 14B DiT; action-aligned post-training and physics-oriented preference/reward alignment
- **Author-reported evidence**: Authors evaluate controllability, video metrics and physics adherence including physical plausibility benchmarks; numeric tables preserved in assets.
- **Boundary**: Physics preference alignment is not explicit contact integration; benchmark physics scores do not certify conservation, collision constraints or force outputs.
- **Release status**: SFT,DPO,A2V training and inference code,model weights,v1SFT dataset,and EZS-Bench evaluation/data all publicly linked in audited official README.

Audited source commit: [`7d47080ea122`](https://github.com/amap-cvlab/ABot-PhysWorld/tree/7d47080ea122346e6b7c1cb37c2a8d43730f624c).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(ropedia)=
### Ropedia W0

It broadens coverage to loco-manipulation and should be grouped separately from stationary dual-arm simulators.

**Pinned source**: [2610.26855v1](https://arxiv.org/html/2610.26855v1).
**First preprint / latest revision**: 2026-10-19 / 2026-10-19.

- **Input**: Egocentric observations and unified human/robot loco-manipulation controls
- **Output**: Egocentric future video; task/embodiment-dependent action interface
- **Mechanism**: Xp-Data10kh human+3kh robot; unified multimodal annotations and embodiment/action adaptation
- **Author-reported evidence**: Cross-embodiment locomotion/manipulation evaluations;14numeric tables and29figure entries preserved.
- **Boundary**: Data-hour coverage is not equivalent to successful deployment across arbitrary embodiments; single-view ego output and task-conditioned adaptation limits apply. The paper's4-step/21fps model must not be treated as a released streaming checkpoint; README released inference uses50steps.
- **Release status**: Released5B pre/midtrained weights,5B inference and Xp-Teleop data. A14B,benchmark-tuned checkpoints,evaluation code/data and post-training code remain TODO. Code Apache2,weights CC BY-NC4,data CC BY4.

Audited source commit: [`759b192fcb0a`](https://github.com/Ropedia/ropedia-w0/tree/759b192fcb0aed48695ace42a4eb2fd7e48c12b9).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(paiworld)=
### PAIWorld

Its useful distinction is between the cross-view communication path and geometric supervision; 3D consistency is not physical correctness.

**Pinned source**: [2606.18375v3](https://arxiv.org/html/2606.18375v3).
**First preprint / latest revision**: 2026-06-16 / 2026-06-23.

- **Input**: Multi-view RGB, camera geometry, text or rendered spatial robot-action maps
- **Output**: Geometrically coordinated multi-view future RGB
- **Mechanism**: Geometry-aware cross-view attention + camera/ray Geo-RoPE + frozen DepthAnything3 relation distillation (3D-REPA)
- **Author-reported evidence**: 30k iterations,~30kH200GPUh; MEt3R14.20 vs15.75 Genie; WorldArena snapshotEWM72.31.
- **Boundary**: 3D visual consistency is not contact physics; physical interaction and closed policy/data loop are future work. Official project says Code soon.
- **Release status**: Official project page explicitly says Code soon as checked2026-11-30; code/weights not verified released.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(ctrl-world)=
### Ctrl-World

A controllable multi-view video environment and synthetic-data source; its improvement experiment is filtered supervised learning, not online policy-gradient RL.

**Pinned source**: [2510.10125v3](https://arxiv.org/html/2510.10125v3).
**First preprint / latest revision**: 2025-10-11 / 2026-03-01.

- **Input**: Multi-view RGB history and robot pose/action chunks
- **Output**: Temporally consistent multi-view future RGB
- **Mechanism**: Memory-conditioned, frame-level action-controlled diffusion; manually filtered imagined successes provide supervised policy data.
- **Author-reported evidence**: 256 ten-second validation clips; spatial instruction following 28.75→87.5% and shape instruction following 43.74→91.25% in appendix tables.
- **Boundary**: Synthetic-data gains concern instruction understanding; no blanket claim about contact-force accuracy or low-level policy improvement is supported.
- **Release status**: DROID pretraining, inference, VLAW world-model post-training code, and Ctrl-World weights are linked; not executed.

Audited source commit: [`99fb20683fd7`](https://github.com/Robert-gyj/Ctrl-World/tree/99fb20683fd79dfa6d0c6feb9d49c6c55eecd50d).

[Official project](https://ctrl-world.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(interactive-world-simulator)=
### Interactive World Simulator

Default128×128, constrained action spaces, graded task scores and in-distribution correlation. Model-only pi0.5 score73.1 vs88.8 real-data score; not universal data parity.

**Pinned source**: [2603.08546v1](https://arxiv.org/html/2603.08546v1).
**First preprint / latest revision**: 2026-03-09 / 2026-03-09.

- **Input**: RGB history and constrained robot actions
- **Output**: Future RGB observations, teleoperated synthetic demonstrations, and policy task scores
- **Mechanism**: Consistency-decoder autoencoding followed by frozen-autoencoder latent consistency dynamics; human teleoperation collects imagined demonstrations for imitation learning.
- **Author-reported evidence**: Six physical interaction domains, about600 play episodes/task;15FPS on one4090;100 demonstrations per source comparison;10physical trials per data point,20matched configurations for policy correlation.
- **Boundary**: Default128×128, constrained action spaces, graded task scores and in-distribution correlation. Model-only pi0.5 score73.1 vs88.8 real-data score; not universal data parity.
- **Release status**: Code/weights and commit not independently inspected in this targeted supplemental audit; retain existing full note as a lead.

*Reading scope: Targeted supplemental audit, reusing an existing full note; not a new exhaustive reading.*

(genie-envisioner)=
### Genie Envisioner

Closed-loop simulator and action decoding do not establish autonomous policy-gradient RL. Parallel-jaw tabletop scope; proxy/human-partial evaluation and single-source pretraining.

**Pinned source**: [2508.05635v3](https://arxiv.org/html/2508.05635v3).
**First preprint / latest revision**: 2025-08-07 / 2025-11-04.

- **Input**: Language/visual history and14D dual-arm end-effector/gripper trajectories
- **Output**: GE-Act actions, GE-Sim future videos, and EWMBench proxies
- **Mechanism**: GE-Base video pretraining; GE-Act flow action decoder; GE-Sim hierarchical Pose2Image and motion-vector conditioning with LTX or Cosmos2 backbone.
- **Author-reported evidence**: 2025 predecessor; AgiBot-World-Beta-only pretraining; action-conditioned GE-Sim Cosmos2/LTX PSNR20.7/19.9 and dynamic-consistency.85/.78 in Table2.
- **Boundary**: Closed-loop simulator and action decoding do not establish autonomous policy-gradient RL. Parallel-jaw tabletop scope; proxy/human-partial evaluation and single-source pretraining.
- **Release status**: Current code/weights and commit not re-audited; fixed paper release promises must be distinguished from current public repository contents.

*Reading scope: Targeted supplemental audit, reusing an existing full note; not a new exhaustive reading.*

(tensororbit)=
### TensorOrbit

Code-policy revision in a learned sandbox is the demonstrated learning mechanism; physical comparisons are promising but release and evaluation details remain incomplete.

**Pinned source**: [official-report-v1.0-2026-11-30](https://www.tensorworld.com/blog/orbit/v1.0/).
**First preprint / latest revision**: 2026-11-30 / 2026-11-30.

- **Input**: Past image/video observations, end-effector pose trajectories, and gripper commands
- **Output**: Future visible robot/object observations; Astra separately revises reusable robot code
- **Mechanism**: Astra repeatedly executes code policies inside an action-conditioned learned visual simulator, revises programs from predicted failure traces, then deploys fixed programs on a physical robot.
- **Author-reported evidence**: Official comparison covers10 tasks with10 layouts/task; author-reported physical success97% direct,47% reconstructed simulation,88% physical iteration,85% TensorOrbit; selected30-task physical video gallery.
- **Boundary**: Code revision is distinct from neural policy-gradient RL. Trial repeats and per-task rates are not disclosed. Timing changes parallelism; model baselines have different action interfaces. No independent external reproduction established.
- **Release status**: No architecture paper, code, weights, or executable API link found in inspected report; only official report and demonstrations.

*Reading scope: Full official release-report audit, not an academic paper or independent reproduction.*

## Policy improvement with world models

(world-gymnast)=
### World-Gymnast

Direct model-based GRPO improves four physical tasks, with task-dependent gains and a clear held-out-model versus physical evaluation distinction.

**Pinned source**: [2602.02454v1](https://arxiv.org/html/2602.02454v1).
**First preprint / latest revision**: 2026-02-02 / 2026-02-02.

- **Input**: Initial RGB image, language goal, and OpenVLA action chunks
- **Output**: Imagined RGB trajectories, VLM rewards, updated policy weights
- **Mechanism**: GRPO in WorldGym; separate variants add single-image test-time training or real-data Dyna model updates.
- **Author-reported evidence**: Four physical tasks, 50 trials each (five groups of ten): SFT [40,62,4,8]% to [58,62,72,78]%; 58→74 refers to model evaluation, not physical trials.
- **Boundary**: Task gains vary; drawer closing is below SIMPLER (62 vs 74). Test-time training can overfit; fixed-model and Dyna variants must be distinguished.
- **Release status**: GRPO training implementation and example launcher are public; a complete policy checkpoint release is not established by the README.

Audited source commit: [`59c83a6e121f`](https://github.com/world-gymnast/world-gymnast/tree/59c83a6e121fc1e099b39a4d6e01421cf1aa55c7).

[Official project](https://world-gymnast.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(world4rl)=
### World4RL

A 2025 predecessor for policy refinement in learned visual dynamics, with 120 physical evaluation trials across six tasks.

**Pinned source**: [2509.19080v2](https://arxiv.org/html/2509.19080v2).
**First preprint / latest revision**: 2025-09-23 / 2026-03-19.

- **Input**: RGB histories, robot actions, and a pretrained behavior policy
- **Output**: Future RGB, learned reward, and PPO-refined policy
- **Mechanism**: Two-hot action encoding and memory-conditioned diffusion dynamics form a frozen visual environment for PPO.
- **Author-reported evidence**: Six Meta-World tasks over three seeds, mean 51.5→67.5%; six physical tasks with 20 trials each, BC68.3%, DP88.3%, World4RL93.3%.
- **Boundary**: First arXiv release is September 2025; August 2026 is the journal date. No independent physical-validity replication was found.
- **Release status**: Project page Code button has no usable repository target; a guessed world4rl/world4rl repository failed verification.

[Official project](https://world4rl.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(wmpo)=
### WMPO

A 2025 model-based policy-optimization baseline; its simulation rollout budget must not be described as a physical-robot budget.

**Pinned source**: [2511.09515v1](https://arxiv.org/html/2511.09515v1).
**First preprint / latest revision**: 2025-11-12 / 2025-11-12.

- **Input**: Limited policy rollouts from physical or native simulation environments
- **Output**: Imagined pixel trajectories, VideoMAE reward, GRPO-refined VLA
- **Mechanism**: OXE-pretrain an OpenSora/STDiT3 video world model, adapt to policy failures, then perform on-policy GRPO in imagination.
- **Author-reported evidence**: Four MimicGen tasks: mean 33.6→47.1% with 128 trajectories and 57.6% with 1280; one physical insertion task, 30 trials, 53→70%.
- **Boundary**: MimicGen “real trajectories” mean native-simulator data, not physical-robot rollouts. Physical setup uses 200 demos plus 128 policy rollouts.
- **Release status**: World/policy training code, data, and checkpoints are public; complete weights/data total 364GiB + 530GiB; not downloaded or run.

Audited source commit: [`c836d74ec6f4`](https://github.com/WM-PO/WMPO/tree/c836d74ec6f4525c93fe980d54d0ca870118615a).

[Official project](https://wm-po.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(wovr)=
### WoVR

A key omission for VLA RL: it explicitly manages imperfect imagined dynamics.

**Pinned source**: [2602.13977v3](https://arxiv.org/html/2602.13977v3).
**First preprint / latest revision**: 2026-02-15 / 2026-11-05.

- **Input**: Current observations, numeric low-level actions, task context, intermediate keyframes, and occasional trajectories collected by the evolving policy.
- **Output**: Action-conditioned imagined videos and post-trained VLA policies.
- **Mechanism**: A Wan2.2-TI2V-5B simulator combines dual-channel action injection, first-frame anchoring, and noisy contexts. Keyframe-Initialized Rollouts reduce error depth; valid-prefix GRPO and low-frequency PACE policy/model co-evolution regulate learning under model errors.
- **Author-reported evidence**: Version 3 Table 2: LIBERO one-trajectory SFT 40.5→69.5%, full SFT 88.1→96.0% (the prose says 95.9%). Each suite has a 2,500-environment-trajectory budget split 1,500+1,000 for PACE. Real tasks have 30 trials each: Franka average 51.1→80.0%, Piper 15.5→28.9%; π0.5 on Piper 34.4→56.7%.
- **Boundary**: PACE requires additional original-environment data after policy evolution. Keyframes and masks manage rather than eliminate dynamics errors. Older RLinf documentation reports different figures and must not be mixed with version 3. Not every appendix configuration was cross-checked.
- **Release status**: Public RLinf documentation and implementation entry points are available; this audit is static.

Audited source commit: [`c663d6f32ecc`](https://github.com/RLinf/RLinf/tree/c663d6f32ecc251ce5c16ca7b09a86a5544bdbdf).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(vlaw)=
### VLAW

An alternating real-data loop calibrates a world model and filters imagined successes; the main missing control is broad evidence beyond five tasks.

**Pinned source**: [2602.12063v2](https://arxiv.org/html/2602.12063v2).
**First preprint / latest revision**: 2026-02-12 / 2026-02-15.

- **Input**: DROID plus online physical success/failure trajectories
- **Output**: Adapted Ctrl-World, success classifier, and pi0.5 policy
- **Mechanism**: Alternate physical collection, DROID-regularized world-model adaptation, synthetic rollout generation, and success-weighted flow matching.
- **Author-reported evidence**: Five tasks, 25 warm-up demonstrations each, 50 real trajectories per task per iteration, two iterations; Table 2 mean .460→.868, versus matched filtered BC .752.
- **Boundary**: Online physical interaction remains essential. Abstract +39.2pp versus table-derived +40.8pp is an unresolved aggregation discrepancy.
- **Release status**: Official Ctrl-World repository exposes the world-model post-training component; complete VLAW policy/reward training and checkpoints are not verified.

Audited source commit: [`99fb20683fd7`](https://github.com/Robert-gyj/Ctrl-World/tree/99fb20683fd79dfa6d0c6feb9d49c6c55eecd50d).

[Official project](https://sites.google.com/view/vlaw-arxiv).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(vla-mbpo)=
### VLA-MBPO

Short replay-rooted model rollouts offer controlled gains, while its horizon ablation exposes compounding model error.

**Pinned source**: [2603.20607v1](https://arxiv.org/html/2603.20607v1).
**First preprint / latest revision**: 2026-03-21 / 2026-03-21.

- **Input**: Offline head/wrist images, states, and pi0.5 rollout chunks
- **Output**: UMM-generated future observations/reward and a FlowNoise-PPO policy
- **Mechanism**: BAGEL-based joint dynamics/reward modeling feeds short replay-rooted branched rollouts and chunked policy updates.
- **Author-reported evidence**: 40 LIBERO tasks, 50 trials each: 76.8→85.9%; LIBERO Long two-chunk rollouts66.8% versus full-horizon52.8%; five physical tasks, 50 trials each.
- **Boundary**: Requires demonstrations and about 50 on-policy collection trajectories per task. Short rollouts limit but do not eliminate model bias.
- **Release status**: Training/serving code and toy one-shot-policy/early Bagel checkpoints are public; stronger paper checkpoints remain unverified.

Audited source commit: [`5e2b21044f2e`](https://github.com/LAMDA-RL/VLA-MBPO/tree/5e2b21044f2ef2189c22777643cf10e80a83bc13).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(ls-mbpo)=
### LS-MBPO

Frozen-VLA residual learning uses latent subchunk feedback and additional online branch roots; two physical ALOHA tasks are present, and hardware-normalized speedup remains unproven.

**Pinned source**: [2611.27645v1](https://arxiv.org/html/2611.27645v1).
**First preprint / latest revision**: 2026-11-20 / 2026-11-20.

- **Input**: Offline visual/action data, frozen pi0.5 chunks, and additional online branch roots
- **Output**: Latent subchunk states, residual corrections, reward and value
- **Mechanism**: Hierarchical Forcing trains recursive latent dynamics; TD3 optimizes a lightweight residual policy around a frozen VLA, with five-step feedback.
- **Author-reported evidence**: LIBERO: 40 tasks × 50 trials; Long 52→71.2. RoboTwin: three tasks × 80 trials, 97.5/95/83.8%. ALOHA: two physical tasks ×20 trials, Fig.3a; 400 offline and 100 expert trajectories/task. Section4.1 gives a generic online schedule of10 trajectories/epoch for10epochs, without separately itemizing the additional physical budget.
- **Boundary**: Also collects ten environment trajectories per epoch for ten epochs. It trains a residual, not full VLA weights; cross-GPU time comparisons are not normalized speedups.
- **Release status**: Repository, checkpoints, and executable release were not verified.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(worldsample)=
### WorldSample

A real-robot grounded sampling loop reduces physical interaction, rather than removing it; the public release is incomplete.

**Pinned source**: [2607.02431v1](https://arxiv.org/html/2607.02431v1).
**First preprint / latest revision**: 2026-07-02 / 2026-07-02.

- **Input**: Online Galaxea A1X physical rollouts, demonstrations, and human interventions
- **Output**: Counterfactual model transitions and a real/synthetic RL policy
- **Mechanism**: Continuously ground dynamics in real rollouts; expand local action alternatives and gate synthetic samples with Policy-Paced Learning.
- **Author-reported evidence**: Five physical tasks: final mean82% versus HiL-SERL56%; mean real training23K versus56K steps (59% reduction).
- **Boundary**: Reduces rather than removes physical interaction. Human intervention and online grounding remain in the pipeline.
- **Release status**: Official project labels both RL framework and world-model release Coming Soon; no executable release verified.

[Official project](https://xxreinsno.github.io/worldsample/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(rollback)=
### Rollback

Backtracking improves credit assignment in three physical tasks, but adaptation and fidelity data overlap and compute cost constrain the evidence.

**Pinned source**: [2610.36068v1](https://arxiv.org/html/2610.36068v1).
**First preprint / latest revision**: 2026-10-26 / 2026-10-26.

- **Input**: Real multiview histories, action chunks, and restorable GE-Sim2 contexts
- **Output**: Search branches, backed-up values, and advantage-conditioned pi0.5
- **Mechanism**: PUCT/progressive-widening backtracking supports tree-value supervision; real rollout LoRA adaptation and advantage-conditioned policy updates.
- **Author-reported evidence**: Three physical tasks69.33/40/64.44% versus58.67/28.89/52.59%; denominators150/90/135; 48H200 system.
- **Boundary**: Curling64-episode fidelity data also informs adaptation and is not held out. State restoration is not exclusive to neural simulators.
- **Release status**: Repository, checkpoints, and executable release were not verified.

[Official project](https://rollback-wm.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(hawmpo)=
### HaWMPO

Complements WoVR by using reliability estimates to modulate policy updates.

**Pinned source**: [2609.09941v1](https://arxiv.org/html/2609.09941v1).
**First preprint / latest revision**: 2026-09-09 / 2026-09-09.

- **Input**: Imagined video chunks, robot actions, current/initial frames, and reference-based reliability signals for supervision.
- **Output**: A hallucination estimate and reliability-weighted VLA policy updates.
- **Mechanism**: A hallucination-aware model learns composite quality/feature/trajectory/depth targets. Reward-Soft scales rewards by 1−αH before GRPO. The learned detector does not require observed future frames at inference.
- **Author-reported evidence**: LIBERO Spatial/Goal/Object average rises from 48.7% to 63.7%; the reproduced WoVR* baseline is 60.9% and explicitly omits PACE. G1 real tasks have 20 trials per method/task: 15/20→17/20 and 12/20→15/20. A 50-chunk human-label set gives HAM AUROC 0.9375 with 95% CI [0.8648,0.9911].
- **Boundary**: WoVR* is not the full WoVR pipeline. HAM and Reward-Soft are ablated together. Proxy-target regression is not independent physical validation, and detector differences were not established as statistically significant.
- **Release status**: The paper is available; complete public code was not confirmed.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

## Joint action/world modeling and data generation

(motus)=
### Motus

A unified latent-action model; its real-robot partial-credit scores and imitation experiments should stay separate from Motus2 policy optimization.

**Pinned source**: [2512.13030v2](https://arxiv.org/html/2512.13030v2).
**First preprint / latest revision**: 2025-12-15 / 2025-12-25.

- **Input**: Language, visual history, states, and optional action/future conditions
- **Output**: Robot actions, future video, and latent actions
- **Mechanism**: Three-expert Mixture-of-Transformers with mode-dependent diffusion supports joint action/world modeling and supervised adaptation.
- **Author-reported evidence**: 50+ RoboTwin tasks; real AC-One average63.22 and ALOHA59.30 are partial-credit scores across different task sets.
- **Boundary**: Partial success cannot be labeled full-task completion. This paper does not establish the same model-based RL loop as Motus2.
- **Release status**: Three-stage training/inference code and Stage1/Stage2/RoboTwin checkpoints are public; project page currently404, GitHub valid; not executed.

Audited source commit: [`88f6fe30c62a`](https://github.com/thu-ml/Motus/tree/88f6fe30c62af033874b0a2e48ad1cbdaf12cfdf).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(motus2)=
### Motus2

A useful two-by-two study separates planning from weight updates, with frozen world/video and evaluator components during MBRL.

**Pinned source**: [2608.30237v2](https://arxiv.org/html/2608.30237v2).
**First preprint / latest revision**: 2026-08-31 / 2026-09-10.

- **Input**: Multiview history, task text, candidate action chunks, optional tactile history
- **Output**: Actions, predicted video, value, and NFT-updated action parameters
- **Mechanism**: Action-first shared-model factorization supports independent planning and NFT policy-learning switches; video backbone and evaluator stay frozen during MBRL.
- **Author-reported evidence**: Two tasks, 20 trials each: baseline65%, planning67.5%, MBRL72.5%, both75%; 130K hours denotes raw recorded human data, not filtered training hours.
- **Boundary**: Small real-task denominator and no broad multi-seed proof. Frozen-model policy optimization differs from bilateral continual world/policy adaptation.
- **Release status**: Stage1 weights and Stage1/2/SFT/memory code are public; Stage2 checkpoint unchecked and no MBRL/NFT release verified in README.

Audited source commit: [`4de816b6600e`](https://github.com/shengshu-ai/Motus2/tree/4de816b6600e706a2bfe476911605d473ed1cf44).

[Official project](https://motus-robotics.github.io/motus2/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(cosmos-policy)=
### Cosmos Policy

Cosmos belongs in the core landscape, but the control/planning paper must be distinguished from video generation and data-augmentation products.

**Pinned source**: [2601.16163v1](https://arxiv.org/html/2601.16163v1).
**First preprint / latest revision**: 2026-01-22 / 2026-01-22.

- **Input**: Robot observations/text/state with non-image quantities encoded as latent frames
- **Output**: Action chunks, future observations, and success values
- **Mechanism**: Post-train Cosmos Predict2 jointly for action, world, and value prediction; rollout-based world/value refinement enables best-of-N planning.
- **Author-reported evidence**: LIBERO98.5% over6000 trials; RoboCasa24 tasks67.1% over3600 trials; ALOHA four-task overall93.6 is a graded task score.
- **Boundary**: Cosmos Policy is distinct from Cosmos Predict, Transfer, and DreamGen. Graded ALOHA scores are not all binary completion; planning is not GRPO.
- **Release status**: Training/evaluation/planning code and official HuggingFace model/data collection are available; not executed.

Audited source commit: [`18a2accadf4e`](https://github.com/nvlabs/cosmos-policy/tree/18a2accadf4e7a3531e56754102af5a24d2316da).

[Official project](https://research.nvidia.com/labs/cosmos-lab/cosmos-policy/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(dexwac)=
### DexWAC

Physical trials evaluate the pretrained actor without imagined policy improvement; the multi-seed improvement evidence is confined to simulation and includes skill regressions.

**Pinned source**: [2611.32654v1](https://arxiv.org/html/2611.32654v1).
**First preprint / latest revision**: 2026-11-24 / 2026-11-24.

- **Input**: Visual/language/proprioceptive context and action candidates
- **Output**: Action chunk, endpoint visual/state prediction, reward, continuation, and value
- **Mechanism**: Unified actor–world–critic pretraining, rollout adaptation, then frozen-backbone imagined PPO or critic-guided best-of-N.
- **Author-reported evidence**: Eight DexJoCo tasks, 50 episodes×3 seeds each: PPO65.50→67.75%; physical tasks50/100% versus20/70%, 30 trials each, without policy improvement.
- **Boundary**: Physical gains validate the pretrained actor only. Endpoint prediction hides within-chunk contact events; optimization regressions and model exploitation are documented.
- **Release status**: Official training-code and checkpoint release not verified; paper explicitly has no large-scale robot pretraining evaluation.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(diwali)=
### DiWALI

Human play reduces action-label requirements, while robot play and a grounded decoder remain essential to execution.

**Pinned source**: [2611.24836v1](https://arxiv.org/html/2611.24836v1).
**First preprint / latest revision**: 2026-11-18 / 2026-11-18.

- **Input**: Matched-workspace human/robot play video and limited robot action labels
- **Output**: Shared latent actions, RSSM states, decoded robot chunks, and PPO policy
- **Mechanism**: Learn dynamics/latent actions from human and robot play; separately train a state-conditioned robot decoder; improve latent-action diffusion policy in a frozen model.
- **Author-reported evidence**: 11 CALVIN tasks over3 seeds; three physical tasks,20 rollouts/task×3 seeds: mean53→70%; two hours each robot and human play.
- **Boundary**: Human play uses the same workstation, not arbitrary internet video. Robot play is still needed to ground execution; limited initial configurations.
- **Release status**: Repository, checkpoints, and executable release were not verified.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(dreamgen)=
### DreamGen

Place under synthetic policy data rather than an interchangeable interactive simulator.

**Pinned source**: [2505.12705v2](https://arxiv.org/html/2505.12705v2).
**First preprint / latest revision**: 2025-05-19 / 2025-06-17.

- **Input**: An initial robot image and a language task specification.
- **Output**: Synthetic demonstration videos and pseudo-action labels for policy learning.
- **Mechanism**: Adapt an image-to-video model to robot data, generate novel behavior videos, infer actions with an inverse/latent action model, and train imitation policies.
- **Author-reported evidence**: The paper evaluates 22 novel behaviors across 10 environments; this entry is fixed to arXiv 2505.12705v2.
- **Boundary**: Its main interface is a synthetic-data engine, not an arbitrary low-level-action interactive environment. Generation, inverse-action labeling, and policy learning each contribute to outcomes.
- **Release status**: Official project and component releases exist; the complete pipeline release was not independently audited.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(dreamzero)=
### DreamZero

A representative joint world-action policy, not automatically an independent environment.

**Pinned source**: [2602.15922v1](https://arxiv.org/html/2602.15922v1).
**First preprint / latest revision**: 2026-02-17 / 2026-02-17.

- **Input**: Robot observations, language, and interaction history.
- **Output**: Joint future videos and robot action chunks.
- **Mechanism**: A 14B autoregressive world-action model couples video and action generation with closed-loop observation feedback.
- **Author-reported evidence**: The paper reports 7 Hz closed-loop operation and adaptation to a new embodiment with 30 minutes / 55 YAM trajectories.
- **Boundary**: Task progress and task success must remain distinct. A joint world-action policy is not automatically an independent environment for training other policies.
- **Release status**: Official source is publicly available; no model execution was performed in this audit.

Audited source commit: [`ab790c198fbc`](https://github.com/dreamzero0/dreamzero/tree/ab790c198fbce33503358efbbd4187ce9a89adf3).

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(lingbotva)=
### LingBot-VA

Explain real-observation feedback to avoid overstating open-loop simulation stability.

**Pinned source**: [2601.21998v2](https://arxiv.org/html/2601.21998v2).
**First preprint / latest revision**: 2026-01-29 / 2026-03-22.

- **Input**: Vision, language, action history, and fresh observation keyframes.
- **Output**: Causal future video and robot actions.
- **Mechanism**: A video-action Mixture-of-Transformers combines causal prediction, observation feedback, and asynchronous action execution.
- **Author-reported evidence**: The fixed paper is arXiv 2601.21998v2; official GitHub and Hugging Face model entries are available.
- **Boundary**: Closed-loop correction uses real observations. Results do not establish unlimited accurate open-loop imagined simulation.
- **Release status**: Official source and model weights are publicly available.

Audited source commit: [`7c6ffa9bfc4b`](https://github.com/robbyant/lingbot-va/tree/7c6ffa9bfc4b83582cafc860fab4c82cc7deeeeb).

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

## Structured state, geometry and hybrid physics

(orbisim)=
### OrbiSim

A close structured-simulator candidate, with explicit assets and states rather than unconstrained video-to-physics.

**Pinned source**: [2605.16395v2](https://arxiv.org/html/2605.16395v2).
**First preprint / latest revision**: 2026-05-12 / 2026-10-16.

- **Input**: Explicit robot and object states, structured scene assets, physical parameters such as mass/inertia/friction, numeric actions, and visual history.
- **Output**: Predicted explicit physical states and RGB observations, with gradients through the learned execution graph.
- **Mechanism**: An object-centric recurrent dynamics model is separated from state-guided latent-diffusion rendering. Differentiable rollouts support policy or action-sequence optimization and state- or image-based system identification.
- **Author-reported evidence**: Version 2 adds oracle-renderer diagnostics and object-count/shape/extreme-parameter OOD tests. On real AgileX Cable Lift, final keypoint distance is 17.5±6.1 pixels versus 62.2±36.3 for π0.5; trial count is not clearly stated. Newton ball optimization needs about 60 gradient steps versus about 800 for OrbiSim. Push success means the second cube moves over 5 cm.
- **Boundary**: Differentiability does not establish mechanical gradient fidelity. Pixel keypoint distance is not task success or metric physical error. Throughput compares RTX 3080 with RTX 4090D. OOD evidence is restricted to the tested settings.
- **Release status**: The official project page states “Code coming soon”; executable source was not confirmed.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(pointworld)=
### PointWorld

A distinct geometry-first route beyond video-only prediction.

**Pinned source**: [2601.03782v1](https://arxiv.org/html/2601.03782v1).
**First preprint / latest revision**: 2026-01-07 / 2026-01-07.

- **Input**: RGB-D or point-cloud observations and numeric robot actions.
- **Output**: Dense 3D point flow and predicted future point clouds.
- **Mechanism**: A shared action-conditioned point-flow model represents motion across objects and embodiments and supports point-cloud model-predictive control.
- **Author-reported evidence**: The paper reports approximately two million trajectories and 500 hours of mixed real and simulated data, with real robot planning experiments.
- **Boundary**: Geometric point motion is not an explicit solver for force, contact impulse, or physical parameters. Dataset and control conditions remain task-specific.
- **Release status**: An official project page is available; the current implementation release was not fully audited.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(rynnworld4d)=
### RynnWorld4D

A geometry-rich WAM route, with a different interface from a forward simulator.

**Pinned source**: [2607.06559v2](https://arxiv.org/html/2607.06559v2).
**First preprint / latest revision**: 2026-07-07 / 2026-09-29.

- **Input**: A single RGB-D observation and a language goal.
- **Output**: Future RGB, depth, and flow, plus policy actions decoded from internal representations.
- **Mechanism**: Joint 4D prediction with geometric constraints is coupled to an inverse-dynamics action head.
- **Author-reported evidence**: The fixed source is arXiv 2607.06559v2, with official source and checkpoint links.
- **Boundary**: Goal-conditioned future generation and action inference have a different interface from a numeric-action-conditioned forward simulator. The 4D label does not make them interchangeable.
- **Release status**: Official source and model weights are publicly available.

Audited source commit: [`2c748539849a`](https://github.com/alibaba-damo-academy/RynnWorld-4D/tree/2c748539849ada70d9148327e2195543ba3a921a).

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(embodiedreamer)=
### EmbodieDreamer

A useful hybrid alternative: align physics parameters and rendering instead of replacing the engine.

**Pinned source**: [2507.05198v1](https://arxiv.org/html/2507.05198v1).
**First preprint / latest revision**: 2025-07-07 / 2025-07-07.

- **Input**: Classical simulator states, segmentation, actions, and real calibration observations.
- **Output**: Visually aligned observations and calibrated classical-physics simulation.
- **Mechanism**: PhysAligner uses surrogate-assisted optimization of physics/control parameters; VisAligner reduces appearance gaps. Robot actions are still executed by the classical physics simulator.
- **Author-reported evidence**: The fixed source is arXiv 2507.05198v1. The inspected official repository root contains README.md and assets only at the pinned commit.
- **Boundary**: This hybrid pipeline does not replace the physical dynamics solver. Physics parameter alignment and visual alignment support different claims. A repository URL alone does not establish a runnable release.
- **Release status**: The project says “Code coming soon”; the public repository is a README/assets placeholder.

Audited source commit: [`baaeb78a204a`](https://github.com/GigaAI-research/EmbodieDreamer/tree/baaeb78a204a6074f9476a44ab8f725c22a9643f).

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(flowdreamer)=
### FlowDreamer

A direct action-conditioned geometry-plus-video omission worth including.

**Pinned source**: [2505.10075v1](https://arxiv.org/html/2505.10075v1).
**First preprint / latest revision**: 2025-05-15 / 2025-05-15.

- **Input**: Past RGB-D observations and candidate numeric actions.
- **Output**: Predicted 3D scene flow and future RGB-D observations.
- **Mechanism**: A U-Net predicts action-conditioned 3D scene flow, which guides diffusion prediction; flow MSE and video denoising are trained jointly and used for visual MPC.
- **Author-reported evidence**: Main video experiments use SimplerEnv RT-1 and simulated Language Table because depth is unavailable in the original real datasets. VP2 planning has seven RoboDesk tasks with four seeds and four Robosuite tasks with three seeds. The paper is published in RA-L 2026.
- **Boundary**: Scene flow is geometric motion, not a contact-force solver. Several planning baselines are quoted from earlier papers. Average performance is comparable to other VP2 predictors and varies by task; the suggested visual-reward cause of Open Slide failure is a hypothesis.
- **Release status**: The official implementation is publicly available under MIT.

Audited source commit: [`c7f24760c774`](https://github.com/sharinka0715/FlowDreamer/tree/c7f24760c774fecfd1ed577719d64add2c028bdb).

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(contactflow)=
### ContactFlow

Contact is a conditioning interface here, not evidence of a contact-force solver.

**Pinned source**: [2607.26579v1](https://arxiv.org/html/2607.26579v1).
**First preprint / latest revision**: 2026-07-29 / 2026-07-29.

- **Input**: Object-side 3D contact positions, motion, weights, and an initial visual observation.
- **Output**: Contact-conditioned future video used to verify a proposed robot trajectory.
- **Mechanism**: A shared seven-dimensional contact-flow representation conditions video flow matching. A symbolic twin proposes trajectories, the video model imagines outcomes, a VLM verifies them, and the accepted trajectory is executed open-loop.
- **Author-reported evidence**: Prediction metrics use 25 held-out clips per dataset, 49 frames at 8 fps and 832×480. Agent-masked regions are used for alignment metrics. In 10 unseen real tabletop scenarios, forecast correctness is 8/10.
- **Boundary**: 8/10 is outcome-prediction accuracy, not task success. Provided contact trajectories are not autonomous contact-force or impulse solving. The complete twin/VLA/video/VLM pipeline contributes to deployment outcomes.
- **Release status**: The full HTML is available; a complete public code release was not confirmed.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(phantom)=
### PHANTOM

An adjacent physics-prior generator, not yet a robot action environment.

**Pinned source**: [2604.08503v3](https://arxiv.org/html/2604.08503v3).
**First preprint / latest revision**: 2026-04-09 / 2026-05-18.

- **Input**: Visual conditions and learned physical-representation latents.
- **Output**: Videos with improved learned physical consistency.
- **Mechanism**: Visual VAE and V-JEPA2 representation branches exchange information through bidirectional cross-attention and are trained with joint flow matching.
- **Author-reported evidence**: The latest screened source is arXiv 2604.08503v3, associated with CVPR 2026, with five figures and six tables.
- **Boundary**: A learned physical latent is not an exposed mass/friction/force state. This screening found no sufficient robot low-level-action environment or policy-training evidence; full experimental replication was not audited.
- **Release status**: An official project is available; executable source release status was not confirmed.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(rla-wm)=
### RLA-WM

An important feature-space alternative to expensive pixel-level simulation.

**Pinned source**: [2605.07079v2](https://arxiv.org/html/2605.07079v2).
**First preprint / latest revision**: 2026-05-08 / 2026-10-05.

- **Input**: Visual DINO features, numeric action chunks, and offline reference videos.
- **Output**: Future feature states decoded from residual latent actions and policy-learning signals.
- **Mechanism**: An autoencoder compresses future-minus-current DINO features into Residual Latent Actions. Lightweight flow matching predicts those latents. A minimal auxiliary WAM and offline PPO use the model, with video-aligned rewards.
- **Author-reported evidence**: Version 2 Table 5 evaluates five tasks over 750 episodes and 15 RL seeds. The mean of each seed’s selected best checkpoint is 59.7% versus BC 59.1%; the best checkpoint across all seeds is 63.7%. SO-101 cup stacking uses 120 demonstrations and 20 real trials: BC 3/20 versus auxiliary-RLA BC 8/20.
- **Boundary**: Even the reported average selects a checkpoint per seed; +4.6 points describes the further selected best result, not the average gain. Rewards depend on aligned reference videos, and OOD actions can induce hallucinated success. The real task tests auxiliary imitation learning, not deployment of world-model RL.
- **Release status**: The official project is available; complete source release status was not independently confirmed.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

## Evaluation, action response and reliability

(worldgym)=
### WorldGym

A learned evaluation environment; policy ranking is the central evidence, rather than policy improvement.

**Pinned source**: [2506.00613v3](https://arxiv.org/html/2506.00613v3).
**First preprint / latest revision**: 2025-05-31 / 2025-09-30.

- **Input**: Observation history and 7D robot action chunks
- **Output**: Future RGB observations and VLM success judgments
- **Mechanism**: An OXE-trained action-conditioned diffusion model runs existing policies in closed loop; GPT-4o scores complete trajectories.
- **Author-reported evidence**: 609M model, 256x256 images; per-task physical-reference comparisons in Tables 4–5; reward FP .03±.05 and FN .19±.14 on the RT-1 check.
- **Boundary**: Primarily evaluation and policy ranking. Physical-reference rates partly come from earlier work; image quality does not establish force/contact accuracy.
- **Release status**: Training and evaluation code plus an approximately 9GB world-model checkpoint link are available; not executed.

Audited source commit: [`738510dd7d3b`](https://github.com/world-model-eval/world-model-eval/tree/738510dd7d3b6f09846732acd757f0329f4851b3).

[Official project](https://world-model-eval.github.io/).

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(worldarena)=
### WorldArena

Keep the benchmark lineage, while preserving version-specific conditions.

**Pinned source**: [2602.08971v2](https://arxiv.org/html/2602.08971v2).
**First preprint / latest revision**: 2026-02-09 / 2026-02-11.

- **Input**: Generated manipulation videos, robot actions, and downstream evaluation tasks.
- **Output**: Quality, action-consistency, and task-utility assessments.
- **Mechanism**: A multidimensional automatic and human benchmark evaluates action control and downstream uses of embodied world models.
- **Author-reported evidence**: This entry is fixed to arXiv 2602.08971v2; benchmark findings are preserved separately from WorldArena 2.0.
- **Boundary**: Do not mix version 1 and version 2 evaluation settings or interpret benchmark quality as real deployment validation.
- **Release status**: The official benchmark project is publicly accessible.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(worldarena2)=
### WorldArena 2.0

Essential use-case diagnostics, not a certificate of physical fidelity.

**Pinned source**: [2605.17912v2](https://arxiv.org/html/2605.17912v2).
**First preprint / latest revision**: 2026-05-18 / 2026-10-26.

- **Input**: Action-conditioned robot world models embedded in tactile prediction, policy optimization, planning, and synthetic-data pipelines.
- **Output**: Multimodal prediction metrics and downstream policy results across simulation and real platforms.
- **Mechanism**: A use-case benchmark standardizes visuotactile generation, learned-reward RL, action decoders, planning, and data generation while retaining each world model’s native action chunks.
- **Author-reported evidence**: The RL study has 7 models × 2 tasks × 3 rewards = 42 runs, using two A800 80 GB GPUs, roughly 57 GB per GPU, and 7.8–28.8 minutes per iteration. Real planning/data-engine cells use 10 trials per task; tactile FastWAM cells use 20.
- **Boundary**: Table 2 uses a fixed initialization seed and peak checkpoint selection on fixed validation episodes. Appendix C.10 values 10/25/30 are multistage task progress, not full success. Six-model simulation-to-real rank correlations are uncertain and not statistically significant. Decoder and reward models contribute to pipeline outcomes.
- **Release status**: Official benchmark project is public; evaluated models and adapters have separate release states.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(worldeval)=
### WorldEval

A policy-screening branch rather than direct evidence of policy training or force simulation.

**Pinned source**: [2505.19017v1](https://arxiv.org/html/2505.19017v1).
**First preprint / latest revision**: 2025-05-25 / 2025-05-25.

- **Input**: A policy to evaluate, initial observations, and tasks.
- **Output**: Generated policy behavior and estimated policy/checkpoint rankings.
- **Mechanism**: Policy2Vec encodes policies as latent action conditions so a video generator can serve as a lower-cost policy evaluator.
- **Author-reported evidence**: The fixed source is arXiv 2505.19017v1; the paper compares real robot policy/checkpoint rankings.
- **Boundary**: Ranking correlation is not a policy-learning improvement or contact-force accuracy claim. Use it for screening with calibrated task-specific validation.
- **Release status**: An official project exists; the complete implementation release was not confirmed.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*

(worldsync)=
### WorldEcho / WorldSync

A strong diagnostic addition: visual quality and action following require separate evidence.

**Pinned source**: [2608.24885v2](https://arxiv.org/html/2608.24885v2).
**First preprint / latest revision**: 2026-08-25 / 2026-10-23.

- **Input**: Initial multiview RGB observations, language instruction, and a numeric robot action sequence.
- **Output**: Future multiview RGB video; diagnostic end-effector trajectories and a visual-gated action-following score.
- **Mechanism**: WorldEcho tests five action distributions from matched initial states. WorldSync combines expanded action coverage, flow matching, Action Feature Enhancement (AFE), and paired Interaction Equivariance (IE). AFE reads video features without direct action input and is removed at inference.
- **Author-reported evidence**: WorldEcho covers 50 RoboTwin tasks and 1,750 queries. WorldSync without embodied pretraining obtains gated score 0.0234, raw NDTW 0.0176, and 97.94% visual pass rate. Four real tasks use 25 trials per condition: Cup Stacking 48→68%, Box Packing 40→60%, Bread Placement 76→96%, and Pen Collection 72→88%.
- **Boundary**: The best gated score is not the lowest raw trajectory error: expanded Cosmos-Predict2.5 has raw NDTW 0.0127. Video references are reconstructed and are evaluated in separate prediction batches. Downstream CtrlWorld is expert-trained, so coverage and alignment losses are not causally isolated.
- **Release status**: Full paper is available; a complete public implementation was not confirmed in this audit.

*Reading scope: Full-source search and topic audit; explicitly screened entries are not exhaustive derivations or reproductions.*

(moreworld)=
### MoReWorld

Useful for motion-locality diagnostics, with policy-learning benefits still bounded by evidence.

**Pinned source**: [2611.27344v1](https://arxiv.org/html/2611.27344v1).
**First preprint / latest revision**: 2026-11-20 / 2026-11-20.

- **Input**: Visual history, 14-dimensional dual-arm joint actions, and robot-rendering conditions.
- **Output**: Future RGB with motion-region, geometry, and flow predictions.
- **Mechanism**: Action-conditioned predictive V-JEPA features produce motion-region gates. Region-normalized supervision and gated conditioning focus Wan2.2 generation on plausible environmental responses, with VGGT and optical-flow supervision.
- **Author-reported evidence**: Training uses 13,310 RoboTwin episodes, about 48.85 hours, 16 history and 32 future frames, eight RTX 4090 GPUs, and 30,000 updates. WorldSimProbe overall is 61.21 versus MVA 55.32; Dynamics is 63.38, Grounding 66.00. Component analysis uses the same 200 videos.
- **Boundary**: There is no separately established policy-training or real-task success gain. Grounding is below MVA 70.00 and Source below LingBot-VA 62.00. The Dynamics judge uses GPT-6.1-sol with the official prompt/gates. Proxy geometry is not a force-state solver.
- **Release status**: The full paper is readable; a public implementation was not confirmed.

*Reading scope: Full-source screening and topic audit; not an exhaustive derivation of every mechanism.*
