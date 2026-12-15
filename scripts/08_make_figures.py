"""Draw the report's figures from the committed result files.

Every figure here reads a file under experiment/ and plots what is in it.
Nothing is typed in from memory, so a figure cannot drift away from the run it
claims to describe: change the run, rerun this, and the figure follows.

    python -I scripts/08_make_figures.py --list
    python -I scripts/08_make_figures.py activity_parity model_cost
    python -I scripts/08_make_figures.py all
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

REPO = Path(__file__).resolve().parent.parent
FIGURE_DIR = REPO / "experiment" / "figures"

# Validated categorical slots, light surface. Assigned in fixed order and never
# cycled; the fourth slot would put yellow next to orange, which fails the
# all-pairs colour-vision floor, so three is the cap for scatter-like forms.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK_SOFT = "#191919", "#666666"
GRID = "#e6e6e6"
SURFACE = "#ffffff"


def korean_font() -> str:
    """Pick an installed font that can draw Hangul, or the labels come out as boxes."""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for candidate in ("Malgun Gothic", "NanumGothic", "Nanum Gothic", "AppleGothic", "Gulim"):
        if candidate in installed:
            return candidate
    raise SystemExit("no Hangul-capable font found; install Malgun Gothic or NanumGothic")


def apply_style() -> None:
    plt.rcParams.update({
        "font.family": korean_font(),
        "axes.unicode_minus": False,      # the Hangul fonts lack U+2212
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "text.color": INK,
        "xtick.color": INK_SOFT,
        "ytick.color": INK_SOFT,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "axes.labelsize": 10,
        "axes.titlesize": 11,
        "legend.fontsize": 9,
        "legend.frameon": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.axisbelow": True,
        "figure.dpi": 150,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
    })


def recede(ax) -> None:
    """Grid and frame stay in the background; the data is the figure."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(length=0)


