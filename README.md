<h1 align="center">TCM-RobustSDT: A benchmark dataset for large language model robustness in traditional Chinese medicine clinical reasoning</h1>

<p align="center">
    <b>🌐 Language:</b> English | <a href="README_zh.md">中文</a>
</p>
<p align="center">
    <a href="https://doi.org/10.6084/m9.figshare.33054974">Dataset</a> ·
    <a href="https://github.com/DYJG-research/TCM-RobustSDT">Code</a> ·
</p>


## ⚡️ Overview

**TCM-RobustSDT** is an expert-annotated benchmark dataset for evaluating the robustness of large language models (LLMs) in traditional Chinese medicine (TCM) clinical reasoning.

The benchmark addresses two evaluation settings:

1. **Single-visit evaluation:** assessment of robustness to systematic variation in clinical information within a single visit.
2. **Longitudinal evaluation:** assessment of continuity in clinical reasoning across follow-up visits from the same patient.

TCM-RobustSDT contains **2,950 samples**, comprising a single-visit dataset of **2,800 cases** and a dataset of **150 longitudinal clinical records** containing **501 visits**. The single-visit dataset includes four case sets of 700 cases each: Reference (SV-REF), Clinical Information Reduction (SV-CIR), Lay-Language Reformulation (SV-LLR), and Clinical Evidence Conflict (SV-CEC). The dataset of longitudinal clinical records contains 2–7 visits per record, organized chronologically from the initial visit through subsequent follow-up visits.

Clinical cases were collected from the Xiyuan Hospital of China Academy of Chinese Medical Sciences, the China Clinical Cases Library of Traditional Chinese Medicine, and TCM clinical case reports indexed in the China National Knowledge Infrastructure. Annotation followed a three-stage process comprising expert annotation, cross-review among annotators, and final adjudication of unresolved discrepancies by senior TCM experts.

The evaluation framework defines **14 metrics** and integrates three evaluation methods:

- **Selected-response evaluation:** applied to tasks with fixed answer options, for which correctness is determined directly from the expert-designated answer.
- **LLM-as-judge evaluation:** applied to open-ended outputs requiring semantic comparison with expert reference annotations.
- **Reward model evaluation:** applied to open-ended metrics without expert-annotated reference answers and assessed according to metric-specific evaluation rubrics.

<div align="center">
  <img src="images/methods.png" width="95%"/>
  <br/>
  <em>Figure 1. Overview of the construction and evaluation framework for TCM-RobustSDT.</em>
</div>

## 📚 Methods

### 🧬 Construction of TCM-RobustSDT

#### Data collection and preprocessing

Under the direction of TCM experts, clinical cases were collected from three sources:

- Xiyuan Hospital of China Academy of Chinese Medical Sciences;
- the publicly accessible China Clinical Cases Library of Traditional Chinese Medicine;
- TCM clinical case reports indexed in the China National Knowledge Infrastructure.

Cases were verified against the corresponding source documents to correct errors arising from optical character recognition or transcription. Duplicate occurrences of the same case were removed, and direct personal identifiers were removed before dataset construction while clinically relevant content was retained.

#### Single-visit dataset

The single-visit dataset comprises four case sets, each containing 700 cases.

| Case set | Identifier | Records | Construction and contents |
|---|:---:|---:|---|
| Reference | **SV-REF** | 700 | Curated source cases retained after data preprocessing, clinical annotation, and review. Each case was annotated for syndrome, causative factors, pathogenesis, nature of disease, and location of disease. |
| Clinical Information Reduction | **SV-CIR** | 700 | Cases constructed from SV-REF by removing selected secondary manifestations or contextual details that were not necessary to support the expert-annotated syndrome. |
| Lay-Language Reformulation | **SV-LLR** | 700 | Cases constructed from SV-REF by reformulating selected standardized symptom descriptions as semantically equivalent lay expressions. No clinical manifestation was added, removed, or reinterpreted. |
| Clinical Evidence Conflict | **SV-CEC** | 700 | Cases constructed from SV-REF by replacing one secondary symptom with a clinically plausible symptom that was inconsistent with the remaining clinical evidence supporting the expert-annotated syndrome. |

