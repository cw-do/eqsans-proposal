"""Write the EQ-SANS experiment script of a proposal.json: one script per loading of the sample holder.

The scripts follow the grammar the beamline's script assistant (ESAC) generates and the instrument's scan
functions accept:

    setipts(<IPTS>)
    loadconf('<configuration>_trans'); openShutter(); runsampleid('T-<name> <label>', 0, '<rack>', 'pc', <pos>, <pc>) ...; closeShutter()
    loadconf('<configuration>_scatt'); openShutter(); runsampleid('S-<name> <label>', 0, '<rack>', 'pc', <pos>, <pc>) ...; closeShutter()

Run titles carry the sample's short name. Charges come from the same rules as the time estimate, so a script
and the proposal's time table agree. The first loading starts every configuration with the empty beam, the
Porasil standard and the empty cell (positions 1, 2, 3).

A script written from a proposal is a draft for the beamtime: the IPTS number is a placeholder, positions
follow the order of the plan, and the local contact must look at it before it runs. Blocks without one of the
standard holders (rheometer, tensile stage, user cells) are listed but not scripted.

Usage:  python make_script.py proposal.json [-o output_folder] [--ipts 12345] [--write]

--write also stores the scripts in the proposal file as "run_scripts", so that the file carries its own
scripts (the submission simulator shows them next to the plan). validate.py checks that they still match.
"""
import argparse
from pathlib import Path

from _lib import config_by_id, eqsans_data, load_json, save_json, utf8_stdout
from estimate_time import scattering_pc, transmission_pc

HEADER = ("from epics import caget\nfrom scan import *\nimport os\nimport sys\n"
          "sys.path.append('/home/controls/var/tmp/scripting/dev/')\nfrom eqsans_scanfunctions_live import *")
POLYSCI_GUARD_TEMP = 80          # Peltier set points at or above this need the chiller at 60 C (beamline rule)


def label(config):
    wl = f"{config['wl_min']:g}"
    return f"{config['sdd_m']:g}m {wl}a" + ("fs" if config["frequency_hz"] == 30 else "")


def run_line(kind, name, lab, rack, pos, pc, temperature=False):
    title = f"{kind}-{name} {lab}" + (" {T}C" if temperature else "")
    quote = "f'" if temperature else "'"
    return f"runsampleid({quote}{title}', 0, '{rack}', 'pc', {pos}, {pc:g})"


