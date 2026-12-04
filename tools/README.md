# Standalone TopSpin tools

- [NUS simulator](nus-simulator/NUS_Sim.py) builds NUS datasets from existing uniformly sampled data.
- [Contour levels](display/clevfix.py) adjusts the levels and spacing of 2D contours.
- [Multiple display](display/displayMDInt.py) opens datasets together in multiple display mode.

## TopSpin dark mode and spectrum presets

Download [topspin_dark_mode.py](theme/topspin_dark_mode.py) and run it with **`xpy`** in Windows TopSpin. The installer uses TopSpin's Jython environment, so `xpy3` is unsupported. The script is self-contained and uses your existing TopSpin installation. It requires TopSpin 4.0 or later and shows a warning on versions outside 4.5.0, 5.0.0, and 5.1.0.

- Choose **Install Dark app theme**, **Install Hot Pink app theme**, or **Install Hot Pink Light app theme**, then restart TopSpin. The Hot Pink app themes leave your current spectrum scheme selected. To restore your prior app styling, choose **Remove installed app theme** and restart.
- Choose **Add Graphite spectrum preset**, **Add Hot Pink spectrum preset**, or **Add Hot Pink Light spectrum preset** to register a preset without changing your active scheme. Select a preset under **Spectra Display Preferences → Spectrum colors → Change spectral window color scheme**. Bruker's **Dark** and **Light** remain available. **Hot Pink Light** uses an off-white canvas with raspberry positive contours and dark teal negative contours.
- To remove a bundled spectrum preset, select another scheme first. Then run `xpy <path-to-topspin_dark_mode.py> remove-graphite`, `xpy <path-to-topspin_dark_mode.py> remove-hot-pink-spectra`, or `xpy <path-to-topspin_dark_mode.py> remove-hot-pink-light-spectra`.

The installer stores its changes and rollback information in your TopSpin user profile.
