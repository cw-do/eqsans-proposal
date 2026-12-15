# Changelog

## 0.2.1 (December 2026)

- README: prompts to paste into Claude Code, Codex or another agent so that it installs or
  updates the skill itself.

## 0.2.0 (December 2026)

The hazard review.

- `references/safety.md`: the agent reviews the hazards of every chemical in the samples, solvents
  included. It reads a safety data sheet or a chemical database, records class, basis and source,
  and translates the result into the choices of the form's Hazard(s) list, class by class. The
  skill carries no table of chemicals: the agent finds the evidence.
- `safety.hazard_review` in the proposal file, and `scripts/safety_review.py`, which
  lays the review out as tables with the form's checklist ticked for every sample row.
- `validate.py` refuses a proposal without a review, a sample whose hazards differ from its
  review, a Safety Considerations text that does not name a hazardous chemical, and a set point
  at or above the boiling point of a liquid in the sample.
- The chemical worksheet takes only the form's choices for hazards, controls and glove material.
- Items with a list of choices: the agent goes through the list and selects, with the reason.
- Neutron contrast: the formula and density behind an SLD carry their source
  (`contrast.sources`).
- Whole days: `estimate_time.py` notes a plan that is a few hours over a day or leaves much of
  its last day empty, and `references/eqsans.md` says how to reshape it. The example now fills
  its three days.

## 0.1.0 (December 2026)

First public version.

- `SKILL.md`: how the agent works, from the science to a validated proposal.
- References: EQ-SANS planning, neutron contrast, the proposal form and who answers each item,
  the Statement of Research template, USANS as a companion instrument.
- `data/eqsans.json`: ten configurations, counting and transmission charges, four sample holders,
  overheads, each number with its origin.
- `schema/proposal.schema.json`, version 0.1 of the proposal file.
- Scripts: `sld.py`, `estimate_time.py`, `validate.py`, `render_pdf.py`, `make_samples.py`,
  `make_script.py`.
- An invented example proposal.
