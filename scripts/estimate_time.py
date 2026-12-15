"""Turn the experiment plan of a proposal.json into a time table and a number of days.

Rules (data/eqsans.json, from the EQ-SANS instrument scientist):
  - a run is counted in proton charge (pc); about 5 pc per hour at 2 MW, proportional to power
  - scattering charge per sample and configuration follows the sample's scattering strength
  - one transmission run per sample, configuration and temperature
  - once per configuration, at the start: empty beam, Porasil standard, empty cell
  - 10 min for every change of configuration, 30 min for every temperature set point,
    15 min for every loading of the sample holder, and one buffer of 2 h for the experiment

Usage:
  python estimate_time.py proposal.json                 print the table
  python estimate_time.py proposal.json --write         also store it as "time_budget" in the file
  python estimate_time.py proposal.json --power 1.4     plan for another beam power (MW)
"""
import argparse
import math

from _lib import config_by_id, eqsans_data, load_json, save_json, utf8_stdout


def scattering_pc(data, sample, config_id, block, notes):
    overrides = block.get("scattering_pc") or {}
    for key in (f"{sample['short_name']}@{config_id}", f"*@{config_id}"):
        if key in overrides:
            return float(overrides[key]), "override"
    strength = sample.get("scattering_strength")
    if strength == "very_weak":
        return data["scattering_pc"]["very_weak_pc"][0], "very_weak"
    if strength is None:
        if sample.get("role", "sample") == "sample":
            notes.add(f"sample '{sample['short_name']}' has no scattering_strength: counted as medium")
        strength = "medium"
    value, source = data["scattering_pc"][config_id][strength]
    return value, source


def transmission_pc(data, config_id, slit_5mm):
    table = data["transmission_pc"]
    if slit_5mm and config_id in table["with_5mm_slit"]:
        return table["with_5mm_slit"][config_id][0]
    return table[config_id][0]


def estimate(proposal, power_mw=None):
    data = eqsans_data()
    configs = config_by_id(data)
    over = data["overheads"]
    power = power_mw or data["beam"]["planning_power_mw"]
    pc_per_hour = data["beam"]["pc_per_hour_at_2mw"] * power / 2.0
    samples = {s["short_name"]: s for s in proposal["samples"]}
    plan = proposal["plan"]
    slit = bool(plan.get("transmission_slit_5mm"))

    notes, rows = set(), []
    previous_config = None
    total = {"scattering_pc": 0.0, "transmission_pc": 0.0, "runs": 0, "config_changes": 0, "temperature_points": 0}
    for block in plan["blocks"]:
        temps = block.get("temperatures_c") or []
        n_temp = max(1, len(temps))
        repeats = block.get("repeats") or 1
        with_trans = block.get("transmission") is not False
        b = {"block": block["id"], "samples": len(block["samples"]), "temperatures": len(temps),
             "configurations": list(block["configurations"]), "scattering_pc": 0.0, "transmission_pc": 0.0,
             "runs": 0, "config_changes": 0}
        for _ in range(n_temp):
            for cid in block["configurations"]:
                if cid not in configs:
                    raise SystemExit(f"block '{block['id']}': unknown configuration '{cid}'")
                if cid != previous_config:
                    b["config_changes"] += 1
                    previous_config = cid
                for name in block["samples"]:
                    if name not in samples:
                        raise SystemExit(f"block '{block['id']}': unknown sample '{name}'")
                    pc, source = scattering_pc(data, samples[name], cid, block, notes)
                    if source == "inferred":
                        notes.add(f"the charge for {cid} is an inferred value, not a measured habit of the beamline")
                    b["scattering_pc"] += pc * repeats
                    b["runs"] += repeats
                    if with_trans:
                        b["transmission_pc"] += transmission_pc(data, cid, slit)
                        b["runs"] += 1
        b["counting_hours"] = (b["scattering_pc"] + b["transmission_pc"]) / pc_per_hour
        b["overhead_hours"] = (b["config_changes"] * over["configuration_change_min"]
                               + len(temps) * over["temperature_equilibration_min"]
                               + over["rack_change_min"]) / 60.0
        rows.append(b)
        total["scattering_pc"] += b["scattering_pc"]
        total["transmission_pc"] += b["transmission_pc"]
        total["runs"] += b["runs"]
        total["config_changes"] += b["config_changes"]
        total["temperature_points"] += len(temps)

    # calibration set, once for every configuration the plan uses
    cal = {"pc": 0.0, "runs": 0, "configurations": list(plan["configurations"])}
    for cid in plan["configurations"]:
        if cid not in configs:
            raise SystemExit(f"plan.configurations: unknown configuration '{cid}'")
        for item in data["calibration"]["per_configuration"]:
            if item.get("scattering_pc") is not None:
                cal["pc"] += item["scattering_pc"]
                cal["runs"] += 1
            elif item.get("scattering"):
                cal["pc"] += data["scattering_pc"][cid][item["scattering"]][0]
                cal["runs"] += 1
            if item["transmission"]:
                cal["pc"] += transmission_pc(data, cid, slit)
                cal["runs"] += 1
    total["runs"] += cal["runs"]
    # With a temperature series the calibration set is measured before the loop, in its own pass through the
    # configurations; without one it rides along with the first loading and costs no extra change.
    cal["config_changes"] = len(plan["configurations"]) if plan["blocks"][0].get("temperatures_c") else 0
    total["config_changes"] += cal["config_changes"]

    extra = sum(e["hours"] for e in plan.get("extra_hours") or [])
    counting = (total["scattering_pc"] + total["transmission_pc"] + cal["pc"]) / pc_per_hour
    overhead = sum(r["overhead_hours"] for r in rows) + cal["config_changes"] * over["configuration_change_min"] / 60.0
    hours = counting + overhead + extra + over["buffer_hours"]
    # beamtime is given in whole days: a plan a few hours over a day, or one that leaves much of its last day empty, is reshaped
    whole, past = int(hours // 24), hours - 24 * int(hours // 24)
    if whole >= 1 and 0.05 < past <= 6:
        notes.add(f"{hours:.1f} h is {past:.1f} h more than {whole} day(s). Beamtime is given in whole days: trim {past:.1f} h and request "
                  f"{whole} day(s), or add measurements that use day {whole + 1} fully")
    elif 24 - past >= 8 and past > 0.05:
        notes.add(f"{hours:.1f} h leaves {24 - past:.1f} h of day {whole + 1} unused. Beamtime is given in whole days: add measurements "
                  f"that use it (statistics, more samples, a condition)" + (f", or trim {past:.1f} h and request {whole} day(s)" if whole else ""))
    return {
        "generated_by": "estimate_time.py",
        "power_mw": power,
        "pc_per_hour": round(pc_per_hour, 3),
        "blocks": [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()} for r in rows],
        "calibration": {"pc": round(cal["pc"], 2), "runs": cal["runs"], "hours": round(cal["pc"] / pc_per_hour, 2),
                        "what": [i["name"] for i in data["calibration"]["per_configuration"]]},
        "total_pc": round(total["scattering_pc"] + total["transmission_pc"] + cal["pc"], 2),
        "scattering_pc": round(total["scattering_pc"], 2),
        "transmission_pc": round(total["transmission_pc"], 2),
        "runs": total["runs"],
        "counting_hours": round(counting, 1),
        "configuration_changes": total["config_changes"],
        "temperature_points": total["temperature_points"],
        "holder_loadings": len(rows),
        "overhead_hours": round(overhead, 1),
        "extra_hours": round(extra, 1),
        "buffer_hours": over["buffer_hours"],
        "total_hours": round(hours, 1),
        "days_needed": round(hours / 24.0, 2),
        "days_recommended": math.ceil(hours / 24.0 - 1e-9),
        "notes": sorted(notes),
    }


