# AU, Jython and Python 3 equivalents

Taken from the TopSpin 4.5.0 *AU Programming* (H146194_013) and *Python Programming* (H166420_005) manuals and from `bruker_nmr_api` 2.0.0 (`bruker/api/topspin.py`, `bruker/data/nmr.py`). Use the table to find the counterpart of a call, then confirm its behaviour in the target build. Rows marked † behave differently enough to change a port.

| Task | AU (C, `xau`) | Jython (`xpy`) | Python 3 SDK (`xpy3` or external) |
| --- | --- | --- | --- |
| Get the current dataset | `GETCURDATA` fills the globals `name`, `expno`, `procno`, `disk`, `user` | `CURDATA()` returns a sequence of four strings (name, expno, procno, dir), or `None` | `dp.getCurrentDataset()` returns an `NMRDataSet` or `None`; `getIdentifier()` gives its path |
| † Select another dataset | `DATASET(name, expno, procno, disk, user)`, or `IEXPNO`/`IPROCNO`/`REXPNO(n)`. These change the AU dataset. Use `SETCURDATA` before a `CPR_exec` or C statement that accesses that dataset. | `RE([name, expno, procno, dir])`, `RE_PATH(path)`, `RE_IEXPNO()`, `RE_IPROCNO()` | For dataset-bound operations, call `dp.getNMRData(path)` and use that object. Helpers: `getNextEXPNO`, `modifyIdentifier`. |
| † Read a parameter | `FETCHPAR("SI", &i1)` into a variable of the parameter's type. It reads the acquisition axis (F2 in 2D). F1 uses `FETCHPAR1`. | `GETPAR("SI")` returns a **string**; axis 0 is the acquisition axis. F1 is `GETPAR("SI", 1)` or `GETPAR("1 SI")`. | `ds.getPar("SI")` returns a **string**, using command-line syntax (`"1 SI"`, `"P 1"`) |
| Read a status parameter | `FETCHPARS`, `FETCHPAR1S` | `GETPARSTAT("SI")`, `GETPAR("status SI")`, `GETPAR("1s SI")` | `ds.getPar("status SI")`, `ds.getPar("1s SI")` |
| Write a parameter | `STOREPAR("SI", i1)`, `STOREPAR1`, `STOREPARS` | `PUTPAR("SI", "2048")` with a string value; `"status SI"`, `"1 SI"` | `ds.setPar("SI", 2048)` (converted with `str()`) |
| † Run a command | Dedicated macro (`EFP`, `ZG`) or `XCMD("cmd")`, which expands to `CPR_exec(cmd, WAIT_TERM)` and sets `AUERR` | `XCMD("cmd")` returns a `CmdThread`. `getResult()` is −1 when a processing command fails and `None` when a parameter dialog is cancelled. It is undefined with `NO_WAIT_TILL_DONE`. Uppercase helpers (`EFP()`, `FP()`, `APK0()`) live in `TopCmds.py`. | `ds.launch("efp", wait=True)` on a dataset object, or `top.executeCommand(cmd, dataset_path=..., wait=...)` |
| Script arguments | `i_argc`/`i_argv`. `i_argv[0]` is the AU program and `i_argv[1]` is `exec`, so user arguments start at index 2. `cmd` holds them as one string. | `sys.argv` | `sys.argv` |
| Stop or fail | `ERRORABORT` (−1), `STOPMSG(text)`, `QUIT` / `QUITMSG(text)`, which return `AUERR` | Raise an exception, or `EXIT()` | Raise an exception; `top.showError(text)` informs the user |
| Ask the user | `GETINT`, `GETFLOAT`, `GETSTRING` | `INPUT_DIALOG`, `CONFIRM`, `SELECT`, `DATASET_DIALOG` | `top.showMessage` and `top.showError` only. Take input from arguments or your own UI. |
| Read a spectrum | File I/O in C | `GETPROCDATA(from_ppm, to_ppm)` gives a 1D list, `GETPROCDATA2D` a 2D region | `ds.getSpecDataPoints()` (dict with `dataPoints`), `ds.getDataArray()` (xarray with coordinates), `ds.getRawDataPoints()` |
| Write a spectrum | File I/O, then fix the status parameters | `SAVE_ARRAY_AS_1R1I(reals, imags)`, 1D only; updates status `SI` | `dp.getNMRData(path, directIO=True)` and then `setDataVector(PROCDATA, array)` |
| Pause | `sleep(i1)` (seconds) | `SLEEP(s)` | `time.sleep(s)` |

