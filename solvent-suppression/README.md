# Background
In 2017, we published a paper ([open access](https://onlinelibrary.wiley.com/doi/abs/10.1002/mrc.4621)) detailing a new method for automated solvent suppression of ethanol and water in Scotch Whisky (applicable to all alcoholic spirits) for <sup>1</sup>H NMR.
This method was developed on Bruker Avance III HD console equipped high field (600, 800 MHz) spectrometers equipped with TCI cryoprobes and three channels (plus deuterium for lock).
The basic experiment involved application of a CW presaturation pulse on water on channel 3, decoupling during presaturation of the <sup>13</sup>C carbons of ethanol on channel 2, and presaturation of the ethanol CH<sub>2</sub> and CH<sub>3</sub> signals. These were coupled with the well known 1D NOESY presaturation sequence commonly used in metabolomics studies.

What was a challenge, though, was to develop a means to optimise this per-sample. Given the variable ethanol strength, pH, and composition of different samples, it was inevitable that chemical shifts (and signal intensities to suppress) would vary across samples. As such, a four-part composite experiment was developed to determine the correct frequencies to suppress and to create the necessary shaped pulses and calculate the power levels and pulse lengths. A number of TopSpin AU and Python scripts were developed to automate these calculations. The purpose of this blog post is to overview (and provide) these scripts and provide practical implementation tips to other groups.

# Overview
The composite experiments have four parts. Because of the scripted nature of the automation, by default the experiments must be run in the correct order with the correct experiment numbers (expno).

**Expno 10** is the first experiment. The parameter set (`whisky_overview_wk1` or `whisky_overview_wk1_highABV` for alcohol > 50%) should be read in, and the AU acquisition program run. This executes getprosol, performs pulse calibrations (channel F1 and F3), finds the resonance frequency of water, and finally acquires a simple zgpr spectrum with water OH (but not ethanol CH2/CH3) suppressed. This spectrum provides a quick QC check that the sampled shimmed OK. (Shimming concentrated ethanol/water solutions has proven to be tricky on occasion in our experience.) It creates additional expno folders (99999, 99998, 99997) to store pulsecal parameters. The associated AU program is efindwater2.wk, available on GitHub. For high strength samples (ethanol > 50%), linear backprediction of only 512 points is used to retain the OH signal. The high-ABV AU also widens the water search window to 4.20–5.20 ppm.

**Expno 11** is the second experiment. Again, the parameter set (`whisky_satellites_2`) should be read in, and the AU automation program executed. Note for this (and the remaining experiments) all the AU program does is execute a Python script which performs the necessary steps. This experiment acquires a reverse INEPT spectrum of the ethanol CH2/CH3 signals. The Jython driver phases the spectrum and peak picks (within narrow ranges to avoid the residual C-12 isotopomer signals) the C-13 signals, calculating the mid-point of each of the quartet and triplet, and their distance apart. This allows determination of the frequency to 'sit' on resonance on F1 in the final experiment, and the offset frequency to simultaneously suppress. The script calculates the necessary shaped pulse, called "EthanolShape". The AU program is `createEthanolShape`.

**Expno 12** is the third experiment. Parameter set (`whisky_carbon`) It acquires a simple zgig 13C spectrum in one scan. The `createCarbonShape` AU program dispatches the carbon stage, which peak-picks the spectrum and finds the midpoint of the two ethanol carbon signals. The decoupling pulse in the final experiment is applied simultaneously at both frequencies, whilst the channel is set to the midpoint frequency between them. Again, frequency ranges are defined for peak picking, although only two signals should be observed in the experiment as described. If samples had high levels of acetone, methanol, or other organic solvent, there may be additional peaks which should not be picked. The calculated pulse lengths and shape (CarbonShape) is stored.

**Expno 13** is the final experiment. Parameter set (`whisky_final`) which acquires the solvent suppressed spectrum. The `acqWhiskey` AU program dispatches the final stage. The driver reads the offsets, pulse lengths, and power settings from experiments 10–12 for the current dataset, then starts the acquisition. It performs a couple of quick power level checks to protect against damage to the hardware - if the wrong peaks have been picked, the power levels may be wildly off and far too high. Acquisition will not start if the power level is too high.

## Shared Jython driver

Install [whisky.py](py/whisky.py) alongside the three compatibility scripts in the TopSpin Python user directory. The existing AU program names and parameter sets remain the IconNMR entry points. The water AU still handles channel routing, pulse calibration, the water search, and the overview acquisition. The existing power-calibration AU programs supply the RF power settings, and ShapeTool generates both waveforms.

For manual operation, select the relevant experiment in TopSpin and invoke one stage at a time.

| Expno | Manual command | Operation |
|---:|---|---|
| 10 | `xpy whisky.py water` | Run the water AU on the overview dataset. Use `xpy whisky.py water high-abv` for the high-ABV overview. |
| 11 | `xpy whisky.py ethanol acq` | Acquire the reverse INEPT and generate the ethanol shape. |
| 12 | `xpy whisky.py carbon acq` | Acquire the carbon spectrum and generate the decoupling shape. |
| 13 | `xpy whisky.py final` | Transfer the parameters from experiments 10–12, check attenuation, and acquire the final spectrum. |

Omit `acq` for experiment 11 or 12 to use an existing spectrum. Experiment 12 expects the spectrum to be processed and phased in that mode. The previous Jython command names still dispatch their corresponding stages.

## Ethanol pulse timing

Experiment 11 applies the +1.53 Hz (CH₂) and +1.11 Hz (CH₃) isotope corrections before calculating the separation in Hz. It chooses the integer number of off-resonance cycles closest to a nominal 50 ms pulse, then divides that count by the measured separation to get the ideal duration. This gives about 74 cycles near 600 MHz and 98 near 800 MHz for a 2.46 ppm separation. Use the measured separation for each sample.

The ethanol shape uses 1,000 points. On the original SGU, a point must last a multiple of 25 ns, which sets the total pulse duration on a 25 µs grid. The script rounds to the nearest grid duration and uses it for shape modulation, power calculation, and P23. The experiment 11 debug file records the target cycle count and the residual off-resonance phase from rounding.

The separate carbon shape calculation varies the point count and duration to suit a much shorter pulse. The [legacy ethanol script](legacy/) preserves the previous fixed 100-cycle rule.

## Validation status (2026-12-04)

**TopSpin 3.6, live IconNMR dispatch, and spectrometer acquisition remain untested as of December 4, 2026.** Offline replays of the consolidated Jython driver passed for the archived 600 MHz samples S13-0091 and S14-1941 under the Jython runtimes bundled with TopSpin 4.5.0 and 5.1.0. The replays used mocked TopSpin commands to check the compatibility launchers, water AU dispatch, both ShapeTool command sequences, final parameter transfer, and acquisition stop conditions. The 800 MHz results are projections using the archived peak positions in ppm.

| Archived sample | Acquired P23 | Replayed 600 MHz timing | Projected 800 MHz timing |
|---|---:|---:|---:|
| S13-0091 | 50.095 ms | 74 cycles, 50.100 ms | 98 cycles, 49.825 ms |
| S14-1941 | 50.094 ms | 74 cycles, 50.100 ms | 98 cycles, 49.825 ms |

### Offline WaveMaker comparison

The acquisition workflow uses ShapeTool. The WaveMaker comparison is a separate offline test. Fresh ShapeTool and WaveMaker references were generated on a TopSpin 4.5.0 data station using archived offsets and calibration. The largest relative RMS difference between the complex waveform samples was 0.00047% for the 1,000-point, 50.100 ms ethanol shape and 0.00052% for the 504-point, 2.457 ms carbon shape. The comparison applied no fitted gain or phase correction.

The [S13-0091](validation/codex_exact_S13-0091.par) and [S14-1941](validation/codex_exact_S14-1941.par) WaveMaker parameter files are fixed test inputs. On the 4.5.0 data station, `wvm -f <file>` read these files from `exp/stan/nmr/wavemaker/par` and generated shapes in the active scratch dataset without applying the proposed power settings. The test temporarily set `clockrate = 40 MHz` in `wvm_globals` to reproduce the carbon dwell of 4.875 µs, then restored the original setting.

The ethanol recipe uses two CW components with a phase correction of 180° × (Δν × T − N) on the off-resonance component, with Δν in Hz, T in seconds, and N the integer cycle count. The carbon cosine recipe sets the B1 amplitude per sideband to half the desired peak B1 of the combined waveform. WaveMaker generated the requested 1,000 ethanol points and recommended a higher count for its phase-increment criterion.

Bruker documents the older pulse-program comment and USERA interfaces in 3.6. The exact WaveMaker recipes, waveform handoff, and resulting suppression still need to be checked on the target TopSpin version and instrument. [TopSpin 3.6 release letter](https://csb.vanderbilt.edu/nmr/software/downloads/ReleaseLetters/Release_Letter_3.6.0.pdf#page=16)

## Installation

The acquisition scripts use TopSpin's embedded Jython and AU. Copy the contents of each repository folder to the corresponding user directory under the TopSpin installation's `exp/stan/nmr` tree, using the paths configured for the instrument.

| Repository folder | TopSpin user directory |
|---|---|
| [AU programs](au/) | `au/src/user` |
| [Jython scripts](py/) | `py/user` |
| [Acquisition parameter sets](par/) | `par/user` |
| [Pulse programs](pp/) | `lists/pp/user` |
| [Decoupling programs](cpd/) | `lists/cpd/user` |
| [Example shapes](wave/) | `lists/wave/user` |

Keep the filenames when installing so the AU wrappers, parameter sets, and pulse programs resolve their dependencies. The example shapes are references. Experiments 11 and 12 generate the sample-specific shapes for experiment 13.

The scripts were originally written by Boris Mitrovic and modified by Will Kew and are distributed under the GPL v3. Example acquisitions are available in the [2017 paper data deposit](https://doi.org/10.7488/ds/2064) and the [Edinburgh Standard Sample Set](https://doi.org/10.7488/ds/2487).
