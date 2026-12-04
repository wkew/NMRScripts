---
name: topspin-processing-rd
description: Validate Bruker NMR data and TopSpin-compatible processing, reconstruction, or chemometrics. Use for NUS intake and benchmarking, phase and quantitative validation, numerical parity studies, and publishing new experiments or procnos with reproducible evidence.
---

# Validate TopSpin processing R&D

## Establish what the input represents

- **Preserve and document the inputs**
  - Preserve acquisition and processed references. Work from read-only sources and write to new scratch experiments or free procnos.
  - Record the processing and acquisition status headers, dimensions, axis order, referencing, and fingerprints relevant to the claim.
  - For incomplete or copied datasets, verify completeness before treating them as a reference.
- **Check axis compatibility**
  - Compare spectra on compatible axes. Equal array lengths can hide different ppm grids, orientations, spectral widths, or reference offsets.
  - If a series needs a shared compute grid, define an overlap and interpolation policy, show the usable range, and map results back to the intended output axes.
  - Verify units, lengths, axis directions, metadata, and scaling on read-back.
- Before reading files directly, use the [Bruker data facts](references/bruker-data-facts.md) for record padding, storage types, scaling, tile and axis order, group delay, and NUS schedules. [scripts/bruker_read.py](scripts/bruker_read.py) reads the saved data and headers.
- For raw and NUS data, read [raw-layout checks](references/raw-layout.md) before decoding records or interpreting reconstruction scores.

## Design the comparison around the scientific claim

- **Keep the comparison matched**
  - Pair methods on the same cases, masks or observations, processing profile, and scoring regions.
  - Keep parameter selection inside training or retained observations and reserve independent comparisons for reporting.
  - Include a simple baseline, such as zero fill for NUS, and a native or published reference when available.
  - Explain differences in phasing, windows, zero filling, or extrapolation that make a saved reference non-equivalent.
- **Measure the downstream outcome**
  - Pick metrics that match the downstream use.
  - For peak work measure signed weak-peak recovery, false detections at a comparable threshold or artifact budget, positions, and integrated volumes.
  - For quantitative series measure the derived quantity, such as a fitted rate, and count failed fits. Whole-spectrum error can be dominated by strong signals.
  - Report common-case denominators and reasons for exclusions, along with convergence, runtime, settings, seeds, and software versions.
- Use retrospective sampling on complete uniform data to explore many masks cheaply. Use completed, genuinely sampled datasets to test whether the result transfers. Label those evidence types and scope any winner to the tested layouts, densities, and endpoints.
- For signed spectra, phase-sensitive comparisons, or quantitative acceptance, follow [phase and quantitative validation](references/phase-validation.md). Use an independent signed control because a decoder error shared by fitting and scoring can leave held-out rankings intact.

## Verify the deliverable in its normal workflow

- **Publish and verify the output**
  - Write the intended data components and metadata into a new destination.
  - Preflight collisions, stage multi-file outputs before publishing, and reopen the result to check axes, scaling, expected components, and data values.
  - For a reconstruction that promises to preserve measured records, verify those bytes.
  - Recheck source fingerprints.
- Try the ordinary TopSpin open and processing path on a derivative, confirming the target and expected outputs. Record offline parser or numerical parity, native processing, and visual inspection as distinct evidence levels. Record unavailable commands or license and service blockers against the affected check.
- Keep the recipe, provenance, metrics, and key plots together. Use synthetic or licensed public inputs for shareable examples, and review derived evidence for private information before publication.
