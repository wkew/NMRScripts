# Validate a port of a numerical method

Use a public archive or a synthetic input to establish a repeatable reference. Record the exact reference revision, runtime, options and redistribution terms. A paper citation documents the method. Code and datasets each have their own terms.

## Compare the calculation first

1. Feed both implementations the exact same prepared arrays in the same order, precision, units, and grid. Record preprocessing separately. For an iterative method, capture stopping rules, iteration limits, and the inputs to any data-dependent weights or penalties.
2. Compare consequential intermediate results as well as the final evaluated arrays. For an alignment method these can include interval boundaries, chosen lag and target. For a baseline solver, compare fitted baselines, iterative weights or termination reasons where the reference exposes them.
3. Set pass tolerances using the expected numerical precision, stored output quantization and intended scientific use. Compare runtime with the workload, worker counts, startup, and I/O boundaries stated. Record failures and cases near stopping thresholds.

## Exercise the original workflow

Run the normal entry point on source-format data. Include case-specific features omitted by prepared-array tests, such as descending ppm axes, slightly different grids, series order, and output quantization. Verify the selected inputs and native output on the intended axes and confirm that the source files are intact.

Test the scientific result with an endpoint independent of implementation parity. For alignment, check both peak-position spread and area over predeclared integration windows. A translation can preserve a tracked peak's shape and area while moving signal across a fixed integration boundary. Include weak or overlapping signals and report the denominator for each endpoint.

The public Whisky example uses the same prepared arrays for engine parity and separate native tests for original-axis read-back. The report includes intermediate iCOshift comparisons and fixed-window integration results. [Whisky validation report](https://github.com/wkew/NMRScripts/blob/master/chemometrics/docs/whisky-validation.md)
