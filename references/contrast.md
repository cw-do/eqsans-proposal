# Neutron contrast

SANS intensity comes from differences in **neutron** scattering length density (SLD). It is not
the electron density that X-rays see. Do not carry a judgement over from SAXS: a system with good
X-ray contrast can be nearly invisible to neutrons and the reverse, and hydrogen and deuterium,
which X-rays cannot tell apart, differ more than almost any two elements. Every contrast argument
in an EQ-SANS proposal is made with neutron SLDs.

Always compute, never recall: `python scripts/sld.py "<formula>" --density <g/cm3> --in <medium>`.
The script does the arithmetic from scattering lengths. Its two inputs are yours to find: the
chemical formula (of the molecule or the repeat unit, with D written for deuterium) and the mass
density. Take them from a source you can name: the supplier's data sheet, a handbook, a chemical
database, a publication, or the user's own measurement. Record the source in
`samples[].contrast.sources`, and write "agent knowledge" when you did not look it up, so that
the user knows which numbers to check. For a deuterated solvent use the density of the
deuterated liquid, not of the hydrogenated one. `python scripts/sld.py --table` lists a few
common materials to orient by; it is not the source of a number in a proposal for anything
outside that list.

## Values to orient by (1e-6 1/A^2, from the script)

| Material | SLD | | Material | SLD |
|---|---|---|---|---|
| H2O | -0.56 | | D2O | 6.37 |
| toluene | 0.94 | | toluene-d8 | 5.66 |
| cyclohexane | -0.28 | | cyclohexane-d12 | 6.70 |
| THF | 0.18 | | THF-d8 | 6.35 |
| DMSO | -0.04 | | DMSO-d6 | 5.28 |
| polystyrene | 1.41 | | polystyrene-d8 | 6.46 |
| PEO / PEG | 0.64 | | PMMA | 1.07 |
| PPO | 0.34 | | PDMS | 0.06 |
| polyethylene | -0.33 | | silica (amorphous) | 3.47 |
| gold | 4.51 | | diamond | 11.70 |

Hydrogenated organic matter sits near 0 to 1.5; deuterated solvents and polymers near 5 to 7;
most inorganic particles between 2.5 and 7.

## What to work out for every proposal

1. **What scatters against what.** Name the scatterer (particle, micelle core, polymer coil,
   pore, one block of a copolymer) and the medium. For more than two components, do it for each
   pair that matters.
2. **The SLDs and the contrast** delta rho = SLD(scatterer) - SLD(medium). Intensity goes with
   its square. Record them in `samples[].contrast` with the assumptions (density used,
   deuteration level, exchange) and the sources of formula and density.
3. **Whether it is enough.** Use I(0) = phi (1 - phi) V (delta rho)^2 for a first estimate
   (`--fraction` and `--radius` of the script) and compare it with the flat background of the
   medium. This estimate is the low-Q limit for non-interacting spheres. It tells you the order
   of magnitude, and it tells you when a signal will sit under the background.
4. **The solvent.** A hydrogenated solute is measured in a deuterated solvent whenever chemistry
   allows: the contrast is high and the incoherent background is low. H2O gives a flat background
   of about 1 1/cm, D2O about 0.05 1/cm. A sample in H2O-rich solvent needs a good reason
   (contrast matching, or the science requires H2O), a 1 mm path, and longer counting.
5. **Feed it into the plan.** Contrast, volume fraction and size together justify the scattering
   strength of each sample. Say so in `strength_basis`.

Rough guide for the strength (a starting point; the counting table in `eqsans.md` is the rule):
an estimated I(0) well above 10 1/cm in a deuterated medium is a strong scatterer; around 1 1/cm
is typical; a signal comparable to the background of its medium or below is weak, and one far
below it is the very weak case the user must own.

## Advice to give

- **Contrast too small** (below about 1e-6 1/A^2): the experiment will cost far more time than
  planned or fail. Propose a deuterated solvent, a different H/D mixture, or deuterated material.
- **Contrast matching.** A component disappears when the medium has its SLD. For water the
  matching D2O fraction is (SLD - SLD_H2O) / (SLD_D2O - SLD_H2O); the script prints it. Typical:
  PEO about 17 %, polystyrene about 28 %, silica about 58 % D2O. Components with an SLD above
  D2O (diamond, deuterated polymers) or below H2O cannot be matched by water mixtures. A matched
  sample is by construction a weak scatterer with a high background when the mixture is
  H2O-rich: plan it as weak.
- **Contrast variation.** For core-shell particles, block copolymers, composites and complexes,
  two or three contrasts separate the parts. Each contrast is a separate sample with its own
  background.
- **Deuterium labelling.** When two components have nearly the same SLD (two hydrogenated
  polymers in a blend, a polymer in a hydrogenated matrix) the only route is deuterating one of
  them. Ask whether deuterated material exists or can be made; CNMS chemical deuteration and
  bio-deuteration are items on the form.
- **Exchange.** Hydrogens on OH, NH and COOH exchange with D2O, which raises the SLD of the
  solute and shifts match points. Proteins, polysaccharides, polyelectrolytes and hydrogels are
  affected. State the assumption.
- **Density.** The SLD scales with mass density. A swollen polymer shell, a hydrated corona or a
  porous particle has a lower effective SLD than the bulk material; say which density was used.
- **Absorbers and odd nuclei.** Samples with much boron, cadmium, gadolinium or lithium absorb
  neutrons; samples with much hydrogen, chlorine or vanadium add incoherent background. Flag
  them, and for gadolinium see the Safety page.

## In the Statement of Research

Choice of Instrument or Experiment Plan should give the SLDs of the components, the contrast of
each sample or contrast condition, and one sentence on why the signal is measurable in the
counting time. Reviewers and the instrument scientist look for exactly this.
