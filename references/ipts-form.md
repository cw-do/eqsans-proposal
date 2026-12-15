# What the IPTS submission form asks

The form (IPTS release 7.5, read December 2026) has these sections. `proposal.json` has a place
for every item; `validate.py` reports the ones still empty.

| Section | Items | Where in proposal.json |
|---|---|---|
| General Information | title (140 characters), proposal type, and yes/no questions: industry affiliation, fundamental research, intent to publish, publication restrictions, restricted-organisation collaboration, nuclear fuel cycle, nuclear material, student thesis, resubmission, continuing work | `proposal` |
| Instrument Selection | up to three instruments, each with facility, run cycle, days, instrument scientist contacted; for EQ-SANS: rheometer needed, alternative SANS instrument, bio-deuteration assistance | `instruments`, `instrument_options` |
| Funding/Research Areas | funding sources; one or two research areas as category and subcategory | `funding` |
| Sample Environment | temperature minimum, maximum and unit; magnetic field; high pressure; gas environment; equipment brought; a research description of cells and holders (4000 characters) | `sample_environment` |
| Samples | per sample: name (120), molecular formula with the whole composition, description, form, special requirements, CAS numbers, density, mass, number | `samples` |
| Safety | twelve yes/no questions; a chemical worksheet when other chemicals are brought | `safety` |
| Other Experiment Resources | CNMS characterization, CNMS chemical deuteration | `other_resources` |
| Team Members | name, e-mail, institution, institution role, role on the proposal | `team` |
| HFIR/SNS Publications | earlier publications of the team from these facilities, or a statement that there are none | `publications` |
| Statement of Research | abstract (2000 characters) and the PDF | `narrative` |

The form has no place for configurations, per-sample counting, path lengths, or lists of
concentrations and temperatures. Those live in `plan` and in the Statement of Research.

Most items are choices from a list (check boxes, radio buttons, drop-down lists). The lists are
the `enum`s of the schema, read from the form itself. For every such item, go down the list and
judge which choices apply to this experiment; the user confirms or corrects the ticked boxes.

## Who answers what

Ask the user (never guess):

- proposal type. The user chooses it. Discretionary Time also needs a category; Mail In asks
  whether the samples exist now
- the run cycle, and whether an instrument scientist was contacted
- funding sources
- every yes/no question of General Information. Most proposals answer the same way (fundamental
  research yes, intent to publish yes, the rest no), so offer that pattern as a single question
  ("Is all of the following true for this work? ...") instead of ten
- student thesis: if yes, a paragraph on earlier neutron work and why the experiment is central
- team members with e-mail, institution and institution role; exactly one PI
- earlier HFIR/SNS publications of the team, or that there are none
- whether equipment is brought, and the sample mass if the usual value does not apply
- CNMS characterization and deuteration requests

Decide and show, then let the user correct:

- research area: for soft matter almost always "Polymer Science: Soft Matter and Polymers";
  otherwise the closest category and subcategory of the schema's list
- rheometer: yes only if the plan uses it
- alternative SANS instrument: "CG-2 GP-SANS" when the Q range fits a reactor SANS (roughly
  0.001 to 0.7 1/A with several settings) and the experiment does not depend on time of flight
  or an EQ-SANS-only environment; "CG-3 Bio-SANS" for biological solutions; otherwise
  "No Alternative Instrument". The Choice of Instrument text must say the same
- bio-deuteration assistance: no unless the user asks for it
- temperature range: the lowest and highest set point of the plan
- magnetic field, high pressure, gas environment: no unless the science needs them
- the research description: cells, path lengths, holder, temperatures and what is done, written
  from the plan
- sample form (Liquid, Polymer, Nanomaterials, Powder, Thin Film, ...) and special requirements
  (None unless storage conditions are stated)
- samples that are one series (a concentration or contrast series of the same components) share
  an `ipts_group` and are entered as one row with its count; unrelated materials are separate rows.
  One row has one container, one disposition and one exposure answer, so samples in different
  cells belong to different groups

