# The Statement of Research

The sections and rules are those of the template IPTS offers.

- Font no smaller than 11 points.
- Page limit, graphics included: 2 pages for one instrument, 3 pages when two or more instruments
  are requested. Safety Considerations and References are outside the limit. `render_pdf.py`
  starts them on a new page and counts the pages before them.
- A request for several instruments must be justified in each section.

| Section | What the template asks | What reviewers and the instrument scientist look for |
|---|---|---|
| Scientific Importance | the question, its background and importance with references, and why neutrons | one clear question; why SANS and not SAXS or microscopy (contrast, hydrogen, bulk average) |
| Preliminary Work | results by neutrons or other methods, and preparation done or planned | evidence the samples exist and behave as described; any scattering already seen |
| Choice of Instrument | why this instrument; alternative instruments if time cannot be awarded | the Q range needed with the length scales, the configurations that give it, the sample environment, and the neutron contrast (SLDs of the components and the solvent). The alternative named here must match the form's answer |
| Experiment Plan | "State clearly and exactly the research tasks. Provide an estimate of the number and quality of the samples, and the expected measurement time needed for each." | the samples in numbers (compositions, concentrations, temperatures as lists), cells and path lengths, backgrounds, the counting basis, the time table, and the days as their sum |
| Data Analysis and Scientific Outcomes | one to three sentences on methods; how the results advance the field | the model to be fitted and what parameter answers the question |
| Safety Considerations | precautions and controls | every hazardous chemical by name with its hazard classes and the control (hood, gloves, sealed cells, amounts), as the hazard review found them; consistent with the Safety page of the form |
| References | | only references that were checked |

Writing:

- Keep the user's science. Do not add claims, results or citations they did not give.
- Numbers in the text must be the numbers of the plan: sample counts, configurations, hours, days.
  After any change to the plan, rerun `estimate_time.py` and correct the text.
- Markup in `proposal.json`: blank line for a new paragraph, `**bold**`, `*italic*`,
  `^superscript^`, `~subscript~`, a paragraph of lines starting with `- ` for a list,
  `{{time_table}}` on its own paragraph for the time table. Citations are `[1]`, `[2,3]`.
- Figures go in `narrative.figures` with the file, a caption and the section they belong to.

The abstract (2000 characters at most) is entered separately in the form: the question, the
preliminary work and the plan in one paragraph, ending with the days requested.
