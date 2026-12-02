# DexLab

**Contact-rich robot manipulation, beyond rigid-body simulation.**

[Research overview](https://huangkiki.github.io/Dexlab/en/latest/index.html) · [Experiments](https://huangkiki.github.io/Dexlab/en/latest/experiments.html) · [Research distillation](https://huangkiki.github.io/Dexlab/en/latest/distillation.html) · [Sim-to-Real Gap](https://huangkiki.github.io/Dexlab/en/latest/failure-root-cause-atlas.html) · [Learn simulation](https://huangkiki.github.io/Dexlab/en/latest/learning.html)

DexLab is my personal research project exploring how Agent Skills and simulation can improve each other.

A grasp can fail because of the policy or because the simulator does not handle contact and friction accurately.

DexLab starts with concrete problems like this. **Use tasks to expose problems, run controlled experiments to identify their causes, then improve the relevant part of the simulation.**

The improved simulation helps the Agent learn new Skills. With those Skills, the Agent can take on harder tasks and probe the limits of the simulation.

<p align="center">
  <a href="https://huangkiki.github.io/Dexlab/en/latest/index.html">
    <img src="docs/site/_static/images/dexlab-architecture.webp" width="100%" alt="DexLab architecture: tasks and protocols, systems under test, action execution, environment backends, and evidence and scoring">
  </a><br>
  <sub>DexLab platform architecture. <a href="https://huangkiki.github.io/Dexlab/en/latest/coverage.html">See validation by task and engine.</a></sub>
</p>

<!-- stable-engines:start -->

## Incline retest · 10 physics engines

| Engine | Tested version | Engine | Tested version |
| --- | --- | --- | --- |
| MuJoCo | 4.0.1 | Drake | 1.59.0 |
| SuperDex | 1.0.1 | Chaos | UE 5.8.4 |
| Genesis | 1.5.0 | Bullet | 3.2.7 |
| Newton Physics | 1.8.0 | SOFA | 26.06.00 |
| PhysX | 5.9.1 | RaiSim | 2.19.0 |

90 scored cases and 10 disabled-collision controls. Results updated on 2026-11-30. [See ranking](https://huangkiki.github.io/Dexlab/en/latest/visual-comparisons.html#incline-results) · [See case results](https://huangkiki.github.io/Dexlab/en/latest/incline-latest.html)

<!-- stable-engines:end -->

[Physics step performance](https://huangkiki.github.io/Dexlab/en/latest/step-timing.html) · [Compare the Sharpa ball rotations on host 02](https://huangkiki.github.io/Dexlab/en/latest/step-timing.html#source=local&machine=i9-14900k-rtx4090-host02&scene=sharpa_baoding&device=cpu&lb=records%2Fgenesis%2Fjf-4090%2Fsharpa_baoding.json)


## Selected experiments

- **Contact model changes the verdict:** point versus torsional contact in a two-finger sphere grasp.
- **Cutting is checked beyond the animation:** tofu and banana records verify piece connectivity, contact impulse and independent motion.
- **A grasp is not a fold:** cloth experiments score deformation, penetration, residual motion and release separately.
- **Incline contact:** [ten engine profiles](https://huangkiki.github.io/Dexlab/en/latest/visual-comparisons.html#incline-results) run the same nine cases. Each result retains its pass, failure or invalid status.

[Browse all experiments →](https://huangkiki.github.io/Dexlab/en/latest/experiments.html)

## Evidence boundary

There are currently **no hardware experiments**. “Physical correctness” here means reproducible consistency inside a frozen simulation model: auditable inputs, analytic or engineering references, positive and negative controls, conservation checks and regression after each declared parameter change. It does not claim real-material calibration or sim-to-real accuracy.

[Read the validation boundary →](https://huangkiki.github.io/Dexlab/en/latest/index.html#physical-validity)

## Citation

```bibtex
@software{dexlab2026,
  author  = {Kiki Huang},
  title   = {DexLab: A Physics-Centric Research Platform for Contact-Rich Robot Manipulation},
  year    = {2026},
  url     = {https://github.com/huangkiki/Dexlab}
}
```

[Email](mailto:huangyue0719@outlook.com) · [GitHub](https://github.com/huangkiki)
