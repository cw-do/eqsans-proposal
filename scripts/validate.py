"""Check a proposal.json: structure, completeness for IPTS submission, and internal consistency.

Three kinds of findings:
  ERROR    the file is wrong or contradicts itself; fix before anything else
  MISSING  a value IPTS requires, or the plan needs, is not there yet: ask the user
  CONFIRM  the agent filled a value in; the user has to see and accept it
  NOTE     worth a look, does not block

Exit status 0 when there is no ERROR and no MISSING, 1 otherwise. With --strict, CONFIRM blocks too.

Usage:  python validate.py proposal.json [--strict] [--json]
"""
import argparse
import json
import re
import sys

from _lib import SCHEMA, check_schema, config_by_id, eqsans_data, load_json, utf8_stdout
from estimate_time import estimate
from make_script import all_scripts

NARRATIVE_SECTIONS = ["scientific_importance", "preliminary_work", "choice_of_instrument", "experiment_plan",
                      "data_analysis_outcomes", "safety_considerations"]
# values an agent must never supply: the user does these in IPTS
USER_ONLY = [
    "the acknowledgement of the DOE Office of Science reporting statement (General Information)",
    "the export control agreement (General Information)",
    "citizenship and mobile phone of team members who are new to IPTS",
]


class Report:
    def __init__(self):
        self.items = []

    def add(self, kind, field, message):
        self.items.append({"kind": kind, "field": field, "message": message})

    def count(self, kind):
        return sum(1 for i in self.items if i["kind"] == kind)


def blank(value):
    return value is None or value == "" or value == []


