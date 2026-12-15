"""Write the sample tables of a proposal.json.

  ipts_samples.csv    one row per sample to enter on the IPTS Samples page, in the form's own field names.
                      Samples that share an "ipts_group" become one row with "Total Number of this Sample"
                      set to the number of members, which is how a concentration or temperature series is entered.
  sample_table.md     every sample with its short name: what it is, where it is loaded (block and holder position),
                      and the proton charge of its runs in each configuration. The short name is what appears in
                      run titles and in the experiment script.

Usage:  python make_samples.py proposal.json [-o output_folder]
"""
import argparse
import csv
from pathlib import Path

from _lib import eqsans_data, load_json, utf8_stdout
from estimate_time import scattering_pc, transmission_pc

IPTS_COLUMNS = ["Sample Name", "Molecular Formula", "Sample Description", "Form", "Special Requirements",
                "CAS Numbers", "Sample Density (g/cm^3)", "Sample Mass", "Mass Unit Of Measure", "Total Number of this Sample",
                "Sample Disposition", "Container", "Exposed to the Neutron Beam Before", "Hazard(s)"]


def ipts_rows(proposal):
    rows, groups = [], {}
    for s in proposal["samples"]:
        if s["role"] in ("empty_cell", "standard"):
            continue                                   # holders and standards are not samples of the proposal
        if s.get("ipts_group"):
            groups.setdefault(s["ipts_group"], []).append(s)
        else:
            groups[f"\0{s['short_name']}"] = [s]
    for key, members in groups.items():
        first = members[0]
        uniq = lambda values: list(dict.fromkeys(v for v in values if v))
        if len(members) == 1:
            name, description = first["name"], first["description"] or ""
        else:
            name = key
            description = f"{len(members)} samples: " + "; ".join(m["name"] for m in members)
            if len(description) > 2000:
                description = description[:1990].rsplit(";", 1)[0] + "; ..."
        # IPTS wants the mass of one sample, also for a series entered as one row: the largest member's mass
        masses = [m.get("mass") for m in members]
        units = uniq(m.get("mass_unit") for m in members)
        rows.append({
            "Sample Name": name[:120],
            "Molecular Formula": "; ".join(uniq(m.get("formula") for m in members))[:2000],
            "Sample Description": description,
            "Form": ", ".join(uniq(f for m in members for f in m["form"])),
            "Special Requirements": ", ".join(uniq(r for m in members for r in m["special_requirements"])),
            "CAS Numbers": ", ".join(uniq(c for m in members for c in m.get("cas_numbers") or [])),
            "Sample Density (g/cm^3)": first.get("density_g_cm3") if len(members) == 1 and first.get("density_g_cm3") is not None else "",
            "Sample Mass": max(masses) if all(m is not None for m in masses) and len(units) == 1 else "",
            "Mass Unit Of Measure": units[0] if len(units) == 1 else "",
            "Total Number of this Sample": sum(m.get("count") or 1 for m in members),
            "Sample Disposition": "; ".join(uniq((m.get("confirmation") or {}).get("disposition") for m in members)),
            "Container": "; ".join(uniq((m.get("confirmation") or {}).get("container") for m in members)),
            "Exposed to the Neutron Beam Before": "; ".join(uniq({True: "Yes", False: "No"}.get((m.get("confirmation") or {}).get("exposed_to_beam_before")) for m in members)),
            "Hazard(s)": ", ".join(uniq(h for m in members for h in (m.get("confirmation") or {}).get("hazards") or [])),
        })
    return rows


def positions(proposal, data):
    """short_name -> list of (block id, holder label, position). The first loading keeps positions for the standards."""
    out = {}
    reserved = data["calibration"]["holder_positions_first_loading"]
    for i, block in enumerate(proposal["plan"]["blocks"]):
        holder = data["holders"].get(block.get("holder") or "")
        start = reserved + 1 if (i == 0 and holder) else 1
        for k, name in enumerate(block["samples"]):
            out.setdefault(name, []).append((block["id"], holder["label"] if holder else "other", start + k if holder else None))
    return out


def sample_table(proposal):
    data = eqsans_data()
    where = positions(proposal, data)
    configs = proposal["plan"]["configurations"]
    slit = bool(proposal["plan"].get("transmission_slit_5mm"))
    blocks = {b["id"]: b for b in proposal["plan"]["blocks"]}
    head = ["Short name", "Sample", "Role", "Strength", "Loading", "Position"] + [f"S {c} (pc)" for c in configs]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for s in proposal["samples"]:
        for block_id, holder, pos in where.get(s["short_name"], [(None, "", None)]):
            block = blocks.get(block_id, {})
            pcs = []
            for c in configs:
                if block_id and c in block["configurations"]:
                    pcs.append(f"{scattering_pc(data, s, c, block, set())[0]:g}")
                else:
                    pcs.append("")
            lines.append("| " + " | ".join([
                f"`{s['short_name']}`", s["name"], s["role"], s.get("scattering_strength") or "", block_id or "not measured",
                str(pos) if pos else "", *pcs]) + " |")
    lines += ["", "Transmission, per run: " + ", ".join(f"{c} {transmission_pc(data, c, slit):g} pc" for c in configs) + "."]
    if data["holders"].get(proposal["plan"]["blocks"][0].get("holder") or ""):
        lines.append("First loading: position 1 open for the empty beam, 2 Porasil standard, 3 empty cell.")
    return "\n".join(lines) + "\n"


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("-o", "--output", help="folder for the two files (default: next to the proposal)")
    args = ap.parse_args()
    src = Path(args.proposal).resolve()
    proposal = load_json(src)
    out = Path(args.output).resolve() if args.output else src.parent
    out.mkdir(parents=True, exist_ok=True)
    rows = ipts_rows(proposal)
    with open(out / "ipts_samples.csv", "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=IPTS_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (out / "sample_table.md").write_text(sample_table(proposal), encoding="utf-8", newline="\n")
    print(f"wrote {out / 'ipts_samples.csv'}: {len(rows)} IPTS sample row(s) for {len(proposal['samples'])} samples")
    print(f"wrote {out / 'sample_table.md'}")


if __name__ == "__main__":
    main()
