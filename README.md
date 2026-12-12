<p align="center"><img src="assets/code-as-auditor-logo.png" width="112" alt="Code-as-Auditor logo"></p>

# Code-as-Auditor

**Executable Compliance Reasoning via Regulation-to-Code** · CIKM 2026

Jisoo Kim, Taeyoon Kwack, Jinwoo Jang, Woo Kyung Kim, and Honguk Woo

[ACM paper](https://doi.org/10.1145/3799682.3840569) · [arXiv preprint](https://arxiv.org/abs/2609.19199) · [Citation](#citation)

This research implementation converts a regulation into an executable compliance scaffold, then evaluates a case against that scaffold. It is a worked implementation, not a legal determination or a turnkey reproduction of all the paper's tables.

## Method

```mermaid
flowchart LR
    R["Local regulation tree"] --> G["Generate, verify, refine"]
    G --> C["Executable rule scaffold"]
    C --> Q["Ground checklist in case evidence"]
    E["Case description"] --> Q
    Q --> V["Execute rules and report predicted violations"]
```

1. **Regulation-to-code** ([paper Fig. 2: overview](https://arxiv.org/html/2609.19199v1/overview.png), [paper §3.1 / Fig. 3: rule template](https://arxiv.org/html/2609.19199v1#S3.SS1)). The generator proposes an article-level rule, and the verifier and regenerator check and revise it. The template separates **when the provision applies**, **what satisfies it**, and **what follows from that decision**. The pipeline renders these rules as executable Python with named checklist variables.
2. **Case-grounded checklist refinement** ([paper Fig. 4](https://arxiv.org/html/2609.19199v1/images/checklist_reformulation.png)). The refiner turns abstract checklist items into evidence questions about **who**, **what**, **where**, and **when**. The runner combines their true, false, or unknown judgments and executes the rule scaffold. For example, evidence that a disclosure occurred does not by itself establish that it occurred on time.

The figures containing worked regulatory examples are linked to the paper rather than copied into this repository.

## Evaluation highlights

**Fig. 5 · PIPA benchmark composition.** The paper evaluates 406 decisions from Korea's Personal Information Protection Commission. The charts show the distribution of respondent types and violation categories, not individual case records.

<p align="center"><img src="assets/paper/figure-05-dataset.png" width="370" alt="Aggregate breakdown of PIPA respondent types and violation categories"></p>

**Fig. 6 · Self-verification depth.** In the paper's loop-depth experiment, F1 generally improves before leveling off around ten iterations. By fourteen iterations it falls, especially on GDPR and PIPA.

<p align="center"><img src="assets/paper/figure-06-verification.png" width="690" alt="F1 versus maximum self-verification depth for EU AI Act, GDPR, and PIPA"></p>

**Fig. 8 · Component ablation.** The experiment compares the full framework with versions that remove checklist refinement, the code template, or self-verification. Removing the template particularly hurts PIPA F1 in this comparison.

<p align="center"><img src="assets/paper/figure-08-ablation.png" width="690" alt="F1 results for the full framework and component ablations across three regulations"></p>

The plots are from the [paper's arXiv version](https://arxiv.org/html/2609.19199v1), not measurements from the demo below.

## Install

From the repository root, using Python 3.12 (tested):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Try it offline

The fixture uses an invented notice rule and prefilled judgments, not an actual legal rule or a model call.

```bash
python -m src.case_grounded_checklist_refinement \
  --code examples/offline_scaffold.py \
  --case-file examples/offline_case.txt \
  --answers examples/offline_answers.json \
  --report artifacts/offline-report.json
```

Expected final line: `violations: TOY_NOTICE_RULE`. The report contains item-level judgments. The scaffold writes its summary beside itself. To run the included tests: `python -m unittest discover -s tests -v`.

## Run with a model

Set `OPENAI_API_KEY` in your environment; do not put credentials in tracked files. The bundled configs use `gpt-5` for stage 1 and `gpt-5-mini` for stage 2. These are example defaults, not the full paper experiment settings. To use another OpenAI-compatible endpoint, copy the relevant stage config to a `*.local.yaml` file, set per-role `model`, `base_url` and, if needed, `api_key_env` (the environment variable name), and pass the file with `--config`.

```bash
mkdir -p artifacts

# Stage 1: generate a scaffold from the bundled synthetic regulation.
python -m src.regulation_to_code --output artifacts/synthetic_notice.py

# Review the generated Python before executing it. Then run Stage 2:
python -m src.case_grounded_checklist_refinement \
  --code artifacts/synthetic_notice.py \
  --case-file examples/offline_case.txt \
  --report artifacts/synthetic_notice-report.json
```

The case is synthetic, and no particular legal outcome is asserted for this online run. Use `--case-text` for inline text instead of `--case-file`, and `--help` for all flags. `scripts/demo.ipynb` walks through the same two stages. For an offline stage 2 run, `--answers` must cover every checklist variable; any missing judgment requires the configured model.

**Execution and privacy:** Stage 2 executes the Python file passed to `--code` with the runner's permissions. It is not a sandbox. Only execute reviewed, trusted scaffolds, ideally in an isolated, least-privilege environment. Online runs transmit inputs to your configured provider. Do not use confidential case text without authorization.

## Repository layout and data

- `src/regulation_to_code/`: stage 1, including prompts and Python renderer.
- `src/case_grounded_checklist_refinement/`: stage 2, including prompts, aggregation and report generation.
- `regulation/`: invented JSON tree and format example. For the EU AI Act, GDPR or Korean PIPA, [get the official text and prepare a local JSON tree and description](regulation/README.md). Processed real regulation text is not distributed.
- `examples/`, `scripts/`, `tests/`: synthetic offline example, demonstration notebook and smoke tests.
- `pipa_evaluation_dataset/`: data provenance and release status. The PIPA case corpus is not included in a clean distribution without a separate release review.
- For research benchmarks, consult the [paper](https://arxiv.org/abs/2609.19199) and [PrivaCI-Bench](https://github.com/HKUST-KnowComp/PrivaCI-Bench), including its terms. This snapshot does not include end-to-end scripts for all of the reported experiments.

## Citation

```bibtex
@inproceedings{kim2026codeasauditor,
  author    = {Kim, Jisoo and Kwack, Taeyoon and Jang, Jinwoo and Kim, Woo Kyung and Woo, Honguk},
  title     = {Code-as-Auditor: Executable Compliance Reasoning via Regulation-to-Code},
  booktitle = {Proceedings of the 35th ACM International Conference on Information and Knowledge Management},
  year      = {2026},
  publisher = {Association for Computing Machinery},
  doi       = {10.1145/3799682.3840569},
  url       = {https://doi.org/10.1145/3799682.3840569}
}
```