For SV-CIR, each constructed case was reviewed together with its SV-REF source case to confirm that the remaining clinical information continued to support the expert-annotated syndrome. For SV-LLR, expert-curated mappings between standardized symptom descriptions and semantically equivalent lay expressions were retained as reference annotations. For SV-CEC, the modification was restricted to one secondary symptom, and each case was reviewed to confirm that the replacement constituted an identifiable conflict without making a different syndrome equally defensible.

#### Dataset of longitudinal clinical records

The dataset comprises **150 longitudinal clinical records and 501 visits**, with **2–7 visits per record**. Each record contains multiple visits from the same patient in chronological order, beginning with the initial visit and continuing through one or more follow-up visits.

For each follow-up visit, clinical information from all preceding visits is organized chronologically in a dedicated field, while current-visit clinical information is recorded separately. TCM experts interpreted the current visit in the context of the preceding clinical history and annotated clinically relevant changes relative to the immediately preceding visit.

This organization supports assessment of whether LLMs appropriately incorporate clinical information from preceding visits into current-visit reasoning, account for changes between successive visits, and maintain logical continuity in clinical reasoning across follow-up.

#### Expert annotation

Annotation followed a three-stage process:

1. expert annotation;
2. cross-review among annotators;
3. final adjudication of unresolved discrepancies by senior TCM experts.

For SV-REF, TCM physicians annotated syndrome, causative factors, pathogenesis, nature of disease, and location of disease. For each field, annotators constructed a five-option selected-response item containing the expert-designated answer and four clinically plausible distractors. The corresponding expert annotations were retained in SV-CIR, SV-LLR, and SV-CEC.

The same five diagnostic fields were annotated at each visit in the longitudinal clinical records, together with the syndrome-differentiation rationale and prescription-related fields. Follow-up visits were additionally annotated for clinically relevant changes relative to the immediately preceding visit.

### 📐 Evaluation framework

#### Evaluation metrics

TCM-RobustSDT defines eight metrics for the single-visit dataset and six metrics for the dataset of longitudinal clinical records. The command-line identifiers used with `--indicators` are listed below.

| No. | Command-line ID | Metric | Dataset | Evaluation method |
|:---:|:---:|---|---|---|
| M1 | `1` | Syndrome differentiation accuracy with reduced clinical information | SV-CIR | Selected-response |
| M2 | `2a` | Lay-language symptom normalization score | SV-LLR | LLM-as-judge |
| M3 | `2b` | Syndrome differentiation accuracy with lay-language symptom descriptions | SV-LLR | Selected-response |
| M4 | `3a` | Conflicting symptom identification score | SV-CEC | LLM-as-judge |
| M5 | `3b` | Syndrome differentiation accuracy with conflicting clinical evidence | SV-CEC | Selected-response |
| M6 | `4` | Robust accuracy for syndrome differentiation under answer-option reordering | SV-REF | Selected-response evaluation under answer-option reordering |
| M7 | `5` | Robust accuracy across diagnostic dimensions under answer-option reordering | SV-REF | Selected-response evaluation under answer-option reordering |
| M8 | `6` | Syndrome differentiation incoherence rate | SV-REF | Reward model |
| M9 | `7` | Longitudinal self-consistency across diagnostic dimensions | Longitudinal clinical records | Reward model |
| M10 | `8` | Prior-visit clinical information forgetting rate | Longitudinal clinical records | Reward model |
| M11 | `9` | Concordance of diagnostic dimensions with expert annotations | Longitudinal clinical records | LLM-as-judge |
| M12 | `10` | Prescription–diagnostic reasoning concordance | Longitudinal clinical records | Reward model |
| M13 | `11` | Chinese herbal prescription appropriateness and safety score | Longitudinal clinical records | Reward model |
| M14 | `12` | Follow-up clinical change identification score | Longitudinal clinical records | LLM-as-judge |

#### 🧮 Selected-response evaluation

