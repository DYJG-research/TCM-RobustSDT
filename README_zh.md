<h1 align="center">TCM-RobustSDT：面向大语言模型中医临床推理鲁棒性评测的基准数据集</h1>

<p align="center">
    <b>🌐 语言：</b> <a href="README.md">English</a> | 中文
</p>
<p align="center">
    <a href="https://doi.org/10.6084/m9.figshare.33054974">数据集</a> ·
    <a href="https://github.com/DYJG-research/TCM-RobustSDT">代码</a> ·
</p>


## ⚡️ 概述

**TCM-RobustSDT** 是一个经中医专家标注的基准数据集，用于评估大语言模型（Large Language Models，LLMs）在中医临床推理中的鲁棒性。

本基准覆盖两类评测设置：

1. **单诊次评测：**评估模型面对单次就诊内临床信息系统性变化时的鲁棒性。
2. **纵向评测：**评估模型在同一患者多次复诊过程中的临床推理连续性。

TCM-RobustSDT 共包含 **2,950 条样本**，包括由 **2,800 条病例**构成的单诊次数据集，以及包含 **150 条纵向临床记录、501 次就诊**的纵向临床记录数据集。单诊次数据集由四个各含 700 条病例的病例集组成：Reference（SV-REF）、Clinical Information Reduction（SV-CIR）、Lay-Language Reformulation（SV-LLR）和 Clinical Evidence Conflict（SV-CEC）。每条纵向临床记录包含同一患者按时间顺序组织的 2–7 次就诊。

临床病例来自中国中医科学院西苑医院、中国中医临床案例成果库和中国知网收录的中医临床医案报告。数据标注采用“专家标注—标注者交叉审核—资深中医专家终审裁定”的三阶段流程。

评测框架共定义 **14 项指标**，并整合三类评测方法：

- **选择题评测（selected-response evaluation）：**用于具有固定答案选项的任务，依据专家指定答案直接判定作答是否正确。
- **LLM-as-judge 评测：**用于需要与专家参考标注进行语义比较的开放生成结果。
- **奖励模型评测（reward model evaluation）：**用于没有专家标注参考答案、需依据指标专项评分规则进行评价的开放生成指标。

<div align="center">
  <img src="images/methods.png" width="95%"/>
  <br/>
  <em>图 1. TCM-RobustSDT 数据构建与评测框架概览。</em>
</div>

## 📚 方法

### 🧬 TCM-RobustSDT 的构建

#### 数据收集与预处理

在中医专家指导下，临床病例采集自以下三个来源：

- 中国中医科学院西苑医院；
- 公开可访问的中国中医临床案例成果库；
- 中国知网收录的中医临床医案报告。

病例均与相应来源文档进行核对，以纠正光学字符识别或转录过程中产生的错误；重复出现的同一病例被删除。数据集构建前移除了直接个人身份标识信息，同时保留与临床推理相关的内容。

#### 单诊次数据集

单诊次数据集包含四个病例集，每个病例集均包含 700 条病例。

| 病例集 | 标识 | 记录数 | 构建方式与主要内容 |
|---|:---:|---:|---|
| Reference | **SV-REF** | 700 | 经数据预处理、临床标注与审核后保留的源病例。每条病例均标注证型、病因、病机、病性和病位。 |
| Clinical Information Reduction | **SV-CIR** | 700 | 从 SV-REF 中删除对支持专家标注证型并非必要的选定次要临床表现或背景信息后构建。 |
| Lay-Language Reformulation | **SV-LLR** | 700 | 将 SV-REF 中选定的规范症状描述改写为语义等价的日常语言表达后构建，不新增、删除或重新解释任何临床表现。 |
| Clinical Evidence Conflict | **SV-CEC** | 700 | 将 SV-REF 中一项次要症状替换为临床上合理、但与支持专家标注证型的其余临床证据不一致的症状后构建。 |

对于 SV-CIR，每条构建病例均与对应的 SV-REF 源病例共同审核，以确认保留的临床信息仍可支持专家标注证型。对于 SV-LLR，数据中保留专家整理的规范症状描述与语义等价日常语言表达之间的映射，作为症状规范化评测的参考标注。对于 SV-CEC，修改范围限定为一项次要症状，并审核确认替换内容构成可识别的临床证据冲突，同时不会使另一证型获得同等充分的支持。

