# TopSpin development skills

These skills capture workflows that recur when building TopSpin add-ons, evaluating NMR processing methods, and maintaining older automation. Each directory contains a `SKILL.md` entry point that can be copied into the skills location used by your agent.

| Skill | Use it when |
| --- | --- |
| [topspin-integration](topspin-integration/SKILL.md) | You need to choose a scripting environment, prototype a native display or processing feature, or give an agent a bounded way to call TopSpin. |
| [topspin-processing-rd](topspin-processing-rd/SKILL.md) | You need to understand Bruker data, compare processing methods, or publish and verify derived spectra. |
| [topspin-legacy-migration](topspin-legacy-migration/SKILL.md) | You need to recover the behavior of a legacy workflow, consolidate AU and Jython scripts, or port an algorithm across runtimes. |

### Worked references

| Task | Reference |
| --- | --- |
| Verify a signed spectrum after reconstruction | [Phase and quantitative validation](topspin-processing-rd/references/phase-validation.md) includes an executable synthetic control and a native comparison procedure. |
| Run a reproducible native processing check | [Native processing smoke test](topspin-integration/references/native-processing-check.md) covers startup, target selection, and saved output. |
| Validate a port of a numerical method | [Numerical port validation](topspin-legacy-migration/references/numerical-port-validation.md) applies a staged comparison to the public Whisky example. |
| Read Bruker files directly | [Bruker data facts](topspin-processing-rd/references/bruker-data-facts.md) covers padding, storage types, scaling, tiles, axes, group delay and NUS. [bruker_read.py](topspin-processing-rd/scripts/bruker_read.py) decodes the saved files. |
| Translate AU, Jython and Python 3 calls | [API equivalents](topspin-legacy-migration/references/api-equivalents.md) maps the common calls. [fake_topspin.py](topspin-legacy-migration/scripts/fake_topspin.py) replays a Jython script with a recording fake. |
| Author and deploy acquisition resources | [Pulse programs, parameter sets, CPD, and waveforms](topspin-integration/references/acquisition-resources.md) covers deployment and calibration checks. |

The scripts need CPython 3.9+ and the reader needs NumPy. The test suites need pytest. Run each folder's tests with `python -m pytest -q` from its `scripts` directory. Tests that use TopSpin's shipped `examdata` or this repository's `whisky.py` skip when those files are absent.

Put repository-wide working rules in that repository’s `AGENTS.md`. Test commands, approved execution environments, and working-directory conventions are examples. Keep version-specific recipes and experimental findings in project documentation. Put a procedure in a skill when it applies across repositories and saves an agent from having to rediscover consequential decisions.

The bundle uses general workflows and stock interface names. For public examples, use synthetic fixtures or data with documented redistribution terms. Check screenshots, logs, settings, and generated files for local paths and private identifiers before sharing them.
