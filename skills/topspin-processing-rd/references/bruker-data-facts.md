# Bruker data facts

Checked against TopSpin 4.5.0 on Windows using three sources: the shipped *Bruker NMR Data Formats* (v004) and *Commands and Parameters* manuals, the installation's `examdata` datasets, and the direct-I/O reader in `bruker_nmr_api` 2.0.0. Treat each item as the first hypothesis for another build or acquisition console. Confirm it against that build's files before relying on it. [scripts/bruker_read.py](../scripts/bruker_read.py) reads saved files. It leaves digital-filter correction and spectral processing to the caller.

## Parameter files

| Fact | Consequence |
| --- | --- |
| Parameter files are JCAMP-DX text. TopSpin parameters start with `##$`. Arrays appear as `##$P= (0..63)` with the values on the following lines. Strings are wrapped in `<...>`. | A line-based `key=value` parser silently drops arrays such as `P`, `PLW`, `D` and `CNST`. |
| `acqu` and `proc` hold foreground values for the *next* run. `acqus` and `procs` hold the status of the data on disk. | Use the status files to describe how a spectrum was produced. A foreground value may have been edited after processing. |
| File suffixes count outward from the acquisition axis. In 2D, `acqus`/`procs` describe F2 (direct) and `acqu2s`/`proc2s` describe F1. In 3D, `procs` is F3, `proc2s` is F2 and `proc3s` is F1. | Command-line and API prefixes use F numbers instead. In a 2D dataset, `1s SI` reads `proc2s` and `2s SI` reads `procs`. |
| Enumerated values are stored as integers. `DTYPA`/`DTYPP` 0 = int32 and 2 = float64. `BYTORDA`/`BYTORDP` 0 = little-endian and 1 = big-endian. `FnMODE` is an index in the manual's listed order: undefined, QF, QSEQ, TPPI, States, States-TPPI, Echo-Antiecho. | Check the meaning of an unfamiliar code with `s <par>` in the target build. Don't guess it from the name. |
| Acquisition `SW` is in ppm and `SW_h` is in Hz. Processing `SW_p` is in Hz. | `SW_p` differs from `SW_h` after a strip transform (`STSR`/`STSI`). Use the processing values for a processed axis. |

## Raw data: `fid` and `ser`

- `DTYPA` = 0: value = int32 × 2^`NC`. `DTYPA` = 2: float64, and `NC` is unused. Both types occur in the shipped examples, in 1D and nD data alike, so a reader must handle both.
- Real and imaginary points alternate. `TD` counts both, so `TD` = 16384 gives 8192 complex points.
- **Each FID record is padded to a 1024-byte boundary**, in `ser` and also in 1D `fid`. In `examdata/exam_DNMR_Me2NCOMe/10`, `TD` = 24948 int32 points make 99 792 bytes of data in a 100 352-byte file. Row stride = ceil(`TD` × bytes ÷ 1024) × 1024. The direct-I/O `ser` reader in `bruker_nmr_api` 2.0.0 reshapes a region request without skipping padding. Its full-vector path returns the stored data including padding.
- For a 2D dataset, `TD` in `acqu2s` is the number of stored records, counting each quadrature component. One hypercomplex increment in States or echo/antiecho is two records.
- A digital filter delays the FID. For modern acquisitions, a valid `GRPDLY` in `acqus` gives the delay in complex sample intervals, and can be fractional. For older acquisitions without a usable `GRPDLY`, use a validated firmware table keyed by `DSPFVS` and `DECIM` before compensating. `exam_DNMR_Me2NCOMe` (`DSPFVS` = 12) is a shipped example. The reader can decode the FID independently of that correction. See the native `ft` comparison below for the phase sign and pivot.

## NUS

- A NUS acquisition stores `nuslist` next to `ser`, and `acqus` contains `NUSLIST= <automatic>` for a generated schedule. `nuslist` has one line per sampled hypercomplex increment. Coordinates are 0-based and listed in **acquisition order, not sorted**. In `Cyclosporine/211` the list starts 0, 260, 93 and has 128 entries with a maximum of 505.
- In that dataset, `NusTD` in `acqu2s` (1024) is the full dense grid in real points, so 512 complex. `TD` in `acqu2s` (256) counts stored records: 128 coordinates × 2 quadrature records. The `ser` size is 256 × row stride.
- `NusAMOUNT`, `NusSEED`, `NusT2` and `NusJSP` in `acqus` record how the schedule was generated. A file someone supplied may not match them, so the ordered `nuslist` is the authoritative record.
- In 3D and higher, the order of quadrature records within a coordinate depends on the pulse program. Confirm it with the [raw-layout checks](raw-layout.md) before assuming it.

