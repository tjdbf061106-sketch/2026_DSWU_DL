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
import matplotlib.ticker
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
    """Stage-by-stage survival, counted in compounds at every stage.

    Every step here is a number of compounds, so the line can only go one way.
    The scaffold count is a property of the set rather than a stage of it --
    putting it in the sequence made the line turn back on itself, because
    781,760 scaffolds and 1,050,446 compounds are not the same kind of number
    -- so it is annotated where it belongs instead.
    """
    summary = read_json("experiment/screening_full/full_library_summary.json")
    counts = summary["counts"]
    per_scaffold = summary["settings"]["representatives_per_scaffold"]

    stages = [
        ("ChEMBL 전체", counts["source_rows_seen"], None),
        ("Ro5 통과", counts["ro5_pass"],
         f"위반 {summary['settings']['max_ro5_violations']}개까지 허용"),
        (f"골격당 대표 {per_scaffold}개", counts["representatives"],
         f"고유 Murcko 골격 {counts['unique_scaffolds']:,}개"),
    ]

    # Later stages join the figure once their result files exist. Nothing is
    # drawn for a stage that has not run.
    selectivity = REPO / "experiment" / "screening_full" / "selectivity_summary.json"
    if selectivity.exists():
        info = json.loads(selectivity.read_text(encoding="utf-8"))
        floor = info["rules"]["primary_floor"]
        stages.append((f"JAK1 예측 ≥ {floor}", info["counts"]["eligible"], None))
        stages.append((f"선택성 상위", info["counts"]["shortlist"],
                       "JAK1 예측 - JAK2 예측 순"))

    docking = REPO / "experiment" / "docking" / "ligands_logS_pass_docking_result.json"
    if docking.exists():
        info = json.loads(docking.read_text(encoding="utf-8"))
        stages.append(("GNINA 도킹 성공", info["counts"]["molecules_scored"], None))

    names = [name for name, _, _ in stages]
    values = [value for _, value, _ in stages]
    positions = list(range(len(stages)))
    start_count = values[0]

    fig, ax = plt.subplots(figsize=(8.2, 0.78 * len(stages) + 2.2))
    ax.plot(values, positions, color=BLUE, linewidth=1.6, zorder=2)
    ax.scatter(values, positions, s=140, color=BLUE, linewidths=0, zorder=3)

    # A log axis earns its place only when the stages really span decades;
    # below that it just squeezes every point into one corner.
    use_log = max(values) / max(min(values), 1) >= 100
    if use_log:
        ax.set_xscale("log")
        ax.set_xlim(min(values) * 0.25, start_count * 4.5)
    else:
        ax.set_xlim(0, start_count * 1.42)
        # Plain counts with separators: matplotlib's default pulls a shared
        # "1e6" out to the corner, which makes every tick a mental multiplication.
        ax.xaxis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))

    for position, (name, value, note) in zip(stages and positions, stages):
        share = value / start_count * 100
        label = f"{value:,}" if position == 0 else f"{value:,}  ({share:.1f}%)"
        ax.annotate(label, xy=(value, position), xytext=(14, 4),
                    textcoords="offset points", va="bottom", ha="left",
                    fontsize=9.5, color=INK)
        if note:
            ax.annotate(note, xy=(value, position), xytext=(14, -7),
                        textcoords="offset points", va="top", ha="left",
                        fontsize=8.5, color=INK_SOFT)

    ax.set_yticks(positions)
    ax.set_yticklabels(names, fontsize=10)
    ax.invert_yaxis()
    ax.set_ylim(len(stages) - 0.35, -0.65)
    ax.set_xlabel("화합물 수" + (" (로그 눈금)" if use_log else ""))
    ax.grid(axis="y", visible=False)
    recede(ax)

    kept = values[-1] / start_count * 100
    ax.set_title(f"스크리닝 단계별 생존 — {start_count:,}개 중 {values[-1]:,}개 ({kept:.2f}%)",
                 pad=14)
    return save(fig, "screening_funnel")


# --------------------------------------------------------------------------
# Figure: where the library sits against the Lipinski limits
# --------------------------------------------------------------------------

