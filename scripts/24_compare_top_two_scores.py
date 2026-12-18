"""Is CNN_VS really better than CNNscore, or is the gap noise?

`20_compare_docking_scores.py` ranks the four GNINA scores by AUC and CNN_VS
comes out on top, a little above CNNscore. The report uses CNNscore anyway.
A reader -- or a model reading the Skill -- will ask why the report ignores
the highest number in its own table, and "AUC가 가장 높아서" is not an answer
a reader can check, because it is not true.

So the gap is measured instead of asserted. The controls are 40 known actives
against 30 implausible structures: 1,200 pairs, which is not many. Resampling
the same molecules in pairs gives an interval for the difference, and that
interval decides whether the two scores can be told apart at all.

    python -I scripts/24_compare_top_two_scores.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
SCORES = REPO / "experiment" / "docking" / "docking_scores_partial.csv"
TARGET = REPO / "experiment" / "docking" / "score_choice_bootstrap.json"
DRAWS = 4000
SEED = 7


def auc(positive: np.ndarray, negative: np.ndarray) -> float:
    """Probability a random positive outranks a random negative."""
    ranks = pd.Series(np.concatenate([positive, negative])).rank().to_numpy()
    n_pos, n_neg = len(positive), len(negative)
    return float((ranks[:n_pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def main() -> None:
    frame = pd.read_csv(SCORES)
    rng = np.random.default_rng(SEED)

    arrays = {}
    summary: dict = {"controls": {}, "draws": DRAWS, "seed": SEED, "scores": {}}
    for column in ["CNNscore", "CNN_VS"]:
        positive = frame.loc[frame.role == "positive_known", column].to_numpy()
        negative = frame.loc[frame.role == "negative_implausible", column].to_numpy()
        arrays[column] = (positive, negative)
        point = auc(positive, negative)
        draws = [auc(rng.choice(positive, len(positive), True),
                     rng.choice(negative, len(negative), True)) for _ in range(DRAWS)]
        low, high = (float(v) for v in np.percentile(draws, [2.5, 97.5]))
        summary["scores"][column] = {"auc": point, "ci95": [low, high]}
        print(f"  {column:10} AUC {point:.4f}   95% [{low:.3f}, {high:.3f}]")

    positive_known, negative_1 = arrays["CNN_VS"]
    positive_score, negative_2 = arrays["CNNscore"]
    summary["controls"] = {"positive_known": len(positive_known),
                           "negative_implausible": len(negative_1)}

    # Resample the same molecules for both scores, so the pair is compared on
    # one draw rather than on two independent ones.
    differences = []
    for _ in range(DRAWS):
        pick_pos = rng.integers(0, len(positive_known), len(positive_known))
        pick_neg = rng.integers(0, len(negative_1), len(negative_1))
        differences.append(auc(positive_known[pick_pos], negative_1[pick_neg])
                           - auc(positive_score[pick_pos], negative_2[pick_neg]))
    differences = np.array(differences)
    low, high = (float(v) for v in np.percentile(differences, [2.5, 97.5]))
    gap = summary["scores"]["CNN_VS"]["auc"] - summary["scores"]["CNNscore"]["auc"]
    straddles_zero = bool(low < 0 < high)

    summary["difference_cnn_vs_minus_cnnscore"] = {
        "point": gap, "ci95": [low, high],
        "includes_zero": straddles_zero,
        "reading": ("두 점수를 대조군 70개로는 구분할 수 없습니다."
                    if straddles_zero else "차이가 0과 구분됩니다."),
    }
    summary["why_cnnscore"] = [
        "CNN_VS 는 CNNscore 에 CNNaffinity 를 곱한 값이라 CNNaffinity 의 크기 편향을 함께 들여옵니다.",
        "CNNscore 는 0~1 확률이라 대조군 중앙값을 기준선으로 쓸 수 있지만 CNN_VS 는 고정된 눈금이 없습니다.",
    ]

    print(f"\n  CNN_VS - CNNscore = {gap:+.4f}   95% [{low:+.4f}, {high:+.4f}]")
    print(f"  0 포함: {'예, 구분 불가' if straddles_zero else '아니오'}")
    TARGET.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  저장  {TARGET.relative_to(REPO)}")


if __name__ == "__main__":
    main()
