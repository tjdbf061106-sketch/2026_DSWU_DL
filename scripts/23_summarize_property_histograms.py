"""Reduce the 197 MB representative library to the bars one figure draws.

`data/screening_full/representatives.csv` holds 1,050,446 rows and is not in
the repository: it is raw library data, too big for git and reproducible only
by rerunning the screen. But `08_make_figures.py` needed it to draw four
histograms, so a fresh clone could not redraw that figure -- and because the
figure raised SystemExit, it could not draw the eight figures after it either.

A histogram is a few hundred numbers. This script computes them once, with the
same binning the figure uses, and writes them where the figure can read them.
The raw file stays out of the repository; the figure stops depending on it.

    python -I scripts/23_summarize_property_histograms.py

Rerun this only when the screen itself is rerun.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "data" / "screening_full" / "representatives.csv"
TARGET = REPO / "experiment" / "screening_full" / "property_histograms.json"

# column, Ro5 limit, counts-are-integers. The figure's panel order.
PANELS = [("mw", 500, False), ("logp", 5, False),
          ("hbd", 5, True), ("hba", 10, True)]


def summarize(data: np.ndarray, limit: float, discrete: bool) -> dict:
    """The bars, and the numbers printed beside them."""
    entry: dict = {"over_limit_percent": float((data > limit).mean() * 100)}

    if discrete:
        # Bin edges on the half-integers put each bar over the value it counts.
        top = int(np.percentile(data, 99.9))
        edges = np.arange(-0.5, max(top, limit + 2) + 1.5, 1.0)
        counts, _ = np.histogram(data, bins=edges)
    else:
        # The long tail is real but it is a handful of molecules; drawn in full
        # it leaves the bulk of the library squeezed against the axis.
        low = float(np.percentile(data, 0.1))
        high = float(np.percentile(data, 99.9))
        pad = (high - low) * 0.04
        view_low = min(low, limit * 0.2) - pad
        view_high = max(high, limit * 1.3) + pad
        edges = np.linspace(view_low, view_high, 71)
        counts, _ = np.histogram(data, bins=edges)
        entry["outside_view_percent"] = float(
            ((data < view_low) | (data > view_high)).mean() * 100)

    entry["edges"] = [float(e) for e in edges]
    entry["counts"] = [int(c) for c in counts]
    return entry


def main() -> None:
    if not SOURCE.exists():
        raise SystemExit(f"{SOURCE} 가 없습니다. 전체 스크리닝을 먼저 돌리십시오.")

    columns = [name for name, _, _ in PANELS]
    frame = pd.read_csv(SOURCE, usecols=columns)
    print(f"원본 {len(frame):,}행 읽음  {SOURCE.relative_to(REPO)}")

    summary = {
        "source": str(SOURCE.relative_to(REPO)).replace("\\", "/"),
        "molecules": int(len(frame)),
        "note": "08_make_figures.py 의 property_distributions 가 읽습니다. "
                "원본 CSV 는 용량 때문에 저장소에 없습니다.",
        "panels": {},
    }
    for name, limit, discrete in PANELS:
        data = frame[name].to_numpy(dtype=float)
        entry = summarize(data, limit, discrete)
        entry["limit"] = limit
        entry["discrete"] = discrete
        summary["panels"][name] = entry
        print(f"  {name:6} 막대 {len(entry['counts']):3}개   "
              f"한계 {limit} 초과 {entry['over_limit_percent']:.1f}%")

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    size_kb = TARGET.stat().st_size / 1024
    print(f"저장  {TARGET.relative_to(REPO)}  ({size_kb:,.0f} KB)")


if __name__ == "__main__":
    main()
