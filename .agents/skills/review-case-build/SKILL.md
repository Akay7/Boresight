---
name: review-case-build
description: Start independent reviewers that try to build a printed gun from its files alone, and check its electronics, its claims and its checks. Slow and costly; only the user starts it.
disable-model-invocation: true
---

Review one of the printed guns in `hardware/case` with the checklist in
`hardware/case/REVIEW.md`.

**Input:** which gun: `small`, or a configuration file or shipped name for
the modular gun. If none is given, ask.

1. Read `hardware/case/REVIEW.md`.
2. In `hardware/case`, run the gun's checks and build its files into a
   temporary directory. `check` takes `--small` or a configuration file; for
   a shipped name, write a file with the same `[build]` settings.

       uv run boresight-case check --small
       uv run boresight-case build-small --out <temporary directory>

   If `check` reports a new problem, show it and ask whether to go on.
3. Start one reviewer for each of the checklist's four parts that applies,
   all at once. Leave part 4 out if neither the checks nor the plans have
   changed since the last review. Give each reviewer:
   - its part of the checklist, and the paths of the README, the gun's guide
     (`small-gun.md` or `modular-gun.md`), the built `bom.md` and the code it
     needs;
   - the known faults, so that it does not report them again;
   - for part 1, only the README, the gun's guide and `bom.md`, not the code;
   - the rule that it changes no file in the project, and writes its own
     scripts in the temporary directory;
   - the reporting format at the end of the checklist.
4. Confirm each finding yourself, on the model, in the code or in a
   datasheet. Drop what you cannot confirm, and say that you did.
5. Report the confirmed findings, the ones that can hurt someone or damage
   hardware first. Say what was found sound.
6. Ask before changing anything. Then follow "Reporting a finding" in the
   checklist for each one.
