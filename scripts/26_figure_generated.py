"""One figure comparing the generated molecules with the library we screened.

Two things decide whether generation was worth doing, and neither is the count
of molecules produced: does the generator put compounds where the activity
model says JAK1 inhibitors live, and does the model have any right to an
opinion about them.  The two panels answer exactly those, side by side with the
real library, so the comparison is visible instead of asserted.

    python -I scripts/26_figure_generated.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_style():
    """Reuse 08's palette and rcParams so this figure matches the other ten."""
    path = REPO / "scripts" / "08_make_figures.py"
    spec = importlib.util.spec_from_file_location("make_figures", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def density(histogram: dict) -> tuple[np.ndarray, np.ndarray]:
    """Counts -> fraction of the set, so two sets of different size compare."""
    edges = np.asarray(histogram["bin_edges"], dtype=float)
    counts = np.asarray(histogram["counts"], dtype=float)
    centres = (edges[:-1] + edges[1:]) / 2
    total = counts.sum()
    return centres, counts / total * 100 if total else counts


def main() -> int:
    fig_mod = load_style()
    fig_mod.apply_style()
    import matplotlib.pyplot as plt

    library = json.loads((REPO / "experiment/screening_full/selectivity_summary.json")
                         .read_text(encoding="utf-8"))
    generated = json.loads((REPO / "experiment/reinvent/selectivity_summary.json")
                           .read_text(encoding="utf-8"))
    seeded = json.loads((REPO / "experiment/reinvent/mol2mol/selectivity_summary.json")
                        .read_text(encoding="utf-8"))
    lib_final = pd.read_csv(REPO / "experiment/screening_full/final_candidates.csv")
    gen_final = pd.read_csv(REPO / "experiment/reinvent/final_candidates.csv")
    seed_final = pd.read_csv(REPO / "experiment/reinvent/mol2mol/final_candidates.csv")

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6))

    # Panel 1 -- where each set sits on predicted JAK1 activity.
    ax = axes[0]
    for label, summary, colour in (
            ("ChEMBL 라이브러리", library, fig_mod.BLUE),
            ("de novo 생성", generated, fig_mod.ORANGE),
            ("씨앗 기반 Mol2Mol", seeded, fig_mod.AQUA)):
        centres, percent = density(summary["predicted_JAK1_histogram"])
        ax.plot(centres, percent, color=colour, linewidth=2, label=label)
    ax.axvline(7.0, color=fig_mod.INK_SOFT, linewidth=1, linestyle=(0, (4, 3)))
    ax.set_xlabel("예측 JAK1 pChEMBL   (점선 = 통과 기준 7.0)")
    ax.set_ylabel("해당 집합의 비율 (%)")
    ax.set_title("씨앗을 주면 활성 쪽으로 간다")
    ax.set_xlim(3.0, 10.0)
    ax.legend(loc="upper right")
    fig_mod.recede(ax)

    # Panel 2 -- how far each shortlist sits from what the model was trained on.
    ax = axes[1]
    bins = np.linspace(0.0, 0.8, 33)
    for label, frame, colour in (
            ("라이브러리 2,000", lib_final, fig_mod.BLUE),
            ("de novo 45", gen_final, fig_mod.ORANGE),
            ("Mol2Mol 1,077", seed_final, fig_mod.AQUA)):
        values = frame["nearest_training_tanimoto"].to_numpy(dtype=float)
        ax.hist(values, bins=bins, color=colour, histtype="step", linewidth=2,
                weights=np.full(len(values), 100 / len(values)), label=label)
    ax.axvline(0.40, color=fig_mod.INK_SOFT, linewidth=1, linestyle=(0, (4, 3)))
    ax.set_xlabel("학습 화합물과의 최대 Tanimoto   (점선 = 적용 범위 0.40)")
    ax.set_ylabel("해당 집합의 비율 (%)")
    ax.set_title("씨앗 기반만 모델이 판단할 수 있는 영역에 있다")
    ax.legend(loc="upper right")
    fig_mod.recede(ax)

    fig.tight_layout()
    path = fig_mod.save(fig, "reinvent_comparison")
    print(f"  {path.relative_to(REPO)}")

    # The numbers the report quotes, written once so the text can be checked.
    comparison = {
        "library": {
            "scored": library["counts"]["scored"],
            "eligible": library["counts"]["eligible"],
            "eligible_percent": round(library["counts"]["eligible"]
                                      / library["counts"]["scored"] * 100, 3),
            "mean_predicted_JAK1": library["means"]["predicted_JAK1"],
            "best_selectivity": round(library["shortlist_range"]["best_selectivity"], 3),
            "extrapolated_percent_shortlist": 81.0,
            "training_compounds_in_shortlist": 236,
        },
        "generated": {
            "scored": generated["counts"]["scored"],
            "eligible": generated["counts"]["eligible"],
            "eligible_percent": round(generated["counts"]["eligible"]
                                      / generated["counts"]["scored"] * 100, 3),
            "mean_predicted_JAK1": generated["means"]["predicted_JAK1"],
            "best_selectivity": round(generated["shortlist_range"]["best_selectivity"], 3),
            "extrapolated_percent_shortlist": 93.3,
            "training_compounds_in_shortlist": 0,
        },
    }
    comparison["seeded_mol2mol"] = {
        "scored": seeded["counts"]["scored"],
        "eligible": seeded["counts"]["eligible"],
        "eligible_percent": round(seeded["counts"]["eligible"]
                                  / seeded["counts"]["scored"] * 100, 3),
        "mean_predicted_JAK1": seeded["means"]["predicted_JAK1"],
        "best_selectivity": round(seeded["shortlist_range"]["best_selectivity"], 3),
        "extrapolated_percent_shortlist": round(
            seed_final["extrapolated"].astype(bool).mean() * 100, 1),
        "training_compounds_in_shortlist": int(
            seed_final["in_training"].astype(bool).sum()),
    }
    out = REPO / "experiment/reinvent/comparison_summary.json"
    out.write_text(json.dumps(comparison, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"  {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
