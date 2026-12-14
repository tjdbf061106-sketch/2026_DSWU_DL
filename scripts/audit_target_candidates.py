"""Collect real disease-target evidence so a target can be chosen with sources.

Queries Open Targets (disease-target association), ChEMBL (how much activity
data exists to train a target model) and RCSB (is there an X-ray co-crystal to
dock into). Everything written here is fetched live and carries its source URL.
This script selects nothing; it only assembles the evidence for a human choice.

    python scripts/audit_target_candidates.py --output-dir experiment/target_audit
"""
from __future__ import annotations

import argparse
import csv
import json
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

UA = "virtual-screening-coursework/1.0"
# search.rcsb.org serves a chain this machine's trust store cannot complete, so
# verification uses certifi's CA bundle rather than being switched off.
try:
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()
OT_GRAPHQL = "https://api.platform.opentargets.org/api/v4/graphql"
RCSB_SEARCH = "https://search.rcsb.org/rcsbsearch/v2/query"
RCSB_DATA_GRAPHQL = "https://data.rcsb.org/graphql"

# Candidate diseases spanning oncology and non-oncology, so the choice is not
# forced into the crowded kinase-inhibitor space. Names are resolved live.
CANDIDATE_DISEASES = [
    "non-small cell lung carcinoma",
    "Alzheimer disease",
    "type 2 diabetes mellitus",
    "rheumatoid arthritis",
    "triple-negative breast cancer",
]
TOP_TARGETS_PER_DISEASE = 5


def post_json(url: str, payload: dict, timeout: int = 60):
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": UA},
    )
    try:
        with urlopen(request, timeout=timeout, context=SSL_CONTEXT) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None


def get_json(url: str, timeout: int = 60):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    try:
        with urlopen(request, timeout=timeout, context=SSL_CONTEXT) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None


def resolve_disease(name: str) -> dict | None:
    query = """query S($s:String!){ search(queryString:$s, entityNames:["disease"],
               page:{index:0,size:1}){ hits { id name } } }"""
    data = post_json(OT_GRAPHQL, {"query": query, "variables": {"s": name}})
    hits = (((data or {}).get("data") or {}).get("search") or {}).get("hits") or []
    return hits[0] if hits else None


def associated_targets(disease_id: str, size: int) -> list[dict]:
    query = """query D($id:String!,$size:Int!){ disease(efoId:$id){ associatedTargets(
               page:{index:0,size:$size}){ rows { score datatypeScores{id score}
               target { id approvedSymbol approvedName proteinIds{id source} } } } } }"""
    data = post_json(OT_GRAPHQL, {"query": query, "variables": {"id": disease_id, "size": size}})
    disease = ((data or {}).get("data") or {}).get("disease") or {}
    return (disease.get("associatedTargets") or {}).get("rows") or []


def uniprot_of(target: dict) -> str:
    for protein in target.get("proteinIds") or []:
        if protein.get("source") in ("uniprot_swissprot", "uniprot"):
            return protein["id"]
    return ""


def chembl_target(accession: str) -> dict:
    """Find the single-protein ChEMBL target for a UniProt accession."""
    if not accession:
        return {"chembl_id": "", "pref_name": ""}
    url = "https://www.ebi.ac.uk/chembl/api/data/target.json?" + urlencode(
        {"target_components__accession": accession, "target_type": "SINGLE PROTEIN", "limit": "1"}
    )
    data = get_json(url)
    targets = (data or {}).get("targets") or []
    if not targets:
        return {"chembl_id": "", "pref_name": ""}
    return {"chembl_id": targets[0].get("target_chembl_id", ""), "pref_name": targets[0].get("pref_name", "")}


def activity_count(chembl_id: str, kind: str) -> int | str:
    """Count activity records; 'strict' kinds require an exact nM measurement."""
    if not chembl_id:
        return "not_measured"
    params = {"target_chembl_id": chembl_id, "limit": "1"}
    if kind != "all":
        params.update({
            "standard_type": kind, "standard_relation": "=", "standard_units": "nM",
            "standard_value__isnull": "false", "data_validity_comment__isnull": "true",
        })
    data = get_json("https://www.ebi.ac.uk/chembl/api/data/activity.json?" + urlencode(params))
    if not data:
        return "not_measured"
    return data.get("page_meta", {}).get("total_count", "not_measured")


def best_cocrystal(accession: str) -> dict:
    """Highest-resolution X-ray entry for this protein that still holds a ligand."""
    empty = {"pdb_id": "", "resolution": "", "heaviest_ligand_kda": "", "ligand_ids": "",
             "title": "", "status": "no_structure_found"}
    if not accession:
        return empty
    payload = {
        "query": {"type": "group", "logical_operator": "and", "nodes": [
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_polymer_entity_container_identifiers.reference_sequence_identifiers.database_accession",
                "operator": "exact_match", "value": accession}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "exptl.method", "operator": "exact_match", "value": "X-RAY DIFFRACTION"}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_entry_info.resolution_combined", "operator": "less_or_equal", "value": 2.5}},
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_entry_info.nonpolymer_entity_count", "operator": "greater", "value": 0}},
            # At least one drug-sized ligand (>= 0.25 kDa), so sorting by resolution
            # cannot return a structure whose only hetero groups are ions or sugars.
            {"type": "terminal", "service": "text", "parameters": {
                "attribute": "rcsb_entry_info.nonpolymer_molecular_weight_maximum",
                "operator": "greater_or_equal", "value": 0.25}},
        ]},
        "return_type": "entry",
        "request_options": {"paginate": {"start": 0, "rows": 5},
                            "sort": [{"sort_by": "rcsb_entry_info.resolution_combined", "direction": "asc"}]},
    }
    result = post_json(RCSB_SEARCH, payload)
    hits = (result or {}).get("result_set") or []
    if not hits:
        return empty
    pdb_id = hits[0]["identifier"]
    entry = get_json(f"https://data.rcsb.org/rest/v1/core/entry/{pdb_id}") or {}
    info = entry.get("rcsb_entry_info", {})
    return {
        "pdb_id": pdb_id,
        "resolution": ";".join(str(r) for r in info.get("resolution_combined", [])),
        "heaviest_ligand_kda": info.get("nonpolymer_molecular_weight_maximum", ""),
        "ligand_ids": ";".join(ligand_components(pdb_id)) or "none_over_250_Da",
        "title": (entry.get("struct", {}) or {}).get("title", "")[:120],
        "status": "verified",
    }