def figure_properties() -> Path:
    """Four descriptors against the four Ro5 limits, as the filter sees them.

    The bars come from `experiment/screening_full/property_histograms.json`,
    not from the 1,050,446-row library CSV: that file is raw screening input,
    too big for the repository, and a figure only ever needed the bar heights.
    `scripts/23_summarize_property_histograms.py` writes them.
    """
    import numpy as np

    summary = read_json("experiment/screening_full/property_histograms.json")
    panels = [
        ("mw", "분자량 (Da)"),
        ("logp", "logP"),
        ("hbd", "수소결합 주개"),
        ("hba", "수소결합 받개"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.4))
    n = summary["molecules"]

    for ax, (column, title) in zip(axes.flat, panels):
        panel = summary["panels"][column]
        edges = np.asarray(panel["edges"], dtype=float)
        counts = np.asarray(panel["counts"], dtype=float)
        limit = panel["limit"]
        over = panel["over_limit_percent"]

        if panel["discrete"]:
            # Counts are integers: bin edges on the half-integers put each bar
            # over the value it counts instead of between two of them.
            centers = (edges[:-1] + edges[1:]) / 2
            ax.bar(centers, counts, width=0.82, color=BLUE, linewidth=0)
            ax.set_xlim(edges[0], edges[-1])
        else:
            # The long tail is real but it is a handful of molecules; drawn in
            # full it leaves the bulk of the library squeezed against the axis.
            ax.stairs(counts, edges, fill=True, color=BLUE, linewidth=0)
            ax.set_xlim(edges[0], edges[-1])
            outside = panel["outside_view_percent"]
            if outside >= 0.05:
                ax.annotate(f"축 밖 {outside:.1f}%", xy=(0.99, 0.99),
                            xycoords="axes fraction", ha="right", va="top",
                            fontsize=8, color=INK_SOFT)

        ax.axvline(limit, color=ORANGE, linewidth=1.6, zorder=3)
        ax.annotate(f"Ro5 한계 {limit}\n초과 {over:.1f}%",
                    xy=(limit, ax.get_ylim()[1] * 0.88), xytext=(8, 0),
                    textcoords="offset points", fontsize=8.5,
                    color=INK, va="top", ha="left", linespacing=1.45)
        ax.set_title(title, pad=8)
        ax.set_yticks([])
        ax.grid(axis="y", visible=False)
        recede(ax)

    fig.suptitle(f"대표 화합물 {n:,}개의 Lipinski 물성 분포 — 위반 1개까지 허용",
                 fontsize=12, y=0.99)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return save(fig, "property_distributions")


# --------------------------------------------------------------------------
# Figure: does the model tell the library apart from the actives it learned on?
# --------------------------------------------------------------------------

