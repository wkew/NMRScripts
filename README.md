# NMRScripts

- [Whisky solvent suppression](solvent-suppression/) contains the four-experiment workflow, setup instructions, pulse programs, and parameter sets.
- [Standalone TopSpin tools](tools/) contains the theme installer, NUS simulator, and display scripts.
- [TopSpin Chemometrics Toolkit](chemometrics/) aligns processed 1D spectra and corrects baselines in TopSpin 4.5.
- [TopSpin development skills](skills/) covers integrations, processing R&D, and legacy script migration.

## Use the skills in Codex

Copy the skill directories you want from `skills/` into `.agents/skills/` at the root of your project, or into `~/.agents/skills/` to use them across projects. Copy each whole directory so Codex can find its `SKILL.md` and any supporting references.

In a Codex prompt, mention the skill by name with `$`. For example, `$topspin-integration Help me choose an interface for a TopSpin processing tool.` See the [Codex skills guide](https://learn.chatgpt.com/docs/build-skills) for discovery and invocation details.