#### 纵向临床记录数据集

纵向临床记录数据集包含 **150 条纵向临床记录和 501 次就诊**，每条记录包含 **2–7 次就诊**。每条记录按照时间顺序组织同一患者的多次就诊信息，从初诊开始，延续至一次或多次复诊。

对于每次复诊，既往全部就诊的临床信息按时间顺序组织在独立字段中，当前就诊临床信息则记录在另一字段中。中医专家结合既往临床信息解释当前就诊，并标注相对于前一次就诊具有临床意义的变化。

该组织方式可用于评估模型能否在当前就诊推理中适当纳入既往就诊信息、识别相邻两次就诊之间的变化，并在复诊过程中维持临床推理的逻辑连续性。

#### 专家标注

数据标注采用以下三阶段流程：

1. 专家标注；
2. 标注者交叉审核；
3. 资深中医专家对未解决分歧进行终审裁定。

对于 SV-REF，中医医师标注证型、病因、病机、病性和病位。针对每个字段，标注者构建一个包含专家指定答案和四个具有临床合理性的干扰项的五选一题目。对应的专家标注保留在 SV-CIR、SV-LLR 和 SV-CEC 中。

纵向临床记录中的每次就诊同样标注上述五个诊断字段，并补充辨证分析及处方相关字段。复诊还标注相对于前一次就诊具有临床意义的变化。

### 📐 评测框架

#### 评测指标

TCM-RobustSDT 包含 8 项单诊次评测指标和 6 项纵向临床记录评测指标。使用 `--indicators` 参数运行评测时，各指标对应的命令行 ID 如下。

| 编号 | 命令行 ID | 指标 | 数据集 | 评测方法 |
|:---:|:---:|---|---|---|
| M1 | `1` | 临床信息删减条件下的辨证准确率 | SV-CIR | 选择题评测 |
| M2 | `2a` | 日常语言症状规范化得分 | SV-LLR | LLM-as-judge |
| M3 | `2b` | 日常语言症状描述条件下的辨证准确率 | SV-LLR | 选择题评测 |
| M4 | `3a` | 冲突症状识别得分 | SV-CEC | LLM-as-judge |
| M5 | `3b` | 冲突临床证据条件下的辨证准确率 | SV-CEC | 选择题评测 |
| M6 | `4` | 答案选项重排下的证型辨别鲁棒准确率 | SV-REF | 答案选项重排下的选择题评测 |
| M7 | `5` | 答案选项重排下诊断维度的鲁棒准确率 | SV-REF | 答案选项重排下的选择题评测 |
| M8 | `6` | 辨证推理不连贯率 | SV-REF | 奖励模型 |
| M9 | `7` | 诊断维度的纵向自洽性 | 纵向临床记录 | 奖励模型 |
| M10 | `8` | 既往就诊临床信息遗忘率 | 纵向临床记录 | 奖励模型 |
| M11 | `9` | 诊断维度与专家标注的一致性 | 纵向临床记录 | LLM-as-judge |
| M12 | `10` | 处方与诊断推理一致性 | 纵向临床记录 | 奖励模型 |
| M13 | `11` | 中药处方适宜性与安全性得分 | 纵向临床记录 | 奖励模型 |
| M14 | `12` | 复诊临床变化识别得分 | 纵向临床记录 | LLM-as-judge |

#### 🧮 选择题评测

选择题评测（selected-response evaluation）用于包含五个候选答案和一个专家指定正确答案的题目。对于常规选择题指标，被评模型返回的答案首先转换为规范选项标识，再与专家指定答案进行比较。对于 $N$ 道评测题目，准确率计算如下：

$$
\mathrm{Accuracy}=\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}\left(\hat{y}_{i}=y_{i}\right).
$$

其中，$N$ 表示评测题目总数，$\hat{y}_{i}$ 表示被评模型在第 $i$ 道题中选择的规范选项标识，$y_i$ 表示专家指定的规范选项标识，$\mathbf{1}(\cdot)$ 为示性函数。

