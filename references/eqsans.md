# EQ-SANS for planning

EQ-SANS (BL-6, Spallation Neutron Source) is a time-of-flight small-angle instrument. One setting
uses a band of wavelengths, so a single configuration covers a wide Q range. The numbers below are
in `data/eqsans.json`; the scripts read them from there.

## Configurations

A configuration is a detector distance and a minimum wavelength. Monochromatic mode is not offered
to general users yet; do not plan with it.

| Configuration | Q min (1/A) | Q max, edge / corner (1/A) | Use |
|---|---|---|---|
| 1.3 m / 2.5 A | 0.021 | 0.96 / 1.30 | high Q |
| 1.3 m / 1 A | 0.028 | 2.4 / 3.2 | highest Q, occasional |
| 2.5 m / 2.5 A | 0.012 | 0.52 / 0.73 | high to intermediate Q |
| 4 m / 2.5 A | 0.0077 | 0.33 / 0.46 | intermediate Q |
| 4 m / 10 A | 0.0035 | 0.082 / 0.116 | low Q |
| 4 m / 2.5 A, 30 Hz | 0.0035 | 0.33 / 0.46 | wide Q in one setting (frame skipping) |
| 8 m / 8 A | 0.0021 | 0.052 / 0.073 | lowest Q |
| 8 m / 10 A | 0.0018 | 0.041 / 0.058 | lowest Q |
| 8 m / 12 A | 0.0016 | 0.035 / 0.049 | lowest Q |
| 9 m / 15 A | 0.0018 | 0.025 / 0.035 | lowest Q |

Q min is the geometric edge of the beam stop; usable data start a little above it. Between the
edge and the corner value only part of the detector contributes, so statistics are poorer there.

Choosing:

- Take the fewest configurations that cover the needed range, with overlap between neighbours.
  Typical pairs: 4 m / 10 A with 2.5 m / 2.5 A (0.0035 to 0.5), 8 m / 10 A with 4 m / 2.5 A
  (0.002 to 0.33), 4 m / 2.5 A with 1.3 m / 2.5 A (0.008 to 1).
- Use the 30 Hz frame-skipping setting only when the configuration cannot be changed during the
  measurement: in situ and operando work, kinetics. It halves the flux in each band.
- Below about 0.002 1/A (structures beyond 300 nm) EQ-SANS ends; see `usans.md`.

## Counting

Runs are counted in proton charge (pc). At 2 MW about 5 pc accumulate in an hour; planning uses
1.8 MW (4.5 pc per hour). Counting time does not scale with flux: at long wavelength the flux is
far lower but samples scatter more, so use the table of practice, not flux ratios.

| Strength | What it looks like | High Q (1.3 m, 2.5 m at 2.5 A) | 4 m / 2.5 A | 4 m / 10 A | 8 m / 10 A |
|---|---|---|---|---|---|
| strong | concentrated or high-contrast: micelles above 1 wt% in D2O, nanoparticle dispersions, ordered phases, porous solids | 0.25 pc (3 min) | 0.5 | 0.8 (10 min) | 2 |
| medium | the typical sample of past experiments | 0.9 to 1.3 | 1.0 | 1.7 | 3 |
| weak | dilute solutions (a few mg/mL), low contrast, mostly H2O solvent | 2.5 (30 min) | 2.1 | 5 (40 min to 2 h) | 4 |
| very weak | searching for a very small signal | 20 pc or more per run: only the user states this, and the instrument scientist should be consulted | | | |

Decide the strength from contrast (difference of scattering length densities), concentration,
size of the scatterers and path length, and write the reason down.

Transmission depends on the configuration only: 0.15 pc at 2.5 A, 0.25 pc at 10 A with the Cd
slit, 0.01 pc at 10 A with the 5 mm slit. One transmission per sample, configuration and
temperature.

Every configuration starts with an empty-beam run, the Porasil standard (0.3 pc at most) and the
empty cell (like a medium sample). `estimate_time.py` adds these.

Overheads: 10 min for each change of configuration, 30 min at each temperature set point (never
plan less than 15), 15 min for each loading of the holder, and one buffer of 2 h for the
experiment.

### Whole days

Beamtime is given in whole days of 24 h. A plan of 28 h is neither a one-day nor a two-day
experiment: the user either gets one day and cannot finish, or two days and leaves most of the
second empty. So after `estimate_time.py`, shape the plan to a whole number of days, and tell
the user which way you went and what it cost.

- **A few hours over (up to about 6 h): trim to fit.** In order of least harm: count solvent
  backgrounds and strong scatterers less; measure the backgrounds that barely differ from each
  other once instead of for every sample; drop the configuration a blank does not need; reduce
  the number of loadings (each costs 15 min and its configuration changes); drop the least
  informative sample. Do not cut the buffer, and do not cut weak samples below the counting
  table.
- **Far from a boundary: fill the last day.** More statistics on the weak samples, a repeat,
  further concentrations or a temperature point, in that order of usefulness to the science.
- Say in the Experiment Plan that the plan fills the days requested.

The script prints a note when the total is within 6 h above a whole day or leaves 8 h or more of
the last day empty.

## Sample holders and cells

| Holder (id in the plan) | Positions | Cells | For | Temperature |
|---|---|---|---|---|
| banjo cell rack (`banjo_rack`) | 15 | quartz banjo cells | liquids and solutions | 10 to 60 C |
| titanium cell rack (`ti_rack`) | 10 | demountable titanium cells | powders, gels, pastes: anything that cannot be filled into a banjo cell | 10 to 60 C |
| Peltier block (`peltier`) | 12 | quartz banjo cells | liquids and solutions over a wide temperature range | -10 to 125 C |
| tumbler (`tumbler`) | 6 | rotating cells | samples that settle or cream while they are measured | ambient |

The banjo and titanium racks are the two inserts of the standard sample changer. Choose by the
form of the sample: a liquid that can be pipetted goes in a banjo cell; a gel made in place, a
paste, a powder or a film stack goes in a demountable titanium cell, which is opened, loaded and
closed. Use the Peltier block when the temperature goes outside 10 to 60 C or when many
temperature steps are planned; set points of 80 C and above need the chiller, which the run
script handles. Samples in different holders are different blocks.

The first loading gives three positions to the empty beam, Porasil and the empty cell. The
empty cell is of the kind the samples use (an empty titanium cell for a titanium rack).

Positions and the powder, gel and paste rule are the instrument scientist's; the temperature
ranges and the tumbler come from the beamline's script-assistant notes and should be confirmed
with the local contact when a plan sits near a limit.

Liquids go in quartz banjo cells. For a proposal, plan every sample of the same kind with a 1 mm
path length; whether a dilute sample would do better in 2 mm is not worth settling at this stage
and is not asked. Use another path length only when the user states one. Hydrogen-rich samples
(H2O, oils, hydrogenated polymers in bulk) have a high incoherent background and low
transmission: expect longer counting and never go thicker than 1 mm. Concentrated strong scatterers in thick cells scatter more than once; say so and
check it from the transmission.

Other environments exist (rheometer for RheoSANS, tensile stage, humidity, pressure, user cells).
This skill does not yet carry their limits. When the user needs one, record what they say, name it
in `sample_environment.eqsans_setup`, leave the block's `holder` null, put set-up time in
`plan.extra_hours` with the user's number, and tell them to confirm it with the instrument
scientist before submitting.

## What a plan must state

- the Q range needed and the length scales behind it
- the configurations and why those
- every sample with composition, concentration, solvent, cell and path length
- the temperatures or other conditions, as lists, not ranges
- the blocks, and the time table from `estimate_time.py`