Propose with a reason, and have the user confirm each one: the hazards of every sample and the
twelve safety answers. Do the hazard review of `references/safety.md` first; every answer is one
of the form's choices. Look in the science for organic solvents and other hazardous liquids, nanomaterials (anything with a dimension between 1 and 100 nm that is not bound in a
matrix), chemicals brought besides the samples, pressure cells or gas systems, electrical
equipment the user brings, biological material, radioactive or heavy elements (atomic number
above 82), gadolinium above 100 mg, beryllium, lasers, controlled substances. A yes needs detail
in `safety.details` and usually a sentence in the research description.

Left to the user in IPTS, never in the file: the acknowledgement of the DOE Office of Science
reporting statement, the export-control agreement, and citizenship and phone number of people new
to IPTS.

## The sample rows and their molecular formula

IPTS wants few sample rows, each with the whole composition. Work both out yourself; the user
should not have to.

**Grouping.** Samples that are one series (the same components in different amounts: a
concentration series, a contrast series in one solvent pair) are one IPTS row: give them the same
`ipts_group`, a group name that says what the series is ("Gold nanorods in PEGDA hydrogel, 17 %
D2O"), and the row's "Total Number" becomes the number of members. Different materials, different
cells or different hazards are different rows. Solvent backgrounds are one row of their own.

**Molecular formula.** The form's field is "Molecular Formula and Quantities (weight or
thickness) of each component". Fill `formula` with the **chemical formula of every component**
and its amount, solvent included. Look the formulas up or derive them from the names the user
gave; do not leave a trade name or an abbreviation alone. Write a polymer as its repeat unit with
n, and name the end groups or cross-linker when they matter. Give isotopes explicitly (D2O, not
"heavy water").

| The user says | Write |
|---|---|
| PEGDA 6 kDa, 10 wt% | poly(ethylene glycol) diacrylate CH2=CHCO-(OCH2CH2)n-OCOCH=CH2, n about 135, 10 wt% |
| gold nanorods with PEG-SH | Au (nanorods 10 x 100 nm), surface HS-(CH2CH2O)n-CH3 |
| 83:17 H2O/D2O | H2O 83 vol%, D2O 17 vol% |
| 0.5 M NaCl in D2O | NaCl 0.5 mol/L in D2O |
| PNIPAM | poly(N-isopropylacrylamide) (C6H11NO)n |

Members of one group carry **the same formula string**, written for the series with its range
("Au 0 to 1.0 vol%"), so that the row shows the composition once. Put what distinguishes a
member in its `name` and `description`. Add CAS numbers in `cas_numbers` when you know them with
certainty; never guess one.

Tell the user in the table of decisions how the samples were grouped and which formulas you
wrote, so that a wrong formula is caught.

## Per-sample items required at confirmation

Once a proposal is approved, Confirm Proposals asks for every sample, as required fields: sample
mass, disposition, container, whether it was exposed to a neutron beam before, and hazards (next
to formula, description, form and special requirements, which the submission form already has).
`proposal.json` requires them from the start, so that confirming needs nothing new. Density is
optional.

| Item | How to fill it |
|---|---|
| `mass`, `mass_unit` | The mass of one sample. Propose the usual value and show it: 0.5 to 1 g for a sample in an ordinary SANS cell, about 10 g for a sample loaded in the rheometer. For a solution it is the mass of the whole sample in its cell. A series entered as one row still gives the mass of one member |
| `confirmation.disposition` | Default "Dispose of as Radioactive Waste". If the user wants the samples back: "Ship to the User’s requested destination" |
| `confirmation.container` | From the IPTS list in the schema. Banjo cells are "Banjo Cell 01", "02", "05", "10" by path length in mm; use "Banjo Cell 01" unless the user says otherwise. Powders, gels and pastes in demountable titanium cells are "Titanium Cell". Other cells have their own entries ("Flow Cell", "Pressure Cell", "Quartz Cuvette not banjo", "Other", ...) |
| `confirmation.exposed_to_beam_before` | Default no; yes only for material that was measured with neutrons before |
| `confirmation.hazards` | A safety answer, chosen from the form's list. It is the union of the classes that the hazard review (`references/safety.md`, `safety.hazard_review`) found for the chemicals of the sample, solvent included, or "None" when every one of them is harmless. The user confirms it. `validate.py` refuses a sample whose hazards differ from its review |

Record the defaults you used in `provenance` (for all samples at once with a path such as
`samples[*].confirmation.disposition`) and include them in the table of decisions you show.