def save(fig, name: str) -> Path:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURE_DIR / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def read_json(relative: str) -> dict:
    return json.loads((REPO / relative).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# Figure: measured against predicted, one panel per target
# --------------------------------------------------------------------------

def figure_activity_parity() -> Path:
    panels = []
    for label, colour in (("JAK1", BLUE), ("JAK2", ORANGE)):
        path = REPO / "experiment" / "activity_model" / f"{label}_test_predictions.csv"
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        column = "pred_fp_mlp"
        if column not in (rows[0] if rows else {}):
            continue
        measured = [float(r["measured_pchembl"]) for r in rows]
        predicted = [float(r[column]) for r in rows]
        summary = read_json(f"experiment/activity_model/{label}_model_summary.json")
        panels.append((label, colour, measured, predicted,
                       summary["results"]["morgan_fp_mlp"]["test"]))

    if not panels:
        raise SystemExit("no prediction files found; train the activity models first")

    fig, axes = plt.subplots(1, len(panels), figsize=(4.4 * len(panels), 4.3))
    axes = [axes] if len(panels) == 1 else list(axes)

    everything = [v for _, _, m, p, _ in panels for v in (m + p)]
    low, high = min(everything) - 0.3, max(everything) + 0.3

    for ax, (label, colour, measured, predicted, stats) in zip(axes, panels):
        # The diagonal is the claim being tested: a perfect model sits on it.
        ax.plot([low, high], [low, high], color=INK_SOFT, linewidth=1,
                linestyle=(0, (4, 3)), zorder=1)
        ax.scatter(measured, predicted, s=9, color=colour, alpha=0.35,
                   linewidths=0, zorder=2)
        ax.set_xlim(low, high); ax.set_ylim(low, high)
        ax.set_aspect("equal")
        ax.set_xlabel("실측 pChEMBL")
        ax.set_ylabel("예측 pChEMBL")
        ax.set_title(f"{label}  (n={stats['n']:,})", pad=10)
        ax.text(0.04, 0.96,
                f"RMSE {stats['rmse']:.3f}\nR² {stats['r2']:.3f}\nPearson {stats['pearson']:.3f}",
                transform=ax.transAxes, va="top", ha="left",
                fontsize=9, color=INK, linespacing=1.5)
        ax.text(0.96, 0.06, "y = x", transform=ax.transAxes,
                ha="right", va="bottom", fontsize=8, color=INK_SOFT)
        recede(ax)

    fig.suptitle("활성 예측 모델 (Morgan 지문 + MLP) — 골격 분할 테스트셋",
                 fontsize=12, y=1.0)
    return save(fig, "activity_parity")


# --------------------------------------------------------------------------
# Figure: what the graph network costs and what it buys
# --------------------------------------------------------------------------

def figure_model_cost() -> Path:
    """Both measures on one plane, because the point is the trade between them.

    Bars were the wrong form here: a 0.4% difference in RMSE is invisible on a
    zero baseline, and shortening the axis to reveal it is the oldest way to
    lie with a bar chart. A scatter may legitimately start its y-axis where the
    data is, so the small difference stays visible and stays honest.
    """
    summary = read_json("experiment/activity_model/JAK1_model_summary.json")
    results, timings = summary["results"], summary["timings"]
    if "message_passing_gnn" not in results:
        raise SystemExit("JAK1 summary has no GNN result to compare against")

    points = [
        ("Morgan 지문 + MLP", timings["morgan_fp_mlp_seconds"],
         results["morgan_fp_mlp"]["test"]["rmse"], BLUE, (14, 10)),
        ("메시지 전달 GNN", timings["message_passing_gnn_seconds"],
         results["message_passing_gnn"]["test"]["rmse"], AQUA, (-14, -22)),
    ]

    fig, ax = plt.subplots(figsize=(6.6, 4.2))

    seconds = [p[1] for p in points]
    rmse = [p[2] for p in points]

    # The connecting line is the trade itself: how far right for how far down.
    ax.plot(seconds, rmse, color=INK_SOFT, linewidth=1,
            linestyle=(0, (4, 3)), zorder=1)

    for name, x, y, colour, offset in points:
        ax.scatter([x], [y], s=150, color=colour, linewidths=0, zorder=3)
        ax.annotate(f"{name}\n{x:,.0f}초 · RMSE {y:.4f}",
                    xy=(x, y), xytext=offset, textcoords="offset points",
                    fontsize=9, color=INK, linespacing=1.45,
                    ha="left" if offset[0] > 0 else "right",
                    va="bottom" if offset[1] > 0 else "top", zorder=4)

    span = max(rmse) - min(rmse)
    ax.set_ylim(min(rmse) - span * 2.2, max(rmse) + span * 2.2)
    ax.set_xlim(-30, max(seconds) * 1.35)
    ax.set_xlabel("학습 시간 (초)")
    ax.set_ylabel("테스트 RMSE (낮을수록 좋음)")

    ratio = seconds[1] / seconds[0]
    gain = rmse[0] - rmse[1]
    ax.set_title(f"GNN은 {ratio:.1f}배 더 걸려 RMSE를 {gain:.4f} 낮춘다\n"
                 f"JAK1 · 결정적 모드 · 골격 분할 테스트셋 n={results['morgan_fp_mlp']['test']['n']:,}",
                 pad=14, linespacing=1.5)
    ax.text(0.99, 0.02, "세로축은 0에서 시작하지 않음",
            transform=ax.transAxes, ha="right", va="bottom",
            fontsize=8, color=INK_SOFT)
    recede(ax)
    return save(fig, "model_cost")


# --------------------------------------------------------------------------
# Figure: how many compounds survive each stage
# --------------------------------------------------------------------------

def figure_funnel() -> Path:
    """Stage-by-stage survival, on a log axis, as points rather than bars.

    The counts span four orders of magnitude, so bars from a zero baseline
    would leave every stage after the first invisible, and bars on a log axis
    are worse still: their length stops being proportional to the value, which
    is the one thing a bar promises. Points joined by a line carry position
    only, and position reads correctly on a log scale.
    """
    summary = read_json("experiment/screening_full/full_library_summary.json")
    counts = summary["counts"]

    stages = [
        ("ChEMBL 전체", counts["source_rows_seen"]),
        ("Ro5 통과", counts["ro5_pass"]),
        ("고유 Murcko 골격", counts["unique_scaffolds"]),
        (f"골격당 대표 {summary['settings']['representatives_per_scaffold']}개",
         counts["representatives"]),
    ]

    # Downstream stages appear once their result files exist; until then the
    # figure simply shows fewer stages rather than inventing them.
    solubility = REPO / "experiment" / "screening_full" / "solubility_pass.json"
    if solubility.exists():
        stages.append(("용해도 통과", json.loads(
            solubility.read_text(encoding="utf-8"))["passed"]))
    selectivity = REPO / "experiment" / "screening_full" / "selectivity_summary.json"
    if selectivity.exists():
        info = json.loads(selectivity.read_text(encoding="utf-8"))
        stages.append((f"선택성 상위 {info['shortlist']}개", info["shortlist"]))

    names = [name for name, _ in stages]
    values = [value for _, value in stages]
    positions = list(range(len(stages)))
    start = values[0]

    fig, ax = plt.subplots(figsize=(7.6, 0.72 * len(stages) + 2.2))
    ax.plot(values, positions, color=BLUE, linewidth=1.6, zorder=2)
    ax.scatter(values, positions, s=130, color=BLUE, linewidths=0, zorder=3)

    for position, (name, value) in zip(positions, stages):
        share = value / start * 100
        label = f"{value:,}" + ("" if position == 0 else f"   ({share:.2f}%)")
        ax.annotate(label, xy=(value, position), xytext=(14, 0),
                    textcoords="offset points", va="center", ha="left",
                    fontsize=9.5, color=INK)

    ax.set_yticks(positions)
    ax.set_yticklabels(names, fontsize=10)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlim(min(values) * 0.35, start * 9)
    ax.set_xlabel("화합물 수 (로그 눈금)")
    ax.grid(axis="y", visible=False)
    recede(ax)

    kept = values[-1] / start * 100
    ax.set_title(f"스크리닝 단계별 생존 수 — {start:,}개에서 시작해 {kept:.3f}%가 남는다",
                 pad=14)
    return save(fig, "screening_funnel")


# --------------------------------------------------------------------------
# Figure: where the library sits against the Lipinski limits
# --------------------------------------------------------------------------

def figure_properties() -> Path:
    """Four descriptors against the four Ro5 limits, as the filter sees them."""
    path = REPO / "data" / "screening_full" / "representatives.csv"
    if not path.exists():
        raise SystemExit(f"{path} not found; run the full screen first")

    columns = ["mw", "logp", "hbd", "hba"]
    values: dict[str, list[float]] = {c: [] for c in columns}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for column in columns:
                values[column].append(float(row[column]))

    panels = [
        ("mw", "분자량 (Da)", 500, 60),
        ("logp", "logP", 5, 60),
        ("hbd", "수소결합 주개", 5, None),
        ("hba", "수소결합 받개", 10, None),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(9.0, 6.2))
    n = len(values["mw"])

    for ax, (column, title, limit, bins) in zip(axes.flat, panels):
        data = values[column]
        if bins is None:
            top = int(max(data))
            edges = range(0, min(top, 30) + 2)
            ax.hist(data, bins=list(edges), color=BLUE, linewidth=0, rwidth=0.86)
        else:
            ax.hist(data, bins=bins, color=BLUE, linewidth=0)
        # The limit is the filter's own rule, drawn where it actually falls.
        ax.axvline(limit, color=ORANGE, linewidth=1.6, zorder=3)
        over = sum(1 for v in data if v > limit) / len(data) * 100
        ax.annotate(f"Ro5 한계 {limit}\n초과 {over:.1f}%",
                    xy=(limit, ax.get_ylim()[1] * 0.92), xytext=(8, 0),
                    textcoords="offset points", fontsize=8.5,
                    color=INK, va="top", ha="left", linespacing=1.45)
        ax.set_title(title, pad=8)
        ax.set_yticks([])
        ax.grid(axis="y", visible=False)
        recede(ax)

    fig.suptitle(f"대표 화합물 {n:,}개의 Lipinski 물성 분포 — 위반 1개까지 허용",
                 fontsize=12, y=0.99)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    return save(fig, "property_distributions")


FIGURES = {
    "activity_parity": figure_activity_parity,
    "model_cost": figure_model_cost,
    "screening_funnel": figure_funnel,
    "property_distributions": figure_properties,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", default=["all"],
                        help="figure names, or 'all'")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()

    if args.list:
        for name in FIGURES:
            print(f"  {name}")
        return

    apply_style()
    chosen = list(FIGURES) if args.names == ["all"] or "all" in args.names else args.names
    for name in chosen:
        if name not in FIGURES:
            raise SystemExit(f"unknown figure: {name}; --list shows them")
        path = FIGURES[name]()
        size_kb = path.stat().st_size / 1024
        print(f"  {name:22} {path.relative_to(REPO)}  ({size_kb:,.0f} KB)")


if __name__ == "__main__":
    main()