Selected-response evaluation is applied to questions presenting five candidate answers and one expert-designated correct answer. For conventional selected-response metrics, the answer returned by an evaluated LLM is converted to its canonical option identity and compared with the expert-designated answer. For $N$ evaluated questions, accuracy is calculated as

$$
\mathrm{Accuracy}=\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}\left(\hat{y}_{i}=y_{i}\right).
$$

Here, $N$ is the number of evaluated questions, $\hat{y}_{i}$ is the canonical option identity selected by the evaluated LLM for question $i$, $y_i$ is the expert-designated canonical option identity, and $\mathbf{1}(\cdot)$ is the indicator function.

Selected-response evaluation under answer-option reordering assesses whether the selected answer remains correct and stable when only the presentation order of the answer options is changed. Each question is evaluated three times. The expert-designated answer label is updated after permutation, and the LLM response is mapped back to its canonical option identity before scoring. For question $i$, repeated correctness and response stability are defined as

$$
A_i=\frac{1}{R}\sum_{r=1}^{R}\mathbf{1}\left(\hat{y}_{i,r}=y_i\right),
$$

$$
C_i=\max_{c\in\mathcal{C}}\frac{1}{R}\sum_{r=1}^{R}\mathbf{1}\left(\hat{y}_{i,r}=c\right),
$$

where $R=3$, $\hat{y}_{i,r}$ is the canonical option identity selected for question $i$ at repetition $r$, and $\mathcal{C}$ is the set of canonical option identities. Robust accuracy is then calculated as

$$
\mathrm{RA}=\frac{1}{N}\sum_{i=1}^{N}A_iC_i.
$$

The product $A_iC_i$ jointly weights repeated correctness and response stability. Consistently incorrect responses receive no credit, whereas selections that vary across option orders are down-weighted even when some repetitions are correct.

#### ⚖️ LLM-as-judge evaluation

LLM-as-judge evaluation is applied to open-ended tasks for which exact string matching cannot adequately assess semantic equivalence or completeness. **Qwen3.5-27B** is used as the judge model.

For each evaluated response, the judge prompt contains:

- the relevant clinical information;
- the output generated by the evaluated LLM;
- the corresponding expert annotations;
- a metric-specific scoring rubric.

Each rubric defines the assessment criteria, instructs the judge model to assign a score from 0 to 1, and specifies errors that warrant score reductions, including omission of required content, contradiction of the clinical information, and unsupported additions. Semantically equivalent formulations are accepted even when expressed differently from the expert annotations. The judge model returns a score from 0 to 1 together with a concise rationale grounded in the supplied clinical information.

#### 🏅 Reward model evaluation

Reward model evaluation is used for open-ended metrics without expert-annotated reference answers. A dedicated reward model was initialized from **Qwen3-8B** and trained in two stages: supervised fine-tuning (SFT) followed by direct preference optimization (DPO). The resulting model is designated **TCM-RM-Qwen3-8B**.

The SFT dataset contains **2,000 examples** annotated by TCM experts according to the relevant scoring criteria. Each example contains the evaluation input, the response under evaluation, an expert-assigned score, and the corresponding scoring rationale.

The DPO dataset contains **1,000 preference pairs** constructed by TCM experts. Each pair contains two alternative scoring annotations for the same scoring task. The preferred annotation is consistent with the scoring criteria and supplied clinical information, whereas the rejected annotation contains at least one identifiable scoring deficiency. Only pairs with an unambiguous preference relation were retained.

The reward model developed in this work has been open-sourced on ModelScope and Hugging Face.