def check_completeness(p, r):
    prop = p["proposal"]
    for key, value in prop["policy"].items():
        if value is None and key not in ("publication_restriction_comment", "thesis_comment", "staff_collaboration", "samples_available"):
            r.add("MISSING", f"proposal.policy.{key}", "General Information question not answered")
    if prop["policy"].get("publication_restriction") and blank(prop["policy"].get("publication_restriction_comment")):
        r.add("MISSING", "proposal.policy.publication_restriction_comment", "describe the publication restriction")
    if prop["policy"].get("student_thesis") and blank(prop["policy"].get("thesis_comment")):
        r.add("MISSING", "proposal.policy.thesis_comment", "describe previous neutron work and why the experiment is central to the thesis")
    if prop["type"] == "Discretionary Time" and blank(prop.get("discretionary_category")):
        r.add("MISSING", "proposal.discretionary_category", "Discretionary Time needs a category")
    if prop["type"] == "Mail In" and prop["policy"].get("samples_available") is None:
        r.add("MISSING", "proposal.policy.samples_available", "Mail In asks whether the samples are available now")

    for i, ins in enumerate(p["instruments"]):
        if blank(ins.get("run_cycle")):
            r.add("MISSING", f"instruments[{i}].run_cycle", "run cycle not chosen")
        if not ins.get("days_requested"):
            r.add("MISSING", f"instruments[{i}].days_requested", "days requested not set")
        if i > 0 and blank(ins.get("reason_additional")):
            r.add("MISSING", f"instruments[{i}].reason_additional", "say why this additional instrument is needed")
    names = [ins["instrument"] for ins in p["instruments"]]
    opts = p.get("instrument_options") or {}
    if any("EQ-SANS" in n for n in names):
        for key, label in (("rheometer", "Do you need a rheometer?"),
                           ("alternative_sans_instrument", "Could it be done on another SANS instrument?"),
                           ("bio_deuteration_assistance", "Assistance with bio-deuteration?")):
            if opts.get(key) is None:
                r.add("MISSING", f"instrument_options.{key}", f"EQ-SANS question not answered: {label}")
    else:
        r.add("ERROR", "instruments", "no EQ-SANS among the instruments: this skill plans EQ-SANS experiments")
    if any("USANS" in n for n in names) and opts.get("sans_complements_usans") is None:
        r.add("MISSING", "instrument_options.sans_complements_usans", "USANS question not answered")

    f = p["funding"]
    if not f["sources"]:
        r.add("MISSING", "funding.sources", "at least one funding source")
    if "Other" in f["sources"] and blank(f.get("other_comment")):
        r.add("MISSING", "funding.other_comment", "specify the other funding source")
    if not f["research_areas"]:
        r.add("MISSING", "funding.research_areas", "at least one research area (up to two)")

    se = p["sample_environment"]
    for key in ("temperature_min", "temperature_max", "gas_environment", "research_description"):
        if blank(se.get(key)):
            r.add("MISSING", f"sample_environment.{key}", "required on the Sample Environment page")
    for key in ("magnetic_field", "high_pressure"):
        if se[key].get("required") is None:
            r.add("MISSING", f"sample_environment.{key}.required", "yes or no")
    if se["user_equipment"].get("bringing") is None:
        r.add("MISSING", "sample_environment.user_equipment.bringing", "yes or no")
    elif se["user_equipment"]["bringing"] and blank(se["user_equipment"].get("description")):
        r.add("MISSING", "sample_environment.user_equipment.description", "describe the equipment you bring")

    for s in p["samples"]:
        tag = f"samples[{s['short_name']}]"
        for key in ("formula", "description", "form", "special_requirements"):
            if blank(s.get(key)):
                r.add("MISSING", f"{tag}.{key}", "required for an IPTS sample")
        if blank(s.get("mass")) or blank(s.get("mass_unit")):
            r.add("MISSING", f"{tag}.mass", "sample mass and its unit (required when the approved proposal is confirmed)")
        conf = s.get("confirmation") or {}
        for key, why in (("disposition", "dispose as radioactive waste, or ship back to the user"), ("container", "the cell or can, from the IPTS list"),
                         ("exposed_to_beam_before", "yes or no"), ("hazards", "hazard classes of the sample, or None")):
            if blank(conf.get(key)) and conf.get(key) is not False:
                r.add("MISSING", f"{tag}.confirmation.{key}", f"asked at confirmation: {why}")
        entry = (p.get("provenance") or {}).get(f"{tag}.confirmation.hazards") or (p.get("provenance") or {}).get("samples[*].confirmation.hazards")
        if conf.get("hazards") and entry and entry["source"] != "user" and not entry.get("confirmed"):
            r.add("MISSING", f"{tag}.confirmation.hazards", "hazards are a safety answer: the user must confirm them")
        if s["role"] == "sample":
            for key, why in (("scattering_strength", "needed to set the counting time"),
                             ("thickness_mm", "needed for feasibility (transmission, multiple scattering)"),
                             ("cell", "needed to choose the holder")):
                if blank(s.get(key)):
                    r.add("MISSING", f"{tag}.{key}", why)
            c = s.get("contrast") or {}
            if c.get("sld_scatterer") is None or c.get("sld_medium") is None:
                r.add("NOTE", f"{tag}.contrast", "no neutron contrast recorded: compute the SLDs with sld.py and say what scatters against what")
            else:
                delta = c["sld_scatterer"] - c["sld_medium"]
                if c.get("delta") is not None and abs(c["delta"] - delta) > 0.02:
                    r.add("ERROR", f"{tag}.contrast", f"delta is {c['delta']} but the two SLDs differ by {delta:.2f}")
                if abs(delta) < 1.0:
                    r.add("NOTE", f"{tag}.contrast", f"contrast is small (delta rho {delta:+.2f}e-6 1/A^2): say why the signal is still measurable, or change the solvent or the labelling")
            if s.get("scattering_strength") == "very_weak":
                r.add("NOTE", f"{tag}.scattering_strength", "very weak signal: long counting, discuss with the instrument scientist")

    for key, value in p["safety"]["answers"].items():
        if value is None:
            r.add("MISSING", f"safety.answers.{key}", "Safety question not answered")
    if p["safety"]["answers"].get("additional_chemicals") and not p["safety"].get("chemicals"):
        r.add("MISSING", "safety.chemicals", "list the additional chemicals (chemical worksheet)")
    for flag in p["safety"].get("flags") or []:
        r.add("NOTE", "safety.flags", flag)

    for key in ("cnms_characterization", "cnms_deuteration"):
        if p["other_resources"].get(key) is None:
            r.add("MISSING", f"other_resources.{key}", "yes or no")

    roles = [m["role"] for m in p["team"]]
    if roles.count("PI") != 1:
        r.add("ERROR" if roles.count("PI") > 1 else "MISSING", "team", "exactly one PI is needed")
    for i, m in enumerate(p["team"]):
        for key in ("email", "institution", "institution_role"):
            if blank(m.get(key)):
                r.add("MISSING", f"team[{i}].{key}", f"{m['first_name']} {m['last_name']}: needed to add a team member")

    pub = p["publications"]
    if pub.get("none") is None or (pub.get("none") is False and not pub.get("items")):
        r.add("MISSING", "publications", "list previous HFIR/SNS publications of the team, or state that there are none")
    if pub.get("none") and pub.get("items"):
        r.add("ERROR", "publications", "'none' is true but publications are listed")

    n = p["narrative"]
    if blank(n.get("abstract")):
        r.add("MISSING", "narrative.abstract", "abstract (up to 2000 characters)")
    for key in NARRATIVE_SECTIONS:
        if blank(n.get(key)):
            r.add("MISSING", f"narrative.{key}", "section of the Statement of Research")


