# TopSpin development skills

These skills capture workflows that recur when building TopSpin add-ons, evaluating NMR processing methods, and maintaining older automation. Each directory contains a `SKILL.md` entry point that can be copied into the skills location used by your agent.

| Skill | Use it when |
| --- | --- |
| [topspin-integration](topspin-integration/SKILL.md) | You need to choose a scripting environment, prototype a native display or processing feature, or give an agent a bounded way to call TopSpin. |
| [topspin-processing-rd](topspin-processing-rd/SKILL.md) | You need to understand Bruker data, compare processing methods, or publish and verify derived spectra. |
| [topspin-legacy-migration](topspin-legacy-migration/SKILL.md) | You need to recover the behavior of a legacy workflow, consolidate AU and Jython scripts, or port an algorithm across runtimes. |

Put repository-wide working rules in that repository’s `AGENTS.md`. Test commands, approved execution environments, and working-directory conventions are examples. Keep version-specific recipes and experimental findings in project documentation. Put a procedure in a skill when it applies across repositories and saves an agent from having to rediscover consequential decisions.

The bundle uses general workflows and stock interface names. For public examples, use synthetic fixtures or data with documented redistribution terms. Check screenshots, logs, settings, and generated files for local paths and private identifiers before sharing them.
