# Chemometrics validation on public Scotch Whisky spectra

The TopSpin Chemometrics Toolkit was evaluated on 148 independently acquired 1D proton NMR spectra from the public Scotch Whisky Standard Sample Set. iCOshift matched the numerical reference exactly on two comparison cohorts. airPLS and MSBC matched their reference outputs within tolerance. Alignment tightened some peaks substantially, while other regions showed modest improvement. The tested toolkit revision is `db9abd4`.

## Dataset and processing

The data are William Kew and Dušan Uhrín’s *1D NMR of Scotch Whisky – Standard Sample Set, 2010–2014*, published by the University of Edinburgh in 2019 under CC BY 4.0. The benchmark uses expno 13, procno 1, the final proton spectra acquired with water and ethanol suppression on a 600 MHz instrument. All spectra and figures in this report derive from that archive. [Dataset and license](https://doi.org/10.7488/ds/2487) · [Full dataset metadata](https://datashare.ed.ac.uk/items/95a4e3b6-054a-41f9-8a1c-6425b6d63431/full) · [Associated study](https://doi.org/10.1016/j.foodchem.2019.125052)

Engine comparisons supplied both implementations with the same float64 intensity arrays. The prepared grid has 262,144 points spanning the common coverage of all 148 published spectra. Each original axis was reconstructed from its processed parameters using `OFFSET − index × SW_p / (SF × SI)`. The preparation used linear interpolation, rounded the data back to each source’s processed integer scale, then decoded those integers as float64. For the baseline fitting benchmarks, both engines used the 0.6–9.2 ppm crop, containing 140,876 points, with the legacy negative cap enabled. The benchmark cohorts of 10, 44, and 148 are prefixes of the same fixed, year-interleaved sample order. [Cohort order, grid and method settings](whisky-validation-settings.json)

## iCOshift alignment

The 44-spectrum test used nine specified intervals with the average2 target and best-lag search. Peak-position spread is the 90th minus 10th percentile across the cohort, expressed in millippm. Fixed-window area changes use the 95th percentile of absolute relative differences with a local linear baseline in each integration window.

| Highlighted peak (ppm) | Before (millippm) | After (millippm) | Fixed-window area change, 95th percentile |
| ---: | ---: | ---: | ---: |
| 0.8840 | 1.932 | 0.130 | 0.22% |
| 8.4188 | 7.159 | 0.260 | 1.96% |
| 2.0689 | 0.254 | 0.235 | 0.08% |

Across the nine windows, points inside the translated interior matched their original values exactly. The tracked peak windows retained their measured areas and widths wherever they remained in that interior. Integrating at fixed ppm bounds gave larger differences for some weak or overlapping features, including the 1.7277 ppm region, where the 95th-percentile relative change was 184% among 16 eligible spectra. Use the chosen integration bounds when interpreting area changes.

![Before-and-after overlays of three iCOshift windows from the public Whisky dataset](figures/icoshift.png)

*Three examples from the 44-spectrum cohort. Each trace is scaled to its original local maximum absolute intensity. The 0.8840 and 8.4188 ppm examples show substantial improvement. The 2.0689 ppm peak was already tightly clustered.*

## Baseline correction

The airPLS and MSBC panels show the same three windows from the 44-spectrum cohort. Solid curves are medians, shading spans the 10th to 90th percentiles, and dashed curves show the median fitted baseline on the input side. Each trace uses the same local intensity scale before and after correction. The plots illustrate the fits. Agreement with the numerical reference measures implementation parity on these inputs.

![airPLS before-and-after Whisky spectra and median fitted baselines at three peaks](figures/airpls-parity.png)

![MSBC before-and-after Whisky spectra and median fitted baselines at three peaks](figures/msbc.png)

## Numerical parity and runtime

Both engines used the same method settings. The GNU Octave 11.3 reference was used for validation. Timing excludes TopSpin display, file I/O and writing procnos. The iCOshift and MSBC Python times are medians of three warm single-threaded calls. The airPLS Python time is one batch with 12 workers and includes worker startup and result collection. Octave times are single kernel calls. The Python environment was CPython 3.12.7, NumPy 2.1.3 and SciPy 1.14.1 on Windows.

| Method | Spectra | Python | Octave | Largest pointwise difference |
| --- | ---: | ---: | ---: | --- |
| iCOshift | 10 | 0.034 s | 0.346 s | Exact |
| iCOshift | 44 | 0.139 s | 0.696 s | Exact |
| airPLS | 148 | 45.33 s | 181.13 s | 7.84 × 10⁻¹⁴ of input peak intensity |
| MSBC | 10 | 0.768 s | 10.08 s | 2.52 × 10⁻¹⁴ of input peak intensity |
| MSBC | 44 | 3.45 s | 56.68 s | 1.18 × 10⁻¹³ of input peak intensity |

iCOshift also matched shift indices, interval definitions, and the reference target exactly on both cohorts. For the baseline methods, the worst normalized row RMS errors were 2.06 × 10⁻¹⁴ for airPLS and 8.12 × 10⁻¹⁵ for MSBC. Profile limits for maximum pointwise and row RMS errors were 3 × 10⁻⁶ and 5 × 10⁻⁷ for airPLS, and 1 × 10⁻⁹ and 2 × 10⁻¹⁰ for MSBC. MSBC weight histories matched exactly. On all 148 spectra, Python took 1.05 s for iCOshift and 11.16 s for MSBC. The full airPLS cohort took approximately 323 s with one worker, so its throughput depends on available parallelism.

## TopSpin workflow check

The numerical benchmark used precomputed common-grid arrays. A separate TopSpin 4.5.0 check used the public expno 13, procno 1 spectra directly to exercise automatic ppm-grid handling. TopSpin read back 15 derived procnos across the three methods, including baseline estimates, on the original axes and within one intensity quantization step. Source fingerprints matched. A subsequent test on disposable Whisky copies confirmed writes to new procnos beside the inputs and to an explicitly chosen root, including overwrite protection. [Launch and processing instructions](../README.md)

## References

- Savorani, F., Tomasi, G., and Engelsen, S. B. (2010). *icoshift: A versatile tool for the rapid alignment of 1D NMR spectra*. Journal of Magnetic Resonance, 202, 190–202. [Paper](https://doi.org/10.1016/j.jmr.2009.11.012)
- Zhang, Z.-M., Chen, S., and Liang, Y.-Z. (2010). *Baseline correction using adaptive iteratively reweighted penalized least squares*. Analyst, 135, 1138–1146. [Paper](https://doi.org/10.1039/B922045C)
- Peng, J., Peng, S., Jiang, A., Wei, J., Li, C., and Tan, J. (2010). *Asymmetric least squares for multiple spectra baseline correction*. Analytica Chimica Acta, 683, 63–68. [Paper](https://doi.org/10.1016/j.aca.2010.08.033)
