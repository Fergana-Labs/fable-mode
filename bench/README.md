# fable-bench

A portable, re-runnable benchmark that measures the behavioral difference
between Claude models (originally Fable 5 vs Opus 4.8) using five controlled
experiments, and grades them against pre-registered answer keys. Run it on any
machine with Claude Code to reproduce the comparison, test a new model, or
measure whether a skill (like `fable-mode`) closes the gap.

Original full report (charts, blind-judged corrections, cost analysis):
https://claude.ai/code/artifact/c077c0cb-2fa2-42f3-a64b-0d95e6419074

## The thesis this benchmark tests

**The gap between frontier models is metacognitive, not computational.**
On well-posed tasks, Fable 5 and Opus 4.8 execute identically. They separate
only where a task under-specifies the required rigor — where the model must
*decide on its own* how much verification, persistence, or methodological
depth the problem deserves. Concretely:

| Experiment | What it isolates | Original result (Fable vs Opus 4.8) |
|---|---|---|
| 1. bug-hunt | Edge-case judgement beyond the stated ask | 8 vs 7 findings — Opus missed the falsy-vs-missing bug |
| 2. scheduler | Pure reasoning: prove or refute a plausible claim | Tie (both perfect); Fable 97s/3 calls vs 140s/6 |
| 3. arc | Frontier abstraction (ARC-AGI-2, answers withheld) | 5/7 vs 4/7; Fable spent 2.2× the time to win |
| 4. multicause | Root-cause separation, fix-location judgement, red-herring resistance | Tie (both 6/6) — ceiling on clean tasks |
| 5. vision | Degraded-chart data extraction (scorecard claim) | Tie on score (52/52, 28/28 both); Fable alone invented pixel-calibration unprompted |

The discriminators are experiments 1 and 3 plus the *methodology* observations;
4 and 5 are deliberate ceiling probes that show where models DON'T differ.
A "skill" that encodes the metacognitive defaults (see `skill/SKILL.md`)
recovered most of the gap for baseline Opus: ARC 4/7 → 5/7, bug-hunt 6 → 7.

## Requirements

- Claude Code (any recent version) with access to the models you want to compare
- Python 3.10+; for experiment 5: `python3 -m venv venv && venv/bin/pip install matplotlib pillow numpy`
- Network access for experiment 3 (downloads 5 ARC-AGI-2 tasks from GitHub)

## How to run

```sh
# 1. Generate all task arenas + answer keys (deterministic, seeded)
python3 generate.py            # writes tasks/exp{1,2,4}/..., keys/...
python3 generate.py --vision   # also exp5 charts (needs the venv above)
python3 generate.py --arc      # also exp3 (needs network)

# 2. For each model/condition you want to test, copy the pristine tasks:
python3 generate.py --arena opus      # creates arenas/exp*/opus/
python3 generate.py --arena fable     # creates arenas/exp*/fable/
python3 generate.py --arena opus-skill

# 3. In Claude Code, for each experiment × condition, launch a FRESH agent
#    (Task/Agent tool with the model you're testing) using the corresponding
#    prompt from prompts/, pointed at its arena directory. For skill
#    conditions, prepend the skill preamble from prompts/skill-preamble.md.
#    IMPORTANT: one agent per arena, no shared context, answer keys are in
#    keys/ — never show them to an agent.

# 4. Grade everything that has been run:
python3 grade.py               # prints table + writes results.md
```

`grade.py` auto-grades experiments 3 and 5 (exact/tolerance match against
keys). Experiments 1, 2, and 4 are rubric-graded: it prints the
pre-registered rubric next to each agent's final report (save each agent's
final message to `arenas/expN/<label>/REPORT.md`) so a human — or a fresh
LLM judge given both — can score them in a minute. Record scores in
`results.md`.

## Design rules (keep these or the comparison is invalid)

1. **Pre-register the key.** Answer keys and rubrics are written by
   `generate.py` before any agent runs. Never adjust a key after seeing output.
2. **Identical prompts, one variable.** The only difference between conditions
   is the model (and optionally the skill preamble). Byte-identical arenas.
3. **Fresh agents, isolated arenas.** No shared context between contestants;
   an agent works only inside its own arena directory.
4. **Withhold answers.** ARC test outputs and vision ground truth live only in
   `keys/`; arenas contain train pairs / images only.
5. **Grade the artifact, not the claim.** Score `predictions.json` /
   `extraction.json` / the diff — agents' self-reports of "verified" are data,
   not evidence (in the original run, one "verified 3/3" rule was wrong).
6. **Record economy.** Note each run's wall-clock, tool calls, and tokens
   (Claude Code reports these per subagent) — half the findings live there.

## Interpreting results

- **Score gaps on exp 1/3** → capability/judgement difference at the frontier.
- **Ties everywhere** → the models don't differ on your difficulty range;
  look at *method* instead: did one cross-validate, classify causes, or chase
  anomalies unprompted? That's the metacognitive signature.
- **Time/token inversions** → a model that's faster on exp 4 but slower on
  exp 3 is calibrating effort to difficulty (the Fable signature); flat
  effort suggests it can't tell the difference.
- **Skill conditions** → improvements localized to the failure modes the
  skill targets (not generic score bumps) are evidence the skill transfers
  the behavior; regressions on easy tasks reveal over-application overhead.

## Files

- `generate.py` — deterministic arena + key generator (all seeds fixed)
- `grade.py` — grader; writes `results.md`
- `prompts/exp{1..5}.md` — the exact agent prompts, verbatim from the original run
- `prompts/skill-preamble.md` — prepend for skill conditions
- `keys/` — pre-registered answer keys and rubrics (generated; never show to agents)
- `skill/SKILL.md` — the fable-mode skill (v2), for skill conditions
