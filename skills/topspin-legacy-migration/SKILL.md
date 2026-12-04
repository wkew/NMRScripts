---
name: topspin-legacy-migration
description: Recover or migrate legacy TopSpin AU, Jython, vendor utility, or external numerical workflows while preserving their observable behavior. Use when old automation, compatibility entry points, or scientific parity need to be recovered before a port.
---

# Migrate legacy TopSpin workflows

## Recover the behavior first

- **Inventory the workflow**
  - Inventory the entry points, including manual commands and queue or automation callers.
  - Trace each stage’s selected dataset, experiment and processing numbers, parameters, list or waveform files, generated outputs, and operator decisions.
  - Separate acquisition and calibration, vendor-tool calls, and numerical code in the inventory so each can be validated at the right level.
- **Establish the behavioral reference**
  - Treat saved acquisitions, status headers, logs, and generated outputs as evidence of what ran. Checked-in defaults and example artifacts may come from another run.
  - Triangulate a behavioral reference across available artifacts before changing the language, shape generator, or deployment path.
  - Record disagreements and which evidence resolves them.
- **Preserve caller and hardware behavior**
  - Preserve names, arguments, stage order, and return behavior where callers depend on them.
  - Thin compatibility launchers can keep AU entry points while delegating shared logic to one driver.
  - Retain hardware-dependent stages at the established boundary until there is a way to validate a replacement.
  - Stop before any acquisition command if a prerequisite, dataset selection, or calibration check fails.

## Port and compare

- **Compare the port at its boundaries**
  - Extract computed values into testable functions.
  - Keep units, rounding or dwell-grid rules, clamp behavior, indexing, and parameter write order explicit at the boundary.
  - Compare generated files as well as the numbers used to produce them.
  - For waveforms, compare point count, duration, and complex amplitude and phase on the same grid, together with associated calibration metadata.
- **Replay representative cases**
  - Replay representative archived or synthetic inputs with a fake TopSpin adapter that records commands, selections, and writes.
  - Cover successful paths and failures before a consequential stage.
  - For a numerical port, compare both intermediate and final output against the reference at defined tolerances.
  - For iterative methods, inspect stopping criteria and sensitivity to floating-point operation order before interpreting a parity failure or introducing a compiled dependency.
- **Validate progressively**
  - Validate progressively in the target interpreter, in a disposable processing session, and through the actual entry point.
  - Record the version and evidence for each stage.
  - A mocked replay can establish call order and parameter propagation.
  - Live automation dispatch and spectrometer behavior require separate checks with the operator.
  - Retain the known working path while field validation is pending if it is needed for routine operation.

To translate calls between AU, Jython and the Python 3 SDK, use the [API equivalents](references/api-equivalents.md). It lists the differences in types, axis numbering and dataset selection that commonly break a port. [scripts/fake_topspin.py](scripts/fake_topspin.py) is a recording fake of the Jython functions for replaying a script before and after the port.

For archived numerical methods, use the [worked port validation](references/numerical-port-validation.md) to compare intermediate states, scientific outcomes, and the normal TopSpin entry point.
