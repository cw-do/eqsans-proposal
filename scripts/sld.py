"""Neutron scattering length density (SLD), contrast, and what it means for a SANS measurement.

SANS sees differences in *neutron* SLD, which has nothing to do with the electron density that X-rays see:
hydrogen and deuterium differ strongly, so a hydrogenated material in D2O has high contrast and the same
material in H2O often has little. This script does the arithmetic so that it is not done from memory.

  python sld.py "C2H4O" --density 1.13
        SLD of a material from its formula (per repeat unit or molecule) and mass density in g/cm3.
        Deuterium is written D. Parentheses and decimals are allowed: "(C8H8)0.5(C8D8)0.5", "SiO2".

  python sld.py "C8H8" --density 1.05 --in D2O
  python sld.py "C8H8" --density 1.05 --in "C7D8" --in-density 0.943
        contrast against a medium, and the H2O/D2O mixture that would match the material

  python sld.py "C" --density 3.51 --in "H2O:0.85,D2O:0.15" --fraction 0.01 --radius 225
        also the forward scattering I(0) = phi * V * (delta rho)^2 of spheres of that radius (in Angstrom)
        at that volume fraction, next to the incoherent background of the medium

  python sld.py --table          SLDs of common solvents, polymers and particles

Scattering lengths are the bound coherent values of Sears, Neutron News 3 (1992) 26, in fm.
Limits: labile hydrogens (OH, NH, COOH) exchange with D2O and raise the SLD of the solute; the density of a
polymer in solution or of a hydrated shell is not its bulk density. State such assumptions in the proposal.
"""
import argparse
import math
import re
import sys

N_A = 6.02214076e23
# element: (bound coherent scattering length in fm, molar mass in g/mol, incoherent cross-section in barn)
ELEMENTS = {
    "H": (-3.7390, 1.008, 80.26), "D": (6.671, 2.014, 2.05), "Li": (-1.90, 6.94, 0.92), "B": (5.30, 10.81, 1.70),
    "C": (6.6460, 12.011, 0.001), "N": (9.36, 14.007, 0.50), "O": (5.803, 15.999, 0.0008), "F": (5.654, 18.998, 0.0008),
    "Na": (3.63, 22.990, 1.62), "Mg": (5.375, 24.305, 0.08), "Al": (3.449, 26.982, 0.0082), "Si": (4.1491, 28.085, 0.004),
    "P": (5.13, 30.974, 0.005), "S": (2.847, 32.06, 0.007), "Cl": (9.5770, 35.45, 5.3), "K": (3.67, 39.098, 0.27),
    "Ca": (4.70, 40.078, 0.05), "Ti": (-3.438, 47.867, 2.87), "V": (-0.3824, 50.942, 5.08), "Cr": (3.635, 51.996, 1.83),
    "Mn": (-3.73, 54.938, 0.40), "Fe": (9.45, 55.845, 0.40), "Co": (2.49, 58.933, 4.8), "Ni": (10.3, 58.693, 5.2),
    "Cu": (7.718, 63.546, 0.55), "Zn": (5.680, 65.38, 0.077), "Ge": (8.185, 72.630, 0.18), "Se": (7.970, 78.971, 0.32),
    "Br": (6.795, 79.904, 0.10), "Sr": (7.02, 87.62, 0.06), "Zr": (7.16, 91.224, 0.02), "Nb": (7.054, 92.906, 0.0024),
    "Mo": (6.715, 95.95, 0.04), "Ag": (5.922, 107.868, 0.58), "Sn": (6.225, 118.710, 0.022), "I": (5.28, 126.904, 0.31),
    "Cs": (5.42, 132.905, 0.21), "Ba": (5.07, 137.327, 0.15), "Ce": (4.84, 140.116, 0.001), "W": (4.86, 183.84, 1.63),
    "Pt": (9.60, 195.084, 0.13), "Au": (7.63, 196.967, 0.43), "Pb": (9.405, 207.2, 0.003),
}
# name: (formula, density g/cm3). Densities near room temperature; polymers as bulk.
MATERIALS = {
    "H2O": ("H2O", 0.997), "D2O": ("D2O", 1.107),
    "toluene": ("C7H8", 0.867), "toluene-d8": ("C7D8", 0.943), "cyclohexane": ("C6H12", 0.779), "cyclohexane-d12": ("C6D12", 0.893),
    "THF": ("C4H8O", 0.889), "THF-d8": ("C4D8O", 0.985), "chloroform": ("CHCl3", 1.489), "chloroform-d": ("CDCl3", 1.500),
    "DMSO": ("C2H6OS", 1.100), "DMSO-d6": ("C2D6OS", 1.190), "ethanol": ("C2H6O", 0.789), "methanol-d4": ("CD4O", 0.888),
    "polystyrene": ("C8H8", 1.05), "polystyrene-d8": ("C8D8", 1.13), "PEO / PEG": ("C2H4O", 1.13), "PPO": ("C3H6O", 1.00),
    "PMMA": ("C5H8O2", 1.19), "PDMS": ("C2H6OSi", 0.97), "polyethylene": ("CH2", 0.92), "polybutadiene": ("C4H6", 0.90),
    "silica (amorphous)": ("SiO2", 2.20), "diamond": ("C", 3.51), "gold": ("Au", 19.32), "titania (rutile)": ("TiO2", 4.23),
    "iron oxide (magnetite)": ("Fe3O4", 5.17), "SDS (surfactant)": ("C12H25NaO4S", 1.01),
}


