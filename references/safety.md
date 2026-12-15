# The hazard review

Every proposal gets a hazard review before it is called complete. The instrument scientist and
the facility's safety staff read the proposal for exactly this, and a sample whose hazards were
not declared is turned back at the feasibility review or, worse, at the beamline.

This skill carries no table of chemicals. **You find the classification yourself, from a source,
for every chemical, and you record the source.** The scripts only check that the review exists
and that the rest of the file agrees with it.

## What to do

1. **List every chemical of every sample.** The solute, the solvent, the co-solvent, salts,
   buffers, surfactants, initiators, residual monomer, stabilisers, the coating of a particle.
   Solvents are the usual miss: an organic or fluorinated solvent is most of the sample by mass.
   A deuterated chemical has the hazards of its hydrogenated form. Then add what is brought
   besides the samples (solvent for dilution or rinsing, stock solutions).
2. **Look each one up.** In this order of preference: the safety data sheet (SDS) of the
   supplier's product; a chemical database that gives the GHS classification (PubChem's safety
   section, the ECHA substance information); the supplier's product page; an encyclopedia
   article with a hazard box. Read the GHS hazard statements (H-codes), the signal word, the
   boiling point and the flash point. When you cannot reach a source, you may use what you know,
   and you say so: `source_type: "agent knowledge"`. The validator then asks the user to check
   that entry against the SDS. Never invent a CAS number, an H-code or an address.
3. **Translate to the IPTS hazard classes.** The form offers a fixed list (the enum of
   `confirmation.hazards` in the schema). The usual correspondence:

   | The source says | IPTS class |
   |---|---|
   | flammable or combustible liquid or solid (H224 to H228) | Combustible / Flammable |
   | fatal, toxic or harmful if swallowed, on skin, inhaled (H300 to H332) | Acute Toxin |
   | skin corrosion, serious eye damage (H314, H318) | Corrosive |
   | skin, eye or respiratory irritation (H315, H319, H335) | Irritant |
   | may cause or suspected of causing cancer (H350, H351) | Carcinogen |
   | may damage or suspected of damaging fertility or the unborn child (H360, H361) | Reproductive Toxin |
   | allergic skin reaction (H317) / asthma or breathing difficulties (H334) | Skin Sensitizer / Respiratory Sensitizer |
   | oxidizer (H270 to H272) | Oxidizer |
   | in contact with water releases flammable gas (H260, H261) | Water-Reactive |
   | catches fire in air (H250) | Pyrophoric |
   | organic peroxide, self-reactive, self-heating (H240 to H252) | Organic Peroxide / Self-Heating / Self-Reactive |
   | a free particle with a dimension between 1 and 100 nm, not bound in a matrix | Unbound Engineered Nanomaterial |
   | a hazard the list has no word for (mutagen, organ damage on repeated exposure) | Other, and say which in `basis` |

   Then go down the form's list for each sample row, class by class, all twenty of them, and
   decide for each whether it applies. The list is a checklist, not a menu: the question is
   not "which word fits my solvent" but "is this sample an acute toxin, biological, a
   carcinogen, flammable, ..." in turn. `safety_review.py` prints the list with the boxes
   ticked for every row, which is what the user will tick in IPTS.
4. **Judge the sample as it is loaded.** The classes of a neat solvent apply to a solution in
   that solvent. An acid, base, salt or surfactant at low concentration may fall below its
   classification: decide, and write the reason and the concentration in `basis`. When in doubt
   keep the class. Declaring too much costs nothing; declaring too little costs the experiment.
5. **Think about the measurement, not only the bottle.**
   - *Volatility.* A liquid that boils below about 70 C leaves an unsealed cell during a run and
     builds pressure when a sealed cell is warmed. Record `boiling_point_c`. Keep every set
     point well below it (the validator stops a set point at or above it) and ask for sealed
     cells.
   - *The cell.* Quartz withstands organic solvents and most acids, but not hydrofluoric acid
     or hot strong base. Elastomer O-rings and plastic stoppers swell or dissolve in many
     organic solvents, and strong solvents for polymers attack them too. You do not know which
     seals the instrument's cells have: write the question for the instrument scientist in
     `cell_compatibility`, and put it in `plan.feasibility_notes`.
   - *Loading.* Toxic, corrosive or volatile liquids are loaded in a fume hood. Say so, with
     the glove material the source recommends (thin nitrile does not hold many chlorinated
     solvents) and the eye protection. That text goes in `controls`.
   - *Amount.* The volume in one cell times the number of cells, and the size of the bottles
     brought. Small amounts are themselves a control.