def as_markdown(t):
    lines = [
        f"Beam power {t['power_mw']} MW ({t['pc_per_hour']} pc per hour).", "",
        "| Block | Samples | Temperatures | Configurations | Runs | Scattering (pc) | Transmission (pc) | Counting (h) | Changes and loading (h) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for b in t["blocks"]:
        lines.append(f"| {b['block']} | {b['samples']} | {b['temperatures'] or 'ambient'} | {', '.join(b['configurations'])} | "
                     f"{b['runs']} | {b['scattering_pc']} | {b['transmission_pc']} | {b['counting_hours']} | {b['overhead_hours']} |")
    c = t["calibration"]
    lines += ["",
              f"- Calibration in every configuration ({', '.join(c['what'])}): {c['pc']} pc in {c['runs']} runs = {c['hours']} h",
              f"- Counting, samples and calibration: {t['total_pc']} pc in {t['runs']} runs = {t['counting_hours']} h",
              f"- Configuration changes ({t['configuration_changes']}), temperature set points ({t['temperature_points']}), "
              f"holder loadings ({t['holder_loadings']}): {t['overhead_hours']} h"]
    if t["extra_hours"]:
        lines.append(f"- Set-up and other time named in the plan: {t['extra_hours']} h")
    lines += [f"- Buffer: {t['buffer_hours']} h",
              f"- **Total {t['total_hours']} h = {t['days_needed']} days; request {t['days_recommended']} day(s)**"]
    lines += [f"- Note: {n}" for n in t["notes"]]
    return "\n".join(lines)


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("--write", action="store_true", help='store the result as "time_budget" in the file')
    ap.add_argument("--power", type=float, help="beam power in MW (default: the planning power of data/eqsans.json)")
    args = ap.parse_args()
    proposal = load_json(args.proposal)
    budget = estimate(proposal, args.power)
    print(as_markdown(budget))
    if args.write:
        proposal["time_budget"] = budget
        save_json(args.proposal, proposal)


if __name__ == "__main__":
    main()
