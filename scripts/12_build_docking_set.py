"""Choose what to dock, with controls that make the scores readable.

Docking a ranked list and reading off the top is not a result: GNINA returns a
number for every pose, and nothing in that number says whether the run
discriminated. So the set carries compounds whose answer is already known.

    positive_approved    JAK inhibitors licensed for human use. These bind
                         JAK1. If they do not score well, the docking setup is
                         wrong and nothing else in the run means anything.
    positive_known       Compounds with measured JAK1 and JAK2 values and real
                         selectivity. A second positive control, from the same
                         chemical space as the library rather than from the
                         handful of marketed drugs.
    negative_implausible Compounds the ranking put near the top that are not
                         plausible ATP-competitive inhibitors -- peptide-like,
                         macrocyclic, or with no aromatic ring at all. The
                         ligand-based model liked these. The whole argument for
                         running docking is that it should not.
    candidate            The novel compounds the screen is actually proposing.

Read the result by comparing those four, not by reading the top of the list.
If the implausible controls score like the approved drugs, docking has not
filtered anything and the shortlist stands unsupported.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors

RDLogger.DisableLog("rdApp.*")
REPO = Path(__file__).resolve().parent.parent

AMIDE = Chem.MolFromSmarts("[NX3][CX3](=[OX1])")


def implausible(smiles: str) -> bool:
    """Unlike an ATP-competitive kinase inhibitor in a way worth testing.

    Not a verdict on the compound. Hinge binding runs through an aromatic
    nitrogen heterocycle, so no aromatic ring at all is a real signal; long
    peptide chains and large macrocycles are outside the chemistry this pocket
    is usually addressed with. Macrocyclic kinase inhibitors do exist, which is
    part of why these are docked rather than deleted.
    """
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False
    biggest_ring = max((len(r) for r in mol.GetRingInfo().AtomRings()), default=0)
    return (len(mol.GetSubstructMatches(AMIDE)) >= 4
            or biggest_ring >= 12
            or rdMolDescriptors.CalcNumAromaticRings(mol) == 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates",
                        default="experiment/screening_full/final_candidates.csv")
    parser.add_argument("--approved",
                        default="experiment/screening_full/approved_jak1_drugs.csv")
    parser.add_argument("--output",
                        default="experiment/docking/docking_set.csv")
    parser.add_argument("--novel", type=int, default=400,
                        help="how many novel candidates to dock")
    parser.add_argument("--known", type=int, default=40)
    parser.add_argument("--implausible", type=int, default=30)
    parser.add_argument("--exclude", default=None,
                        help="CSV of compounds already docked; they are left "
                             "out so a second run finishes the set rather "
                             "than repeating it")
    parser.add_argument("--max-admet-flags", type=int, default=3,
                        help="novel candidates carrying more concerns than "
                             "this are not worth a docking slot")
    args = parser.parse_args()

    candidates = pd.read_csv(REPO / args.candidates)
    approved = pd.read_csv(REPO / args.approved)

    for column in ("in_training", "admet_flags", "selectivity"):
        if column not in candidates.columns:
            raise SystemExit(
                f"{args.candidates} has no '{column}'. Run scripts 10 and 11 first.")

    candidates = candidates.sort_values("final_rank")
    candidates["implausible"] = candidates["canonical_smiles"].apply(implausible)

    # A run that ran out of time leaves its finished ligands on disk. Docking
    # them again would spend the same hours to learn the same thing, so they
    # are dropped here and the two score tables are read together afterwards.
    already = set()
    if args.exclude:
        done = pd.read_csv(REPO / args.exclude)
        already = set(done["chembl_id"])
        print(f"이미 끝남  {len(already):,}개 제외")
        candidates = candidates[~candidates["chembl_id"].isin(already)]
        approved = approved[~approved["chembl_id"].isin(already)]

    picks = []

    approved4 = approved[approved["max_phase"] >= 4].copy()
    approved4["role"] = "positive_approved"
    approved4["note"] = approved4["name"]
    picks.append(approved4[["chembl_id", "canonical_smiles", "role", "note"]])

    known = candidates[candidates["in_training"] & ~candidates["implausible"]]
    known = known.head(args.known).copy()
    known["role"] = "positive_known"
    known["note"] = ("rank " + known["final_rank"].astype(str)
                     + ", 예측 선택성 " + known["selectivity"].round(2).astype(str))
    picks.append(known[["chembl_id", "canonical_smiles", "role", "note"]])

    odd = candidates[candidates["implausible"]].head(args.implausible).copy()
    odd["role"] = "negative_implausible"
    odd["note"] = ("rank " + odd["final_rank"].astype(str)
                   + ", 예측 선택성 " + odd["selectivity"].round(2).astype(str))
    picks.append(odd[["chembl_id", "canonical_smiles", "role", "note"]])

    novel = candidates[(~candidates["in_training"])
                       & (~candidates["implausible"])
                       & (candidates["admet_flags"] <= args.max_admet_flags)]
    novel = novel.head(args.novel).copy()
    novel["role"] = "candidate"
    novel["note"] = ("rank " + novel["final_rank"].astype(str)
                     + ", 예측 선택성 " + novel["selectivity"].round(2).astype(str))
    picks.append(novel[["chembl_id", "canonical_smiles", "role", "note"]])

    docking_set = pd.concat(picks, ignore_index=True)
    # A compound chosen as a control must not reappear as a candidate.
    docking_set = docking_set.drop_duplicates(subset="chembl_id", keep="first")

    output = REPO / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    docking_set.to_csv(output, index=False, encoding="utf-8")

    counts = docking_set["role"].value_counts().to_dict()
    summary = {
        "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": {"candidates": args.candidates, "approved": args.approved},
        "roles": {k: int(v) for k, v in counts.items()},
        "total": int(len(docking_set)),
        "selection": {
            "novel_requested": args.novel, "known_requested": args.known,
            "implausible_requested": args.implausible,
            "max_admet_flags": args.max_admet_flags,
        },
        "how_to_read": ("Compare the four roles. Approved drugs failing to "
                        "score well means the setup is wrong. Implausible "
                        "controls scoring like the approved drugs means "
                        "docking did not filter, and the shortlist is "
                        "unsupported."),
        "output": args.output,
    }
    (output.parent / "docking_set_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"도킹 대상 {len(docking_set):,}개")
    for role in ("positive_approved", "positive_known",
                 "negative_implausible", "candidate"):
        print(f"  {role:22} {counts.get(role, 0):>5}개")
    print(f"  결과  {args.output}")


if __name__ == "__main__":
    main()
