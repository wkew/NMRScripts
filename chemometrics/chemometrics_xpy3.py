"""Launch the TopSpin Chemometrics Toolkit with xpy3."""

import argparse
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.dont_write_bytecode = True

from bruker.api.topspin import Topspin
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.widgets import SpanSelector

from chemometrics_theme import style_controls
from chemometrics_topspin import (GRID_WARNING_FRACTION, PRESETS, compute, dataset_label, load_series,
                                  processing_grid, project_candidates, publish, series_candidates, show_series,
                                  source_path)


class ChemometricsApp:
    def __init__(self, root, top, *, output_root=""):
        self.root = root
        self.top = top
        self.background = style_controls(root)
        self.candidates = []
        self.selected = []
        self.source = []
        self.grid = None
        self.ranges = []
        self.output = []
        self.preview = None
        self.preview_request = None
        self.single_preview = False
        self.last_picker = None
        self.range_patches = []
        self.selector = None
        self.status = tk.StringVar(value="Choose a series and load its processed spectra.")
        self.method = tk.StringVar(value="iCOshift")
        self.procno = tk.StringVar(value="5000")
        self.output_root = tk.StringVar(value=str(output_root))
        self.crop_high = tk.StringVar()
        self.crop_low = tk.StringVar()
        self.legacy_clip = tk.BooleanVar(value=True)
        self.include_baseline = tk.BooleanVar(value=False)
        root.title("TopSpin Chemometrics")
        root.geometry("1100x730")
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)
        pane = ttk.Panedwindow(frame, orient="horizontal")
        pane.pack(fill="both", expand=True)
        series = ttk.Frame(pane, padding=(0, 0, 12, 0), width=290)
        processing = ttk.Frame(pane)
        pane.add(series, weight=0)
        pane.add(processing, weight=1)

        ttk.Button(series, text="Find series from current TopSpin data",
                   command=self.read_current).pack(fill="x")
        self.find_project_button = ttk.Button(series, text="Find spectra in project…",
                                              command=lambda: self.browse(project=True))
        self.find_project_button.pack(fill="x")
        ttk.Button(series, text="Browse dataset folder…", command=self.browse).pack(fill="x")
        ttk.Label(series, text="Matching processed spectra").pack(anchor="w", pady=(10, 2))
        self.available = tk.Listbox(series, selectmode="extended", exportselection=False, height=8)
        self.available.bind("<<ListboxSelect>>", self.note_selection)
        self.available.pack(fill="both", expand=True)
        choices = ttk.Frame(series)
        choices.pack(fill="x")
        self.add_button = ttk.Button(choices, text="Add selected", command=self.add_selected)
        self.add_button.pack(side="left", expand=True, fill="x")
        ttk.Button(choices, text="Add all", command=lambda: self.add_paths(self.candidates)).pack(
            side="right", expand=True, fill="x")
        ttk.Button(series, text="Add individual procno…", command=self.add_file).pack(fill="x")
        ttk.Label(series, text="Processing order").pack(anchor="w", pady=(10, 2))
        self.cohort = tk.Listbox(series, selectmode="browse", exportselection=False, height=7)
        self.cohort.bind("<<ListboxSelect>>", self.note_selection)
        self.cohort.pack(fill="both", expand=True)
        row = ttk.Frame(series)
        row.pack(fill="x")
        ttk.Button(row, text="Up", command=lambda: self.move(-1)).pack(side="left", expand=True, fill="x")
        ttk.Button(row, text="Down", command=lambda: self.move(1)).pack(side="left", expand=True, fill="x")
        ttk.Button(row, text="Remove", command=self.remove).pack(side="left", expand=True, fill="x")
        self.preview_selected_button = ttk.Button(series, text="Preview", command=self.preview_selected)
        self.preview_selected_button.pack(fill="x", pady=(4, 0))
        self.load_button = ttk.Button(series, text="Load series", command=self.load, style="Primary.TButton")
        self.load_button.pack(fill="x", pady=(4, 0))
        self.open_source_button = ttk.Button(series, text="Open input series in TopSpin",
                                             command=lambda: self._action(lambda: show_series(self.top, self.selected)))
        self.open_source_button.pack(fill="x")

        controls = ttk.Frame(processing)
        controls.pack(fill="x")
        ttk.Label(controls, text="Method").pack(side="left")
        self.method_choice = ttk.Combobox(controls, textvariable=self.method, values=list(PRESETS),
                                          state="readonly", width=10)
        self.method_choice.pack(side="left", padx=(4, 12))
        self.method_choice.bind("<<ComboboxSelected>>", self.method_changed)
        ttk.Label(controls, text="Optional crop (ppm)").pack(side="left")
        ttk.Entry(controls, textvariable=self.crop_high, width=7).pack(side="left", padx=4)
        ttk.Entry(controls, textvariable=self.crop_low, width=7).pack(side="left")
        self.clip_option = ttk.Checkbutton(controls, text="Legacy negative cap", variable=self.legacy_clip)
        self.clip_option.pack(side="right")

        self.figure = Figure(figsize=(6.8, 4), layout="constrained")
        self.ax = self.figure.add_subplot()
        self.canvas = FigureCanvasTkAgg(self.figure, master=processing)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        toolbar = NavigationToolbar2Tk(self.canvas, processing, pack_toolbar=False)
        toolbar.pack(fill="x")
        ranges = ttk.Frame(processing)
        ranges.pack(fill="x", pady=(4, 6))
        self.range_text = ttk.Label(ranges, text="Drag on the spectrum overlay to add alignment ranges.")
        self.range_text.pack(side="left")
        ttk.Button(ranges, text="Clear ranges", command=self.clear_ranges).pack(side="right")
        ttk.Button(ranges, text="Undo range", command=self.undo_range).pack(side="right")
        destination = ttk.Frame(processing)
        destination.pack(fill="x", pady=(0, 6))
        ttk.Label(destination, text="Output root (blank = source experiments)").pack(side="left")
        ttk.Entry(destination, textvariable=self.output_root).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(destination, text="Browse…", command=self.choose_output_root).pack(side="right")
        actions = ttk.Frame(processing)
        actions.pack(fill="x")
        self.preview_button = ttk.Button(actions, text="Preview series", command=self.preview_result)
        self.preview_button.pack(side="left")
        ttk.Label(actions, text="New procno").pack(side="left", padx=(8, 4))
        ttk.Entry(actions, textvariable=self.procno, width=7).pack(side="left")
        self.baseline_option = ttk.Checkbutton(actions, text="Save baseline to procno + 1",
                                               variable=self.include_baseline)
        self.baseline_option.pack(side="left", padx=8)
        self.write_button = ttk.Button(actions, text="Write new procnos", command=self.write, style="Primary.TButton")
        self.write_button.pack(side="right")
        self.open_button = ttk.Button(actions, text="Open result series in TopSpin", command=self.open_result)
        self.open_button.pack(side="right", padx=5)
        ttk.Label(frame, textvariable=self.status, wraplength=1040).pack(fill="x", pady=(8, 0))
        self.method_changed()
        self.draw_overlay()

    def _action(self, operation):
        try:
            return operation()
        except Exception as error:
            self.status.set(str(error))
            messagebox.showerror("TopSpin Chemometrics", str(error), parent=self.root)
            return None

    def choose_output_root(self):
        start = Path(self.output_root.get()).expanduser() if self.output_root.get().strip() else None
        if start is None or not start.is_dir():
            path = self.browser_dataset()
            start = path.parents[2] if path else None
        folder = filedialog.askdirectory(parent=self.root, title="Choose output data root", mustexist=True,
                                         initialdir=start)
        if folder:
            self.output_root.set(folder)

    def offer(self, folder, procno):
        self.show_candidates(series_candidates(folder, procno), f"at procno {procno}")

    def show_candidates(self, paths, description):
        self.candidates = paths
        self.available.delete(0, "end")
        for path in self.candidates:
            self.available.insert("end", dataset_label(path))
        self.status.set(f"Found {len(paths)} processed 1D spectra {description}.")

    def note_selection(self, event):
        self.last_picker = event.widget

    def browser_dataset(self):
        for picker in (self.last_picker, self.cohort, self.available):
            if picker is not None and (selection := picker.curselection()):
                paths = self.selected if picker is self.cohort else self.candidates
                return paths[selection[0]]
        current = self.top.getDataProvider().getCurrentDatasetIdentifier()
        if current:
            try:
                return source_path(current)
            except (OSError, ValueError):
                return None
        return None

    def read_current(self):
        def read():
            current = self.top.getDataProvider().getCurrentDatasetIdentifier()
            if not current:
                raise ValueError("Open a processed 1D spectrum in TopSpin first")
            path = source_path(current)
            self.offer(path.parents[2], path.name)
            if path in self.candidates:
                self.available.selection_set(self.candidates.index(path))
                self.last_picker = self.available
        self._action(read)

    def browse(self, *, project=False):
        title = "Choose the project folder containing sample datasets" if project else "Choose the dataset folder"
        path = self.browser_dataset()
        start = path.parents[3 if project else 2] if path else None
        selected = filedialog.askdirectory(title=title, parent=self.root, mustexist=True, initialdir=start)
        if not selected:
            return
        dialog = tk.Toplevel(self.root, background=self.background)
        dialog.title("Find spectra in project" if project else "Source procno")
        dialog.transient(self.root)
        dialog.grab_set()
        fields = []
        if project:
            fields.append(("Expno", path.parents[1].name if path else ""))
        fields.append(("Procno", path.name if path else "1"))
        entries = []
        for row, (label, value) in enumerate(fields):
            ttk.Label(dialog, text=label).grid(row=row, column=0, padx=(12, 4), pady=6, sticky="w")
            entry = ttk.Entry(dialog, width=10)
            entry.insert(0, value)
            entry.grid(row=row, column=1, padx=(0, 12), pady=6)
            entries.append(entry)

        def accept():
            def update():
                try:
                    numbers = [int(entry.get()) for entry in entries]
                except ValueError:
                    raise ValueError("Enter a positive integer for each number") from None
                if any(number < 1 for number in numbers):
                    raise ValueError("Enter a positive integer for each number")
                if project:
                    expno, procno = numbers
                    paths = project_candidates(selected, expno, procno)
                    self.show_candidates(paths, f"at expno {expno}, procno {procno}")
                else:
                    self.offer(selected, numbers[0])
                dialog.destroy()
            self._action(update)
        ttk.Button(dialog, text="Find" if project else "List experiments", command=accept).grid(
            row=len(fields), columnspan=2, pady=8)
        dialog.bind("<Return>", lambda _: accept())
        entries[0].focus_set()

    def add_file(self):
        selected = filedialog.askdirectory(title="Choose an individual pdata procno folder", parent=self.root,
                                           mustexist=True, initialdir=self.browser_dataset())
        if selected:
            self._action(lambda: self.add_paths([source_path(selected)]))

    def add_paths(self, paths):
        self.selected.extend(path for path in paths if path not in self.selected)
        self.refresh_cohort()

    def add_selected(self):
        self.add_paths([self.candidates[index] for index in self.available.curselection()])

    def refresh_cohort(self):
        self.cohort.delete(0, "end")
        for path in self.selected:
            self.cohort.insert("end", dataset_label(path))
        self.source = []
        self.grid = None
        self.ranges.clear()
        self.draw_overlay()
        self.status.set(f"{len(self.selected)} spectra in the processing list. Load the series to see the overlay.")

    def move(self, step):
        choice = self.cohort.curselection()
        if choice and 0 <= choice[0] + step < len(self.selected):
            index = choice[0]
            new = index + step
            self.selected[index], self.selected[new] = self.selected[new], self.selected[index]
            self.refresh_cohort()
            self.cohort.selection_set(new)

    def remove(self):
        choice = self.cohort.curselection()
        if choice:
            del self.selected[choice[0]]
            self.refresh_cohort()

    def load(self):
        def read():
            source = load_series(self.top, self.selected)
            grid = processing_grid(source)
            if grid.difference > GRID_WARNING_FRACTION:
                messagebox.showwarning("Large ppm grid difference",
                                       f"Shared coverage, width or point spacing differs by up to {grid.difference:.1%} "
                                       "relative to the first spectrum. Processing will use only the shared range.",
                                       parent=self.root)
            self.source, self.grid = source, grid
            self.ranges.clear()
            self.draw_overlay()
            status = f"Loaded {len(self.source)} spectra."
            if grid.adjusted:
                status += f" Processing will use the shared range {grid.axis[-1]:.6g} to {grid.axis[0]:.6g} ppm."
            self.status.set(status)
        self._action(read)

    def method_changed(self, _=None):
        align_method = self.method.get() == "iCOshift"
        self.clip_option.configure(state="disabled" if align_method else "normal")
        self.baseline_option.configure(state="disabled" if align_method else "normal")
        if self.selector is not None:
            self.selector.set_active(align_method)
        self.refresh_ranges()

    def draw_overlay(self, corrected=None, *, single=None):
        if self.selector is not None:
            self.selector.disconnect_events()
            self.selector = None
        self.range_patches = []
        self.single_preview = single is not None
        self.ax.clear()
        self.ax.set(xlabel="Chemical shift (ppm)", ylabel="Scaled intensity")
        displayed = self.source if single is None else [single]
        for i, item in enumerate(displayed):
            values = item.real if corrected is None else corrected[i]
            self.ax.plot(item.axis, values, lw=.8, alpha=.8)
        if displayed:
            axis = self.grid.axis if single is None else single.axis
            self.ax.set_xlim(axis[0], axis[-1])
        if self.source and single is None:
            self.selector = SpanSelector(self.ax, self.range_drawn, "horizontal", useblit=True,
                                         button=1, props={"facecolor": "#176970", "alpha": .24})
            self.selector.set_active(self.method.get() == "iCOshift")
        self.refresh_ranges()
        self.canvas.draw_idle()

    def refresh_ranges(self):
        for patch in self.range_patches:
            patch.remove()
        self.range_patches = []
        if self.single_preview:
            self.range_text.configure(text="Single spectrum preview. Load the series to draw alignment ranges.")
        elif self.method.get() != "iCOshift":
            self.range_text.configure(text="Baseline correction uses the full spectrum or the optional crop.")
        elif self.ranges:
            self.range_text.configure(text=f"{len(self.ranges)} alignment ranges selected")
            self.range_patches = [self.ax.axvspan(low, high, color="#176970", alpha=.16)
                                  for high, low in self.ranges]
        else:
            self.range_text.configure(text="Drag on the spectrum overlay to add alignment ranges.")
        self.canvas.draw_idle()

    def range_drawn(self, first, second):
        if self.source and first != second:
            high, low = sorted((first, second), reverse=True)
            axis = self.grid.axis
            self.ranges.append((min(high, float(axis[0])), max(low, float(axis[-1]))))
            self.refresh_ranges()

    def clear_ranges(self):
        self.ranges.clear()
        self.refresh_ranges()

    def undo_range(self):
        if self.ranges:
            self.ranges.pop()
            self.refresh_ranges()

    def current_preview(self):
        if not self.source:
            raise ValueError("Load a series before processing")
        bounds = [self.crop_high.get().strip(), self.crop_low.get().strip()]
        if any(bounds) and not all(bounds):
            raise ValueError("Enter both crop bounds or leave both blank")
        crop = tuple(map(float, bounds)) if all(bounds) else None
        request = (self.method.get(), tuple(self.ranges), crop, self.legacy_clip.get())
        if self.preview is None or self.preview.source is not self.source or request != self.preview_request:
            self.preview = compute(self.source, *request)
            self.preview_request = request
        return self.preview

    def preview_result(self):
        def run():
            self.preview = self.current_preview()
            self.draw_overlay(self.preview.corrected)
            self.status.set(f"{self.preview.method} preview. No datasets were written.")
        self._action(run)

    def preview_selected(self):
        def run():
            selection = self.cohort.curselection()
            if not selection:
                raise ValueError("Select one spectrum in the processing list to preview")
            item, = load_series(self.top, [self.selected[selection[0]]])
            self.draw_overlay(single=item)
            self.status.set(f"Input spectrum {dataset_label(item.path)}")
        self._action(run)

    def write(self):
        def run():
            output_root = self.output_root.get().strip() or None
            self.status.set("Computing, staging and verifying derived files…")
            self.root.update_idletasks()
            self.preview = self.current_preview()
            self.output = publish(self.top, self.preview, int(self.procno.get()),
                                  output_root=output_root,
                                  include_baseline=self.include_baseline.get() and self.method.get() != "iCOshift")
            self.draw_overlay(self.preview.corrected)
            self.status.set(f"Wrote and verified {len(self.output)} new procnos. "
                            f"First result: {self.output[0]['path']}")
        self._action(run)

    def open_result(self):
        def show():
            if not self.output:
                raise ValueError("Write results before opening them in TopSpin")
            show_series(self.top, (item["path"] for item in self.output if item["role"] == "corrected"))
        self._action(show)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", default=os.environ.get("NMR_CHEMOMETRICS_OUTPUT_ROOT", ""),
                        help="Optional separate TopSpin data folder for derived spectra")
    args = parser.parse_args()
    top = Topspin()
    if not str(top.getVersion()).startswith("TopSpin 4.5"):
        raise RuntimeError("This workflow requires a running TopSpin 4.5 network interface")
    root = tk.Tk()
    app = ChemometricsApp(root, top, output_root=args.output_root)
    app.read_current()
    root.mainloop()


if __name__ == "__main__":
    main()