6. **Record it** in `safety.hazard_review`, one entry per chemical: `chemical` (full name),
   `aliases` (the abbreviations the text uses), `formula`, `cas`, `in_samples`, `amount`,
   `hazards`, `basis`, `source_type`, `source`, `boiling_point_c`, `flash_point_c`, `controls`,
   `cell_compatibility`. Harmless components are entered too, with `["None"]`: water, D2O, a
   polymer that is not classified. An empty review cannot be told from one that was not done.
7. **Carry it through the file.**
   - `samples[].confirmation.hazards` of each sample is the union of the classes of its
     chemicals. Samples with different hazards are different IPTS rows.
   - `safety.answers`: chemicals brought besides the samples make `additional_chemicals` yes
     and need a row each in `safety.chemicals` (name, bottle size, state, hazards, controls,
     glove material). Check the other eleven against the review as well: pressure (a sealed
     volatile liquid that is heated), heavy elements, gadolinium, beryllium, biological
     material, compressed gas, controlled substances.
   - `safety.flags`: one line for everything the user or the instrument scientist must look
     at.
   - `narrative.safety_considerations` names every hazardous chemical, its classes and the
     control. "Standard precautions will be taken" is not a safety section.
   - `sample_environment.research_description` says how the hazardous samples are contained.
8. **Show the user.** Run `python scripts/safety_review.py proposal.json` and show the table.
   The user confirms the hazards of the samples and each of the twelve answers. Until then the
   validator reports them as missing. You propose with evidence; you do not confirm for them.

## Every answer is one of the form's choices

IPTS does not take free words for these items. What you find in a source is translated into the
choices the form offers, and the schema accepts nothing else.

| Item | Choices |
|---|---|
| Hazard(s) of a sample and of a worksheet chemical | the twenty classes of `confirmation.hazards` in the schema, "None" and "Other" among them. "Other" needs the hazard in words (`hazard_other` on the worksheet; for a sample, in `basis` and in the Safety Considerations) |
| The twelve Safety questions | yes or no |
| Worksheet: State | Gas, Liquid, Solid |
| Worksheet: Unit of the bottle size | Gram, Killogram, Liter, MilliLiter (the form's spelling) |
| Worksheet: PPE/Engineering Controls | Additional Eye/Face Protection - Goggles, Face shield, etc; Chemical Apron; Double Glove; Glove Box - inert atmosphere; Hood - Good Ventilation; Lab Coat; Small volumes/amounts; Static Mat; Other Controls (then `ppe_other`, 500 characters) |
| Worksheet: Glove Material | Butol (butyl), Cryo, Heat Resistant, Leather/Cutting, Neoprene, Nitrile |
| Container, Disposition | the lists of `confirmation` in the schema |

When the right answer is not among the choices (the glove the source recommends is a laminate
film, the hazard is a mutagen), take the nearest choice or "Other", and put the exact words in
`controls`, `ppe_other` and the Safety Considerations. `basis`, `source`, `controls` and
`cell_compatibility` of the review are your working notes behind the choices; the form sees the
choices.

## When the review finds a problem

Say it as a feasibility problem with an alternative, as for any other: a less hazardous solvent
that does the same science, a lower temperature, a smaller volume (a thinner cell), a sealed
cell. Do not drop a hazardous sample silently and do not play the hazard down. If the proposal
depends on something unusual (hydrofluoric acid, a pyrophoric or water-reactive material, a
highly toxic liquid, heating a volatile solvent), tell the user to talk to the instrument
scientist before submitting, and record that in `safety.flags`.

## Starting from an existing draft

A draft's safety section is usually one sentence. Do the review from the samples, not from that
sentence: compare what the draft declares with what the sources say, and tell the user what the
draft left out.

## What you do not do

You do not answer for the user, you do not decide that a hazard is acceptable, and you do not
write that a procedure is approved. The facility's safety review decides. Your work is that
nothing in the samples reaches that review undeclared.
