"""Shortlist receptor structures for docking, with the checks a pose depends on.

For one UniProt accession this lists X-ray entries that hold a drug-sized
ligand, and for each records resolution, chains, the modelled residue range
(which tells the kinase domain apart from the pseudokinase domain), engineered
mutations, and the co-crystal ligand. A mutation or the wrong domain silently
invalidates a docking box, so these are reported rather than assumed.

    python scripts/audit_receptor_structures.py --uniprot P23458 --label JAK1
"""
from __future__ import annotations

import argparse
import csv
import json
import ssl
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

UA = "virtual-screening-coursework/1.0"
SEARCH = "https://search.rcsb.org/rcsbsearch/v2/query"
DATA_GRAPHQL = "https://data.rcsb.org/graphql"

try:
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()


def post(url: str, payload: dict):
    request = Request(url, data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json", "Accept": "application/json",
                               "User-Agent": UA})
    try:
        with urlopen(request, timeout=120, context=SSL_CONTEXT) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None


def search_entries(accession: str, max_resolution: float, rows: int) -> list[str]:
    payload = {
        "query": {"type": "group", "logical_operator": "and", "nodes": [
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_polymer_entity_container_identifiers.reference_sequence_identifiers.database_accession",
                "operator": "exact_match", "value": accession}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "exptl.method", "operator": "exact_match", "value": "X-RAY DIFFRACTION"}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_entry_info.resolution_combined",
                "operator": "less_or_equal", "value": max_resolution}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_entry_info.nonpolymer_molecular_weight_maximum",
                "operator": "greater_or_equal", "value": 0.25}},
        ]},
        "return_type": "entry",
        "request_options": {"paginate": {"start": 0, "rows": rows},
                            "sort": [{"sort_by": "rcsb_entry_info.resolution_combined", "direction": "asc"}]},
    }
    result = post(SEARCH, payload)
    return [hit["identifier"] for hit in (result or {}).get("result_set", [])]


DETAIL_QUERY = """
query E($ids:[String!]!){
  entries(entry_ids:$ids){
    rcsb_id
    struct { title }
    rcsb_entry_info { resolution_combined deposited_polymer_entity_instance_count }
    polymer_entities {
      rcsb_polymer_entity { pdbx_description }
      rcsb_polymer_entity_container_identifiers { auth_asym_ids }
      entity_poly { rcsb_sample_sequence_length }
      rcsb_entity_source_organism { scientific_name }
      rcsb_polymer_entity_align { reference_database_accession aligned_regions { ref_beg_seq_id length } }
      entity_poly_seq_scheme_mutations: rcsb_polymer_entity { rcsb_enzyme_class_combined { ec } }
      rcsb_polymer_entity_feature { type name description }
    }
    nonpolymer_entities {
      nonpolymer_comp { chem_comp { id name formula_weight } }
      rcsb_nonpolymer_entity_container_identifiers { auth_asym_ids }
    }
  }
}
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uniprot", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--max-resolution", type=float, default=2.0)
    parser.add_argument("--rows", type=int, default=12)
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/target_audit"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    ids = search_entries(args.uniprot, args.max_resolution, args.rows)
    print(f"{args.label} ({args.uniprot}): {len(ids)} candidate entries <= {args.max_resolution} A")
    if not ids:
        return
    data = post(DATA_GRAPHQL, {"query": DETAIL_QUERY, "variables": {"ids": ids}})
    entries = ((data or {}).get("data") or {}).get("entries") or []

    ignore = {"HOH", "SO4", "PO4", "GOL", "EDO", "CL", "NA", "MG", "ZN", "CA", "K", "ACT", "DMS", "PEG", "MN"}
    rows = []
    for entry in entries:
        target_entity, regions = None, []
        for entity in entry.get("polymer_entities") or []:
            for align in entity.get("rcsb_polymer_entity_align") or []:
                if align.get("reference_database_accession") == args.uniprot:
                    target_entity = entity
                    regions = align.get("aligned_regions") or []
        if target_entity is None:
            continue
        spans = [(r["ref_beg_seq_id"], r["ref_beg_seq_id"] + r["length"] - 1) for r in regions]
        # Engineered point mutations are reported as entity features by RCSB.
        mutations = [f.get("name") or f.get("description")
                     for f in (target_entity.get("rcsb_polymer_entity_feature") or [])
                     if (f.get("type") or "").upper() == "MUTATION"]
        ligands = []
        for nonpolymer in entry.get("nonpolymer_entities") or []:
            comp = ((nonpolymer or {}).get("nonpolymer_comp") or {}).get("chem_comp") or {}
            weight = comp.get("formula_weight")
            if comp.get("id") and comp["id"] not in ignore and isinstance(weight, (int, float)) and weight >= 250:
                chains = (nonpolymer.get("rcsb_nonpolymer_entity_container_identifiers") or {}).get("auth_asym_ids") or []
                ligands.append((weight, comp["id"], comp.get("name", "")[:60], ";".join(chains)))
        ligands.sort(reverse=True)
        organisms = [o.get("scientific_name") for o in (target_entity.get("rcsb_entity_source_organism") or [])]
        rows.append({
            "pdb_id": entry["rcsb_id"],
            "resolution_A": ";".join(str(r) for r in (entry.get("rcsb_entry_info") or {}).get("resolution_combined") or []),
            "organism": ";".join(filter(None, organisms)),
            "uniprot_residue_span": ";".join(f"{a}-{b}" for a, b in spans),
            "chains": ";".join((target_entity.get("rcsb_polymer_entity_container_identifiers") or {}).get("auth_asym_ids") or []),
            "mutations": ";".join(filter(None, mutations)) or "none_reported",
            "top_ligand_id": ligands[0][1] if ligands else "",
            "top_ligand_mass_Da": round(ligands[0][0]) if ligands else "",
            "top_ligand_name": ligands[0][2] if ligands else "",
            "top_ligand_chains": ligands[0][3] if ligands else "",
            "all_ligands": ";".join(f"{c}({w:.0f})" for w, c, _, _ in ligands),
            "description": ((target_entity.get("rcsb_polymer_entity") or {}).get("pdbx_description") or "")[:70],
            "title": ((entry.get("struct") or {}).get("title") or "")[:90],
            "rcsb_url": f"https://www.rcsb.org/structure/{entry['rcsb_id']}",
        })
    rows.sort(key=lambda r: float(r["resolution_A"].split(";")[0]) if r["resolution_A"] else 99)

    out = args.output_dir / f"{args.label}_receptor_candidates.csv"
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    (args.output_dir / f"{args.label}_receptor_provenance.json").write_text(json.dumps({
        "accessed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "uniprot": args.uniprot,
        "filter": f"X-RAY DIFFRACTION; resolution <= {args.max_resolution} A; ligand >= 0.25 kDa",
        "sources": {"search": SEARCH, "data": DATA_GRAPHQL},
        "note": "Evidence for a receptor choice. Mutations and residue spans are reported, not filtered out.",
    }, indent=2) + "\n", encoding="utf-8")

    for r in rows:
        print(f'{r["pdb_id"]}  {r["resolution_A"]:>6}A  res {r["uniprot_residue_span"]:<12} '
              f'mut={r["mutations"][:28]:<28} {r["top_ligand_id"]}({r["top_ligand_mass_Da"]}Da)')
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
