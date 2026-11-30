# 机器人世界模型证据目录

按问题分类的固定来源目录。与[研究总览](robot-world-models.md)配套阅读，分类表示本次比较角色，同一工作可以承担其他用途。

**核查于 2026-11-30 · 51 项作品**. [下载双语来源清单](https://huangkiki.github.io/Dexlab/zh-cn/latest/_static/research/robot-world-models-catalogue.json)。

以上为文献与源码证据，不是 DexLab 推理、训练或真机结果。代码、权重、数据与训练配方分别看待；仅在实际核查提交后提供固定源码链接。未核实日期不由编号月份推算。

## 动作条件视频与交互环境

(cosmos25)=
### Cosmos-Predict2.5 · robot action conditioning

必须覆盖的共同底座：讨论机器人接口时要指明动作条件版本，不能把通用文生视频分数当机器人闭环证据。

**固定来源**: [2511.00062v2](https://arxiv.org/html/2511.00062v2).
**首次预印本 / 最近修订**: 2025-10-28 / 2026-02-24.

- **输入**: 初始图片或视频、文本；机器人后训练版本再接入按时间对齐的动作序列
- **输出**: 未来RGB视频
- **机制**: flow matching视频基础模型，目标机器人动作条件后训练
- **作者证据**: 底座使用2亿精选视频片段；机器人动作能力属于独立后训练配方/权重，需与通用视频生成区分
- **结论边界**: 基础视频分数不能证明机器人闭环策略评价，更不证明接触力与约束正确
- **公开状态**: 官方代码、基础权重与动作条件训练/推理示例公开；按具体checkpoint核对许可

已核查源码提交: [`a2c298b0a3df`](https://github.com/nvidia-cosmos/cosmos-predict2.5/tree/a2c298b0a3df3778b973fe65e9e58877b292d8a7).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(cosmos3)=
### Cosmos 3

应同时介绍统一模态架构与具体机器人接口；家族层面能力与Sim-Bimanual能力分开。

**固定来源**: [2606.02800v4](https://arxiv.org/html/2606.02800v4).
**首次预印本 / 最近修订**: 2026-06-01 / 2026-06-23.

- **输入**: 语言、图像、视频、音频、动作的灵活组合
- **输出**: 按任务和checkpoint生成文本、视频、音频或动作
- **机制**: 统一mixture-of-transformers；模态expert与共享attention，全模态预训练和域后训练
- **作者证据**: 全文含广泛生成、推理、正/逆动力学和策略实验；33张数值表已保留
- **结论边界**: 家族统一架构不代表任意checkpoint都有全部接口；后续Sim-Bimanual报告单独评价
- **公开状态**: 官方模型家族索引和代码公开；开放程度按各checkpoint核对

已核查源码提交: [`0eab578a8935`](https://github.com/NVIDIA/cosmos/tree/0eab578a8935e26aa41c2b7dc9f5ab00f790a037).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(cosmos-sim)=
### Cosmos3-Nano-Sim-Bimanual

这是比通用Cosmos视频模型更直接的Uranus同类：动作输入、流式视觉反馈，但仍需单独审查奖励、状态与任务有效性。

**固定来源**: [official technical report 2026-11-04](https://research.nvidia.com/labs/cosmos-lab/cosmos-simulation/technical-report.pdf).
**首次预印本 / 最近修订**: 2026-11-04 / 2026-11-04.

- **输入**: 初始RGB、初态语言、59D统一动作及有效位mask：ego9D＋双手各24D与夹爪各1D；4个动作对齐1latent、8RGB一chunk
- **输出**: 流式RGB片段
- **机制**: 双向适配→因果teacher forcing→因果consistency蒸馏→self-forcing DMD；状态化KV缓存与流式解码
- **作者证据**: 2026-11-04报告：单GB300、640×352、4去噪步、8帧chunk，720chunks/3runs，p50为166ms、p95为169ms，吞吐48.1fps。机器人表为232/100个视频window
- **结论边界**: Sim-Bimanual视觉动力学与依靠外部仿真条件的Sim-Transfer不同；吞吐不等于逐动作反馈延迟，视频分数未证明RL迁移
- **公开状态**: 官方报告、nvidia/Cosmos3-Nano-Sim-Bimanual权重和模型卡公开；完整训练复现需分支核对

已核查源码提交: [`0eab578a8935`](https://github.com/NVIDIA/cosmos/tree/0eab578a8935e26aa41c2b7dc9f5ab00f790a037).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(unisim)=
### UniSim (2023)

早期关键先驱，Uranus相关工作必须提；注意同名工程。

**固定来源**: [2310.06114v3](https://arxiv.org/html/2310.06114v3).
**首次预印本 / 最近修订**: 2023-10-09 / 2024-09-26.

- **输入**: 图像历史、高层语言或低层机器人动作
- **输出**: 可交互未来RGB
- **机制**: 大规模异构视频训练条件视频扩散；连接高层VLM规划和低层RL
- **作者证据**: Google UniSim 2310.06114v3；论文含低层策略在生成模型中RL并零样本真机迁移
- **结论边界**: 不能同DexLab内部同名仿真工程混淆；没有显式守恒/接触求解保证
- **公开状态**: 官方项目和论文；本次未确认完整模型源码

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(irasim)=
### IRASim

它提醒调研不能只从2026大模型开始：早期的精细动作与帧对齐就是关键问题。

**固定来源**: [2406.14540v2; 2025-07-29](https://arxiv.org/html/2406.14540v2).
**首次预印本 / 最近修订**: 2024-06-20 / 2025-07-29.

- **输入**: 历史RGB与逐帧对齐机器人动作；RT1/Bridge7D相对位姿＋夹爪，LanguageTable2D，RoboNet5D
- **输出**: 未来RGB视频
- **机制**: DiT逐帧动作调制，与视频级条件区分；多片段自回归
- **作者证据**: PushT候选轨迹规划IoU .637→.961；4类机器人数据视频/评价实验
- **结论边界**: 正确固定版本2406.14540v2/2025-07-29；旧README早于ICCV扩充实验，动作空间与新真机实验不可混用
- **公开状态**: Apache2训练/评估/推理脚本与RT1/Bridge/LanguageTable数据和权重公开；新真机规划数据模型未在旧发布中开放

已核查源码提交: [`c72b6dade6fc`](https://github.com/bytedance/IRASim/tree/c72b6dade6fcd65971e0aa8ab49ea39b15108c90).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(enerverse-ac)=
### EnerVerse-AC

它是Uranus之前就有的动作空间投影与多视角路线，是技术谱系中不可省的前作。

**固定来源**: [2505.09723v1](https://arxiv.org/html/2505.09723v1).
**首次预印本 / 最近修订**: 2025-05-14 / 2025-05-14.

- **输入**: 初始多视角RGB、相机射线与未来末端位姿投影图；单臂7D/双臂14D
- **输出**: 未来多视角RGB
- **机制**: UNet视频扩散；空间posemap＋delta动作双层注入，跨视角attention和动态raymap；稀疏历史与失败轨迹
- **作者证据**: 加入30%合成数据，表1策略成功率.28→.36；未给清晰trial分母
- **结论边界**: 动作图表达控制指令而非真实接触状态；数据引擎与评价器效果分开审查公开权重不等于论文的多视角、含失败数据训练设置。
- **公开状态**: 公开checkpoint仅单视角，只用AgiBotWorld且明确不含任何失败轨迹（商业限制）；推理公开，另有challenge最小训练基线。仓库代码/数据CC BY-NC-SA4.0。

已核查源码提交: [`fffbdc364009`](https://github.com/AgibotTech/EnerVerse-AC/tree/fffbdc364009ba30080c837b79f125e8c7d2d2d1).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(vid2world)=
### Vid2World

应纳入把通用视频生成器改造成可交互模型这条路线，同时逐任务注明动作与规划方式。

**固定来源**: [2505.14357v3](https://arxiv.org/html/2505.14357v3).
**首次预印本 / 最近修订**: 2025-05-20 / 2026-03-08.

- **输入**: 近期观测、逐步到达动作或候选动作；各域动作语义不同
- **输出**: 未来RGB与供规划的后果预测
- **机制**: Extrapolative Weight Transfer把非因果视频模型变因果；因果动作guidance；域适配和自回归rollout
- **作者证据**: 覆盖操作、导航和CSGO；6张数值表与66条公式/推导已保留
- **结论边界**: 不同域帧率/动作/目标不同，不能合并成统一机器人成功率或物理精度
- **公开状态**: 训练/推理/评测及RT1/CSGO/RECON和消融权重已放出；主模型100ksteps，示例4GPU启动；代码MIT。

已核查源码提交: [`ae24077adbd0`](https://github.com/thuml/Vid2World/tree/ae24077adbd0783bc6e1b79f705d9b8fad5888ce).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(uranus)=
### Uranus

最值得对照的不是视觉像不像，而是统一动作/相机接口、长时闭环、失败分布与策略排名；论文自己显示外推仍有明显缺口。

**固定来源**: [2609.24815v3](https://arxiv.org/html/2609.24815v3).
**首次预印本 / 最近修订**: 2026-09-21 / 2026-09-23.

- **输入**: 未来关节位置、MJCF/URDF运动学、相机标定、参考RGB和近期历史
- **输出**: 未来多视角RGB；1latent对应4个RGB时间戳
- **机制**: 1.3B自回归flow模型；骨架投影＋Plücker射线；DMD/PCM蒸馏与滑动KV缓存
- **作者证据**: RoboTwin5任务×9策略×每任务15episode，任务适配及失败数据后r=.98、MMRV=.01；人类真实一致性训练域86%/测试域58%，各n50
- **结论边界**: 关节位置条件视觉不积分力矩、不输出接触力；原生仿真内策略排名不能代替普适真机物理正确性；单会话口径勿混headline24fps
- **公开状态**: 推理SDK/代码与权重公开；未证实完整训练链开源

已核查源码提交: [`7f9626cfe7a3`](https://github.com/D-Robotics-AI-Lab/Uranus-OSS/tree/7f9626cfe7a3f8c3b914703d533d7d674ee798ea).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(gesim2)=
### GE-Sim 2.0

它补到了很多视频模型缺的本体状态和任务裁判；但把接口存在说成完整可复现RL训练会夸大当前公开证据。

**固定来源**: [2605.27491v1](https://arxiv.org/html/2605.27491v1).
**首次预印本 / 最近修订**: 2026-05-26 / 2026-05-26.

- **输入**: 头部和两腕3视角初态、稀疏记忆、双臂14D末端位姿/夹爪动作
- **输出**: 3视角RGB＋16D关节/夹爪状态；独立任务judge
- **机制**: Cosmos-Predict2-2B；raymap与posemap；状态flow expert；事件监督judge；少步DMD2
- **作者证据**: 六任务闭环accuracy .63→.81、recall .25→.82；3项真机filteredBC均值41.7%→56.7%
- **结论边界**: 验证的是筛选合成数据后的BC，不是PPO；公开reward client未捆绑judge；25帧与100帧/2.3s措辞口径冲突
- **公开状态**: 推理代码和视觉/状态权重公开；judge及完整训练开放不完整

已核查源码提交: [`508c60f1a737`](https://github.com/AgibotTech/GE-Sim-V2/tree/508c60f1a737a54ad2aaa974e63489c7f0c1b1a2).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(dreamdojo)=
### DreamDojo

关键贡献是利用大量无动作人类视频学交互，再对齐机器人动作；不能忽略它依然需要目标机器人数据与高额训练。

**固定来源**: [2602.06949v1](https://arxiv.org/html/2602.06949v1).
**首次预印本 / 最近修订**: 2026-02-06 / 2026-02-06.

- **输入**: 初始单视角第一视角RGB；目标机器人适配后的相对动作
- **输出**: 未来单视角RGB
- **机制**: 44,711小时人类视频，连续latent action代理，机器人微调、时序一致性flow监督和self-forcing蒸馏
- **作者证据**: 2B/14B预训练140k步/256H100，机器人后训练50k步/128H100；蒸馏2B单H100为10.81fps；20个水果装袋场景、每场景5水果，r=.995/MMRV=.003
- **结论边界**: 生成成功率常偏高，少见动作与细微失败仍弱；单视角与窄任务排名实验限制泛化
- **公开状态**: latent action/预训练/后训练/蒸馏/评测代码、2B/14B预训练与后训练权重、GR1后训练和评测集均公开；完整44k小时人类混合不全部下载；代码Apache2。

已核查源码提交: [`02f119b759d5`](https://github.com/NVIDIA/DreamDojo/tree/02f119b759d5c7f84a399fdeea3c6e82e7ed6cff).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(giga)=
### GigaWorld-1

这项应作为评估方法主干：把“视频好看”与“策略好坏排得准”分开，并系统检查长时与分布外。

**固定来源**: [2607.02642v1](https://arxiv.org/html/2607.02642v1).
**首次预印本 / 最近修订**: 2026-07-02 / 2026-07-02.

- **输入**: 初始机器人观测与对齐的控制序列；评估协议包含策略rollout
- **输出**: 动作条件视频及基于结果的评价量
- **机制**: 1.2万余小时数据；7模型/4动作表征对比；长时和分布外评估，WMBench驱动模型设计
- **作者证据**: 分析32.4万条人工标注模拟rollout与真实策略执行的对应，作者报告核心评价对齐指标提升14.9%
- **结论边界**: 32.4万模拟轨迹不是32.4万独立真机试验；视觉质量不充分代表策略评价准确
- **公开状态**: Stage1 Nano/Pro权重、stage1/stage2DMD2训练、推理、toy数据公开，WMBench部分公开；stage2蒸馏权重、RL后训练、其他域配方和优化加速框架coming soon；代码Apache2。

已核查源码提交: [`0ad5e2b10424`](https://github.com/open-gigaai/giga-world-1/tree/0ad5e2b10424f6680f9836fd7055fb43d8e5855d).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(bwm)=
### BWM

低成本应以929GPUh及其底座、数据来源为边界；是有效的数据引擎候选，但当前公开训练链尚不完整。

**固定来源**: [2607.29302v1](https://arxiv.org/html/2607.29302v1).
**首次预印本 / 最近修订**: 2026-07-31 / 2026-07-31.

- **输入**: 固定初始帧、近期滚动历史、双臂14D绝对末端/夹爪动作
- **输出**: 未来RGB片段
- **机制**: Wan2.2-TI2V-5B；逐帧cross attention＋时域AdaLN；初态/历史前缀钳制，future-only flow损失；重放与重叠clip
- **作者证据**: 32A800、12k步、929GPUh；WorldArena跨5策略r=.978；两任务各100执行，数据引擎94.5%vs71.5%；真机报告6任务71%，失败包含评价r=.908/MAE14.67
- **结论边界**: Table7声称25次/任务但58%无法由该分母产生，71%均值需作者澄清；真机r跨6任务非跨策略；README训练代码仍TODO 若按单批25次二元成败理解，58%需澄清；原文未说明是否重复均值或其他聚合。
- **公开状态**: 推理、模型定义、权重公开；完整训练代码未发布

已核查源码提交: [`cc0bc74ec248`](https://github.com/boundless-large-model/boundless-world-model/tree/cc0bc74ec24867975f1dd26939f3864343368367).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(abot)=
### ABot-PhysWorld

物理对齐是值得单列的方法路线，但奖励偏好约束不能替代可测的接触与受力精度。

**固定来源**: [2603.23376v2](https://arxiv.org/html/2603.23376v2).
**首次预印本 / 最近修订**: 2026-03-24 / 2026-03-27.

- **输入**: 初始RGB、机器人动作/embodiment条件
- **输出**: 动作条件机器人操作视频
- **机制**: 14B DiT、300万操作片段；分离的VLM物理偏好判断＋Diffusion-DPO；并行context空间动作注入
- **作者证据**: 在PBench/EZSbench衡量视频物理合理性和动作对齐；3张数值表已保留
- **结论边界**: 偏好对齐不是接触积分；物理评分不能证明守恒、非穿透或力输出
- **公开状态**: 官方README已提供SFT/DPO/A2V训练及推理、模型权重、v1SFT数据和EZS-Bench评测/数据链接。

已核查源码提交: [`7d47080ea122`](https://github.com/amap-cvlab/ABot-PhysWorld/tree/7d47080ea122346e6b7c1cb37c2a8d43730f624c).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(ropedia)=
### Ropedia W0

它把范围推进到移动加操作，应与桌面双臂模型分组比较，不能用一个总分掩盖动作语义差异。

**固定来源**: [2610.26855v1](https://arxiv.org/html/2610.26855v1).
**首次预印本 / 最近修订**: 2026-10-19 / 2026-10-19.

- **输入**: 第一视角初态、文本、统一相机与骨架控制条件
- **输出**: 第一视角未来视频；目标任务可再适配动作模型
- **机制**: XpData1万小时人类＋3000小时机器人；Plücker射线、正运动学骨架投影；预训练/midtraining/posttraining与少步蒸馏
- **作者证据**: 跨8embodiment400windows；LIBERO动作建模97.00%/LIBEROPlus56.82%；5B GR1蒸馏3→21fps
- **结论边界**: 数据小时数不等于任意embodiment部署成功；动作建模的任务成功率不可写成视频评价器准确率论文4步/21fps模型不能直接视为已公开流式权重；公开README推理默认50步。
- **公开状态**: 已放5B预训练/midtrained权重、推理和Xp-Teleop；A14B、benchmark微调权重、评测代码/数据、posttraining代码仍TODO。代码Apache2、权重CC BY-NC4、数据CC BY4。

已核查源码提交: [`759b192fcb0a`](https://github.com/Ropedia/ropedia-w0/tree/759b192fcb0aed48695ace42a4eb2fd7e48c12b9).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(paiworld)=
### PAIWorld

最有价值的是把多视角几何一致性拆成通信路径与训练监督两个必要组件；三维一致不等于物理正确。

**固定来源**: [2606.18375v3](https://arxiv.org/html/2606.18375v3).
**首次预印本 / 最近修订**: 2026-06-16 / 2026-06-23.

- **输入**: 多视角RGB、相机几何、文本或空间动作map
- **输出**: 几何协调的多视角未来RGB
- **机制**: 几何cross-view attention＋相机/射线GeoRoPE＋冻结DepthAnything3关系蒸馏3DREPA
- **作者证据**: 30k迭代，约30kH200GPUh；MEt3R14.20vs15.75；论文固定WorldArena快照72.31
- **结论边界**: 三维视觉一致不等于接触物理；作者把物理交互和闭环策略/数据学习列为未来工作
- **公开状态**: 2026-11-30官方页面写Code soon；未核实代码或权重已公开

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(ctrl-world)=
### Ctrl-World

记忆+逐帧动作条件+多视角联合扩散；从生成成功轨迹人工筛选，SFT增强指令理解。说明语义/指令SFT增益；不代表接触力或现有低层运动能力普遍提升。

**固定来源**: [2510.10125v3](https://arxiv.org/html/2510.10125v3).
**首次预印本 / 最近修订**: 2025-10-11 / 2026-03-01.

- **输入**: 多视角RGB历史+机器人关节/位姿动作块
- **输出**: 一致多视角未来RGB视频
- **机制**: 记忆+逐帧动作条件+多视角联合扩散；从生成成功轨迹人工筛选，SFT增强指令理解
- **作者证据**: 256个10秒clips；每轮15步动作、10轮自回归；空间理解28.75→87.5%，形状43.74→91.25%
- **结论边界**: 说明语义/指令SFT增益；不代表接触力或现有低层运动能力普遍提升
- **公开状态**: 已开放DROID预训练、推理、VLAW世界模型post-train代码与CtrlWorld权重；未运行

已核查源码提交: [`99fb20683fd7`](https://github.com/Robert-gyj/Ctrl-World/tree/99fb20683fd79dfa6d0c6feb9d49c6c55eecd50d).

[官方项目入口](https://ctrl-world.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(interactive-world-simulator)=
### Interactive World Simulator

已取得固定版本全文，核读方法/合成数据/评测与局限；复用既有完整笔记并追加本轮审计，不能把本轮定向核读伪称全新精读。

**固定来源**: [2603.08546v1](https://arxiv.org/html/2603.08546v1).
**首次预印本 / 最近修订**: 2026-03-09 / 2026-03-09.

- **输入**: RGB history and constrained robot actions
- **输出**: Future RGB observations, teleoperated synthetic demonstrations, and policy task scores
- **机制**: Consistency-decoder autoencoding followed by frozen-autoencoder latent consistency dynamics; human teleoperation collects imagined demonstrations for imitation learning.
- **作者证据**: Six physical interaction domains, about600 play episodes/task;15FPS on one4090;100 demonstrations per source comparison;10physical trials per data point,20matched configurations for policy correlation.
- **结论边界**: Default128×128, constrained action spaces, graded task scores and in-distribution correlation. Model-only pi0.5 score73.1 vs88.8 real-data score; not universal data parity.
- **公开状态**: Code/weights and commit not independently inspected in this targeted supplemental audit; retain existing full note as a lead.

*阅读层级: 定向补充核查，复用既有完整笔记；本轮未重新完成全篇精读.*

(genie-envisioner)=
### Genie Envisioner

已取得固定版本全文，核读方法/合成数据/评测与局限；复用既有完整笔记并追加本轮审计，不能把本轮定向核读伪称全新精读。

**固定来源**: [2508.05635v3](https://arxiv.org/html/2508.05635v3).
**首次预印本 / 最近修订**: 2025-08-07 / 2025-11-04.

- **输入**: Language/visual history and14D dual-arm end-effector/gripper trajectories
- **输出**: GE-Act actions, GE-Sim future videos, and EWMBench proxies
- **机制**: GE-Base video pretraining; GE-Act flow action decoder; GE-Sim hierarchical Pose2Image and motion-vector conditioning with LTX or Cosmos2 backbone.
- **作者证据**: 2025 predecessor; AgiBot-World-Beta-only pretraining; action-conditioned GE-Sim Cosmos2/LTX PSNR20.7/19.9 and dynamic-consistency.85/.78 in Table2.
- **结论边界**: Closed-loop simulator and action decoding do not establish autonomous policy-gradient RL. Parallel-jaw tabletop scope; proxy/human-partial evaluation and single-source pretraining.
- **公开状态**: Current code/weights and commit not re-audited; fixed paper release promises must be distinguished from current public repository contents.

*阅读层级: 定向补充核查，复用既有完整笔记；本轮未重新完成全篇精读.*

(tensororbit)=
### TensorOrbit

价值在于编码智能体利用世界模型反馈修改可复用控制程序；广义闭环策略学习首创与物理准确性仍需限定。

**固定来源**: [official-report-v1.0-2026-11-30](https://www.tensorworld.com/blog/orbit/v1.0/).
**首次预印本 / 最近修订**: 2026-11-30 / 2026-11-30.

- **输入**: 历史图像/视频、末端位姿轨迹与夹爪命令
- **输出**: 未来机器人和物体的可见观测；Astra独立修改可复用控制程序
- **机制**: Astra在动作条件视觉模拟器中反复执行代码策略，根据预测失败修改程序，再将固定程序部署到真机。
- **作者证据**: 官方比较覆盖10任务、每任务10布局；真机完成率报告Direct97%、重建仿真47%、真机迭代88%、TensorOrbit85%；另有30任务定性视频。
- **结论边界**: 程序修改与神经策略梯度RL不同；未披露每布局重复次数和逐任务成功率；时间对比改变并行度，模型动作接口不同，缺少独立复现。
- **公开状态**: 核查的官方报告中未找到架构论文、代码、权重或可执行API链接；当前证据为官方报告及演示。

*阅读层级: 官方发布报告全文核查，不是学术论文或独立复现.*

## 利用世界模型改进策略

(world-gymnast)=
### World-Gymnast

OpenVLA在WorldGym内GRPO；可另做单初始图TTT或真实数据Dyna更新。闭抽屉低于SIMPLER(62vs74)；TTT可能过拟合；核心固定模型版本不等于在线双边更新。

**固定来源**: [2602.02454v1](https://arxiv.org/html/2602.02454v1).
**首次预印本 / 最近修订**: 2026-02-02 / 2026-02-02.

- **输入**: 初始RGB+任务文本，策略输出动作块
- **输出**: WorldGym未来RGB、GPT-4o成功奖励、更新后VLA权重
- **机制**: OpenVLA在WorldGym内GRPO；可另做单初始图TTT或真实数据Dyna更新
- **作者证据**: 实际4任务各50次（5组×10）；SFT [40,62,4,8]%→[58,62,72,78]%；58→74是模型评估集而非真机
- **结论边界**: 闭抽屉低于SIMPLER(62vs74)；TTT可能过拟合；核心固定模型版本不等于在线双边更新
- **公开状态**: 已开放GRPO训练代码/示例；README未列完整策略checkpoint；未运行

已核查源码提交: [`59c83a6e121f`](https://github.com/world-gymnast/world-gymnast/tree/59c83a6e121fc1e099b39a4d6e01421cf1aa55c7).

[官方项目入口](https://world-gymnast.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(world4rl)=
### World4RL

两热动作编码的扩散世界模型、时序记忆，冻结模型内PPO精炼。首次arXiv为2025-09-23；2026-08-27是正式刊发；图像一致性不是动力学外部验证。

**固定来源**: [2509.19080v2](https://arxiv.org/html/2509.19080v2).
**首次预印本 / 最近修订**: 2025-09-23 / 2026-03-19.

- **输入**: RGB历史+动作，预训练策略
- **输出**: 未来RGB、学习奖励、PPO改进策略
- **机制**: 两热动作编码的扩散世界模型、时序记忆，冻结模型内PPO精炼
- **作者证据**: MetaWorld6任务3seeds；真机6任务每任务20次：BC68.3%、DP88.3%、本法93.3%
- **结论边界**: 首次arXiv为2025-09-23；2026-08-27是正式刊发；图像一致性不是动力学外部验证
- **公开状态**: 项目页Code按钮无可用外链；此前猜测world4rl/world4rl查询失败，不应引用

[官方项目入口](https://world4rl.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(wmpo)=
### WMPO

OpenSora/STDiT3世界模型经OXE和有限rollout适配；反复模型内采样GRPO。2025-11-12已公开；所谓real在MimicGen指原生仿真，不能混作物理真机样本。

**固定来源**: [2511.09515v1](https://arxiv.org/html/2511.09515v1).
**首次预印本 / 最近修订**: 2025-11-12 / 2025-11-12.

- **输入**: 少量真实/原生仿真策略rollout、文本、RGB、动作
- **输出**: 想象轨迹、VideoMAE成功奖励、GRPO后VLA
- **机制**: OpenSora/STDiT3世界模型经OXE和有限rollout适配；反复模型内采样GRPO
- **作者证据**: MimicGen4任务；预算128条时均33.6→47.1%，1280条时见Table1；P指可用环境轨迹数
- **结论边界**: 2025-11-12已公开；所谓real在MimicGen指原生仿真，不能混作物理真机样本
- **公开状态**: 训练脚本、world-model训练、VLA/world权重与数据均有官方链接；全量364GiB权重+530GiB数据，未下载运行

已核查源码提交: [`c836d74ec6f4`](https://github.com/WM-PO/WMPO/tree/c836d74ec6f4525c93fe980d54d0ca870118615a).

[官方项目入口](https://wm-po.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(wovr)=
### WoVR

真正把视频世界模型拿来训练VLA的关键遗漏；重点是管理不可靠模型。

**固定来源**: [2602.13977v3](https://arxiv.org/html/2602.13977v3).
**首次预印本 / 最近修订**: 2026-02-15 / 2026-11-05.

- **输入**: 当前观测/关键帧、语言、低层动作、策略回收数据
- **输出**: 可交互动作条件视频；VLA强化学习更新
- **机制**: 动作条件Wan视频模型+关键帧初始化KIR+掩码GRPO+策略模型共同演化PACE
- **作者证据**: v3 Table2 LIBERO40任务，one-trajectory SFT40.5→69.5%；full SFT88.1→96.0%(正文95.9)；每套2500采样轨迹1500+1000 PACE。Table3真机每任务30次，Franka51.1→80.0%、Piper15.5→28.9%；Table4 π0.5 Piper34.4→56.7%
- **结论边界**: 低频PACE仍需额外真实/原仿真环境回收，不可宣称无需新数据；KIR和mask管理误差而非消除物理偏差；旧官方文档结果不得与v3混排；LIBERO评估N待附录
- **公开状态**: RLinf公开文档与实现入口

已核查源码提交: [`c663d6f32ecc`](https://github.com/RLinf/RLinf/tree/c663d6f32ecc251ce5c16ca7b09a86a5544bdbdf).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(vlaw)=
### VLAW

两轮真实采集→世界模型DROID混训适配→500合成/任务→成功加权flow matching；不是PPO。摘要+39.2pp与表2+40.8pp聚合差异未解决；依赖在线真实交互；FP下降只在50事件clip。

**固定来源**: [2602.12063v2](https://arxiv.org/html/2602.12063v2).
**首次预印本 / 最近修订**: 2026-02-12 / 2026-02-15.

- **输入**: 真实成功/失败轨迹、DROID、动作条件视频
- **输出**: 更新的CtrlWorld、成功奖励模型与pi0.5策略
- **机制**: 两轮真实采集→世界模型DROID混训适配→500合成/任务→成功加权flow matching；不是PPO
- **作者证据**: 5任务；每任务25 demos、每轮50真机轨迹、2轮；表2 .460→.868；匹配FilteredBC2 .752→.868
- **结论边界**: 摘要+39.2pp与表2+40.8pp聚合差异未解决；依赖在线真实交互；FP下降只在50事件clip
- **公开状态**: 已开放世界模型post-train部分；完整VLAW策略/奖励训练与全部权重未在该README证实；未运行

已核查源码提交: [`99fb20683fd7`](https://github.com/Robert-gyj/Ctrl-World/tree/99fb20683fd79dfa6d0c6feb9d49c6c55eecd50d).

[官方项目入口](https://sites.google.com/view/vlaw-arxiv).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(vla-mbpo)=
### VLA-MBPO

BAGEL统一世界/奖励模型→短分支rollouts从真实replay启动→chunked PPO。仍需50条on-policy轨迹/任务和演示；README示例权重非paper最强checkpoint。

**固定来源**: [2603.20607v1](https://arxiv.org/html/2603.20607v1).
**首次预印本 / 最近修订**: 2026-03-21 / 2026-03-21.

- **输入**: 离线真实/原生环境轨迹、头/腕RGB、状态、pi0.5动作
- **输出**: UMM多视角未来帧+成功奖励、FlowNoise PPO策略
- **机制**: BAGEL统一世界/奖励模型→短分支rollouts从真实replay启动→chunked PPO
- **作者证据**: LIBERO40任务×50次=2000 trials/方法，76.8→85.9%；Long短分支2 chunks66.8 vs全长52.8；真机5任务各50次
- **结论边界**: 仍需50条on-policy轨迹/任务和演示；README示例权重非paper最强checkpoint
- **公开状态**: 训练/服务代码与toy-example one-shot策略、Bagel Goal2500step权重；README明确更强paper权重后续释放；未运行

已核查源码提交: [`5e2b21044f2e`](https://github.com/LAMDA-RL/VLA-MBPO/tree/5e2b21044f2ef2189c22777643cf10e80a83bc13).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(ls-mbpo)=
### LS-MBPO

Hierarchical Forcing训练潜在动力学；冻结pi0.5，训练以潜在状态为输入的TD3残差策略；每epoch真实/原生环境采10条×10epoch，用作短分支起点。子chunk h=5，chunk H=50。依赖额外在线真实/原生仿真起始轨迹；冻结VLA、训练残差，不等于完整VLA参数RL；跨GPU/实现时间对照不能单独归因算法倍速。

**固定来源**: [2611.27645v1](https://arxiv.org/html/2611.27645v1).
**首次预印本 / 最近修订**: 2026-11-20 / 2026-11-20.

- **输入**: 真实/原生仿真RGB、机器人动作chunk
- **输出**: 潜在状态子chunk预测+奖励/价值、改进VLA
- **机制**: Hierarchical Forcing训练潜在动力学；冻结pi0.5，训练以潜在状态为输入的TD3残差策略；每epoch真实/原生环境采10条×10epoch，用作短分支起点。子chunk h=5，chunk H=50。
- **作者证据**: LIBERO40任务各50次；Long52→71.2；RoboTwin3任务各80次97.5/95/83.8%；ALOHA两任务各20次，见Fig3a；每真机任务400离线+100 expert。§4.1通用在线流程每epoch10条×10epoch，未单独细分真机额外总预算。
- **结论边界**: 依赖额外在线真实/原生仿真起始轨迹；冻结VLA、训练残差，不等于完整VLA参数RL；跨GPU/实现时间对照不能单独归因算法倍速。
- **公开状态**: 未独立核查代码/权重

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(worldsample)=
### WorldSample

真实rollout持续校准世界模型；生成反事实动作分支；PPL调度由易到难引入模型数据。依赖在线真实采集及人工干预；不是纯离线或免真机学习；训练框架项目页仍ComingSoon。

**固定来源**: [2607.02431v1](https://arxiv.org/html/2607.02431v1).
**首次预印本 / 最近修订**: 2026-07-02 / 2026-07-02.

- **输入**: 在线GalaxeaA1X真实数据、动作、多视角观测
- **输出**: 反事实想象样本、Q选择动作、人机协作RL策略
- **机制**: 真实rollout持续校准世界模型；生成反事实动作分支；PPL调度由易到难引入模型数据
- **作者证据**: 5真机任务；均成功率82 vsHIL-SERL56%；实际交互均23K vs56K；单任务见Table1
- **结论边界**: 依赖在线真实采集及人工干预；不是纯离线或免真机学习；训练框架项目页仍ComingSoon
- **公开状态**: 世界模型/RL训练开源承诺不等于已释放

[官方项目入口](https://xxreinsno.github.io/worldsample/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(rollback)=
### Rollback

PUCT+渐进拓展从关键状态rollback，树价值监督；真实rollout LoRA适配模型，按优势更新策略。curling64条fidelity集合也用于adaptation，不是heldout；restore并非神经模拟器独占；48H200系统。

**固定来源**: [2610.36068v1](https://arxiv.org/html/2610.36068v1).
**首次预印本 / 最近修订**: 2026-10-26 / 2026-10-26.

- **输入**: 真实多视角历史+动作，GE-Sim2想象可恢复状态
- **输出**: 分支轨迹/树价值/优势条件pi0.5
- **机制**: PUCT+渐进拓展从关键状态rollback，树价值监督；真实rollout LoRA适配模型，按优势更新策略
- **作者证据**: 3真机任务：69.33/40/64.44%；强基线58.67/28.89/52.59；分母150/90/135
- **结论边界**: curling64条fidelity集合也用于adaptation，不是heldout；restore并非神经模拟器独占；48H200系统
- **公开状态**: 需当前代码/权重核查

[官方项目入口](https://rollback-wm.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(hawmpo)=
### HaWMPO

把“模型不靠谱时如何训练策略”作为核心，和WoVR互补。

**固定来源**: [2609.09941v1](https://arxiv.org/html/2609.09941v1).
**首次预印本 / 最近修订**: 2026-09-09 / 2026-09-09.

- **输入**: 动作条件世界模型、策略、轨迹/特征/深度一致性信号
- **输出**: 幻觉分数和加权策略更新
- **机制**: 幻觉估计+RewardSoftGRPO降低不可靠想象轨迹影响
- **作者证据**: LIBERO三套Spatial/Goal/Object平均48.7→63.7%，WoVR*60.9%明确去掉PACE；G1每任务每方法20次，纸巾15/20→17/20、耳机12/20→15/20；50条独立chunk人标检测AUROC0.9375[0.8648,0.9911]
- **结论边界**: 代理一致性不是物理真值；WoVR*不是完整WoVR；HAM与Reward-Soft集成消融；罚强度按任务选择；基线差异统计显著性未建立。
- **公开状态**: 论文可读；未确认公开代码

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

## 联合动作、世界预测与数据生成

(motus)=
### Motus

视频专家+动作专家+VLM融合，多模式训练，六层数据金字塔。partial success不能写完整任务成功率；演示和生成能力不自动证明模型内RL，需Motus2分开。

**固定来源**: [2512.13030v2](https://arxiv.org/html/2512.13030v2).
**首次预印本 / 最近修订**: 2025-12-15 / 2025-12-25.

- **输入**: 语言+历史视频/机器人状态，或视频目标/动作
- **输出**: 动作、未来视频、潜在动作
- **机制**: 视频专家+动作专家+VLM融合，多模式训练，六层数据金字塔
- **作者证据**: RoboTwin50+任务；实际跨AC-One/Aloha2，主要指标partial success，AC-One均63.22、Aloha59.30
- **结论边界**: partial success不能写完整任务成功率；演示和生成能力不自动证明模型内RL，需Motus2分开
- **公开状态**: 三阶段训练/推理代码，Stage1/2/RoboTwin checkpoint；项目主页当前404，官方GitHub有效；未运行

已核查源码提交: [`88f6fe30c62a`](https://github.com/thu-ml/Motus/tree/88f6fe30c62af033874b0a2e48ad1cbdaf12cfdf).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(motus2)=
### Motus2

共享模型action-first因子化；独立开关planning与NFT MBRL；RL冻结视频骨干和评估器。固定模型/评估器内优化动作参数；不是世界模型与策略同步更新；130K小时是原始采集并非全部最终样本。

**固定来源**: [2608.30237v2](https://arxiv.org/html/2608.30237v2).
**首次预印本 / 最近修订**: 2026-08-31 / 2026-09-10.

- **输入**: 多相机历史、文本、候选动作，可加触觉历史
- **输出**: 动作、候选未来视频、进度价值；NFT后动作参数
- **机制**: 共享模型action-first因子化；独立开关planning与NFT MBRL；RL冻结视频骨干和评估器
- **作者证据**: 2任务各20次：baseline65、planning67.5、MBRL72.5、both75平均%；非大样本多seed
- **结论边界**: 固定模型/评估器内优化动作参数；不是世界模型与策略同步更新；130K小时是原始采集并非全部最终样本
- **公开状态**: Stage1权重和Stage1/2/SFT/memory代码已发；Stage2权重未发，README未提供MBRL/NFT release承诺或入口；未运行

已核查源码提交: [`4de816b6600e`](https://github.com/shengshu-ai/Motus2/tree/4de816b6600e706a2bfe476911605d473ed1cf44).

[官方项目入口](https://motus-robotics.github.io/motus2/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(cosmos-policy)=
### Cosmos Policy

Cosmos Predict2联合扩散动作/未来/价值；真实rollout后适配world/value用于best-of-N规划。Cosmos家族需分Predict/Transfer/DreamGen/Policy；93.6是任务评分非全部二元成功；规划不是GRPO。

**固定来源**: [2601.16163v1](https://arxiv.org/html/2601.16163v1).
**首次预印本 / 最近修订**: 2026-01-22 / 2026-01-22.

- **输入**: 机器人观测/文本/状态，以latent帧编码非图像量
- **输出**: 动作chunk、未来观测、成功价值
- **机制**: Cosmos Predict2联合扩散动作/未来/价值；真实rollout后适配world/value用于best-of-N规划
- **作者证据**: LIBERO98.5%=6000trials；RoboCasa24任务67.1%=3600trials；ALOHA四任务含partial score，93.6总分
- **结论边界**: Cosmos家族需分Predict/Transfer/DreamGen/Policy；93.6是任务评分非全部二元成功；规划不是GRPO
- **公开状态**: 训练/评估代码与官方HF模型/数据collection；规划入口与ALOHA指南；未运行

已核查源码提交: [`18a2accadf4e`](https://github.com/nvlabs/cosmos-policy/tree/18a2accadf4e7a3531e56754102af5a24d2316da).

[官方项目入口](https://research.nvidia.com/labs/cosmos-lab/cosmos-policy/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(dexwac)=
### DexWAC

统一actor/world/critic；不用完整中间视频；模型内PPO或best-of-N，真实rollout适配。终点预测不保留chunk内部碰撞证据；大规模预训练/真实更多任务未充分验证。

**固定来源**: [2611.32654v1](https://arxiv.org/html/2611.32654v1).
**首次预印本 / 最近修订**: 2026-11-24 / 2026-11-24.

- **输入**: 观测、语言、机器人状态与动作候选
- **输出**: 动作chunk、chunk终点图像latent/状态、奖励、继续概率和价值
- **机制**: 统一actor/world/critic；不用完整中间视频；模型内PPO或best-of-N，真实rollout适配
- **作者证据**: DexJoCo8任务×50×3seeds=1200；PPO均65.50→67.75%；真机2任务各30次，50/100% vs20/70%，但均为预训练策略，无后续policy improvement。
- **结论边界**: 真机75%vs45%不能作为想象RL收益；真机每任务300demos。chunk终点预测遗漏中间接触；附录E承认技能退化和过优化；未大规模预训练。
- **公开状态**: 需官方代码/权重核查

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(diwali)=
### DiWALI

人机play学习latent动作世界，状态条件robot解码器单独学习，冻结模型内PPO。人play来自同工作台，不是任意互联网视频；仍需机器人动作grounding；用机器人play训练decoder。

**固定来源**: [2611.24836v1](https://arxiv.org/html/2611.24836v1).
**首次预印本 / 最近修订**: 2026-11-18 / 2026-11-18.

- **输入**: 同工作区人/机器人play视频、少量机器人动作示范
- **输出**: 共享潜在动作、RSSM潜在状态、机器人动作chunk、PPO策略
- **机制**: 人机play学习latent动作世界，状态条件robot解码器单独学习，冻结模型内PPO
- **作者证据**: CALVIN11任务3seeds；真实3任务各20rollouts×3seeds，53→70%；2h机器人+2h人play
- **结论边界**: 人play来自同工作台，不是任意互联网视频；仍需机器人动作grounding；用机器人play训练decoder
- **公开状态**: 需仓库/权重核查

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(dreamgen)=
### DreamGen

归入训练数据路线，避免和动作条件模拟器放成同一排行榜。

**固定来源**: [2505.12705v2](https://arxiv.org/html/2505.12705v2).
**首次预印本 / 最近修订**: 2025-05-19 / 2025-06-17.

- **输入**: 初始机器人图像、语言任务
- **输出**: 生成演示视频，再经IDM/潜动作生成训练动作
- **机制**: 机器人视频适配→新行为视频生成→伪动作标注→模仿学习
- **作者证据**: 2505.12705v1；22新行为10环境，作者下游策略实验
- **结论边界**: 主要是合成数据引擎；不是连续输入低层动作的自由交互环境
- **公开状态**: 官方项目/开源组件；完整流水线状态待复核

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(dreamzero)=
### DreamZero

世界模型与策略合一的代表，需要独立分类。

**固定来源**: [2602.15922v1](https://arxiv.org/html/2602.15922v1).
**首次预印本 / 最近修订**: 2026-02-17 / 2026-02-17.

- **输入**: 观测、语言、历史
- **输出**: 联合未来视频和动作
- **机制**: 14B自回归世界动作模型，闭环生成、执行并读回真实观测
- **作者证据**: 2602.15922v1；报告7Hz闭环、30分钟55条YAM跨本体适配
- **结论边界**: 下游任务进度不应写成任务成功；WAM策略不自动等于可独立训练别的策略的环境
- **公开状态**: 官方源码公开

已核查源码提交: [`ab790c198fbc`](https://github.com/dreamzero0/dreamzero/tree/ab790c198fbce33503358efbbd4187ce9a89adf3).

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(lingbotva)=
### LingBot-VA

要写清它怎么接回真实观测，否则容易误读“无限稳定想象”。

**固定来源**: [2601.21998v2](https://arxiv.org/html/2601.21998v2).
**首次预印本 / 最近修订**: 2026-01-29 / 2026-03-22.

- **输入**: 视觉、语言、历史动作
- **输出**: 因果视频和动作块
- **机制**: Mixture-of-Transformers视觉动作联合建模；真实关键帧反馈与异步动作执行
- **作者证据**: 2601.21998v2；有官方repo和HF模型
- **结论边界**: 闭环纠偏依赖真实观测；不可把预测视频误差隐藏后视为纯模型环境精度
- **公开状态**: 官方源码和权重公开

已核查源码提交: [`7c6ffa9bfc4b`](https://github.com/robbyant/lingbot-va/tree/7c6ffa9bfc4b83582cafc860fab4c82cc7deeeeb).

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

## 结构化状态、几何与混合物理

(orbisim)=
### OrbiSim

和Uranus接近的关键候选，但需要显式资产与状态；不能写成从任意视频恢复完整物理。

**固定来源**: [2605.16395v2](https://arxiv.org/html/2605.16395v2).
**首次预印本 / 最近修订**: 2026-05-12 / 2026-10-16.

- **输入**: 显式物体/机器人状态、结构化场景资产、质量惯性摩擦等参数、动作；视觉历史
- **输出**: 下一显式状态和RGB；可回传学习模型梯度
- **机制**: 对象中心递归动力学+空间/对象条件潜扩散视觉；状态和渲染分离；参数化物理资产接口
- **作者证据**: v2 Table2新增Oracle渲染对照；Table3对象数/形状/极端参数OOD；CableLift AgileX双臂真机，终点关键点距离17.5±6.1px vs π0.5 62.2±36.3px，实验N正文未明示；Newton球优化60vs800梯度步；Push成功定义第二方块移动>5cm
- **结论边界**: 可微梯度不等于机械梯度准确；真机指标是像素关键点距离非成功率/米制物理误差，N待补；吞吐对比RTX3080 vs RTX4090D；分布外限于作者测试条件
- **公开状态**: 项目页Code coming soon

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(pointworld)=
### PointWorld

给想保留3D几何又不想只看视频的人一条独立路线。

**固定来源**: [2601.03782v1](https://arxiv.org/html/2601.03782v1).
**首次预印本 / 最近修订**: 2026-01-07 / 2026-01-07.

- **输入**: RGB-D/点云、数值机器人动作
- **输出**: 稠密3D点流和未来点云
- **机制**: 多任务动作条件点流建模；统一跨物体、跨机器人表征；点云MPC
- **作者证据**: 约2M轨迹约500h混合真机/仿真，真实机器人规划实验
- **结论边界**: 点流是几何运动表征；没有因此获得力、接触冲量或机械参数求解器
- **公开状态**: 官方项目；源码状态待当前repo复核

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(rynnworld4d)=
### RynnWorld4D

几何丰富的WAM路线，不应硬当Uranus替身。

**固定来源**: [2607.06559v2](https://arxiv.org/html/2607.06559v2).
**首次预印本 / 最近修订**: 2026-07-07 / 2026-09-29.

- **输入**: 单帧RGB-D、语言任务
- **输出**: 未来RGB/深度/流；由内部特征解码动作
- **机制**: 联合4D预测及几何约束；IDM动作头
- **作者证据**: 2607.06559v2；官方源码和权重入口
- **结论边界**: 主要是目标条件未来预测和动作推断；不能只因4D命名归为动作条件前向模拟器
- **公开状态**: 官方源码和权重公开

已核查源码提交: [`2c748539849a`](https://github.com/alibaba-damo-academy/RynnWorld-4D/tree/2c748539849ada70d9148327e2195543ba3a921a).

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(embodiedreamer)=
### EmbodieDreamer

混合路线值得加入，因为它改变了替换物理引擎这个选择。

**固定来源**: [2507.05198v1](https://arxiv.org/html/2507.05198v1).
**首次预印本 / 最近修订**: 2025-07-07 / 2025-07-07.

- **输入**: 传统模拟器状态/分割/动作、真实校准观测
- **输出**: 经外观模型对齐的RGB和校准后的物理模拟
- **机制**: PhysAligner代理优化控制/摩擦等参数；VisAligner负责视觉域差；动作仍由传统模拟器执行
- **作者证据**: 2507.05198v1；系统辨识与sim2real策略证据
- **结论边界**: 不是抛弃传统物理引擎；应把物理参数对齐与视觉对齐分开
- **公开状态**: 官方GitHub仅README/资产占位，项目称Code coming soon

已核查源码提交: [`baaeb78a204a`](https://github.com/GigaAI-research/EmbodieDreamer/tree/baaeb78a204a6074f9476a44ab8f725c22a9643f).

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(flowdreamer)=
### FlowDreamer

行动条件3D运动+视频的直接相关遗漏，值得正式收录。

**固定来源**: [2505.10075v1](https://arxiv.org/html/2505.10075v1).
**首次预印本 / 最近修订**: 2025-05-15 / 2025-05-15.

- **输入**: 过去RGB-D和候选动作
- **输出**: 3D scene flow与未来RGB-D
- **机制**: UNet预测动作条件场景流；引导视频扩散，联合训练用于视觉规划
- **作者证据**: 主视频预测为SimplerEnv RT1与仿真LanguageTable；真实数据在附录C。VP2规划含7RoboDesk任务4seed、4Robosuite任务3seed；数个基线引用前作；RA-L2026
- **结论边界**: 几何流不等于接触方程；平均规划成绩与其他VP2模型相当且按任务变化；OpenSlide视觉奖励失效只是作者假设，无同步运行证据，不能当根因。
- **公开状态**: 官方源码公开

已核查源码提交: [`c7f24760c774`](https://github.com/sharinka0715/FlowDreamer/tree/c7f24760c774fecfd1ed577719d64add2c028bdb).

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(contactflow)=
### ContactFlow

接触是条件接口，不要把contact一词解读成接触物理求解。

**固定来源**: [2607.26579v1](https://arxiv.org/html/2607.26579v1).
**首次预印本 / 最近修订**: 2026-07-29 / 2026-07-29.

- **输入**: 跨人/机器人3D接触点轨迹、视觉
- **输出**: 接触条件未来视频，再经验证选择动作
- **机制**: propose-imagine-VLM-verify-act；接触轨迹作为共享抽象
- **作者证据**: 每数据集25留出clip、49帧/8FPS/832×480；逐像素/感知指标去掉agent，FID/FVD整帧。Franka10个未见桌面场景预测结果正确8/10
- **结论边界**: 8/10是预测正确率不是任务成功；接触流是给定条件，不解接触力；twin/VLA/视频/VLM整体决定部署表现，最后真机为开环执行。
- **公开状态**: 论文可读；代码未确认

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(phantom)=
### PHANTOM

作为邻近边界补充，避免凭“物理”名字挤进机器人模拟器主表。

**固定来源**: [2604.08503v3](https://arxiv.org/html/2604.08503v3).
**首次预印本 / 最近修订**: 2026-04-09 / 2026-05-18.

- **输入**: 视觉条件和物理表征潜变量
- **输出**: 物理一致性更强的视频
- **机制**: 视觉VAE与V-JEPA2表征双分支，双向交叉注意力和流匹配
- **作者证据**: 2604.08503v2；CVPR2026视频物理基准
- **结论边界**: physical latent不是公开质量/摩擦参数；未见机器人低层动作环境或策略训练证据
- **公开状态**: 官方项目；源码状态待复核

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(rla-wm)=
### RLA-WM

重要遗漏：世界模型也能只预测控制需要的特征，而不是高成本视频。

**固定来源**: [2605.07079v2](https://arxiv.org/html/2605.07079v2).
**首次预印本 / 最近修订**: 2026-05-08 / 2026-10-05.

- **输入**: 视觉特征、数值/潜动作
- **输出**: DINO特征残差及策略学习反馈
- **机制**: 从DINO残差学习Residual Latent Action，再用flow matching预测RLA；含WAM和离线WM内RL
- **作者证据**: v2 Table5 5任务、750评估episode、15训练seed，各seed最佳checkpoint均值59.7% vs BC59.1%，全seed全checkpoint最佳63.7%；Table4 SO101杯堆叠120演示，3/20→8/20
- **结论边界**: WM内RL无新增交互数据，仍用参考视频对齐奖励；所报avg也先选每seed最佳checkpoint，best再跨seed挑选；模型可对OOD动作幻觉成功；真机20次是辅助RLA模仿策略而非WM内RL部署
- **公开状态**: 官方项目；源码待核查

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

## 评测、动作响应与可靠性

(worldgym)=
### WorldGym

OXE预训练动作条件扩散模型，闭环复现不同现成策略并由GPT-4o判成功；原论文以评测为主。现成策略排序/视频分数不证明低层接触或任意策略训练；物理参考率主要取既有论文。

**固定来源**: [2506.00613v3](https://arxiv.org/html/2506.00613v3).
**首次预印本 / 最近修订**: 2025-05-31 / 2025-09-30.

- **输入**: 图像历史+机器人7D动作块
- **输出**: 未来RGB视频+VLM任务成功分数
- **机制**: OXE预训练动作条件扩散模型，闭环复现不同现成策略并由GPT-4o判成功；原论文以评测为主
- **作者证据**: 609M模型；256×256；Bridge逐任务和RT-1逐任务物理结果对照见Tables4–5；GPT-4o FP .03±.05、FN .19±.14
- **结论边界**: 现成策略排序/视频分数不证明低层接触或任意策略训练；物理参考率主要取既有论文
- **公开状态**: 已开放world-model训练、评估与约9GB checkpoint链接；未运行

已核查源码提交: [`738510dd7d3b`](https://github.com/world-model-eval/world-model-eval/tree/738510dd7d3b6f09846732acd757f0329f4851b3).

[官方项目入口](https://world-model-eval.github.io/).

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(worldarena)=
### WorldArena

作为评测谱系保留，具体选择优先看新版的条件。

**固定来源**: [2602.08971v2](https://arxiv.org/html/2602.08971v2).
**首次预印本 / 最近修订**: 2026-02-09 / 2026-02-11.

- **输入**: 生成机器人操作视频与动作轨迹、评估任务
- **输出**: 质量/动作一致性/可用性评测
- **机制**: 多维自动和人工世界模型评测，含动作控制和下游任务
- **作者证据**: 固定2602.08971v2；基准证据不等于真机部署证据
- **结论边界**: 应与WorldArena2并列说明代际，不把WA1数字与WA2配置混排
- **公开状态**: 官方项目公开

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(worldarena2)=
### WorldArena 2.0

把世界模型能做什么拆成任务，是目录必备；它不是可信物理引擎认证。

**固定来源**: [2605.17912v2](https://arxiv.org/html/2605.17912v2).
**首次预印本 / 最近修订**: 2026-05-18 / 2026-10-26.

- **输入**: 动作条件机器人视频模型；动作解码器、奖励模型和RL/规划/数据流水线
- **输出**: 视频/触觉指标及跨平台策略表现
- **机制**: 统一诊断视觉触觉、学习环境RL、规划及合成数据用途；保持各模型原生动作分块
- **作者证据**: 7模型×2任务×3奖励=42 RL训练；2×A800，57GB/GPU，7.8–28.8min/迭代；真机小样本按表区分
- **结论边界**: Table2固定单seed和验证集挑峰值；C10的10/25/30是分阶段任务进度不是成功率；sim-real排名相关未显著
- **公开状态**: 官方项目公开；评测模型来源分散

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(worldeval)=
### WorldEval

用于筛策略而不是训练或物理仿真的一条支线。

**固定来源**: [2505.19017v1](https://arxiv.org/html/2505.19017v1).
**首次预印本 / 最近修订**: 2025-05-25 / 2025-05-25.

- **输入**: 待评估策略、初始观测、任务
- **输出**: 世界模型生成的策略行为和估计策略排名
- **机制**: Policy2Vec把策略编码成潜动作条件；用生成器做低成本评估
- **作者证据**: 2505.19017v1；比较真实机器人策略/检查点排名
- **结论边界**: 评估相关性不是策略优化收益，更不是接触力预测精度
- **公开状态**: 官方项目；本次未确认完整代码

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*

(worldsync)=
### WorldEcho / WorldSync

最该补的是动作服从性诊断；漂亮视频和机器人按指令运动必须分开验。

**固定来源**: [2608.24885v2](https://arxiv.org/html/2608.24885v2).
**首次预印本 / 最近修订**: 2026-08-25 / 2026-10-23.

- **输入**: 当前多视角RGB、语言、数值机器人动作序列
- **输出**: 未来多视角RGB视频；诊断得到视觉门控的动作轨迹误差
- **机制**: WorldEcho同初态五类动作测试；WorldSync流匹配+动作特征增强AFE+成对交互等变IE，扩展动作分布训练
- **作者证据**: 50 RoboTwin任务1750查询；4真机任务每条件25次，单项提升须按任务读，初始策略和数据量不同
- **结论边界**: 门控分数与原始轨迹误差不同；原始NDTW最优不是WorldSync；视频指标重建参考；RL对照为expert-only CtrlWorld，不能独立归因AFE/IE
- **公开状态**: 论文全文；未确认公开实现

*阅读层级: 全文检索与专题核查；条目明确标出的筛选阅读不等于逐式复现.*

(moreworld)=
### MoReWorld

针对机器人动了物体却没动等动作局部性问题，适合可靠性专题。

**固定来源**: [2611.27344v1](https://arxiv.org/html/2611.27344v1).
**首次预印本 / 最近修订**: 2026-11-20 / 2026-11-20.

- **输入**: 历史RGB、机器人动作
- **输出**: 未来RGB和运动区域预测
- **机制**: 动作/历史驱动运动区域预测器；区域监督和潜特征门控；WorldSimProbe诊断
- **作者证据**: RoboTwin13310episode约48.85h；8×4090训练30000更新；WorldSimProbe总分61.21 vs MVA55.32，Dynamics63.38、Ground66（MVA70）；消融同200视频
- **结论边界**: 无独立策略训练/真机任务成功证据；Dynamics judge换GPT-6.1-sol但保留官方prompt/gates；Source和Ground非最优；几何/流不是显式力状态。
- **公开状态**: 论文可读；未确认公开代码

*阅读层级: 全文筛选与专题核查，未完成全部机制的逐项精读.*
