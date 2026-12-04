# Author and deploy TopSpin acquisition resources

Use the target installation's editors and configured paths. Work on a disposable experiment so you can check which resource TopSpin resolved, inspect the resulting parameters, and review the compiled sequence before instrument validation.

## Install the dependency set

| Resource | Default user location under `<tshome>/exp/stan/nmr` | Check the binding |
| --- | --- | --- |
| Pulse program | `lists/pp/user` | Open the unique `PULPROG` name with `edpul`. Check includes, compile flags, phase tables, channel assignments, and the parameters exposed by `ased`. |
| Parameter set | `par/user/<set-name>` | Save and load with `wpar` and `rpar <set-name> all`. Keep the set directory intact, including dimensional parameter files. Read back routing, `PULPROG`, `AUNM`, `CPDPRG` and shape names. |
| CPD program | `lists/cpd/user` | Inspect with `edcpd`. Trace the `cpds<n>` call to `CPDPRG<n>`, the active channel and its `PCPD` and power settings. Verify phase steps and when the pulse program switches decoupling off. |
| RF waveform | `lists/wave/user` | Preview with `edshape` or ShapeTool. Read back the selected `SPNAM`, its duration and power in the experiment. |
| AU and Jython | `au/src/user` and `py/user` | Compile AU on the target version with `cpluser` and verify the wrapper resolves its Jython script. Test the same named entry point used by IconNMR separately from a manual Jython launch. |

Use distinct names across user, shared, and vendor resources. In the 4.5.0 Commands and Parameters manual, acquisition looks up a pulse or CPD program in the database first and then in `PULPPROG_DIR` or `CPDPROG_DIR` if set. Prefix the environment value with `-` to search that directory first. These variables apply on the acquisition host, and `edpul` and `edcpd` do not consult them. Use `hist` to check an override. For parameter sets and waveforms, inspect the owner and directory in the installed browser and read back the active result after resolving the name. Use archived `pulseprogram`, `cpdprg2`, `spnam23` and `spnam24` snapshots when checking what an acquisition actually used.

## Check the waveform and calibration together

- An RF waveform such as [EthanolShape](https://github.com/wkew/NMRScripts/blob/master/solvent-suppression/wave/EthanolShape) is JCAMP-DX text with `##XYPOINTS= (XY..XY)` followed by normalized amplitude (0–100 percent) and phase (degrees) pairs, then `##END=`. Read the `##NPOINTS` adjacent to the data block. The same key near the top of the shipped example is annotated as a modification sequence number. Check the number of pairs and compare the complex waveform to a known shape when changing generators.
- Check the applied duration in the pulse program or CPD against the generated `SHAPE_LENGTH` in microseconds. Compute dwell as duration divided by point count and check the instrument's supported dwell grid. In the original Whisky SGU, 1,000 points and a 25 ns dwell tick give a 25 µs duration grid. The corrected driver uses the same rounded duration for modulation, power calibration and `P 23`. For carbon decoupling, check `P 24` and `PCPD 2` together.
- Read the probe- and channel-specific hard 90° pulse and power after `getprosol` and any sample calibration. The Whisky AU programs use `P 1`/`PLW 1` for proton and `P 3`/`PLW 2` for carbon. Check the shape's effective amplitude at the target frequencies, `SPW` or `SPdB`, and total RF on-time through repeat counts and decoupling. Lower attenuation in dB means higher power. Treat this project's attenuation cutoffs as checks for its own workflow. Have the instrument operator verify the applicable probe limits and routing before acquisition.

## Failure modes from the Whisky workflow

- The old ethanol script selected 100 modulation cycles. Changing field changes the absolute frequency separation in Hz, so that rule changed the duration with field. Use the measured separation, keep the post-rounding phase error visible, and carry the actual dwell and duration through all consumers.
- The final driver assumes experiments 10–12 belong to the same sample and procno as experiment 13. Verify the selection after each read and restore the final experiment before changing parameters. Check that the shape names resolve to this sample's generated files. The repository's example shapes are archived references and the workflow generates shapes under fixed names.
- The TopSpin 4.5.0 data-station WaveMaker comparison needed a compatible digitizer setting in its scratch copy and a 40 MHz WaveMaker clock for the archived carbon dwell. `wvm -f <file>` produced waveform files while read-back still showed the previous `SPNAM`, pulse durations and `SPW`. Check generation, assignment, and power as separate steps. The station comparison established waveform parity with ShapeTool. Live IconNMR dispatch and acquisition of the revised driver still require instrument evidence.

[Whisky workflow and validation](https://github.com/wkew/NMRScripts/blob/master/solvent-suppression/README.md) · [Pulse program](https://github.com/wkew/NMRScripts/blob/master/solvent-suppression/pp/whisky.du) · [CPD program](https://github.com/wkew/NMRScripts/blob/master/solvent-suppression/cpd/ch2_ch3.du) · [Final parameter set](https://github.com/wkew/NMRScripts/tree/master/solvent-suppression/par/whisky_final) · [Calibration AU](https://github.com/wkew/NMRScripts/blob/master/solvent-suppression/au/pulsec180_whiskey)
