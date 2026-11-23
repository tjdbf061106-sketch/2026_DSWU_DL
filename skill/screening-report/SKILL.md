---
name: screening-report
description: Validate actual final-project screening artefacts and draft a concise Korean report only when all required evidence is present.
---

# Final-project screening report gate

Use this Skill when preparing the final report from this repository. This is a
reproducibility gate, not a generator of missing experimental results.

## Required actual artefacts

Before drafting conclusions, check that these exist and can be parsed:

1. `experiment/screening/counts.json`, `audit.csv`, `representatives.csv`, and `solubility.csv`.
2. Target decision evidence: `target_selection_audit/results/chembl_activity_count_audit.csv` and a documented final target/PDB choice.
3. Target activity-model training data, split definition, held-out metrics, and prediction table.
4. ADMET model name/version, endpoint directions, and candidate-level predictions.
5. GNINA receptor preparation record, co-crystal redocking result, docking command, successes/failures, and candidate table.

Stop and tell the user what is missing if any required item is absent. Do not use
the instructor ZIP's `experiment/` or `report/` files as this project's results.

## Integrity checks

- `counts.json.status` must be `success`.
- The number of unique `chembl_id` values in `representatives.csv` must equal
  `counts.json.representatives`.
- Each representative must occur exactly once in `audit.csv` with status
  `representative`; no duplicate ChEMBL IDs may be reported.
- State the fixed sampling namespace, sample size, Ro5 criterion, and
  representatives-per-scaffold value.
- Clearly label the ESOL-style MLP as a *teaching solubility baseline*; it is
  not target affinity, docking, or clinical efficacy.
- Keep GNINA affinity (lower is better) separate from CNN pose score. A docking
  result is a ranking aid, not evidence of clinical treatment effect.

## Report outline (maximum 20 pages, 11 pt body text)

1. Question, disease subtype, target, and limits.
2. Reproducible data provenance and target-selection evidence.
3. Library screening count audit and chemical-diversity visualization.
4. Models: input, output, validation split, metric, threshold, and role in
   narrowing candidates. Do not inflate RDKit descriptors into deep-learning models.
5. GNINA redocking and candidate docking, including failures.
6. Multi-objective final shortlist with uncertainty/limitations.
7. Optional REINVENT expansion, explicitly separated from observed ChEMBL hits.
8. Reproduction instructions and exact commands.

Only make claims supported by the committed result files. Mark unrun stages as
`미실행` and avoid fabricating counts, metrics, or rankings.