def check_consistency(p, r):
    data = eqsans_data()
    configs = config_by_id(data)
    short = [s["short_name"] for s in p["samples"]]
    samples_by_name = {s["short_name"]: s for s in p["samples"]}
    for name in sorted({x for x in short if short.count(x) > 1}):
        r.add("ERROR", f"samples[{name}]", "short_name is used more than once")
    # a series entered as one IPTS row has one container, one disposition, one exposure answer
    groups = {}
    for s in p["samples"]:
        if s.get("ipts_group"):
            groups.setdefault(s["ipts_group"], []).append(s)
    for name, members in groups.items():
        for key in ("container", "disposition", "exposed_to_beam_before"):
            values = {json.dumps((m.get("confirmation") or {}).get(key)) for m in members}
            if len(values) > 1:
                r.add("ERROR", f"samples (group '{name}')", f"members differ in {key}: one IPTS row takes one value, so split the group")
    plan = p["plan"]
    used_samples, used_configs, plan_ok = set(), set(), True
    for cid in plan["configurations"]:
        if cid not in configs:
            r.add("ERROR", "plan.configurations", f"unknown configuration '{cid}'")
            plan_ok = False
    for b in plan["blocks"]:
        for name in b["samples"]:
            used_samples.add(name)
            if name not in short:
                r.add("ERROR", f"plan.blocks[{b['id']}]", f"sample '{name}' is not in the sample list")
                plan_ok = False
        for cid in b["configurations"]:
            used_configs.add(cid)
            if cid not in plan["configurations"]:
                r.add("ERROR", f"plan.blocks[{b['id']}]", f"configuration '{cid}' is not in plan.configurations")
                plan_ok = False
        holder = b.get("holder")
        if holder:
            if holder not in data["holders"]:
                r.add("ERROR", f"plan.blocks[{b['id']}].holder", f"unknown holder '{holder}'")
            else:
                h = data["holders"][holder]
                room = h["positions"] - (data["calibration"]["holder_positions_first_loading"] if b is plan["blocks"][0] else 0)
                if len(b["samples"]) > room:
                    first = " (the first loading also carries the Porasil standard and the empty cell)" if b is plan["blocks"][0] else ""
                    r.add("ERROR", f"plan.blocks[{b['id']}]", f"{len(b['samples'])} samples, but one {h['label']} loading has room for {room}{first}")
                temps = b.get("temperatures_c") or []
                if temps and not h["temperature_control"]:
                    r.add("ERROR", f"plan.blocks[{b['id']}]", f"temperatures are listed but the {h['label']} has no temperature control")
                elif temps:
                    lo, hi = h["temperature_c"]
                    out = [t for t in temps if not lo <= t <= hi]
                    if out:
                        r.add("ERROR", f"plan.blocks[{b['id']}]", f"{', '.join(f'{t:g}' for t in out)} C is outside what the {h['label']} reaches ({lo} to {hi} C)")
                    if h["script_rack"] == "peltier" and any(t >= 80 for t in temps):
                        r.add("NOTE", f"plan.blocks[{b['id']}]", "set points of 80 C and above on the Peltier block need the chiller at 60 C")
                for name in b["samples"]:
                    form = set(samples_by_name.get(name, {}).get("form") or [])
                    if h["script_rack"] in ("banjo", "peltier") and form & {"Powder"} and "Liquid" not in form:
                        r.add("NOTE", f"plan.blocks[{b['id']}]", f"'{name}' is a powder: a banjo cell is for liquids, the demountable titanium cell (ti_rack) suits powders, gels and pastes")
        if any(samples_by_name.get(n, {}).get("role") == "empty_cell" for n in b["samples"]):
            r.add("NOTE", f"plan.blocks[{b['id']}]", "an empty cell is listed as a sample: the calibration set already measures the empty cell in every configuration")
        if b.get("scattering_pc") and not b.get("pc_basis"):
            r.add("MISSING", f"plan.blocks[{b['id']}].pc_basis", "say why the counting charge was overridden")
        for key in b.get("scattering_pc") or {}:
            if "@" not in key:
                r.add("ERROR", f"plan.blocks[{b['id']}].scattering_pc", f"key '{key}' must be 'short_name@configuration'")
        lo, hi = p["sample_environment"].get("temperature_min"), p["sample_environment"].get("temperature_max")
        if p["sample_environment"]["temperature_unit"] == "Celsius" and lo is not None and hi is not None:
            for t in b.get("temperatures_c") or []:
                if not lo <= t <= hi:
                    r.add("ERROR", f"plan.blocks[{b['id']}]", f"{t} C is outside the sample environment range {lo} to {hi} C")
    for name in short:
        if name not in used_samples:
            r.add("NOTE", f"samples[{name}]", "listed but not measured in any block")
    for cid in plan["configurations"]:
        if cid not in used_configs:
            r.add("NOTE", "plan.configurations", f"'{cid}' is listed but no block uses it")
    if not any(s["role"] == "background" for s in p["samples"]):
        r.add("NOTE", "samples", "no solvent or matrix background in the sample list")

    # Q coverage
    q = plan["q_range_needed"]
    if blank(q.get("q_min")) or blank(q.get("q_max")) or blank(q.get("basis")):
        r.add("MISSING", "plan.q_range_needed", "the Q range the science needs, and the length scales behind it")
    elif plan_ok:
        chosen = sorted((configs[c] for c in plan["configurations"]), key=lambda c: c["q_min"])
        if chosen[0]["q_min"] > q["q_min"]:
            r.add("ERROR", "plan.configurations", f"lowest Q reached is {chosen[0]['q_min']} 1/A, the plan needs {q['q_min']}")
        top = max(c["q_max_corner"] for c in chosen)
        if top < q["q_max"]:
            r.add("ERROR", "plan.configurations", f"highest Q reached is {top} 1/A, the plan needs {q['q_max']}")
        reach = chosen[0]["q_max"]
        for c in chosen[1:]:
            if c["q_min"] > reach:
                r.add("ERROR", "plan.configurations", f"gap in Q between {reach} and {c['q_min']} 1/A: the configurations do not overlap")
            reach = max(reach, c["q_max"])
        for c in chosen:
            if c["use"] == "rare":
                r.add("NOTE", "plan.configurations", f"{c['id']} is rarely used: {c['purpose']}")

    # days
    if plan_ok and not r.count("ERROR"):
        budget = estimate(p)
        eq = next((ins for ins in p["instruments"] if "EQ-SANS" in ins["instrument"]), None)
        if eq and eq.get("days_requested"):
            need, asked = budget["days_needed"], eq["days_requested"]
            if asked + 0.25 < need:
                r.add("ERROR", "instruments.days_requested", f"{asked} day(s) requested, the plan needs {need} ({budget['total_hours']} h)")
            elif asked > budget["days_recommended"]:
                r.add("NOTE", "instruments.days_requested", f"{asked} day(s) requested, the plan needs {need}: justify the difference or trim the request")
        stored = p.get("time_budget")
        if stored and abs(stored.get("total_hours", 0) - budget["total_hours"]) > 0.05:
            r.add("ERROR", "time_budget", "does not match the plan any more: run estimate_time.py --write again")
        for note in budget["notes"]:
            r.add("NOTE", "plan", note)
        stored = p.get("run_scripts")
        if stored is not None:
            fresh = all_scripts(p)
            if [x.get("script") for x in stored] != [x["script"] for x in fresh]:
                r.add("ERROR", "run_scripts", "do not match the plan any more: run make_script.py --write again")
        else:
            r.add("NOTE", "run_scripts", "no run scripts in the file: make_script.py --write stores them")

    # narrative
    n = p["narrative"]
    text = " ".join(n.get(k) or "" for k in NARRATIVE_SECTIONS)
    cited = {int(x) for group in re.findall(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]", text) for x in re.findall(r"\d+", group)}
    listed = {ref["n"] for ref in n["references"]}
    for missing in sorted(cited - listed):
        r.add("ERROR", "narrative.references", f"[{missing}] is cited but not in the reference list")
    for ref in n["references"]:
        if not ref.get("verified"):
            r.add("CONFIRM", f"narrative.references[{ref['n']}]", "reference not verified: check that it exists as cited")
    if len(p["instruments"]) > 1 and blank(n.get("choice_of_instrument")) is False:
        for ins in p["instruments"][1:]:
            key = ins["instrument"].split()[-1]
            if key.lower() not in (n.get("choice_of_instrument") or "").lower():
                r.add("NOTE", "narrative.choice_of_instrument", f"{ins['instrument']} is requested but not discussed in Choice of Instrument")
    alt = (p.get("instrument_options") or {}).get("alternative_sans_instrument")
    if alt and alt != "No Alternative Instrument" and alt.split()[-1].lower() not in (n.get("choice_of_instrument") or "").lower():
        r.add("NOTE", "narrative.choice_of_instrument", f"the form names {alt} as an alternative; the template asks the text to say so too")

    # provenance
    for path, entry in (p.get("provenance") or {}).items():
        if entry["source"] in ("inferred", "default") and not entry.get("confirmed"):
            r.add("CONFIRM", path, f"{entry['source']}: {entry.get('evidence') or 'no reason recorded'}")
    for key in p["safety"]["answers"]:
        entry = (p.get("provenance") or {}).get(f"safety.answers.{key}")
        if entry and entry["source"] != "user" and not entry.get("confirmed"):
            r.add("MISSING", f"safety.answers.{key}", "safety answers must be confirmed by the user")
    for item in p.get("open_items") or []:
        r.add("MISSING", item["field"], f"open question: {item['question']}")


def review_for(p, short_name):
    """Entries of safety.hazard_review that cover a sample."""
    return [e for e in p["safety"].get("hazard_review") or [] if short_name in e["in_samples"] or "*" in e["in_samples"]]


def check_safety(p, r):
    """The hazard review (references/safety.md): every sample is covered by entries that name a source, the hazards
    of the sample are those of its chemicals, the text names them, and no liquid is taken to its boiling point.
    The script holds no chemical knowledge: it checks that the review was done and that the file agrees with it."""
    review = p["safety"].get("hazard_review") or []
    samples = [s for s in p["samples"] if s["role"] in ("sample", "background")]
    names = {s["short_name"] for s in p["samples"]}
    if samples and not review:
        r.add("MISSING", "safety.hazard_review", "no hazard review: look up every chemical of the samples (solvents included) in a safety data sheet "
              "or a chemical database and record class, basis and source (references/safety.md)")
        return
    for i, e in enumerate(review):
        tag = f"safety.hazard_review[{e['chemical']}]"
        for name in e["in_samples"]:
            if name not in names and name not in ("*", "worksheet"):
                r.add("ERROR", tag, f"'{name}' is not a sample of this proposal")
        if "None" in e["hazards"] and len(e["hazards"]) > 1:
            r.add("ERROR", tag, "'None' stands next to other hazard classes")
        if e["source_type"] == "agent knowledge":
            r.add("CONFIRM", tag, "classification from the agent's own knowledge, not read from a source: check it against the safety data sheet")
        if e["hazards"] != ["None"] and blank(e.get("controls")):
            r.add("MISSING", f"{tag}.controls", "say what is done about this hazard while loading and measuring")
    text = " ".join([p["narrative"].get("safety_considerations") or ""]).lower()
    for e in review:
        if e["hazards"] == ["None"]:
            continue
        if not any(n.lower() in text for n in [e["chemical"]] + (e.get("aliases") or [])):
            r.add("MISSING", "narrative.safety_considerations", f"does not name {e['chemical']} ({', '.join(e['hazards'])}): state the hazard and the control")
    for s in samples:
        tag = f"samples[{s['short_name']}]"
        entries = review_for(p, s["short_name"])
        if not entries:
            r.add("MISSING", f"{tag}.confirmation.hazards", "no entry of safety.hazard_review covers this sample")
            continue
        stated = set((s.get("confirmation") or {}).get("hazards") or [])
        if not stated:
            continue                                   # reported as MISSING by the completeness check
        found = {h for e in entries for h in e["hazards"]} - {"None"}
        if "None" in stated and len(stated) > 1:
            r.add("ERROR", f"{tag}.confirmation.hazards", "'None' stands next to other hazard classes")
        lacking = sorted(found - stated)
        if lacking:
            who = ", ".join(sorted({e["chemical"] for e in entries if set(e["hazards"]) & set(lacking)}))
            r.add("ERROR", f"{tag}.confirmation.hazards", f"the hazard review finds {', '.join(lacking)} ({who}), the sample does not list "
                  + ("it" if len(lacking) == 1 else "them"))
        extra = sorted(stated - found - {"None"})
        if extra:
            r.add("ERROR", f"{tag}.confirmation.hazards", f"{', '.join(extra)} is listed, but no entry of the hazard review gives it: add the chemical and its source")
    groups = {}
    for s in samples:
        if s.get("ipts_group"):
            groups.setdefault(s["ipts_group"], set()).add(json.dumps(sorted((s.get("confirmation") or {}).get("hazards") or [])))
    for name, values in groups.items():
        if len(values) > 1:
            r.add("ERROR", f"samples (group '{name}')", "members differ in their hazards: one IPTS row takes one answer, so split the group")
    # liquids near their boiling point
    for b in p["plan"]["blocks"]:
        temps = b.get("temperatures_c") or []
        for e in review:
            bp = e.get("boiling_point_c")
            inside = [n for n in b["samples"] if n in e["in_samples"] or "*" in e["in_samples"]]
            if bp is None or not inside:
                continue
            hot = max(temps) if temps else None
            if hot is not None and hot >= bp:
                r.add("ERROR", f"plan.blocks[{b['id']}]", f"{hot:g} C is at or above the boiling point of {e['chemical']} ({bp:g} C)")
            elif hot is not None and bp - hot < 20:
                r.add("NOTE", f"plan.blocks[{b['id']}]", f"{hot:g} C is within 20 C of the boiling point of {e['chemical']} ({bp:g} C): sealed cells, and ask the instrument scientist")
            elif bp < 70:
                r.add("NOTE", f"plan.blocks[{b['id']}]", f"{e['chemical']} boils at {bp:g} C: the cells must be sealed, and the fill checked before and after")
    worksheet = {c["name"].lower() for c in p["safety"].get("chemicals") or []}
    for e in review:
        if "worksheet" in e["in_samples"] and not p["safety"]["answers"].get("additional_chemicals"):
            r.add("ERROR", "safety.answers.additional_chemicals", f"{e['chemical']} is reviewed as a chemical brought besides the samples, but the answer is not yes")
    for c in p["safety"].get("chemicals") or []:
        tag = f"safety.chemicals[{c['name']}]"
        if not c.get("hazards"):
            r.add("MISSING", f"{tag}.hazards", "hazard classes of this chemical, or None, from its safety data sheet")
        if "Other" in (c.get("hazards") or []) and blank(c.get("hazard_other")):
            r.add("MISSING", f"{tag}.hazard_other", "the form asks which hazard 'Other' is")
        if "Other Controls" in (c.get("ppe") or []) and blank(c.get("ppe_other")):
            r.add("MISSING", f"{tag}.ppe_other", "the form asks which controls 'Other Controls' are")
    for s in samples:
        c = s.get("contrast") or {}
        if s["role"] == "sample" and c.get("sld_scatterer") is not None and blank(c.get("sources")):
            r.add("NOTE", f"samples[{s['short_name']}].contrast.sources", "say where the formulas and densities behind the SLDs came from")


def validate(proposal):
    r = Report()
    for message in check_schema(proposal, load_json(SCHEMA)):
        field, _, text = message.partition(": ")
        r.add("ERROR", field, text)
    if r.count("ERROR"):
        return r
    check_completeness(proposal, r)
    check_safety(proposal, r)
    check_consistency(proposal, r)
    return r


def grouped(rows):
    """One line per finding; the same finding on many samples or references is folded into one line."""
    seen, out = {}, []
    for i in rows:
        m = re.match(r"^(samples|narrative\.references)\[[^\]]+\](.*)$", i["field"])
        key = (m.group(1), m.group(2), i["message"]) if m else None
        if key is None or "[*]" in i["field"]:
            out.append([i["field"], i["message"], None])
        elif key in seen:
            seen[key][2].append(i["field"])
        else:
            seen[key] = [i["field"], i["message"], [i["field"]]]
            out.append(seen[key])
    lines = []
    for field, message, members in out:
        if members and len(members) > 1:
            m = re.match(r"^([^\[]+)\[[^\]]+\](.*)$", field)
            ids = [re.search(r"\[([^\]]+)\]", x).group(1) for x in members]
            shown = ", ".join(ids[:4]) + (f", and {len(ids) - 4} more" if len(ids) > 4 else "")
            lines.append(f"{m.group(1)}[{len(ids)} of them]{m.group(2)}: {message} ({shown})")
        else:
            lines.append(f"{field}: {message}")
    return lines


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("--strict", action="store_true", help="unconfirmed agent values also fail")
    ap.add_argument("--json", action="store_true", help="print the findings as JSON")
    args = ap.parse_args()
    report = validate(load_json(args.proposal))
    if args.json:
        print(json.dumps(report.items, indent=1, ensure_ascii=False))
    else:
        for kind in ("ERROR", "MISSING", "CONFIRM", "NOTE"):
            rows = [i for i in report.items if i["kind"] == kind]
            if rows:
                print(f"{kind} ({len(rows)})")
                for line in grouped(rows):
                    print("  " + line)
        print("Left to the user in IPTS: " + "; ".join(USER_ONLY) + ".")
        blocking = report.count("ERROR") + report.count("MISSING") + (report.count("CONFIRM") if args.strict else 0)
        print("RESULT:", "complete" if not blocking else f"{blocking} item(s) to resolve")
    blocking = report.count("ERROR") + report.count("MISSING") + (report.count("CONFIRM") if args.strict else 0)
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
