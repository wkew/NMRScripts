# Phase and quantitative validation

Verify acquisition decoding, native processing, and the scientific endpoint with independent controls. A shared quadrature convention can produce a small held-out residual even when the displayed spectrum puts a correlation at the wrong frequency.

## Synthetic signed control

Run this example with Python 3.10 or later. It models one indirect complex axis assembled from pairs of signed integers. The schedule is intentionally out of order and leaves one coordinate unmeasured. The fully sampled four-point control supplies independent frequency and sign expectations. Apply the same assertions to a real reader using a sequence-specific fixture whose expected rows and axes were established independently.

```python
from cmath import exp, pi

schedule = (3, 0, 1)
records = ((0, -1), (1, 0), (0, 1))
expected = (1, 1j, -1, -1j)
expected_observations = {0: (1, 0), 1: (0, 1), 3: (0, -1)}

observed = dict(zip(schedule, records, strict=True))
assert observed == expected_observations
assert dict(zip(sorted(schedule), records, strict=True)) != expected_observations

# A sign error shared by measurements and predictions preserves residual size.
measured = complex(*observed[1])
predicted = 0.75j
assert abs(measured - predicted) == abs(measured.conjugate() - predicted.conjugate())

def coefficient(samples, bin_index):
    size = len(samples)
    return sum(
        sample * exp(-2j * pi * bin_index * index / size)
        for index, sample in enumerate(samples)
    )

# A conjugation error moves the peak from the expected bin to its mirror.
conjugated = tuple(sample.conjugate() for sample in expected)
assert abs(coefficient(expected, 1) - 4) < 1e-12
assert abs(coefficient(conjugated, 1)) < 1e-12
assert abs(coefficient(conjugated, 3) - 4) < 1e-12

# Magnitude agrees even when the real peak has the opposite sign.
inverted = tuple(-sample for sample in expected)
assert abs(coefficient(inverted, 1) + 4) < 1e-12
assert abs(abs(coefficient(inverted, 1)) - abs(coefficient(expected, 1))) < 1e-12
print("Synthetic schedule, frequency, and sign controls passed.")
```

The example exercises coordinate placement and signed transforms on a toy array. Native conventions for States-TPPI, echo/antiecho, and mixed-mode acquisitions depend on the actual sequence and storage layout. For compact exports, add a serialized fixture that checks the ordered schedule and retained raw records, including padding where present. Check source fingerprints after each run.

## Freeze and verify the native profile

1. Select a completed reference acquisition and save the processing profile before comparing methods. Record axis order and direction, transform sizes, referencing, digital-filter treatment, windows, baseline operations, and phase. Keep editable processing parameters and saved status parameters distinct. Read phase and geometry from the same family when interpreting a saved spectrum or comparing settings.
2. Process a fresh derivative and the control with the appropriate ordinary TopSpin command and matched settings. When an acquisition model or grid differs, verify the new processing profile independently. Apply digital-filter and phase corrections at their intended stage and verify their effect in the saved components. Test deliberate sign reversal or a phase ramp on a disposable challenge copy.
3. Read calibrated axes and signed components from the finished processing number. Use matched-grid comparisons or declare a common overlap and interpolation policy. A valid native file and good held-out complex error each establish specific parts of the result. Signed and quantitative claims require an independently qualified reference.

## Report the result that matters

- Keep complete physical observations together in held-out splits. Fix the split and baseline before ranking methods. Fit normalization, phase or regularization from retained information when these are estimated as part of the method. Reserve a separate reference for scientific scoring.
- Freeze signed peak windows and tolerances ahead of comparison. Report peak sign, position, linewidth or volume as appropriate, alongside weak-feature recovery and false detections at comparable thresholds. For quantitative series, include the final fitted quantity and failed fits. Stratify results across signal strengths or regions when dominant peaks set the whole-spectrum error.
- Record source and derivative identifiers, relevant fingerprints, layout, profile, split settings, method versions, and pass or failure at each stage. Use retrospective controls for known missing values and genuine acquisitions for transfer.
