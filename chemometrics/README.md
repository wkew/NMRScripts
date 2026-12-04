# TopSpin Chemometrics Toolkit

Align a series of processed 1D spectra with iCOshift, or correct baselines with airPLS or MSBC. The TopSpin `xpy3` window lets you select a series, draw alignment ranges on a ppm overlay, preview the corrections, and open the published results in TopSpin Multiple Display.

## Install and launch

Tested on Windows x64 with TopSpin 4.5.0 and its bundled Python 3.12, Bruker API, NumPy, SciPy, Tk and Matplotlib. Keep this directory together. Larger airPLS series use standard Python worker processes to fit spectra in parallel.

Start the TopSpin network interface (`start_network_interface` in the TopSpin command line), then run the launcher from that command line.

```text
xpy3 C:/Coding/NMRScripts/chemometrics/chemometrics_xpy3.py
```

At launch the toolkit reads the application colors from the standard `.topspin1` user profile when available. It uses those colors for buttons, lists, entry fields, and the plot toolbar, with a light palette as the fallback. Relaunch the toolkit after changing the TopSpin theme. The spectrum plot keeps its usual colors.

## Process a series

1. Use **Find spectra in project** to find the same expno and procno across sample folders. Choose the parent project folder, enter both numbers, and use **Add selected** or **Add all**. For example, search the original Whisky project at expno `13`, procno `1`. The active-dataset and dataset-folder shortcuts list experiments within a single sample. **Add individual procno** adds a specific processed spectrum.
2. Select a row in **Processing order** and click **Preview** to inspect that input spectrum. Use **Open input series in TopSpin** to inspect the selection in native Multiple Display, or click **Load series** to prepare it for processing. The order matters for MSBC and determines which spectrum supplies the working grid.
3. Select iCOshift and drag across each ppm range to align in the toolkit overlay. For airPLS or MSBC, optionally enter the crop bounds. Click **Preview series** to check the processing result.
4. Leave **Output root** blank to write beside the source procno in each experiment. To write elsewhere, choose an existing, writable output root. You can preset a separate root with `--output-root "C:/NMR/derived spectra"` or the `NMR_CHEMOMETRICS_OUTPUT_ROOT` environment variable. Clear the field in the window to write to the source experiments.
5. Choose a free procno and click **Write new procnos**. If you save baseline estimates, reserve the next procno as well. Optionally open the results in TopSpin Multiple Display and close that display after reviewing them.

By default, results go to `<source dataset>/<expno>/pdata/<new procno>`. Existing procnos are protected. If you choose a separate root, results go to `<output root>/<dataset name>/<expno>/pdata/<new procno>`. The separate output contains processed spectra and the acquisition parameters needed to open them. If two different source experiments share a dataset name and expno, use different roots for those exports. Each result includes `chemometrics.json` with source fingerprints and processing settings.

Input browsers open relative to the most recently selected spectrum, or the active TopSpin dataset if the list has no selection. Project search starts in the folder containing the sample folders. The dataset browser starts in the sample folder, and the individual-spectrum browser starts at the selected procno.

When ppm grids differ, the toolkit uses the first spectrum’s grid within the shared ppm coverage. It interpolates the inputs on that grid and applies the computed corrections back on each spectrum’s own axis. Data outside the processed region retain their original values. A warning appears if coverage, spectral width, or point spacing differs by more than 10% relative to the first spectrum. You can continue after acknowledging the warning when there is usable overlap.

## Public Whisky example

See the [public Whisky validation report](docs/whisky-validation.md) for before-and-after figures, reference comparisons, and timings.

Use expno 13, procno 1 of William Kew and Dušan Uhrín’s *1D NMR of Scotch Whisky – Standard Sample Set, 2010–2014* (University of Edinburgh, 2019). Cite the dataset and paper when reusing the traces. [Public dataset and license](https://datashare.ed.ac.uk/items/95a4e3b6-054a-41f9-8a1c-6425b6d63431/full) · [Whisky study](https://doi.org/10.1016/j.foodchem.2019.125052)

A live TopSpin 4.5.0 check on three common-grid Whisky spectra exercised all three methods and two output folders. TopSpin read back 15 derived procnos, including baseline estimates, within one processed-intensity quantization step. The input files were unchanged.

## Algorithm citations

- Francesco Savorani, Giorgio Tomasi and Søren Balling Engelsen. *icoshift: A versatile tool for the rapid alignment of 1D NMR spectra*. Journal of Magnetic Resonance (2010). [Paper](https://doi.org/10.1016/j.jmr.2009.11.012)
- Zhi-Min Zhang, Shan Chen and Yi-Zeng Liang. *Baseline correction using adaptive iteratively reweighted penalized least squares*. Analyst (2010). [Paper](https://doi.org/10.1039/B922045C)
- Jiangtao Peng, Silong Peng, An Jiang, Jiping Wei, Changwen Li and Jie Tan. *Asymmetric least squares for multiple spectra baseline correction*. Analytica Chimica Acta (2010). [Paper](https://doi.org/10.1016/j.aca.2010.08.033)

Boris Mitrovic adapted the original workflow for TopSpin. The series picker drew on Will Kew’s Multiple Display workflow. The current upstream [airPLS project](https://github.com/zmzhang/airPLS/blob/master/LICENSE) and [iCOshift release](https://lovelacesquare.org/the-square/codes/interval-correlation-optimized-shifting-icoshift?version=1-3-1) show BSD 3-Clause terms. Redistribution terms for the exact archived revisions and local adaptations remain under review.