## Processed data

- Files: `1r`/`1i`; `2rr`, `2ri`, `2ir`, `2ii`; `3rrr` and so on. `DTYPP` = 0: value = int32 × 2^`NC_proc`. The 4.5.0 examples and 5.0.0 live outputs checked here use int32. The quantization step for each stored component is **2^`NC_proc`**. Use this to set a tolerance for a write/read-back comparison.
- 2D and 3D files are stored as tiles: `XDIM` points per axis, from each axis's proc file. Tiles are ordered with the acquisition axis fastest, and so are the points within each tile. For a 2D array `A[F1, F2]`, reshape to (SI1/X1, SI2/X2, X1, X2), transpose to (0, 2, 1, 3), then reshape to (SI1, SI2). The SDK's `_organizeProcFiles` does the same. Reading without reassembling the tiles gives a plausible-looking but scrambled spectrum. The 4.5.0 shipped 2D examples checked here use a single tile. Test multi-tile reassembly separately. The live comparison below used a prior native multi-tile output.
- The ppm axis is left to right, high to low: ppm[i] = `OFFSET` − i × (`SW_p` / `SF`) / `SI` for i = 0 … `SI` − 1. This matches the SDK's `linspace(OFFSET, OFFSET - SW_p/SF, SI, endpoint=False)`. When the status parameters define an explicit axis, check `AXLEFT`, `AXRIGHT`, and `AXUNIT`. The reference reader uses those endpoints when they differ. The SDK's `getSW()` divides by `SFO1` rather than `SF`, so don't use it for processed axes.
- For a stripped spectrum, check whether `SI` or `STSI` matches the file size before building the axis.

## Native processing checks

Windows TopSpin 5.0.0 Processing (2025-12-15 12:40:24, build `local`).

- **2D tiling.** Native `xfb` at F1 × F2 `SI` = 2048 × 4096 still produced one tile for `exam_CMCse_1/3`. For the multi-tile check, reopened a disposable copy of the toolkit's Ubiquitin 202-derived experiment 8205, previously written by native TopSpin 5.0.0. Its `SI` was 512 × 1024 and its `XDIM` was 64 × 256. All 96 signed `2rr` values in four native `GETPROCDATA2D` regions crossing tile boundaries matched `read_processed` exactly after transposing the native result (horizontal index first). The files used `NC_proc=2`.
- **Group delay.** Native `ft` of copies of `exam_nmrquant/1` used `SI=65536`, `GRPDLY=67.9841613769531` and `PKNL` both off and on. With `PKNL` off, TopSpin's `1r + 1j*1i` matched `fftshift(fft(conj(fid), n=SI))` at relative complex RMS error below `7e-8`. With `PKNL` on, the correction in that convention was multiplication by `exp(+2j*pi*(i/SI)*GRPDLY)`, with index `i=0..SI-1` in stored spectrum order. Equivalently, zero-pad the conjugated FID to `SI`, circularly shift it left by `m=floor(GRPDLY)`, and apply `(-1)**m * exp(+2j*pi*(i/SI)*(GRPDLY-m))` after the shifted FFT. This split matched both components with relative complex RMS error about `7e-8` and no fitted gain or phase. Flipping the fraction's sign gave `1.66`. Dropping the leading samples changed the result. Verify again when using a different FFT convention, filter, or a transform that truncates the FID.

## Runtimes

- `xpy` runs Jython, a Python 2.7 dialect, inside the TopSpin JVM. It has **no numpy** and no Python 3 syntax. Bruker's functions are defined in `<install>/classes/lib/topspin_py/py/pycmd/TopCmds.py`. Parameter getters return **strings**.
- `xpy3` runs CPython. By default on Windows this is the bundled `<install>/python` (3.12 in 4.5.0); TopSpin Setup can select another interpreter. The SDK is `from bruker.api.topspin import Topspin`, and it reaches the desktop through the network interface on `localhost:3081`. Check whether the service is enabled in the active profile. Use the installed help for Preferences or `start_network_interface` and the permission requirements on the target build. Shipped examples are in `<install>/python/examples`.
