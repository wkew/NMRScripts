Various TopSpin AU and Python scripts.

[Whisky Solvent Suppression](./WhiskySolSup.md)

Python Script "clevfix.py" fixes the contour levels in TopSpin to make 2D spectra look nicer.

## TopSpin dark mode and spectrum presets

Download [topspin_dark_mode.py](./py/topspin_dark_mode.py) and run it with the `xpy` command in Windows TopSpin. The script is self-contained and uses your existing TopSpin installation. It requires TopSpin 4.0 or later and shows a warning on versions outside 4.5.0, 5.0.0, and 5.1.0.

- Choose **Install Dark app theme** or **Install Hot Pink app theme**, then restart TopSpin. To restore your prior app styling, choose **Remove installed app theme** and restart.
- Choose **Add Graphite spectrum preset** or **Add Hot Pink spectrum preset** to register a preset without changing your active scheme. Select a preset under **Spectra Display Preferences → Spectrum colors → Change spectral window color scheme**. Bruker's **Dark** remains available.
- To remove a bundled spectrum preset, select another scheme first. Then run `xpy <path-to-topspin_dark_mode.py> remove-graphite` or `xpy <path-to-topspin_dark_mode.py> remove-hot-pink-spectra`.

The installer stores its changes and rollback information in your TopSpin user profile.