def block_script(proposal, data, block, index, ipts):
    configs = config_by_id(data)
    samples = {s["short_name"]: s for s in proposal["samples"]}
    holder = data["holders"][block["holder"]]
    rack = holder["script_rack"]
    slit = bool(proposal["plan"].get("transmission_slit_5mm"))
    temps = block.get("temperatures_c") or []
    first = index == 0
    start = data["calibration"]["holder_positions_first_loading"] + 1 if first else 1
    placed = [(start + k, samples[name]) for k, name in enumerate(block["samples"])]
    repeats = block.get("repeats") or 1
    with_trans = block.get("transmission") is not False

    out = [f"# {proposal['proposal']['title']}",
           f"# Loading {index + 1} of {len(proposal['plan']['blocks'])}: {block['id']}" + (f" ({block['description']})" if block.get("description") else ""),
           f"# Holder: {holder['label']}. Draft written from the proposal: check positions and charges with the local contact.",
           "#", "# pos  short name        sample"]
    if first:
        out += ["#   1  (open)            empty beam", "#   2  porsil            Porasil standard", "#   3  emptycell         empty cell"]
    out += [f"# {pos:3d}  {s['short_name']:<16}  {s['name']}" for pos, s in placed]
    out += ["", HEADER, "", f"setipts({ipts})" if ipts else "setipts(0)   # replace 0 with the IPTS number", ""]

    body = []
    for cid in block["configurations"]:
        c = configs[cid]
        base, lab = c.get("beamline_config"), label(c)
        if not base:
            body += [f"# {lab}: no saved beamline configuration is known for this setting. Ask the local contact for its name.", ""]
            base = f"conf_{int(c['sdd_m'] * 1000)}mm_{str(c['wl_min']).replace('.', 'p')}A_{c['frequency_hz']}Hz"
        tpc = transmission_pc(data, cid, slit)
        t_lines, s_lines = [], []
        if first:
            t_lines.append(run_line("T", "empty beam", lab, rack, 1, tpc))
            t_lines.append(run_line("T", "porsil", lab, rack, 2, tpc))
            t_lines.append(run_line("T", "emptycell", lab, rack, 3, tpc))
            porsil = next(i for i in data["calibration"]["per_configuration"] if i["name"].startswith("Porasil"))
            s_lines.append(run_line("S", "porsil", lab, rack, 2, porsil["scattering_pc"]))
            s_lines.append(run_line("S", "emptycell", lab, rack, 3, data["scattering_pc"][cid]["medium"][0]))
        cal_t, cal_s = t_lines, s_lines
        t_lines = [run_line("T", s["short_name"], lab, rack, pos, tpc, bool(temps)) for pos, s in placed] if with_trans else []
        s_lines = [run_line("S", s["short_name"], lab, rack, pos, scattering_pc(data, s, cid, block, set())[0], bool(temps))
                   for pos, s in placed for _ in range(repeats)]
        if temps:
            # the calibration set is measured once, before the temperature loop
            if cal_t:
                body.append(("calibration", cid, base, lab, cal_t, cal_s))
            body.append(("loop", cid, base, lab, t_lines, s_lines))
        else:
            body.append(("plain", cid, base, lab, cal_t + t_lines, cal_s + s_lines))

    def emit(base, lab, t_lines, s_lines, indent=""):
        lines = []
        if t_lines:
            lines += [f"# Transmission {lab}", f"loadconf('{base}_trans')", "openShutter()", *t_lines, "closeShutter()", ""]
        if s_lines:
            lines += [f"# Scattering {lab}", f"loadconf('{base}_scatt')", "openShutter()", *s_lines, "closeShutter()", ""]
        return [indent + line if line else "" for line in lines]

    plain = [item for item in body if isinstance(item, tuple) and item[0] in ("plain", "calibration")]
    loops = [item for item in body if isinstance(item, tuple) and item[0] == "loop"]
    for item in body:
        if isinstance(item, str):
            out.append(item)
    for _, _, base, lab, t_lines, s_lines in plain:
        out += emit(base, lab, t_lines, s_lines)
    if loops:
        wait = data["overheads"]["temperature_equilibration_min"] * 60
        out += [f"temp_list = {[int(t) if float(t).is_integer() else t for t in temps]}", "", "for T in temp_list:"]
        if rack == "peltier":
            out += [f"    if T >= {POLYSCI_GUARD_TEMP}:", "        set_polysci_temp(60)", "    setpeltier1temp(T)", "    setpeltier2temp(T)"]
        else:
            out += [f"    # set the {holder['label']} to T here (ask the local contact for the command of this rack)"]
        out += [f"    delay({wait})   # temperature equilibration", ""]
        for _, _, base, lab, t_lines, s_lines in loops:
            out += emit(base, lab, t_lines, s_lines, "    ")
    return "\n".join(out).rstrip() + "\n"


def all_scripts(proposal, ipts=None):
    """[{block, file, script}] for every block with a standard holder; script is None for the others."""
    data = eqsans_data()
    out = []
    for i, block in enumerate(proposal["plan"]["blocks"]):
        name = f"run_{i + 1:02d}_{block['id']}.py"
        if block.get("holder") not in data["holders"]:
            out.append({"block": block["id"], "file": None, "script": None,
                        "note": "No standard holder is named for this loading, so no script is written. The local contact prepares it."})
        else:
            out.append({"block": block["id"], "file": name, "script": block_script(proposal, data, block, i, ipts)})
    return out


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("proposal")
    ap.add_argument("-o", "--output", help="folder for the scripts (default: next to the proposal)")
    ap.add_argument("--ipts", type=int, help="IPTS number, once the proposal has one")
    ap.add_argument("--write", action="store_true", help='also store the scripts in the proposal file as "run_scripts"')
    args = ap.parse_args()
    src = Path(args.proposal).resolve()
    proposal = load_json(src)
    out = Path(args.output).resolve() if args.output else src.parent
    out.mkdir(parents=True, exist_ok=True)
    scripts = all_scripts(proposal, args.ipts)
    for item in scripts:
        if item["script"] is None:
            print(f"block '{item['block']}': no standard holder named, no script written")
            continue
        (out / item["file"]).write_text(item["script"], encoding="utf-8", newline="\n")
        print("wrote", out / item["file"])
    if args.write:
        proposal["run_scripts"] = scripts
        save_json(src, proposal)
        print('stored the scripts in the proposal file as "run_scripts"')


if __name__ == "__main__":
    main()