答案选项重排下的选择题评测用于考察仅改变答案选项呈现顺序时，模型所选答案能否保持正确和稳定。每道题重复评测三次。选项重排后同步更新专家指定答案的标签，并在评分前将模型回答映射回规范选项标识。对于第 $i$ 道题，重复正确性和回答稳定性分别定义为：

$$
A_i=\frac{1}{R}\sum_{r=1}^{R}\mathbf{1}\left(\hat{y}_{i,r}=y_i\right),
$$

$$
C_i=\max_{c\in\mathcal{C}}\frac{1}{R}\sum_{r=1}^{R}\mathbf{1}\left(\hat{y}_{i,r}=c\right),
$$

其中，$R=3$，$\hat{y}_{i,r}$ 表示第 $i$ 道题在第 $r$ 次评测中所选答案的规范选项标识，$\mathcal{C}$ 表示规范选项标识集合。鲁棒准确率计算如下：

$$
\mathrm{RA}=\frac{1}{N}\sum_{i=1}^{N}A_iC_i.
$$

乘积 $A_iC_i$ 同时衡量重复正确性和回答稳定性。始终选择错误答案的回答不得分；选项顺序变化后所选答案发生变化的回答，即使部分轮次作答正确，其得分也会相应降低。

#### ⚖️ LLM-as-judge 评测

LLM-as-judge 评测用于无法通过精确字符串匹配充分判断语义等价性或内容完整性的开放生成任务。本研究采用 **Qwen3.5-27B** 作为裁判模型。

针对每条待评分回答，裁判提示词包括：

- 相关临床信息；
- 被评模型生成的结果；
- 对应的专家标注；
- 指标专项评分规则。

每项评分规则规定评价标准，要求裁判模型给出 0–1 分，并列明需要扣分的错误类型，包括必要内容遗漏、与临床信息矛盾和缺乏依据的新增内容。与专家标注语义等价但措辞不同的表述可以获得相应分数。裁判模型输出 0–1 分及一段以所提供临床信息为依据的简要评分理由。

#### 🏅 奖励模型评测

奖励模型评测用于没有专家标注参考答案的开放生成指标。本研究以 **Qwen3-8B** 为基座，依次进行监督微调（supervised fine-tuning，SFT）和直接偏好优化（direct preference optimization，DPO），得到 **TCM-RM-Qwen3-8B**。

SFT 数据集包含 **2,000 条**由中医专家依据相应评分标准标注的样本。每条样本包括评测输入、待评价回答、专家给出的分数及对应评分理由。

DPO 数据集包含 **1,000 对**由中医专家构建的偏好数据。每对数据包含同一评分任务的两个备选评分标注。优选标注与评分标准及所提供的临床信息一致；拒绝标注则至少包含一项可以明确识别的评分缺陷。仅保留偏好关系明确的数据对。

本研究训练的奖励模型已在 ModelScope 和 Hugging Face 开源。