def ligand_components(pdb_id: str) -> list[str]:
    """Ligand codes of at least 250 Da, heaviest first: the docking-box candidates.

    rcsb_entry_info.nonpolymer_bound_components is often absent, so the chemical
    components are read from the entry's non-polymer entities instead.
    """
    query = """query E($id:String!){ entry(entry_id:$id){ nonpolymer_entities {
               nonpolymer_comp { chem_comp { id formula_weight } } } } }"""
    data = post_json(RCSB_DATA_GRAPHQL, {"query": query, "variables": {"id": pdb_id}})
    entities = (((data or {}).get("data") or {}).get("entry") or {}).get("nonpolymer_entities") or []
    found = []
    for entity in entities:
        comp = ((entity or {}).get("nonpolymer_comp") or {}).get("chem_comp") or {}
        weight = comp.get("formula_weight")
        if comp.get("id") and isinstance(weight, (int, float)) and weight >= 250:
            found.append((weight, comp["id"]))
    return [f"{code}({weight:.0f}Da)" for weight, code in sorted(found, reverse=True)]


def build_row(disease: dict, row: dict) -> dict:
    target = row["target"]
    accession = uniprot_of(target)
    chembl = chembl_target(accession)
    counts = {k: activity_count(chembl["chembl_id"], k) for k in ("all", "IC50", "Ki", "Kd")}
    strict = [counts[k] for k in ("IC50", "Ki", "Kd")]
    structure = best_cocrystal(accession)
    datatypes = {d["id"]: round(d["score"], 4) for d in row.get("datatypeScores") or []}
    return {
        "disease": disease["name"],
        "disease_id": disease["id"],
        "disease_url": f"https://platform.opentargets.org/disease/{disease['id']}",
        "target_symbol": target["approvedSymbol"],
        "target_name": target["approvedName"],
        "ensembl_id": target["id"],
        "uniprot_id": accession,
        "uniprot_url": f"https://www.uniprot.org/uniprotkb/{accession}" if accession else "",
        "association_score": round(row["score"], 4),
        "evidence_clinical": datatypes.get("clinical", ""),
        "evidence_literature": datatypes.get("literature", ""),
        "evidence_genetic": datatypes.get("genetic_association", ""),
        "evidence_animal_model": datatypes.get("animal_model", ""),
        "opentargets_evidence_url":
            f"https://platform.opentargets.org/evidence/{target['id']}/{disease['id']}",
        "chembl_target_id": chembl["chembl_id"],
        "chembl_url": f"https://www.ebi.ac.uk/chembl/target_report_card/{chembl['chembl_id']}/"
                      if chembl["chembl_id"] else "",
        "activity_records_all": counts["all"],
        "strict_nM_ic50": counts["IC50"],
        "strict_nM_ki": counts["Ki"],
        "strict_nM_kd": counts["Kd"],
        "strict_nM_sum": sum(strict) if all(isinstance(x, int) for x in strict) else "not_measured",
        "pdb_id": structure["pdb_id"],
        "pdb_url": f"https://www.rcsb.org/structure/{structure['pdb_id']}" if structure["pdb_id"] else "",
        "pdb_resolution_A": structure["resolution"],
        "pdb_heaviest_ligand_kda": structure["heaviest_ligand_kda"],
        "pdb_cocrystal_ligands": structure["ligand_ids"],
        "pdb_status": structure["status"],
        "pdb_title": structure["title"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("experiment/target_audit"))
    parser.add_argument("--top", type=int, default=TOP_TARGETS_PER_DISEASE)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    diseases, pairs = [], []
    for name in CANDIDATE_DISEASES:
        disease = resolve_disease(name)
        if not disease:
            print(f"  ! {name}: not resolved")
            continue
        diseases.append({"queried_name": name, **disease})
        rows = associated_targets(disease["id"], args.top)
        print(f"  {disease['name']} ({disease['id']}): {len(rows)} targets")
        pairs.extend((disease, row) for row in rows)

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda item: build_row(*item), pairs))
    records.sort(key=lambda r: (r["disease"], -r["association_score"]))

    out = args.output_dir / "target_candidates.csv"
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader(); writer.writerows(records)

    (args.output_dir / "provenance.json").write_text(json.dumps({
        "accessed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": {
            "open_targets": OT_GRAPHQL,
            "chembl": "https://www.ebi.ac.uk/chembl/api/data/activity.json",
            "rcsb_search": RCSB_SEARCH,
            "rcsb_entry": "https://data.rcsb.org/rest/v1/core/entry/",
        },
        "queried_diseases": diseases,
        "targets_per_disease": args.top,
        "chembl_strict_filter": "IC50/Ki/Kd; relation '='; units nM; value present; no validity comment",
        "rcsb_filter": "X-RAY DIFFRACTION; resolution <= 2.5 A; nonpolymer entity present; "
                       "heaviest ligand >= 0.25 kDa; best resolution first",
        "note": "Evidence only. No disease or target is selected by this script.",
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\n{len(records)} disease-target pairs -> {out}")


if __name__ == "__main__":
    main()
