"""Prepare the JAK1 receptor and its reference ligand for GNINA docking.

The raw RCSB entry holds two copies of the kinase domain, crystallisation
additives and waters.  Docking needs one copy, stripped of everything that is
not the protein, plus the co-crystal ligand kept aside: GNINA sizes its search
box from that ligand (``--autobox_ligand``) and redocking it is how we check
the box and the scoring function before trusting any new compound.

Two details in this entry decide whether the output is usable:

* Residues 1034 and 1035 are PTR (phosphotyrosine), not TYR.  The PDB stores
  them as HETATM because they are chemically modified, but they are backbone
  residues of the activation loop -- a plain "drop every HETATM" would cut two
  residues out of the chain.  They are kept and reported.
* At 1.33 A several side chains are modelled in two conformations.  Only the
  first (altLoc A) is kept, and the altLoc column is cleared, so downstream
  tools do not see one atom twice.

Run the audit first to see how the two chains compare, then the extraction::

    python -I scripts/04_prepare_receptor.py --audit
    python -I scripts/04_prepare_receptor.py --chain B
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Heteroatoms that belong to the crystal, not to the protein or the inhibitor.
SOLVENT = {"HOH", "GOL", "EDO", "SO4", "PO4", "CL", "NA", "MG", "ACT", "DMS"}

# Chemically modified residues that are part of the polymer chain.  Stored as
# HETATM by the PDB, kept here because dropping them would break the backbone.
MODIFIED_RESIDUES = {"PTR", "SEP", "TPO", "MSE", "CSO", "CME"}


class Atom:
    """One ATOM/HETATM line, parsed by the fixed PDB column positions."""

    __slots__ = ("line", "record", "name", "altloc", "resname",
                 "chain", "resseq", "icode", "x", "y", "z", "element")

    def __init__(self, line: str) -> None:
        self.line = line.rstrip("\n")
        self.record = line[0:6].strip()
        self.name = line[12:16].strip()
        self.altloc = line[16]
        self.resname = line[17:20].strip()
        self.chain = line[21]
        self.resseq = int(line[22:26])
        self.icode = line[26]
        self.x = float(line[30:38])
        self.y = float(line[38:46])
        self.z = float(line[46:54])
        self.element = line[76:78].strip()

    @property
    def residue_key(self) -> tuple[str, int, str]:
        return (self.chain, self.resseq, self.icode)

    def distance_to(self, other: "Atom") -> float:
        return math.dist((self.x, self.y, self.z), (other.x, other.y, other.z))

    def without_altloc(self) -> str:
        """The same line with the altLoc column blanked."""
        return self.line[:16] + " " + self.line[17:]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_atoms(pdb_path: Path) -> list[Atom]:
    atoms: list[Atom] = []
    with pdb_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith(("ATOM  ", "HETATM")):
                atoms.append(Atom(line))
    return atoms


def read_missing_residues(pdb_path: Path) -> dict[str, list[int]]:
    """REMARK 465 lists residues present in the construct but not modelled."""
    missing: dict[str, list[int]] = {}
    in_table = False
    with pdb_path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.startswith("REMARK 465"):
                continue
            body = line[10:].rstrip()
            if "RES C SSSEQI" in body:
                in_table = True
                continue
            if not in_table:
                continue
            fields = body.split()
            if len(fields) == 3 and len(fields[0]) == 3 and fields[2].lstrip("-").isdigit():
                missing.setdefault(fields[1], []).append(int(fields[2]))
    return missing


def classify(atoms: list[Atom], ligand_code: str) -> dict:
    """Split the atom list into protein, the named ligand, and discarded rest."""
    protein, ligand, solvent, other_het = [], [], [], []
    for atom in atoms:
        if atom.record == "ATOM" or atom.resname in MODIFIED_RESIDUES:
            protein.append(atom)
        elif atom.resname == ligand_code:
            ligand.append(atom)
        elif atom.resname in SOLVENT:
            solvent.append(atom)
        else:
            other_het.append(atom)
    return {"protein": protein, "ligand": ligand,
            "solvent": solvent, "other_het": other_het}


def binding_site(protein: list[Atom], ligand: list[Atom],
                 cutoff: float) -> list[tuple[str, int, str]]:
    """Residues with any atom within `cutoff` of any ligand atom."""
    found: dict[tuple[str, int, str], str] = {}
    for residue_atom in protein:
        for ligand_atom in ligand:
            if residue_atom.distance_to(ligand_atom) <= cutoff:
                chain, seq, _ = residue_atom.residue_key
                found[(chain, seq, residue_atom.resname)] = residue_atom.resname
                break
    return sorted(found, key=lambda key: (key[0], key[1]))


def audit(atoms: list[Atom], missing: dict[str, list[int]],
          ligand_code: str, cutoff: float) -> dict:
    """Compare the chains so the choice of one of them is on the record."""
    chains = sorted({atom.chain for atom in atoms if atom.record == "ATOM"})
    report = {}
    for chain in chains:
        chain_atoms = [atom for atom in atoms if atom.chain == chain]
        parts = classify(chain_atoms, ligand_code)
        protein, ligand = parts["protein"], parts["ligand"]
        residues = {atom.resseq for atom in protein}
        site = binding_site(protein, ligand, cutoff)

        # A gap next to the pocket matters far more than one in a distant loop.
        gaps = missing.get(chain, [])
        site_numbers = {seq for _, seq, _ in site}
        gaps_near_site = sorted(
            seq for seq in gaps
            if any(abs(seq - site_seq) <= 2 for site_seq in site_numbers)
        )

        # Distance from the pocket to the phosphotyrosines, to show whether
        # keeping them changes anything about the docking box.
        modified = [a for a in protein if a.resname in MODIFIED_RESIDUES]
        ptr_distance = min(
            (m.distance_to(l) for m in modified for l in ligand), default=None
        )

        report[chain] = {
            "protein_atoms": len(protein),
            "residues_modelled": len(residues),
            "residue_span": f"{min(residues)}-{max(residues)}" if residues else None,
            "missing_residues": len(gaps),
            "missing_residue_numbers": gaps,
            "missing_near_binding_site": gaps_near_site,
            "ligand_atoms": len(ligand),
            "binding_site_residues": [f"{name}{seq}" for _, seq, name in site],
            "modified_residues": sorted(
                {f"{a.resname}{a.resseq}" for a in modified}),
            "min_distance_modified_to_ligand_angstrom":
                round(ptr_distance, 2) if ptr_distance is not None else None,
            "alternate_conformation_atoms":
                sum(1 for a in chain_atoms if a.altloc != " "),
            "solvent_atoms": len(parts["solvent"]),
            "unexpected_heteroatoms": sorted(
                {a.resname for a in parts["other_het"]}),
        }
    return report


def write_receptor(protein: list[Atom], out_path: Path, chain: str,
                   entry: str, ligand_code: str) -> dict:
    """Write the protein-only PDB, keeping one conformation per atom."""
    kept, dropped_altloc = [], 0
    for atom in protein:
        if atom.altloc not in (" ", "A"):
            dropped_altloc += 1
            continue
        kept.append(atom)

    lines = [
        f"REMARK   PREPARED RECEPTOR FOR DOCKING",
        f"REMARK   SOURCE ENTRY      {entry}",
        f"REMARK   CHAIN             {chain}",
        f"REMARK   LIGAND REMOVED    {ligand_code} (kept as the autobox reference)",
        f"REMARK   WATERS/ADDITIVES  removed",
        f"REMARK   MODIFIED RESIDUES kept (activation-loop phosphotyrosine)",
        f"REMARK   ALTLOC            first conformation only",
    ]
    lines.extend(atom.without_altloc() for atom in kept)
    lines.append(f"TER")
    lines.append("END")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"atoms_written": len(kept),
            "alternate_conformation_atoms_dropped": dropped_altloc}


def fetch_ligand_sdf(entry: str, chain: str, resseq: int, out_path: Path) -> dict:
    """Fetch the ligand with crystal coordinates and correct bond orders.

    Taking bond orders from the deposited model rather than guessing them from
    PDB coordinates: perceiving aromatic rings from geometry alone is where
    ligand preparation usually goes wrong.
    """
    url = (f"https://models.rcsb.org/v1/{entry.lower()}/ligand"
           f"?auth_asym_id={chain}&auth_seq_id={resseq}&encoding=sdf")
    with urllib.request.urlopen(url, timeout=60) as response:
        payload = response.read()
    out_path.write_bytes(payload)

    text = payload.decode("utf-8", errors="replace")
    counts = text.splitlines()[3] if len(text.splitlines()) > 3 else ""
    return {"url": url,
            "atoms": int(counts[0:3]) if counts[0:3].strip().isdigit() else None,
            "bonds": int(counts[3:6]) if counts[3:6].strip().isdigit() else None}


def describe_ligand(sdf_path: Path) -> dict:
    """Read the ligand back with RDKit, so a broken file fails here, not in GNINA."""
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import Descriptors
    except ImportError:
        return {"rdkit": "not available"}

    RDLogger.DisableLog("rdApp.*")
    supplier = Chem.SDMolSupplier(str(sdf_path), removeHs=False, sanitize=True)
    mol = next(iter(supplier), None)
    if mol is None:
        return {"rdkit_parse": "failed"}
    return {
        "rdkit_parse": "ok",
        "smiles": Chem.MolToSmiles(mol),
        "formula": Chem.rdMolDescriptors.CalcMolFormula(mol),
        "molecular_weight": round(Descriptors.MolWt(mol), 2),
        "heavy_atoms": mol.GetNumHeavyAtoms(),
    }


def box_from_ligand(ligand: list[Atom], padding: float) -> dict:
    """The box GNINA will build with --autobox_ligand, reported in advance."""
    xs = [a.x for a in ligand]
    ys = [a.y for a in ligand]
    zs = [a.z for a in ligand]
    return {
        "autobox_padding_angstrom": padding,
        "center": [round(sum(xs) / len(xs), 3),
                   round(sum(ys) / len(ys), 3),
                   round(sum(zs) / len(zs), 3)],
        "size": [round(max(xs) - min(xs) + 2 * padding, 3),
                 round(max(ys) - min(ys) + 2 * padding, 3),
                 round(max(zs) - min(zs) + 2 * padding, 3)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/receptor/rcsb_6n7a/6n7a.pdb")
    parser.add_argument("--entry", default="6N7A")
    parser.add_argument("--ligand-code", default="KEV")
    parser.add_argument("--chain", default="B",
                        help="chain to keep; --audit first to justify it")
    parser.add_argument("--output-dir", default="experiment/receptor")
    parser.add_argument("--site-cutoff", type=float, default=5.0)
    parser.add_argument("--autobox-padding", type=float, default=4.0,
                        help="GNINA's own default is 4 A")
    parser.add_argument("--audit", action="store_true",
                        help="compare the chains and stop, writing nothing")
    args = parser.parse_args()

    pdb_path = (REPO / args.input).resolve()
    atoms = read_atoms(pdb_path)
    missing = read_missing_residues(pdb_path)
    chain_report = audit(atoms, missing, args.ligand_code, args.site_cutoff)

    if args.audit:
        for chain, info in chain_report.items():
            print(f"=== chain {chain} ===")
            print(f"  protein atoms        {info['protein_atoms']}")
            print(f"  residues modelled    {info['residues_modelled']}"
                  f"  span {info['residue_span']}")
            print(f"  missing residues     {info['missing_residues']}"
                  f"  near site: {info['missing_near_binding_site'] or 'none'}")
            print(f"  ligand atoms         {info['ligand_atoms']}")
            print(f"  site residues ({len(info['binding_site_residues'])})"
                  f"  {', '.join(info['binding_site_residues'])}")
            print(f"  modified residues    {', '.join(info['modified_residues'])}"
                  f"  nearest to ligand {info['min_distance_modified_to_ligand_angstrom']} A")
            print(f"  altloc atoms         {info['alternate_conformation_atoms']}")
            print(f"  solvent atoms        {info['solvent_atoms']}")
            if info["unexpected_heteroatoms"]:
                print(f"  UNEXPECTED HETATM    {info['unexpected_heteroatoms']}")
        return

    chain = args.chain
    if chain not in chain_report:
        raise SystemExit(f"chain {chain} not in {sorted(chain_report)}")

    out_dir = (REPO / args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    chain_atoms = [atom for atom in atoms if atom.chain == chain]
    parts = classify(chain_atoms, args.ligand_code)
    if not parts["ligand"]:
        raise SystemExit(f"no {args.ligand_code} in chain {chain}")

    receptor_path = out_dir / f"{args.entry}_{chain}_receptor.pdb"
    receptor_stats = write_receptor(parts["protein"], receptor_path,
                                    chain, args.entry, args.ligand_code)

    ligand_resseq = parts["ligand"][0].resseq
    ligand_path = out_dir / f"{args.entry}_{chain}_{args.ligand_code}_reference.sdf"
    fetch_stats = fetch_ligand_sdf(args.entry, chain, ligand_resseq, ligand_path)

    provenance = {
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "entry": args.entry,
            "file": str(pdb_path.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_of(pdb_path),
            "download_url": f"https://files.rcsb.org/download/{args.entry}.pdb",
        },
        "selection": {
            "chain": chain,
            "reason": "chain with fewer unmodelled residues; see chain_audit",
            "ligand_code": args.ligand_code,
            "ligand_residue_number": ligand_resseq,
        },
        "receptor": {
            "path": str(receptor_path.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_of(receptor_path),
            **receptor_stats,
            "waters_and_additives_removed": len(parts["solvent"]),
            "modified_residues_kept": chain_report[chain]["modified_residues"],
        },
        "reference_ligand": {
            "path": str(ligand_path.relative_to(REPO)).replace("\\", "/"),
            "sha256": sha256_of(ligand_path),
            **fetch_stats,
            **describe_ligand(ligand_path),
        },
        "docking_box": box_from_ligand(parts["ligand"], args.autobox_padding),
        "chain_audit": chain_report,
        "note": ("Prepared for GNINA --autobox_ligand. Redock the reference "
                 "ligand and check the RMSD before docking any new compound."),
    }

    provenance_path = out_dir / f"{args.entry}_{chain}_preparation.json"
    provenance_path.write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")

    print(f"receptor  {receptor_path.relative_to(REPO)}"
          f"  ({receptor_stats['atoms_written']} atoms,"
          f" {receptor_stats['alternate_conformation_atoms_dropped']} altloc dropped)")
    print(f"ligand    {ligand_path.relative_to(REPO)}"
          f"  ({fetch_stats['atoms']} atoms, {fetch_stats['bonds']} bonds)")
    print(f"box       center {provenance['docking_box']['center']}"
          f"  size {provenance['docking_box']['size']}")
    print(f"record    {provenance_path.relative_to(REPO)}")


if __name__ == "__main__":
    main()
