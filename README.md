# eqsans-proposal

A skill for AI coding agents (Claude Code, Codex and others) that helps a scientist write a complete
beamtime proposal for **EQ-SANS**, the extended Q-range small-angle neutron scattering instrument at
beamline 6 of the Spallation Neutron Source, Oak Ridge National Laboratory.

You describe the science, or hand over a draft you already have. The agent plans the measurement so
that it works on the instrument, tells you what will not work, asks only what you alone can answer,
and writes:

| File | What it is |
|---|---|
| `proposal.json` | the whole proposal as data: every item the submission form asks, the Statement of Research, and the experiment plan |
| `statement_of_research.pdf` | the Statement of Research in the facility's template, checked against the page limit |
| `ipts_samples.csv` | the samples grouped into rows for the Samples page, with the molecular formula of every component |
| `sample_table.md` | every sample with a short name, its holder position and its counting: the loading checklist at the beamline |
| `run_*.py` | draft run scripts in the beamline's commands, one per loading of the sample holder |

The plan accounts for the whole experiment time: counting, the calibration runs of every
configuration, configuration and temperature changes, loading, and a buffer.

Version 0.1.0. A first version: it has been used on a few proposals, not many. See "Limits".

## What the agent knows from this skill

- the common EQ-SANS configurations with their Q ranges, and how to choose the fewest that cover
  the science
- how long samples are counted, by scattering strength, from the instrument scientist's practice
  and from past experiments
- sample holders and what each is for: banjo cells for liquids, demountable titanium cells for
  powders, gels and pastes, the Peltier block for wide temperature ranges
- neutron contrast: scattering length densities, match points, solvent choice, computed by a script
  from the formula and density the agent finds and cites
- the hazard review: the agent looks up every chemical of the samples, solvents included, in a
  safety data sheet or a chemical database, records the source, and ticks the form's hazard list
  for every sample row; you confirm
- beamtime comes in whole days: a plan a few hours over a day is trimmed, one that leaves a day
  half empty is filled
- what the proposal form asks, section by section, and who answers each item
- the template and page limit of the Statement of Research

The skill carries what an agent cannot find elsewhere (the instrument's numbers and practice, the
form's items and choices) and the list of things that must not be missed. General knowledge, such
as the hazards or the density of a chemical, the agent looks up and cites.

Judgement is written down in `SKILL.md` and `references/`. Arithmetic is done by the scripts in
`scripts/`, which read their numbers from `data/eqsans.json`, so two agents arrive at the same
time table.

## Install

Python 3.9 or newer is needed (standard library only). Writing the PDF needs Microsoft Edge or
Google Chrome; without one you get the HTML and print it yourself.

**Ask your agent to install it**

The quickest way: paste one of these into a session of your agent.

Claude Code:

```
Install the eqsans-proposal skill for me. Clone https://github.com/cw-do/eqsans-proposal into my
personal skills folder (~/.claude/skills/eqsans-proposal; on Windows
%USERPROFILE%\.claude\skills\eqsans-proposal). If the folder already exists, run git pull in it
instead. Then check that Python 3.9 or newer is available, run
python scripts/validate.py examples/micelle_temperature/proposal.json in that folder, and tell me
whether it ends with "RESULT: complete". Tell me to start a new session to use the skill.
```

Codex, or any other agent that reads `AGENTS.md`:

```
Install the eqsans-proposal skill for me. Clone https://github.com/cw-do/eqsans-proposal into
~/skills/eqsans-proposal (if it already exists, run git pull in it instead). Then add this line to
my global AGENTS.md (for Codex: ~/.codex/AGENTS.md), unless it is already there:
"For anything about a beamtime proposal for the EQ-SANS instrument, read
~/skills/eqsans-proposal/SKILL.md and follow it."
Check that Python 3.9 or newer is available, run
python scripts/validate.py examples/micelle_temperature/proposal.json in the cloned folder, and
tell me whether it ends with "RESULT: complete".
```

To update later, say: "Update the eqsans-proposal skill: run git pull in its folder and tell me
what changed, from CHANGELOG.md."

Or do it by hand:

**Claude Code**

```
git clone https://github.com/cw-do/eqsans-proposal ~/.claude/skills/eqsans-proposal
```

On Windows the folder is `%USERPROFILE%\.claude\skills\eqsans-proposal`. Start a new session; the
skill appears under `/skills`.

**Codex and other agents**

Clone the repository anywhere and tell the agent to read `SKILL.md` in it and follow it, or add
that line to your `AGENTS.md`. `AGENTS.md` in this repository says the same.

## Use

Start a session in an empty folder and say what you want, for example:

- "I want to write an EQ-SANS proposal. I want to study how salt changes the size of polymer
  chains in dilute solution."
- "Complete the EQ-SANS proposal in `draft.docx` in this folder. Find what is missing."
- "Would this be feasible on EQ-SANS, and how many days should I request?"

The agent drafts, shows you its decisions with reasons, and asks its questions together. A
proposal is finished when `scripts/validate.py` reports `RESULT: complete`.

`examples/micelle_temperature/proposal.json` is an invented, complete proposal to look at. Try:

```
python scripts/validate.py examples/micelle_temperature/proposal.json
python scripts/estimate_time.py examples/micelle_temperature/proposal.json
```

## What stays with you

The agent never answers these for you: the safety questions (it proposes, you confirm each one),
the agreements of the submission form, and personal data. It does not invent results or
references; references it could not check are marked for you to check.

The proposal is yours to read, correct and submit in the facility's proposal system. The run
scripts are drafts: the local contact checks them before anything runs.

## Limits

- This is not an official product of Oak Ridge National Laboratory or of the Spallation Neutron
  Source. The instrument numbers are planning values and change with the instrument: check with
  an EQ-SANS instrument scientist before you submit.
- Counting times are typical values. Samples that scatter very weakly need a discussion with the
  instrument scientist.
- Sample environments other than the standard holders (rheometer, tensile stage, pressure,
  humidity) are recorded as you describe them; the skill does not yet know their limits.
- For a companion instrument only USANS has a short reference, and it gives no counting times.
- Fields of the proposal form that open only in special cases (furnaces, single crystals) are not
  covered.
- The proposal form was read in December 2026. If the form changes, the skill has to follow.

## Author

Changwoo Do, Oak Ridge National Laboratory. Written with Claude Code. Released under the MIT
license.