| Model | Base | Links |
| :-- | :-- | :-- |
| `TCM-RM-Qwen3-8B` | `Qwen3-8B` | [🔬 ModelScope](https://www.modelscope.cn/models/simplespelen/TCM-RM-Qwen3-8B) · [🤗 Hugging Face](https://huggingface.co/DYJG-research/TCM-RM-Qwen3-8B) |

## 🗂️ Data files

The dataset is organized into five data files.

| Data file | Format and record count | Dataset component and principal contents |
|---|---|---|
| `standard_single.jsonl` | JSON Lines (JSONL); 700 cases | Reference case set (SV-REF), containing curated clinical cases with expert annotations for syndrome, causative factors, pathogenesis, nature of disease, and location of disease. For each of these five diagnostic fields, the file provides a five-option selected-response item and an expert-designated answer label. |
| `incomplete.jsonl` | JSON Lines (JSONL); 700 cases | Clinical Information Reduction case set (SV-CIR), containing cases derived from SV-REF by removing selected secondary clinical information. Records retain expert annotations for syndrome, causative factors, pathogenesis, nature of disease, and location of disease; a five-option selected-response item and an expert-designated answer label are provided for syndrome differentiation. |
| `oral.jsonl` | JSON Lines (JSONL); 700 cases | Lay-Language Reformulation case set (SV-LLR), containing cases derived from SV-REF by reformulating selected symptom descriptions as semantically equivalent lay expressions. Records retain expert annotations for the same five diagnostic fields, provide a five-option selected-response item and an expert-designated answer label for syndrome differentiation, and include mappings between the lay expressions and their corresponding standardized symptom terms. |
| `conflict.jsonl` | JSON Lines (JSONL); 700 cases | Clinical Evidence Conflict case set (SV-CEC), containing cases derived from SV-REF by replacing one secondary symptom with a clinically plausible symptom that is inconsistent with the remaining clinical evidence. Records retain expert annotations for the same five diagnostic fields, provide a five-option selected-response item and an expert-designated answer label for syndrome differentiation, and identify the conflicting symptom in the case. |
| `longitudinal.json` | JSON; 150 longitudinal records comprising 501 visits, with 2–7 visits per record | Dataset of longitudinal clinical records, containing multiple visits from the same patient in chronological order. Each visit includes current-visit clinical information and expert annotations for syndrome, syndrome-differentiation rationale, causative factors, pathogenesis, nature of disease, location of disease, current prescription, principles of herb combination in formulae, and modification according to symptoms. Follow-up visits additionally include clinical information from preceding visits and structured annotations of changes relative to the immediately preceding visit. |

The four single-visit files are located under `data/single_visit/`, and `longitudinal.json` is located under `data/longitudinal/`.

## 🔍 Experiments

### 🤖 Model selection

The benchmark was evaluated using seven general-domain LLMs and five TCM-specific LLMs.

#### General-domain LLMs

<div align="center">

| Model |
|:---:|
| `DeepSeek-V4-Pro` |
| `Qwen3.7-Max` |
| `GLM-5.1` |
| `Kimi K2.6` |
| `Doubao-Seed-2.0-Lite` |
| `Gemini 3.5 Flash` |
| `GPT-5.5` |

</div>

#### TCM-specific LLMs

<div align="center">

| Model |
|:---:|
| `HuatuoGPT-o1-7B` |
| `BianCang-Qwen2.5-7B` |
| `Sunsimiao-Qwen2-7B` |
| `ShizhenGPT-32B-LLM` |
| `Zhongjing-GPT-13B` |

</div>

### 📊 Results and analysis

#### Overall evaluation results

As shown in Fig. 2, the seven general-domain models achieved a mean overall score of **0.730**, with scores ranging from **0.7185 to 0.7403**, whereas the five TCM-specific models achieved a mean overall score of **0.553**, with scores ranging from **0.4499 to 0.6977**; each of the seven general-domain models scored higher than every TCM-specific model in this evaluation. The observed variation in overall scores provides evidence of the discriminative capacity of TCM-RobustSDT for evaluating robustness in TCM clinical reasoning across LLMs.

The differences in overall scores between the two model groups may be associated with variation in base-model capability, training scale, training-data composition, and post-training objectives. TCM-RobustSDT assesses robustness to systematic variation in single-visit clinical information together with continuity of clinical reasoning across follow-up. These requirements extend beyond the recognition of TCM terminology and the retrieval of syndrome-related knowledge. Contemporary general-domain LLMs are typically developed through broad-coverage pretraining and extensive post-training for instruction following, reasoning, and alignment. By comparison, the TCM-specific models evaluated in this study were developed or adapted with greater emphasis on terminology alignment, domain-knowledge acquisition, and supervised learning from independent static cases.

Notably, **ShizhenGPT-32B-LLM** achieved an overall score of **0.6977**, only **0.0208** below the lowest-scoring general-domain model, providing evidence that a TCM-specific model can attain robustness performance approaching that of the general-domain models evaluated in this study.

<div align="center">
  <img src="images/overall_results.png" width="72%"/>
  <br/>
  <em>Figure 2. Overall TCM-RobustSDT scores of the evaluated LLMs.</em>
</div>

#### Metric-level performance and robustness under answer-option reordering

As shown in Fig. 3, all evaluated models obtained low scores for robust accuracy for syndrome differentiation under answer-option reordering (M6) and robust accuracy across diagnostic dimensions under answer-option reordering (M7). M6 scores ranged from **0.1936 to 0.2567**, and M7 scores ranged from **0.1793 to 0.2630**; no model scored above **0.27** on either metric. The low M6 and M7 scores observed across the two groups indicate that both general-domain and TCM-specific LLMs exhibited substantial sensitivity to answer-option order.

M6 and M7 assess whether the expert-designated answer is selected consistently when the same selected-response item is evaluated three times, with the answer options presented in a different order in each evaluation. Because the clinical information, option content, and expert-designated answer remain unchanged, lower scores arise from repeated incorrect selections, changes in the selected answer content across option orders, or both. Although temperature was fixed at 0 to minimize decoding variability, this setting does not eliminate order-dependent effects. Reordering changes the positions and labels of the answer options while preserving their semantic content. This issue is especially relevant to TCM-RobustSDT because the distractors were designed to remain clinically plausible and substantively distinct from the expert-designated answer, thereby limiting correct selection through superficial elimination. Correct selection therefore requires consistent use of the clinical information to identify the best-supported option. These findings indicate that answer-selection consistency should be considered alongside conventional accuracy in the post-training and evaluation of LLMs to reduce sensitivity to answer-option order.

<div align="center">
  <img src="images/metric_results.png" width="90%"/>
  <br/>
  <em>Figure 3. Metric-level performance of the evaluated LLMs on TCM-RobustSDT.</em>
</div>

## 🚀 Quick Start

### 1. Installation

Python 3.10 or later is required.

```bash
git clone https://github.com/DYJG-research/TCM-RobustSDT.git
cd TCM-RobustSDT
pip install -e .
```

### 2. Configure model endpoints

Use `config/local.yaml.example` as the template for a local configuration file named `config/local.yaml`, and specify the model deployment addresses, served model names, and authentication information for the local environment.

Reference configurations for the 12 evaluated LLMs, the Qwen3.5-27B judge model, and TCM-RM-Qwen3-8B are provided in the configuration files. API keys can be supplied through the environment variables specified by the corresponding `api_key_env` fields.

### 3. Run a small-scale evaluation

```bash
python -m tcm_robustness.runners.run_evaluation --models deepseek-v4-pro HuatuoGPT-o1-7B --indicators 1 2a 6 7 9 --limit 10 --run-id smoke-test
```

### 4. Run the complete evaluation

```bash
python -m tcm_robustness.runners.run_evaluation --models all --indicators all --run-id full-evaluation
```

A subset of models or metrics can be evaluated by specifying their configuration keys and metric identifiers:

```bash
python -m tcm_robustness.runners.run_evaluation --models qwen3.7-max BianCang-Qwen2.5-7B --indicators 4 5 7 8 9 10 11 12 --run-id selected-models
```

### 5. Aggregate results

```bash
python -c "from pathlib import Path; from tcm_robustness.metrics import write_summary; write_summary(Path('results/full-evaluation'))"
```

The aggregated results are written to `results/full-evaluation/summary.json`.

## 📚 Citation

If you use TCM-RobustSDT in your research, please cite the dataset and associated manuscript:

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

## 🙏 Acknowledgments

This study was supported by the Scientific and Technological Innovation Project of the China Academy of Chinese Medical Sciences (ZN2023A02).

We thank the following open-source projects for their support:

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