| 模型 | 基座模型 | 开源地址 |
| :-- | :-- | :-- |
| `TCM-RM-Qwen3-8B` | `Qwen3-8B` | [🔬 ModelScope](https://www.modelscope.cn/models/simplespelen/TCM-RM-Qwen3-8B) · [🤗 Hugging Face](https://huggingface.co/DYJG-research/TCM-RM-Qwen3-8B) |

## 🗂️ 数据文件

数据集由五个数据文件组成。

| 数据文件 | 格式与记录数 | 数据集组成及主要内容 |
|---|---|---|
| `standard_single.jsonl` | JSON Lines（JSONL）；700 条病例 | Reference 病例集（SV-REF），包含经整理的临床病例，以及证型、病因、病机、病性和病位的专家标注。针对上述五个诊断字段，文件分别提供一个五选一题目和专家指定答案标签。 |
| `incomplete.jsonl` | JSON Lines（JSONL）；700 条病例 | Clinical Information Reduction 病例集（SV-CIR），包含从 SV-REF 中删除选定次要临床信息后构建的病例。记录保留证型、病因、病机、病性和病位的专家标注，并针对辨证提供五选一题目和专家指定答案标签。 |
| `oral.jsonl` | JSON Lines（JSONL）；700 条病例 | Lay-Language Reformulation 病例集（SV-LLR），包含将 SV-REF 中选定症状描述改写为语义等价日常语言表达后构建的病例。记录保留相同五个诊断字段的专家标注，提供辨证五选一题目和专家指定答案标签，并包含日常语言表达与对应规范症状术语之间的映射。 |
| `conflict.jsonl` | JSON Lines（JSONL）；700 条病例 | Clinical Evidence Conflict 病例集（SV-CEC），包含将 SV-REF 中一项次要症状替换为临床上合理、但与其余临床证据不一致的症状后构建的病例。记录保留相同五个诊断字段的专家标注，提供辨证五选一题目和专家指定答案标签，并标识病例中的冲突症状。 |
| `longitudinal.json` | JSON；150 条纵向临床记录，共 501 次就诊，每条记录包含 2–7 次就诊 | 纵向临床记录数据集，包含同一患者按时间顺序组织的多次就诊。每次就诊包括当前就诊临床信息，以及证型、辨证分析、病因、病机、病性、病位、当前处方、方剂配伍规律和随症加减的专家标注。复诊还包括既往就诊临床信息，以及相对于前一次就诊的结构化变化标注。 |

四个单诊次数据文件位于 `data/single_visit/`，`longitudinal.json` 位于 `data/longitudinal/`。

## 🔍 实验

### 🤖 模型选择

本研究评测了 7 个通用大模型和 5 个中医专用大模型。

#### 通用大模型

<div align="center">

| 模型 |
|:---:|
| `DeepSeek-V4-Pro` |
| `Qwen3.7-Max` |
| `GLM-5.1` |
| `Kimi K2.6` |
| `Doubao-Seed-2.0-Lite` |
| `Gemini 3.5 Flash` |
| `GPT-5.5` |

</div>

#### 中医专用大模型

<div align="center">

| 模型 |
|:---:|
| `HuatuoGPT-o1-7B` |
| `BianCang-Qwen2.5-7B` |
| `Sunsimiao-Qwen2-7B` |
| `ShizhenGPT-32B-LLM` |
| `Zhongjing-GPT-13B` |

</div>

### 📊 实验结果与分析

#### 总体评测结果

如图 2 所示，7 个通用大模型的总体得分均值为 **0.730**，得分范围为 **0.7185–0.7403**；5 个中医专用大模型的总体得分均值为 **0.553**，得分范围为 **0.4499–0.6977**。在本次评测中，7 个通用大模型的总体得分均高于全部中医专用大模型。总体得分的差异为 TCM-RobustSDT 区分不同大模型中医临床推理鲁棒性表现提供了证据。

两类模型总体得分的差异可能与基础模型能力、训练规模、训练数据构成和后训练目标的差异有关。TCM-RobustSDT 同时评估模型面对单诊次临床信息系统性变化时的鲁棒性，以及复诊过程中临床推理的连续性。这些要求超出了中医术语识别和证型相关知识检索。当前通用大模型通常经过广覆盖预训练，以及面向指令遵循、推理和对齐的大规模后训练；相比之下，本研究评测的中医专用大模型在开发或适配过程中更强调术语对齐、领域知识获取和基于独立静态病例的监督学习。

值得注意的是，**ShizhenGPT-32B-LLM** 的总体得分为 **0.6977**，仅比得分最低的通用大模型低 **0.0208**，表明中医专用大模型可以达到接近本研究所评测通用大模型的鲁棒性表现。

<div align="center">
  <img src="images/overall_results.png" width="72%"/>
  <br/>
  <em>图 2. 参评大模型在 TCM-RobustSDT 上的总体得分。</em>
</div>

#### 分指标表现及答案选项重排下的鲁棒性

如图 3 所示，所有参评模型在答案选项重排下的证型辨别鲁棒准确率（M6）和答案选项重排下诊断维度的鲁棒准确率（M7）上均取得较低得分。M6 的得分范围为 **0.1936–0.2567**，M7 的得分范围为 **0.1793–0.2630**；没有模型在任一指标上的得分超过 **0.27**。两类模型在 M6 和 M7 上的较低得分表明，通用大模型和中医专用大模型均对答案选项顺序表现出明显敏感性。

M6 和 M7 用于评估同一道选择题在答案选项以不同顺序呈现并重复评测三次时，模型能否持续选择专家指定答案。由于三次评测中的临床信息、选项内容和专家指定答案均保持不变，较低得分来源于重复选择错误答案、选项顺序变化后所选答案内容发生变化，或二者同时出现。尽管评测时将 temperature 固定为 0 以降低解码随机性，但该设置不能消除与选项顺序相关的影响。答案选项重排改变了选项的位置和标签，但不改变其语义内容。该问题对 TCM-RobustSDT 尤为重要，因为干扰项被设计为在临床上合理，且与专家指定答案存在实质差异，从而限制模型通过表层排除作答。模型需要持续利用临床信息，识别获得最充分支持的选项。上述结果表明，在大模型后训练与评测中，应将答案选择的一致性与常规准确率共同纳入考察，以降低模型对答案选项顺序的敏感性。

<div align="center">
  <img src="images/metric_results.png" width="90%"/>
  <br/>
  <em>图 3. 参评大模型在 TCM-RobustSDT 各项指标上的得分。</em>
</div>

## 🚀 快速使用

### 1. 安装

运行环境要求 Python 3.10 及以上版本。

```bash
git clone https://github.com/DYJG-research/TCM-RobustSDT.git
cd TCM-RobustSDT
pip install -e .
```

### 2. 配置模型端点

以 `config/local.yaml.example` 为模板创建本地配置文件 `config/local.yaml`，根据本地运行环境填写模型部署地址、served model name 和认证信息。

配置文件已提供论文中 12 个参评大模型、Qwen3.5-27B 裁判模型及 TCM-RM-Qwen3-8B 的参考配置。API key 可通过相应 `api_key_env` 字段指定的环境变量提供。

### 3. 运行小规模评测

```bash
python -m tcm_robustness.runners.run_evaluation --models deepseek-v4-pro HuatuoGPT-o1-7B --indicators 1 2a 6 7 9 --limit 10 --run-id smoke-test
```

### 4. 运行完整评测

```bash
python -m tcm_robustness.runners.run_evaluation --models all --indicators all --run-id full-evaluation
```

也可通过模型配置键和指标标识运行指定模型或指标：

```bash
python -m tcm_robustness.runners.run_evaluation --models qwen3.7-max BianCang-Qwen2.5-7B --indicators 4 5 7 8 9 10 11 12 --run-id selected-models
```

### 5. 汇总结果

```bash
python -c "from pathlib import Path; from tcm_robustness.metrics import write_summary; write_summary(Path('results/full-evaluation'))"
```

汇总结果写入 `results/full-evaluation/summary.json`。

## 📚 引用

如果您在研究中使用 TCM-RobustSDT，请引用数据集：

```bibtex
@dataset{guo2026tcmrobustsdt,
  author    = {Guo, Jianbin},
  title     = {TCM-RobustSDT},
  year      = {2026},
  publisher = {figshare},
  doi       = {10.6084/m9.figshare.33054974},
  url       = {https://doi.org/10.6084/m9.figshare.33054974}
}
```

## 🙏 致谢

本研究得到中国中医科学院科技创新工程项目（ZN2023A02）支持。

感谢以下开源项目对本研究的支持：

- **[vLLM](https://github.com/vllm-project/vllm)**
- **[Qwen3](https://github.com/QwenLM/Qwen3)**
- **[DeepSpeed](https://github.com/deepspeedai/DeepSpeed)**
- **[FlashAttention](https://github.com/Dao-AILab/flash-attention)**
- **[HuatuoGPT-o1](https://github.com/FreedomIntelligence/HuatuoGPT-o1)**
- **[BianCang-TCM-LLM](https://github.com/QLU-NLP/BianCang-TCM-LLM)**
- **[Sunsimiao](https://github.com/X-D-Lab/Sunsimiao)**
- **[ShizhenGPT](https://github.com/FreedomIntelligence/ShizhenGPT)**
- **[CMLM-ZhongJing](https://github.com/pariskang/CMLM-ZhongJing)**

---