def figure_applicability() -> Path:
    """Predictions on the screened library against predictions on known actives.

    The activity model learned only from compounds someone had already measured
    against JAK1, so it never saw a true inactive. That makes its behaviour on
    an arbitrary library the thing to check before trusting any shortlist: a
    model that had learned nothing transferable would return roughly the
    training mean for everything. Both histograms are model output on held-out
    compounds, so they are the same quantity and can share an axis.
    """
    import numpy as np

    summary = read_json("experiment/screening_full/selectivity_summary.json")
    key = next(k for k in summary if k.endswith("_histogram") and k.startswith("predicted_"))
    target = key[len("predicted_"):-len("_histogram")]
    library = summary[key]
    edges = np.asarray(library["bin_edges"])
    counts = np.asarray(library["counts"], dtype=float)
    centres = (edges[:-1] + edges[1:]) / 2

    path = REPO / "experiment" / "activity_model" / f"{target}_test_predictions.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        actives = [float(r["pred_fp_mlp"]) for r in csv.DictReader(handle)]
    active_counts, _ = np.histogram(actives, bins=edges)

    # Shares, not counts: 1,050,446 against 1,199 on one count axis would hide
    # the smaller set entirely, and the question is about shape, not size.
    # Rebinned coarser: 1,199 actives in 0.1-wide bins is mostly sampling noise,
    # and a jagged line invites reading structure that is not there.
    step = 4
    usable = (len(counts) // step) * step
    edges = edges[:usable + 1:step]
    counts = counts[:usable].reshape(-1, step).sum(axis=1)
    active_counts, _ = np.histogram(actives, bins=edges)
    centres = (edges[:-1] + edges[1:]) / 2

    library_share = counts / counts.sum() * 100
    active_share = active_counts / active_counts.sum() * 100

    fig, ax = plt.subplots(figsize=(8.2, 4.5))
    width = edges[1] - edges[0]
    ax.bar(centres, library_share, width=width * 0.96, color=BLUE, linewidth=0)
    ax.plot(centres, active_share, color=ORANGE, linewidth=2.2)

    # Two series, far apart on the axis: naming them where they sit beats a
    # legend box that has to be squeezed in somewhere.
    library_peak = int(np.argmax(library_share))
    active_peak = int(np.argmax(active_share))
    ax.annotate(f"스크리닝 라이브러리\n{int(counts.sum()):,}개",
                xy=(centres[library_peak], library_share[library_peak]),
                xytext=(-8, 14), textcoords="offset points",
                ha="right", va="bottom", fontsize=9, color=INK, linespacing=1.4)
    ax.annotate(f"측정값이 있는 {target} 화합물\n{len(actives):,}개 (테스트셋)",
                xy=(centres[active_peak], active_share[active_peak]),
                xytext=(12, 8), textcoords="offset points",
                ha="left", va="bottom", fontsize=9, color=INK, linespacing=1.4)

    floor = summary["rules"]["primary_floor"]
    ax.axvline(floor, color=INK_SOFT, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
    ax.set_ylim(0, max(library_share.max(), active_share.max()) * 1.38)
    ax.annotate(f"선별 기준 {floor}", xy=(floor, 0), xytext=(7, 30),
                textcoords="offset points", fontsize=9, color=INK,
                va="bottom", ha="left")

    library_mean = summary["means"][f"predicted_{target}"]
    ax.set_xlim(3.5, 11)
    ax.set_xlabel(f"예측 {target} pChEMBL")
    ax.set_ylabel("비율 (%)")
    ax.set_title(f"모델은 라이브러리와 기지 활성 화합물을 구분한다 \u2014 "
                 f"라이브러리 평균 {library_mean:.2f}", pad=12)
    recede(ax)
    return save(fig, "model_applicability")


# --------------------------------------------------------------------------
# Figure: the selectivity score across the library
# --------------------------------------------------------------------------

def figure_selectivity() -> Path:
    """The selectivity score, and why selectivity alone does not pick candidates.

    A compound scores well on JAK1 minus JAK2 just as easily by being weak on
    both as by being strong on one, so the score has to be read together with
    the potency floor. Colouring the right tail of the full distribution as if
    it were the shortlist overstates it by three thousand compounds; the two
    distributions are drawn separately instead.
    """
    import numpy as np

    summary = read_json("experiment/screening_full/selectivity_summary.json")
    histogram = summary["selectivity_histogram"]
    edges = np.asarray(histogram["bin_edges"])
    counts = np.asarray(histogram["counts"], dtype=float)
    eligible = np.asarray(histogram["counts_eligible"], dtype=float)
    centres = (edges[:-1] + edges[1:]) / 2

    cutoff = summary["shortlist_range"]["worst_in_shortlist"]
    best = summary["shortlist_range"]["best_selectivity"]
    mean = summary["means"]["selectivity"]
    floor = summary["rules"]["primary_floor"]
    target = summary["rules"]["selectivity"].split()[1]
    shortlist = summary["counts"]["shortlist"]

    above_cut_all = int(counts[centres >= cutoff].sum())

    fig, ax = plt.subplots(figsize=(8.4, 4.6))
    width = edges[1] - edges[0]
    ax.bar(centres, counts, width=width, color=BLUE, linewidth=0, zorder=2)
    ax.bar(centres, eligible, width=width, color=ORANGE, linewidth=0, zorder=3)

    ax.axvline(cutoff, color=INK, linewidth=1.3, linestyle=(0, (4, 3)), zorder=5)

    ax.set_yscale("log")
    ax.set_xlim(-2.6, max(best, 4) + 0.25)
    ax.set_ylim(0.7, counts.max() * 9)

    ax.annotate(f"채점된 전체 {summary['counts']['scored']:,}개",
                xy=(centres[int(np.argmax(counts))], counts.max()),
                xytext=(-10, 16), textcoords="offset points",
                ha="right", va="bottom", fontsize=9, color=INK)
    ax.annotate(f"{target} 예측 ≥ {floor} 인 {int(eligible.sum()):,}개",
                xy=(centres[int(np.argmax(eligible))], eligible.max()),
                xytext=(10, 14), textcoords="offset points",
                ha="left", va="bottom", fontsize=9, color=INK)
    # Placed left of the line: to its right there is not enough axis left for
    # two lines of text before the edge.
    ax.annotate(f"최종 후보 하한 {cutoff:.2f}\n"
                f"오른쪽 {above_cut_all:,}개 중 후보 {shortlist:,}개",
                xy=(cutoff, 1.1), xytext=(-10, 18), textcoords="offset points",
                ha="right", va="bottom", fontsize=8.5, color=INK, linespacing=1.5)

    anti = summary["rules"]["selectivity"].split()[-2]
    ax.set_xlabel(f"선택성 점수 (예측 {target} pChEMBL - 예측 {anti} pChEMBL)")
    ax.set_ylabel("화합물 수 (로그 눈금)")
    ax.set_title(f"선택성 분포 \u2014 평균 {mean:+.2f}, 최고 {best:.2f}; "
                 f"선택성만으로는 후보를 고를 수 없다", pad=12)
    recede(ax)
    return save(fig, "selectivity_distribution")


# --------------------------------------------------------------------------
# Figure: which ADMET concerns belong to the compounds, not to the drug class
# --------------------------------------------------------------------------

def figure_admet() -> Path:
    """Flag rates for the candidates beside the approved drugs for this target.

    A flag rate on its own says nothing: judged against an absolute 0.5, nine
    of nine approved JAK inhibitors failed on liver injury, which measures the
    chemical class rather than the compound. Read against the same approved
    drugs, an endpoint only counts as a liability where the candidates are
    flagged more often than the drugs already on the market are.
    """
    candidates = read_json("experiment/screening_full/admet_summary.json")
    reference = read_json("experiment/screening_full/admet_reference/admet_summary.json")
    by_endpoint = {r["endpoint"]: r for r in reference["rules"]}

    rows = []
    for rule in candidates["rules"]:
        name = rule["endpoint"]
        if name not in by_endpoint:
            continue
        rows.append((name, rule["flagged_share_percent"],
                     by_endpoint[name]["flagged_share_percent"]))
    rows.sort(key=lambda r: r[1] - r[2])

    names = [r[0] for r in rows]
    candidate_rate = [r[1] for r in rows]
    approved_rate = [r[2] for r in rows]
    positions = list(range(len(rows)))

    fig, ax = plt.subplots(figsize=(8.6, 0.46 * len(rows) + 2.4))

    for y, (c, a) in enumerate(zip(candidate_rate, approved_rate)):
        ax.plot([a, c], [y, y], color=GRID, linewidth=2.4, zorder=1,
                solid_capstyle="round")
    ax.scatter(approved_rate, positions, s=95, color=ORANGE, linewidths=0, zorder=3)
    ax.scatter(candidate_rate, positions, s=95, color=BLUE, linewidths=0, zorder=3)

    # Named once, at the row where the two are furthest apart, instead of a
    # legend: with two series there is nothing a legend adds here.
    widest = max(positions, key=lambda y: abs(candidate_rate[y] - approved_rate[y]))
    ax.annotate(f"후보 {candidates['input']['compounds']:,}개",
                xy=(candidate_rate[widest], widest), xytext=(0, 13),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=9, color=BLUE)
    ax.annotate(f"승인 JAK 억제제 {reference['input']['compounds']}종",
                xy=(approved_rate[widest], widest), xytext=(0, 13),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=9, color=ORANGE)

    ax.set_yticks(positions)
    ax.set_yticklabels(names, fontsize=9.5)
    ax.set_xlim(-3, max(max(candidate_rate), max(approved_rate)) * 1.18)
    ax.set_xlabel("경고를 받은 비율 (%)")
    ax.grid(axis="y", visible=False)
    recede(ax)
    ax.set_title("승인 약물보다 후보가 더 걸리는 항목만 실제 문제다\n"
                 f"기준: 승인 약물의 {candidates['rules'][0]['flag_percentile']:.0f}%보다 나쁠 때 경고",
                 pad=14, linespacing=1.5)
    return save(fig, "admet_flags")


# --------------------------------------------------------------------------
# Figure: how far the shortlist sits from anything the model learned from
# --------------------------------------------------------------------------

def figure_domain() -> Path:
    """Nearest-training-neighbour similarity, candidates against known drugs.

    The strongest caveat this pipeline carries, stated as a number. The drugs
    already licensed against this target were measured against it, so they sit
    inside the training set and score 1.0; that is what "the model has seen
    this" looks like. The shortlist sits at 0.27, which is what extrapolation
    looks like. Both are nearest-neighbour Tanimoto on the fingerprint the
    model itself consumes, so they are the same quantity on one axis.
    """
    import numpy as np
    import pandas as pd

    candidates = pd.read_csv(REPO / "experiment/screening_full/final_candidates.csv")
    approved = pd.read_csv(
        REPO / "experiment/screening_full/admet_reference/final_candidates.csv")
    summary = read_json("experiment/screening_full/applicability_summary.json")
    cut = summary["near_threshold"]

    values = candidates["nearest_training_tanimoto"].dropna().to_numpy()
    reference = approved["nearest_training_tanimoto"].dropna().to_numpy()

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    bins = np.arange(0.0, 1.0 + 0.025, 0.025)
    ax.hist(values, bins=bins, color=BLUE, edgecolor=SURFACE, linewidth=0.6)

    ax.axvline(cut, color=INK_SOFT, linewidth=1.2, linestyle=(0, (4, 3)), zorder=4)
    top = ax.get_ylim()[1]
    ax.annotate(f"{cut:.2f} 미만 = 외삽\n후보의 {summary['slices']['all']['extrapolated_percent']:.0f}%",
                xy=(cut, top * 0.97), xytext=(-8, 0), textcoords="offset points",
                ha="right", va="top", fontsize=9, color=INK_SOFT, linespacing=1.5)

    # The 15 approved drugs as individual marks: a histogram of fifteen points
    # would invent a shape it does not have.
    y = top * 0.055
    ax.scatter(reference, np.full(len(reference), y), s=70, color=ORANGE,
               zorder=5, clip_on=False, linewidths=0.8, edgecolors=SURFACE)

    ax.annotate(f"후보 {len(values):,}개\n중앙 {np.median(values):.2f}",
                xy=(np.median(values), top * 0.62), xytext=(16, 0),
                textcoords="offset points", ha="left", va="center",
                fontsize=9.5, color=BLUE, linespacing=1.5)
    ax.annotate(f"승인 JAK 억제제 {len(reference)}종\n중앙 {np.median(reference):.2f}",
                xy=(np.median(reference), y), xytext=(-14, 34),
                textcoords="offset points", ha="right", va="bottom",
                fontsize=9.5, color=ORANGE, linespacing=1.5,
                arrowprops=dict(arrowstyle="-", color=ORANGE, linewidth=1.0,
                                shrinkA=0, shrinkB=6))

    ax.set_xlim(0, 1.0)
    ax.set_xlabel("학습 화합물과의 최근접 Tanimoto 유사도 (Morgan r=2, 2048 bit)")
    ax.set_ylabel("화합물 수")
    ax.yaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    recede(ax)
    ax.set_title("후보는 모델이 배운 범위 밖에 있다\n"
                 "승인 약물은 학습 집합 안에 있어 1.0 — 외삽이 아닌 보간의 모습",
                 pad=14, linespacing=1.5)
    return save(fig, "applicability_domain")


# --------------------------------------------------------------------------
# Figure: does the docking score tell the controls apart?
# --------------------------------------------------------------------------

def figure_docking_roles() -> Path:
    """Docking scores by the role each molecule was put in the set to play.

    The screening ranked compounds on predicted activity; docking is the only
    step that looks at the pocket, so the question it has to answer first is
    whether it can tell apart molecules whose answer is already known. The
    thirty implausible structures are there to fail. If they score like the
    approved inhibitors, the docking column means nothing and the candidates
    below it cannot be read either.

    Role is on the x axis, so colour is not carrying identity alone and the
    two positive groups can share a hue: they are both positives, and the
    axis labels keep them apart.
    """
    import numpy as np
    import pandas as pd

    frame = pd.read_csv(REPO / "experiment/docking/docking_scores_partial.csv")
    # CNNaffinity 가 아니라 CNNscore 입니다. 친화도 쪽은 대조군을 가르지
    # 못하고(AUC 0.667) 분자 크기를 따라가, 음성 대조군의 거대고리가 승인
    # 약물만큼 점수를 받습니다. 20_compare_docking_scores.py 참고.
    score = "CNNscore"

    roles = [
        ("positive_approved", "승인된\nJAK 억제제", BLUE),
        ("positive_known", "실측 활성\n확인된 화합물", BLUE),
        ("negative_implausible", "이상한 구조\n(음성 대조군)", ORANGE),
        ("candidate", "신규 후보", AQUA),
    ]
    present = [(key, label, colour) for key, label, colour in roles
               if (frame["role"] == key).any()]
    if not present:
        raise SystemExit("도킹 점수에 역할이 하나도 없습니다.")

    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    generator = np.random.default_rng(0)
    medians = {}

    for position, (key, label, colour) in enumerate(present):
        values = frame.loc[frame["role"] == key, score].dropna().to_numpy()
        if len(values) == 0:
            continue
        # A fixed seed keeps the jitter the same between runs, so the figure
        # does not change shape when only the caption is edited.
        spread = 0.17 if len(values) > 12 else 0.10
        jitter = generator.normal(0, spread, len(values))
        ax.scatter(position + jitter, values, s=26, color=colour,
                   linewidths=0.8, edgecolors=SURFACE, alpha=0.85, zorder=3)
        median = float(np.median(values))
        medians[key] = median
        ax.plot([position - 0.33, position + 0.33], [median, median],
                color=INK, linewidth=2.0, solid_capstyle="round", zorder=5)
        ax.annotate(f"{median:.2f}", xy=(position + 0.33, median),
                    xytext=(6, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=9, color=INK)
        # 축 아래쪽에 한 줄로 맞춥니다. y 를 데이터 좌표로 두면 점이 더해질
        # 때마다 축 범위가 바뀌어, 묶음마다 다른 높이에 떠 버립니다.
        ax.annotate(f"n={len(values)}", xy=(position, 0.02),
                    xycoords=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=8.5, color=INK_SOFT)

    ax.set_xticks(range(len(present)))
    ax.set_xticklabels([label for _, label, _ in present], fontsize=9.5)
    ax.set_xlim(-0.6, len(present) - 0.4)
    ax.set_ylabel(f"GNINA {score} — 포즈가 결합 포즈일 확률")

    gap = None
    if "positive_known" in medians and "negative_implausible" in medians:
        gap = medians["positive_known"] - medians["negative_implausible"]
    if gap is None and "positive_approved" in medians \
            and "negative_implausible" in medians:
        gap = medians["positive_approved"] - medians["negative_implausible"]

    if gap is not None:
        verdict = (f"양성 대조군이 음성 대조군보다 중앙값 {gap:+.2f} 높다"
                   if gap > 0 else
                   f"양성 대조군이 음성 대조군보다 중앙값 {gap:+.2f} — 구분하지 못했다")
    else:
        verdict = "대조군이 아직 다 끝나지 않았다"
    ax.set_title(f"역할별 도킹 점수 — {verdict}", pad=12)
    recede(ax)
    return save(fig, "docking_roles")


# --------------------------------------------------------------------------
# Figure: what the candidates actually look like
# --------------------------------------------------------------------------

def figure_top_candidates() -> Path:
    """The leading candidate from each of eight distinct Murcko scaffolds.

    Ranking alone cannot show whether a screen explored chemical space or
    walked down one series: the top eight rows of a sorted table are usually
    eight analogues of the same molecule. Taking the best compound per
    scaffold instead answers the question the ranking cannot, and the
    scaffolds that do appear are the honest record of what the search covered.

    Docking is shown when the molecule has been docked and left out when it
    has not, rather than holding the figure back until all 267 have finished.
    """
    import io

    import pandas as pd
    from PIL import Image
    from rdkit import Chem, RDLogger
    from rdkit.Chem.Draw import rdMolDraw2D
    from rdkit.Chem.Scaffolds import MurckoScaffold

    RDLogger.DisableLog("rdApp.*")

    frame = pd.read_csv(REPO / "experiment/screening_full/final_candidates.csv")

    docked_path = REPO / "experiment/docking/docking_scores_partial.csv"
    docked = {}
    if docked_path.exists():
        scores = pd.read_csv(docked_path)
        if "CNNaffinity" in scores.columns:
            docked = dict(zip(scores["chembl_id"], scores["CNNaffinity"]))

    # 골격이 겹치지 않게 위에서부터 하나씩. 정렬된 표의 윗줄 여덟 개는
    # 대개 한 계열의 유사체라, 그대로 그리면 다양성을 보여주지 못합니다.
    #
    # Murcko 골격만으로는 부족합니다. 치환기 하나가 다른 거대고리 셋이
    # 서로 다른 골격으로 잡혀, 눈으로는 같은 그림이 세 칸을 차지했습니다.
    # 원자 종류와 결합 차수를 지운 generic framework 로 비교하면 고리
    # 뼈대가 같은 것들이 하나로 묶입니다.
    def framework(smiles: str) -> str | None:
        scaffold = Chem.MolFromSmiles(smiles)
        if scaffold is None:
            return None
        try:
            generic = MurckoScaffold.MakeScaffoldGeneric(scaffold)
        except Exception:
            return smiles
        return Chem.MolToSmiles(generic)

    chosen, seen = [], set()
    for _, row in frame.sort_values("final_rank").iterrows():
        scaffold = row.get("murcko_scaffold")
        if not isinstance(scaffold, str) or not scaffold:
            continue
        key = framework(scaffold) or scaffold
        if key in seen:
            continue
        molecule = Chem.MolFromSmiles(row["canonical_smiles"])
        if molecule is None:
            continue
        seen.add(key)
        chosen.append((row, molecule))
        if len(chosen) == 8:
            break

    if not chosen:
        raise SystemExit("그릴 수 있는 후보 구조가 없습니다.")

    # 칸 비율을 분자 그림 비율에 맞춥니다. 안 맞추면 imshow 가 위아래로
    # 흰 띠를 넣고, 그 띠만큼 분자가 작게 그려집니다. 쪽수는 그대로 쓰면서
    # 구조만 커지는 유일한 자리라 맞춰 둘 값어치가 있습니다.
    columns = 4
    rows_count = (len(chosen) + columns - 1) // columns
    panel_w = 10.4 / columns
    panel_h = panel_w * (455 / 700) + 0.62      # 그림 비율 + 두 줄 캡션
    fig, axes = plt.subplots(rows_count, columns,
                             figsize=(10.4, panel_h * rows_count))
    axes = axes.ravel() if hasattr(axes, "ravel") else [axes]

    for axis, (row, molecule) in zip(axes, chosen):
        Chem.rdDepictor.Compute2DCoords(molecule)
        drawer = rdMolDraw2D.MolDraw2DCairo(700, 455)
        options = drawer.drawOptions()
        options.clearBackground = False
        options.bondLineWidth = 2
        rdMolDraw2D.PrepareAndDrawMolecule(drawer, molecule)
        drawer.FinishDrawing()
        axis.imshow(Image.open(io.BytesIO(drawer.GetDrawingText())))
        axis.axis("off")

        caption = (f"{row['chembl_id']}  (순위 {int(row['final_rank'])})\n"
                   f"예측 pJAK1 {row['pred_JAK1']:.2f} · "
                   f"선택성 {row['selectivity']:+.2f}")
        score = docked.get(row["chembl_id"])
        if score is not None and pd.notna(score):
            caption += f" · 도킹 {score:.2f}"
        axis.set_title(caption, fontsize=8.5, color=INK, pad=4, linespacing=1.45)

    for axis in axes[len(chosen):]:
        axis.axis("off")

    fig.suptitle(f"최종 후보 — 고리 뼈대가 서로 다른 {len(chosen)}개의 대표 화합물",
                 fontsize=12, color=INK)
    fig.tight_layout()
    fig.subplots_adjust(top=0.90, hspace=0.05)
    return save(fig, "top_candidates")


# --------------------------------------------------------------------------
# Figure: the ligand ranking against the docking score
# --------------------------------------------------------------------------

def figure_rank_vs_docking() -> Path:
    """후보 400개를 리간드 모델 순위 대 CNNscore 로 흩어 그립니다.

    두 방법이 같은 것을 본다면 왼쪽이 높고 오른쪽이 낮은 기울기가 보여야
    합니다. 보이지 않는다는 것이 이 그림의 내용입니다.
    """
    import pandas as pd

    frame = pd.read_csv(REPO / "experiment/docking/candidates_ranked_by_docking.csv")
    summary = read_json("experiment/docking/docking_rank_summary.json")
    bands = summary["control_thresholds"]
    approved = bands["positive_approved_median"]
    implausible = bands["negative_implausible_median"]
    agreement = summary["rank_agreement_spearman"]

    apply_style()
    fig, ax = plt.subplots(figsize=(7.0, 4.0))

    # 대조군이 정한 두 선. 후보가 어디에 놓였는지는 이 선에 대해서만 뜻이 있다.
    ax.axhspan(approved, 1.0, color=BLUE, alpha=0.07, zorder=0)
    ax.axhspan(0.0, implausible, color=ORANGE, alpha=0.07, zorder=0)
    for value, color, label in ((approved, BLUE, f"승인 JAK 억제제 중앙값 {approved:.2f}"),
                                (implausible, ORANGE, f"이상한 구조 중앙값 {implausible:.2f}")):
        ax.axhline(value, color=color, linewidth=1.2, linestyle=(0, (4, 3)), zorder=1)
        ax.text(0.995, value, f"  {label}", transform=ax.get_yaxis_transform(),
                va="center", ha="left", fontsize=8, color=color)

    ax.scatter(frame["final_rank"], frame["CNNscore"], s=14, color=AQUA,
               alpha=0.55, linewidths=0.6, edgecolors=SURFACE, zorder=3)

    above = frame[frame["CNNscore"] >= approved]
    ax.scatter(above["final_rank"], above["CNNscore"], s=46, color=BLUE,
               linewidths=1.2, edgecolors=SURFACE, zorder=4)
    for _, row in above.iterrows():
        ax.annotate(f"{int(row['final_rank'])}위",
                    (row["final_rank"], row["CNNscore"]),
                    textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=8, color=BLUE)

    ax.set_xlabel("리간드 기반 모델 순위 (낮을수록 모델이 좋게 본 것)")
    ax.set_ylabel("GNINA CNNscore (결합 포즈일 확률)")
    ax.set_ylim(0, 1.05)
    ax.set_title(f"두 방법은 서로 다른 것을 본다 — 순위 상관 {agreement:+.3f}, "
                 f"{len(above)}/{len(frame)}개만 승인 약물 수준")
    ax.grid(axis="x", visible=False)
    recede(ax)
    fig.subplots_adjust(right=0.78)
    return save(fig, "rank_vs_docking")


FIGURES = {
    "activity_parity": figure_activity_parity,
    "model_cost": figure_model_cost,
    "screening_funnel": figure_funnel,
    "property_distributions": figure_properties,
    "model_applicability": figure_applicability,
    "selectivity_distribution": figure_selectivity,
    "admet_flags": figure_admet,
    "applicability_domain": figure_domain,
    "docking_roles": figure_docking_roles,
    "top_candidates": figure_top_candidates,
    "rank_vs_docking": figure_rank_vs_docking,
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

    # One figure that cannot find its input used to stop the whole run, so a
    # missing file silently cost every figure after it. Each is drawn on its
    # own now; what failed is named at the end, and the exit code still says so.
    failed: list[tuple[str, str]] = []
    for name in chosen:
        try:
            path = FIGURES[name]()
        except (SystemExit, FileNotFoundError, KeyError) as problem:
            failed.append((name, str(problem)))
            print(f"  {name:22} 건너뜀 — {problem}")
            continue
        size_kb = path.stat().st_size / 1024
        print(f"  {name:22} {path.relative_to(REPO)}  ({size_kb:,.0f} KB)")

    if failed:
        print(f"\n그린 그림 {len(chosen) - len(failed)}개 / 실패 {len(failed)}개")
        for name, problem in failed:
            print(f"  {name}: {problem}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