def parse(formula):
    """'(C8H8)0.5(C8D8)0.5' -> {'C': 8.0, 'H': 4.0, 'D': 4.0}"""
    tokens = re.findall(r"([A-Z][a-z]?|\(|\)|\d+\.?\d*|\.\d+)", formula.replace(" ", ""))
    if "".join(tokens) != formula.replace(" ", ""):
        raise ValueError(f"cannot read the formula '{formula}'")
    stack = [{}]
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        number = float(tokens[i + 1]) if i + 1 < len(tokens) and re.match(r"^[\d.]", tokens[i + 1]) else None
        if tok == "(":
            stack.append({})
        elif tok == ")":
            group = stack.pop()
            for el, n in group.items():
                stack[-1][el] = stack[-1].get(el, 0) + n * (number or 1)
        elif re.match(r"^[A-Z]", tok):
            if tok not in ELEMENTS:
                raise ValueError(f"element '{tok}' is not in the table of this script")
            stack[-1][tok] = stack[-1].get(tok, 0) + (number or 1)
        else:
            raise ValueError(f"unexpected number in '{formula}'")
        i += 2 if number is not None and tok != "(" else 1
    if len(stack) != 1:
        raise ValueError(f"unbalanced parentheses in '{formula}'")
    return stack[0]


def sld(formula, density):
    """(SLD in 1e-6 1/A^2, incoherent background in 1/cm per steradian) of a material.

    The background is the bound-atom incoherent cross-section per volume divided by 4 pi. It is a lower
    estimate: hydrogen-rich liquids measure higher (multiple and inelastic scattering), H2O about 1 1/cm."""
    atoms = parse(formula)
    molar = sum(ELEMENTS[el][1] * n for el, n in atoms.items())
    number_density = density * N_A / molar                      # formula units per cm3
    b = sum(ELEMENTS[el][0] * n for el, n in atoms.items())      # fm
    incoherent = sum(ELEMENTS[el][2] * n for el, n in atoms.items()) * 1e-24 * number_density / (4 * math.pi)
    return b * 1e-13 * number_density * 1e-16 * 1e6, incoherent


def resolve(text, density=None):
    """A material name, a formula with a density, or a volume mixture 'H2O:0.85,D2O:0.15' -> (sld, incoherent, label)."""
    if ":" in text:
        total, rho, inc, parts = 0.0, 0.0, 0.0, []
        for item in text.split(","):
            name, frac = item.split(":")
            s, i, _ = resolve(name.strip())
            rho, inc, total = rho + s * float(frac), inc + i * float(frac), total + float(frac)
            parts.append(f"{float(frac):g} {name.strip()}")
        if abs(total - 1) > 1e-6:
            raise ValueError("volume fractions of the mixture must add up to 1")
        return rho, inc, " + ".join(parts)
    if text in MATERIALS and density is None:
        formula, density = MATERIALS[text]
        return (*sld(formula, density), f"{text} ({formula}, {density} g/cm3)")
    if density is None:
        raise ValueError(f"'{text}' is not a named material: give its density")
    return (*sld(text, density), f"{text}, {density} g/cm3")


def table():
    lines = ["| Material | Formula | Density (g/cm3) | SLD (1e-6 1/A^2) |", "|---|---|---|---|"]
    for name, (formula, density) in MATERIALS.items():
        lines.append(f"| {name} | {formula} | {density} | {sld(formula, density)[0]:.2f} |")
    return "\n".join(lines)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("material", nargs="?", help="formula, or a name from --table")
    ap.add_argument("--density", type=float, help="mass density of the material, g/cm3")
    ap.add_argument("--in", dest="medium", help="the medium: a name, a formula (with --in-density), or a mixture 'H2O:0.85,D2O:0.15'")
    ap.add_argument("--in-density", type=float)
    ap.add_argument("--fraction", type=float, help="volume fraction of the scatterers, for the I(0) estimate")
    ap.add_argument("--radius", type=float, help="radius of the scatterers in Angstrom, for the I(0) estimate")
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()
    if args.table:
        print(table())
        return
    if not args.material:
        ap.error("give a material, or --table")
    try:
        rho, _, label = resolve(args.material, args.density)
        print(f"{label}: SLD = {rho:.3f} e-6 1/A^2")
        h2o, d2o = sld(*MATERIALS["H2O"])[0], sld(*MATERIALS["D2O"])[0]
        match = (rho - h2o) / (d2o - h2o)
        if 0 <= match <= 1:
            print(f"matched by water with {100 * match:.0f} vol% D2O (ignoring H/D exchange of labile hydrogens)")
        else:
            print("cannot be matched by any H2O/D2O mixture" + (" (SLD above D2O)" if match > 1 else " (SLD below H2O)"))
        if args.medium:
            rho_m, inc_m, label_m = resolve(args.medium, args.in_density)
            delta = rho - rho_m
            print(f"medium {label_m}: SLD = {rho_m:.3f} e-6 1/A^2, incoherent background at least {inc_m:.3f} 1/cm")
            print(f"contrast: delta rho = {delta:+.3f} e-6 1/A^2, (delta rho)^2 = {delta * delta:.2f} e-12 1/A^4")
            if args.fraction and args.radius:
                volume = 4.0 / 3.0 * math.pi * args.radius ** 3
                i0 = args.fraction * (1 - args.fraction) * volume * (delta * 1e-6) ** 2 * 1e8
                print(f"spheres of radius {args.radius:g} A at volume fraction {args.fraction:g}: I(0) about {i0:.3g} 1/cm, "
                      f"{i0 / inc_m:.3g} times that background" if inc_m > 0 else f"I(0) about {i0:.3g} 1/cm")
                print("I(0) is the low-Q limit for non-interacting spheres; at higher Q the signal falls and the flat background remains.")
    except ValueError as err:
        sys.exit(f"error: {err}")


if __name__ == "__main__":
    main()