## Differences that break ports

- **Types.** AU variables are typed, and the manual requires each one to match the parameter's type (int, float, double or text). An AU program that disagrees with the manual is worth a second look before you treat its numbers as the reference. Jython and the SDK return strings: `float(GETPAR("P 1"))`. Write back with `str()`, and keep the formatting the original produced if a downstream AU program parses the value.
- **Axis numbering.** Unprefixed reads target the acquisition axis for the calls above. In nD, `1` means F1. A status read on F1 uses `proc2s` in 2D or `proc3s` in 3D for processing parameters. Use F1 when translating `FETCHPAR1`.
- **Selection.** AU and Jython act on a *current dataset*, which changes when the script or the user selects another one. The SDK acts on the object you hold. For a Jython script that temporarily reads from other experiments, verify each selection with `CURDATA()` and restore the original in a `finally` block, as in `whisky.py`. When the name itself might be missing, also check that the expected dataset files exist.
- **Legacy `CURDATA`.** Some TopSpin 2.x scripts unpack five values (`name, expno, procno, disk, user`). The 4.5.0 manual and the 5.0.0 Processing probe use a four-element form. Check arity and path semantics when migrating.
- **Interpreter.** Jython is Python 2.7 without numpy. Code that is shared between `xpy` and `xpy3` has to stay in the common subset. Keep numpy in modules that only `xpy3` imports.
- **Command completion.** `XCMD(..., NO_WAIT_TILL_DONE)` and `launch(..., wait=False)` can return before the command finishes. Verify completion and check the expected files or parameters.

## Live Jython check

Windows TopSpin 5.0.0 Processing (2025-12-15 12:40:24, build `local`), Jython 2.7.2, Java 11.0.28. On a disposable copy of `exam_CMCse_1/3/pdata/1`, foreground and status sizes were distinct.

| Call | Returned string | File |
| --- | --- | --- |
| `GETPAR("SI")` | `8192` | `proc` (F2) |
| `GETPAR("SI", 1)` | `512` | `proc2` (F1) |
| `GETPAR("1 SI")` | `512` | `proc2` (F1) |
| `GETPAR("1s SI")` | `1024` | `proc2s` (F1 status) |

`RE` for a missing experiment number on an existing dataset opened the experiment chooser. After cancelling, it returned `None` and `CURDATA()` still identified the original selection. With a completely absent dataset name in an existing data root, `RE` also returned `None`. `CURDATA()` echoed the requested target, no files appeared, and parameter reads still returned values from the prior experiment. An undefined parameter returned `None`. `PUTPAR("SI", 2048)` raised `TypeError` at the Java string conversion and left `SI` at `8192`. The fake models these selection and read results without displaying the chooser.

## Replay before porting

[scripts/fake_topspin.py](../scripts/fake_topspin.py) records the Jython calls above and runs a script under CPython. Use it to capture the reference sequence of selections, reads, writes and commands from the legacy script, then assert that the port produces the same sequence. The fake handles TopSpin's `EXIT()` as a normal end to replay and propagates explicit Python exit statuses. Include the failure paths: a failed command, a missing dataset, and an out-of-range parameter before acquisition. [test_fake_topspin.py](../scripts/test_fake_topspin.py) replays this repository's `whisky.py` as a worked example. It checks that calibrations are copied between experiments and that acquisition is withheld when an attenuation check fails.

On the same 5.0.0 Processing build, a partial live replay of `whisky.py final` on copies of S13-0091 experiments 10–13 used native selection and parameter calls. The recorded order was `pulse_whiskey 12.5KHZ`, `pulsec180_whiskey 2457us`, `zgwait`, `fp`, `apk0f`, matching the fake and the driver before consolidation. The probe intercepted the two calibration commands and acquisition. Native `fp` and `apk0f` both returned 0. The archived TopSpin 3.2 audit trail records acquisition and later reprocessing, but does not contain the calibration dispatch sequence.
