# Native processing smoke test

Use a disposable copy of a completed acquisition or a redistributable fixture. A smoke test should exercise the same entry point as the final tool and leave a native spectrum that can be inspected independently.

## Establish the processing session

1. Open the intended TopSpin processing session through its normal launcher. Record the exact build, OS, Python and SDK versions, and the capability under test. Confirm normal desktop startup and the SDK import separately.
2. Use the installed help and SDK examples to start and identify the documented network interface for the build. Try a read-only API operation against that session, such as reading a known parameter on the fixture. Record service reachability, the resolved dataset, and the returned value. The desktop, SDK import, service connection, and command authorization each need their own check. [Bruker TopSpin Python interface](https://www.bruker.com/en/products-and-solutions/mr/nmr-software/topspin/topspin-python-interface.html)
3. For a separate worker, run the SDK client where it can reach the intended processing session. A local worker can receive approved jobs from a separate client and keep the TopSpin connection local. Use the documented SDK or command interface for the installed version.

## Process an explicit target

- Choose a fresh processing destination and capture its initial state. Point the processing call to the exact dataset, experiment, and processing number if the API supports an explicit dataset context. If the integration uses the selected spectrum, verify and record the selection immediately before dispatch.
- Use a documented processing command appropriate to the fixture, such as `xfb` on a compatible 2D acquisition or `ft3d` on a compatible dense 3D acquisition. Wait for completion through the supported interface. Verify that the expected components were created for this run and decode their shape, calibration, and intensity scaling. Compare values against a matched reference. Use exact hashes for independently reproducible binary outputs or a declared numerical tolerance where encodings or builds differ.
- To test a dataset-bound call, deliberately leave a different disposable spectrum selected. Verify that the intended destination gained fresh output and check whether the selected spectrum and its files were preserved. When using a selection-based command, verify the expected selection changes and restore the previous view if your tool promises to do so.
- Record startup, connection, command dispatch, and artifact verification independently. On timeout after dispatch, inspect the intended output and processing state before retrying. Keep one result per build and operation, with the exact fixture and processing settings.

Use the same pattern at increasing scope. A read-only probe isolates service setup. A one-command fixture exercises the native processing path. A larger end-to-end comparison can then exercise export, native processing and scientific checks together.
