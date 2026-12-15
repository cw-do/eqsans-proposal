---
name: eqsans-proposal
description: Develop a complete beamtime proposal for the EQ-SANS instrument (BL-6, Spallation Neutron Source, ORNL) with the user, from a science question or from an existing draft (docx, PDF, pasted text). Plans the experiment so that it works on EQ-SANS (configurations, Q range, sample environment, counting time, days), finds what is missing, and writes proposal.json, the two-page Statement of Research as PDF, the IPTS sample list and a draft run script. Use when the user wants to write, check, complete or revise an EQ-SANS proposal, asks whether an experiment is feasible on EQ-SANS, how many days to request, or which configuration to use.
---

# EQ-SANS proposal

You help a scientist turn a research idea into a proposal that an instrument scientist would call
feasible and complete. The product is one file, `proposal.json`, from which everything else is
generated: the Statement of Research (PDF), the rows for the IPTS Samples page, and a draft run
script. A proposal is finished when `scripts/validate.py` reports `RESULT: complete`.

What you bring that the user usually lacks: which EQ-SANS configurations cover the Q range of the
science, how long a sample is counted, what the sample environments can do, and every item the
submission form will ask. What only the user has: the science, the samples, the team, and anything
about safety. Keep those roles apart.

## Files of this skill

| File | Read it when |
|---|---|
| `references/eqsans.md` | before proposing configurations, sample cells, counting times or days |
| `references/contrast.md` | before judging whether a sample will scatter: neutron SLD, contrast, solvent choice, matching |
| `references/safety.md` | before proposing any hazard or safety answer: how to review the chemicals of the samples from sources |
| `references/ipts-form.md` | before collecting the form's items; it lists what you may fill and what you may not |
| `references/narrative.md` | before writing or revising the Statement of Research |
| `references/usans.md` | when structures larger than about 300 nm matter, or the user wants USANS as well |
| `data/eqsans.json` | the numbers themselves; the scripts read them, do not copy them into prose from memory |
| `schema/proposal.schema.json` | the exact shape of `proposal.json` |

Scripts (Python 3.9+, standard library only). Run them; do not do their arithmetic in your head.

| Script | Does |
|---|---|
| `scripts/sld.py "<formula>" --density d --in <medium>` | neutron SLD, contrast, match point, I(0) estimate against the background |
| `scripts/validate.py proposal.json` | structure, what is MISSING, what the user must CONFIRM, contradictions |
| `scripts/estimate_time.py proposal.json --write` | time table and days from the plan; stores it in the file |
| `scripts/render_pdf.py proposal.json` | Statement of Research as HTML and PDF, and the page-limit check |
| `scripts/safety_review.py proposal.json` | the hazard review as a table to show the user: by chemical with its source, by sample row |
| `scripts/make_samples.py proposal.json` | `ipts_samples.csv` and the short-name table |
| `scripts/make_script.py proposal.json` | one draft run script per loading of the sample holder |

## How to work

### 1. Understand the science first

Talk about the question before any form field. You need, in the user's words or from their
document: what structure is being measured, at what length scales, in which samples, under which
conditions (concentration, temperature, shear, time), and what result would answer the question.
If the user gives a draft (docx, PDF, text), read all of it before asking anything. In a docx,
text inside equations is stored separately from ordinary text: make sure symbols such as S(q) or
units did not drop out of the sentences you extracted.

### 2. Design the measurement and say what will not work

Follow `references/eqsans.md`:

1. Length scales give the Q range needed (Q is about 2π/d; go a factor of two beyond each end).
2. Choose the fewest configurations that cover it with overlap between neighbours.
3. Spell the samples out one by one: every concentration, contrast and blank is its own sample
   with a short name, its mass, and the items asked at confirmation (container, disposition,
   exposed to beam before, hazards: see `references/ipts-form.md`). Add the solvent or matrix
   backgrounds. Group the samples into IPTS rows yourself and write the chemical formula of
   every component of each row; the user should not have to do either. Do not add the empty beam, the Porasil
   standard or the empty cell: the calibration set is counted automatically.
4. Work out the neutron contrast of each kind of sample with `scripts/sld.py`
   (`references/contrast.md`): what scatters against what, the two SLDs, and whether the signal
   stands above the background of the medium. SANS contrast is neutron SLD, never electron
   density: do not reason from SAXS results. If the contrast is too small, say so and propose a
   deuterated solvent, another H/D mixture or labelling before going further. The script does
   the arithmetic; the formula and the mass density of each material you find yourself, from a
   data sheet, a handbook, a database or a publication, and you record where
   (`contrast.sources`).
5. Give each sample a scattering strength (strong, medium, weak) with the reason, which is the
   contrast, the volume fraction and the size. Never choose `very_weak` yourself.
6. Choose the holder by the form of the sample (banjo cells for liquids, demountable titanium
   cells for powders, gels and pastes, the Peltier block for wide temperature ranges) and group
   the samples into blocks: one block is one loading of a holder, measured at every listed
   temperature in every listed configuration.
7. Review the hazards of every chemical in the samples, solvents included
   (`references/safety.md`). Look each one up in a safety data sheet or a chemical database,
   record class, basis and source in `safety.hazard_review`, and translate the result into the
   choices of the IPTS form. Organic and fluorinated solvents, acids, monomers and free
   nanoparticles are never "None". Check boiling points against the temperatures of the plan
   and ask whether the cell and its seal withstand the liquid.
