---
name: topspin-integration
description: Discover, build, debug, or verify TopSpin integrations. Use for AU, Jython and xpy, Python 3 and xpy3, the TopSpin network service, configuration and deployment layout, pulse programs, parameter sets, CPD, shaped pulses, version compatibility, native displays, and agent-driven processing.
---

# Integrate with TopSpin

## Find the smallest supported entry point

- Start with the [interface, configuration, and compatibility map](references/platform-map.md) when choosing an interface, locating files or settings, qualifying a new TopSpin build, or planning unattended processing.
- Identify whether the target is a processing installation, an offline workstation, or an acquisition console. Use the manuals and examples shipped with that build. Check the interpreter, service, and license for the operation you need.
- **Keep the TopSpin adapter small**
  - Keep numerical algorithms, file transformations, and simulation state in code that can be tested outside the host.
  - Keep TopSpin imports, current-dataset lookup, UI objects, and command dispatch in a small adapter.
  - Favor documented interfaces.
  - Keep any internal viewer hooks optional and local to a version-checked adapter.
- **Probe on a disposable fixture**
  - Start with one observable action on a marked disposable fixture, such as opening it or changing one visible feature.
  - Validate the selected dataset and resulting artifact or display before adding a command sequence or optimizing it.
  - Use an isolated processing installation or temporary profile when available.
  - Keep the original installation and source datasets read-only during development probes.

For native rendering, profile changes, or agent command dispatch, read [native integration and agent operations](references/native-operations.md).

For testing a processing worker or SDK call through a running desktop, follow the [native processing smoke test](references/native-processing-check.md).

For pulse programs, parameter sets, CPD, and shaped pulses, follow [acquisition resource authoring and deployment](references/acquisition-resources.md).
