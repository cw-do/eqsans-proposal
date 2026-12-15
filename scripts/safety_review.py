"""Show the hazard review of a proposal.json and write it as safety_review.md.

The review itself is the agent's work (references/safety.md): for every chemical in the samples it reads a
safety data sheet or a chemical database, and records the hazard classes, the basis and the source in
safety.hazard_review. This script holds no chemical knowledge. It lays the review out so that the user can
check it: one table by chemical with its source, one table by IPTS sample row with the hazards that follow,
and the twelve Safety answers.

Usage:  python safety_review.py proposal.json [-o output_folder]
"""
import argparse
from pathlib import Path

from _lib import SCHEMA, load_json, utf8_stdout
from make_samples import ipts_rows

QUESTIONS = {
    "biological": "biological material", "radioactive_elements": "radioactive elements", "atomic_number_gt_82": "elements above atomic number 82",
    "gadolinium_gt_100mg": "gadolinium above 100 mg", "electrical_equipment": "electrical equipment brought", "explosive": "explosive material",
    "pressure_system": "pressure system", "additional_chemicals": "chemicals brought besides the samples", "class_3b_4_laser": "class 3B or 4 laser",
    "beryllium": "beryllium", "hazardous_compressed_gas": "hazardous compressed gas", "dea_controlled": "DEA-controlled substance",
}


def cell(text):
    return str(text if text not in (None, "") else "").replace("|", "/").replace("\n", " ")


def review_md(p):
    review = p["safety"].get("hazard_review") or []
    out = ["# Hazard review", ""]
    if not review:
        return "\n".join(out + ["No hazard review in the file yet (safety.hazard_review).", ""])
    out += ["## By chemical", "", "| Chemical | CAS | In | Amount | Hazard classes (IPTS) | Basis | Boiling point | Source |", "|---|---|---|---|---|---|---|---|"]
    for e in review:
        where = "all samples" if "*" in e["in_samples"] else ", ".join(e["in_samples"])
        bp = f"{e['boiling_point_c']:g} C" if e.get("boiling_point_c") is not None else ""
        out.append(f"| {cell(e['chemical'])} | {cell(e.get('cas'))} | {cell(where)} | {cell(e.get('amount'))} | {cell(', '.join(e['hazards']))} | "
                   f"{cell(e['basis'])} | {bp} | {cell(e['source_type'])}: {cell(e['source'])} |")
    out += ["", "## Controls and cells", "", "| Chemical | Controls while loading and measuring | Cell, seal, stopper |", "|---|---|---|"]
    for e in review:
        if e["hazards"] != ["None"] or e.get("cell_compatibility"):
            out.append(f"| {cell(e['chemical'])} | {cell(e.get('controls'))} | {cell(e.get('cell_compatibility'))} |")
    out += ["", "## By IPTS sample row", "", "| Sample row | Number | Container | Hazard(s) entered |", "|---|---|---|---|"]
    for row in ipts_rows(p):
        out.append(f"| {cell(row['Sample Name'])} | {row['Total Number of this Sample']} | {cell(row['Container'])} | {cell(row['Hazard(s)'])} |")
    classes = load_json(SCHEMA)["properties"]["samples"]["items"]["properties"]["confirmation"]["properties"]["hazards"]["items"]["enum"]
    rows = ipts_rows(p)
    out += ["", "## The Hazard(s) checklist of the form, row by row", "",
            "| Hazard(s) | " + " | ".join(f"Row {i + 1}" for i in range(len(rows))) + " |", "|---|" + "---|" * len(rows)]
    for name in classes:
        ticks = ["[x]" if name in [h.strip() for h in row["Hazard(s)"].split(", ")] else "[ ]" for row in rows]
        out.append(f"| {name.split(':')[0].split(' (')[0]} | " + " | ".join(ticks) + " |")
    out += [""] + [f"Row {i + 1}: {row['Sample Name']}" for i, row in enumerate(rows)]
    yes = [QUESTIONS[k] for k, v in p["safety"]["answers"].items() if v]
    unanswered = [QUESTIONS[k] for k, v in p["safety"]["answers"].items() if v is None]
    out += ["", "## Safety page", "", "Answered yes: " + (", ".join(yes) if yes else "none of the twelve questions") + "."]
    if unanswered:
        out.append("Not answered yet: " + ", ".join(unanswered) + ".")
    for c in p["safety"].get("chemicals") or []:
        out.append(f"Chemical worksheet: {c['name']}, {c.get('amount') or '?'} {c.get('unit') or ''}, {c['state']}, hazards {', '.join(c.get('hazards') or []) or 'not given'}, "
                   f"controls {', '.join(c.get('ppe') or []) or 'not given'}, gloves {c.get('glove_material') or 'not given'}.")
    for flag in p["safety"].get("flags") or []:
        out.append(f"Flag: {flag}")
    out += ["", "The hazard classes are proposals read from the sources named above. The user confirms them, the safety data sheet of the "
            "product in hand decides, and the facility's safety review has the last word.", ""]
    return "\n".join(out)


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("-o", "--output", default=None, help="folder for safety_review.md (default: next to the proposal)")
    args = ap.parse_args()
    p = load_json(args.proposal)
    text = review_md(p)
    folder = Path(args.output) if args.output else Path(args.proposal).resolve().parent
    (folder / "safety_review.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print(f"wrote {folder / 'safety_review.md'}")


if __name__ == "__main__":
    main()