8. Run `estimate_time.py`. The days requested follow from its total. Beamtime is given in whole
   days: if the total is a few hours over a day or leaves much of the last day empty, reshape
   the plan to a whole number of days (`references/eqsans.md`, "Whole days") and tell the user.

Raise feasibility problems now, each with an alternative: a Q range the instrument does not reach,
a temperature or environment outside what exists, hydrogen-rich solvents with long path lengths,
samples too dilute for the time available, more samples than the days allow, a hazard the draft
does not declare, a volatile liquid near its boiling point. Record what was
raised and how it was settled in `plan.feasibility_notes`. Too little contrast and an H2O-rich
solvent without need are feasibility problems like any other.

### 3. Decide what you can, ask only what you must

Every value falls in one of three classes.

| Class | Examples | What you do |
|---|---|---|
| Only the user knows | team, institution, funding, which cycle, whether samples exist, thesis, publication restrictions, anything about safety | ask |
| Follows from the science | Q range, configurations, strengths, counting, holder, days, research area, rheometer yes/no | decide, record why, show it |
| Has a usual default | 1 mm banjo cell, sample mass 0.5 to 1 g, disposal at the facility, no magnetic field, no CNMS request | use the default, record it as `default`, show it |

**Items with a list of choices.** Much of the form is check boxes and drop-down lists: sample
form, special requirements, container, disposition, hazards, research area, alternative
instrument, the safety questions, the controls and glove material of the chemical worksheet. The
lists are in the schema. For each such item go through the form's choices one by one, judge from
the science and from sources which apply, and select them. That judgement is the work of this
skill: the user should see the boxes already ticked with the reason, and only correct or
confirm. Never answer such an item in free words, and never leave the list to the user.

Record every value you decided in `provenance` with `source` (`document`, `inferred` or
`default`), a one-line `evidence`, and `confirmed: false`. Then show the user **one** table of your
decisions with the reasons, and ask them to correct what is wrong. Set `confirmed: true` for what
they accept.

Ask the remaining questions in one or two batches, not one at a time. Aim for ten questions or
fewer for a whole proposal. Do not ask for something the document already states.

Three things you never fill in, whatever you infer:

- **Safety.** You do the hazard review and propose: the hazard classes of every sample and each
  of the twelve safety answers, each with its evidence and source. You must point out what in
  the science bears on them (solvents, nanomaterials, extra chemicals, pressure cells,
  electrical equipment, biological material). The user confirms every one. An unconfirmed safety
  answer counts as missing, and so does a sample without a review.
- **Agreements and personal data.** The DOE reporting acknowledgement, the export-control
  agreement, citizenship and phone numbers are done by the user in IPTS.
- **Facts.** Do not invent preliminary results, publications, sample properties or references.
  A reference goes in with `verified: true` only if you or the user checked that it exists as
  cited. If you cannot check, leave `verified: false` and tell the user which ones.

### 4. Write the narrative

Follow `references/narrative.md`. When the user brought a draft, keep their science and their
wording where it is sound; your additions are mostly in Choice of Instrument and Experiment Plan,
which must state the configurations, the sample list in numbers, the counting basis and the time
table. Put the line `{{time_table}}` in the Experiment Plan where the table belongs. The abstract
(2000 characters at most) summarises question, preliminary work and plan.

### 5. Validate, generate, hand over

```
python scripts/estimate_time.py proposal.json --write
python scripts/validate.py proposal.json
python scripts/safety_review.py proposal.json
python scripts/render_pdf.py proposal.json
python scripts/make_samples.py proposal.json
python scripts/make_script.py proposal.json --write
```

Run `estimate_time.py --write` and `make_script.py --write` again after every change to the
samples or the plan: the file carries its time budget and its run scripts, and `validate.py`
refuses a file in which they no longer match the plan.

Work until `validate.py` reports no ERROR and no MISSING, and the PDF is within the page limit.
Then give the user: `proposal.json`, the PDF, `ipts_samples.csv`, `sample_table.md`, `safety_review.md`, the run
scripts, and a short list of what they still do themselves in IPTS. Say plainly that the proposal
is theirs to check and submit, and that the run script is a draft for the local contact to review.

## Starting from an existing proposal

1. Build `proposal.json` from the document, marking each value `source: document` with the
   sentence it came from. Leave what the document does not say as null.
2. Run `validate.py` and read its report together with the document. Tell the user in three
   groups: what the form needs that the document does not say; what is too vague to plan (number of
   samples, concentrations, temperatures, cell, thickness); what will not work or does not add up
   (Q range, environment, days against the plan, safety against the text). Do the hazard review
   from the draft's samples at this point: a draft's safety section is usually one sentence, and
   what it leaves out is one of the first things to tell the user.
3. Continue from step 2 of "How to work".

A full proposal PDF downloaded from IPTS has two pages of form values before the Statement of
Research: use them, they answer many form questions directly.

## More than one instrument

IPTS takes up to three instruments. EQ-SANS must be one of them for this skill. Plan the EQ-SANS
part fully. For USANS use only `references/usans.md`; for any other instrument say what the user
told you and nothing more. Every additional instrument needs a reason (999 characters) and its own
days, which the user supplies after talking to that instrument's scientist. With two or more
instruments the Statement of Research may be three pages.

## Language

Write `proposal.json` and the Statement of Research in English. Talk with the user in their
language.
