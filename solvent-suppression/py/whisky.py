"""TopSpin Jython driver for whisky solvent suppression (experiments 10-13)."""

# Based on the original TopSpin automation by Boris Mitrovic and Will Kew.
import os
import sys
from time import sleep


SHAPE_POINTS = 1000
NOMINAL_PULSE_SECONDS = 0.050
DWELL_TICK_US = 0.025
ETHANOL_WINDOWS = ((3.70, 3.58), (3.49, 3.40), (1.27, 1.12), (1.04, 0.85))
WARM_ETHANOL_WINDOWS = ((3.80, 3.69), (3.60, 3.50), (1.32, 1.25), (1.17, 1.07))
CARBON_WINDOWS = ((65, 55), (24, 14))
USAGE = "xpy whisky.py water [high-abv] | ethanol [acq] | carbon [acq] | final"


def run_command(command):
    if XCMD(command).getResult() == -1:
        raise ValueError("TopSpin command failed: " + command)


def current_dataset():
    dataset = CURDATA()
    if dataset is None:
        raise ValueError("Select the whisky experiment in TopSpin first.")
    return list(dataset)


def select_dataset(dataset):
    # RE opens a modal chooser for a missing experiment, and for a missing dataset name
    # CURDATA() reports the target while reads still use the previous experiment.
    name, expno, procno, disk = dataset
    if not os.path.isdir(os.path.join(disk, name, expno, "pdata", procno)):
        raise ValueError("Missing %s experiment %s procno %s under %s." % (name, expno, procno, disk))
    RE(dataset)
    selected = current_dataset()
    if (selected[:3] != dataset[:3] or
            os.path.normcase(os.path.normpath(selected[3])) !=
            os.path.normcase(os.path.normpath(dataset[3]))):
        raise ValueError("Could not select %s experiment %s." % (dataset[0], dataset[1]))


def read_parameters(dataset, expno, names):
    name, _, procno, disk = dataset
    select_dataset([name, expno, procno, disk])
    return [GETPAR(parameter) for parameter in names]


def processing_file(filename):
    name, expno, procno, disk = current_dataset()
    return os.path.join(disk, name, expno, "pdata", procno, filename)


def pick_peaks(windows, mi, pc, psign, pscal, required_count, retained_count):
    maxi = "100000000"
    for name, value in (("CY", "-3"), ("MI", mi), ("MAXI", maxi), ("PC", pc),
                        ("PSIGN", psign), ("PSCAL", pscal)):
        PUTPAR(name, value)
    with open(processing_file("peakrng"), "w") as handle:
        handle.write("P    #regions in PPM\n# low field   high field   mi   maxi\n")
        for start, end in windows:
            handle.write("  %s  %s  %s  %s\n" % (start, end, mi, maxi))

    run_command("PPL")
    result = GETPEAKSARRAY()
    if result is None:
        raise ValueError("No peak list found after PPL.")
    peaks = result.tolist()
    if len(peaks) < required_count:
        raise ValueError("Found %d peaks; at least %d are required. Check the peak-picking windows and PC."
                         % (len(peaks), required_count))
    if len(peaks) > required_count:
        print("WARNING: found %d peaks. The strongest %d will be used." % (len(peaks), retained_count))

    peaks.sort(key=lambda peak: abs(peak.getIntensity()), reverse=True)
    positions = sorted((peak.getPositions()[0] for peak in peaks[:retained_count]), reverse=True)
    if retained_count == 2 and len(peaks) > required_count:
        print("Used carbon peaks: %s" % positions)
    return positions


def water(high_abv):
    # Keep instrument routing and the pulsecal datasets in the existing AU programs.
    run_command("efindwater2-highABV.wk" if high_abv else "efindwater2.wk")


def ethanol_timing(separation_hz):
    """Return cycle count, ideal and hardware-grid durations in us, and phase error."""
    if not 0.0 < separation_hz < float("inf"):
        raise ValueError("The corrected ethanol peak separation must be positive and finite.")

    cycles = int(separation_hz * NOMINAL_PULSE_SECONDS + 0.5)
    if cycles < 1:
        raise ValueError("The corrected ethanol peaks are too close for a 50 ms pulse.")

    ideal_us = 1e6 * cycles / separation_hz
    # Round the dwell to the nearest SGU tick, keeping the shape at 1000 points.
    pulse_tick_us = SHAPE_POINTS * DWELL_TICK_US
    pulse_us = int(ideal_us / pulse_tick_us + 0.5) * pulse_tick_us
    phase_error_deg = 360.0 * (separation_hz * pulse_us / 1e6 - cycles)
    return cycles, ideal_us, pulse_us, phase_error_deg


def ethanol(acquire):
    run_command("rpar whisky_satellites_2 all")
    run_command("getprosol")
    if acquire:
        run_command("zgwait")
        EFP()
    run_command("apk0f")

    dataset = current_dataset()
    try:
        p1, = read_parameters(dataset, "10", ("P 1",))
    finally:
        select_dataset(dataset)
    PUTPAR("P 1", p1)

    temperature = float(GETPAR("1s TE"))
    windows = WARM_ETHANOL_WINDOWS if temperature > 301 else ETHANOL_WINDOWS
    peaks = pick_peaks(windows, "-100000000", "50", "both", "global", 14, 10)
    observe_mhz = float(GETPAR("SFO1"))
    if not 0.0 < observe_mhz < float("inf"):
        raise ValueError("SFO1 must be positive and finite to calculate ethanol offsets.")

    quartet_left = (peaks[0] + peaks[1]) / 2
    quartet_right = (peaks[2] + peaks[3]) / 2
    ch2_ppm = (quartet_left + quartet_right) / 2 + 1.53 / observe_mhz
    ch3_ppm = (peaks[5] + peaks[8]) / 2 + 1.11 / observe_mhz
    separation_hz = abs(ch2_ppm - ch3_ppm) * observe_mhz
    cycles, ideal_us, pulse_us, phase_error_deg = ethanol_timing(separation_hz)

    # Apply the same grid duration to the shape, calibration, and P23.
    run_command("st generate Rectangle %d 100 filename=EthanolShape" % SHAPE_POINTS)
    run_command("pulse180_whiskey %sus" % pulse_us)
    run_command("st manipulate EthanolShape offs m %s 2 0 %s" % (pulse_us, -separation_hz))
    PUTPAR("O3P", str(ch2_ppm))
    PUTPAR("SPNAM 23", "EthanolShape")
    PUTPAR("P 23", str(pulse_us))

    with open(processing_file("debugfile"), "w") as handle:
        handle.write("#O3P\tC4-C3Hz\tOriginalTime\tNewTime\n")
        handle.write("# Target cycles: %d; residual off-resonance phase (degrees): %+.6f\n"
                     % (cycles, phase_error_deg))
        handle.write("  %s\t%s\t%s\t%s\n" % (ch2_ppm, separation_hz, ideal_us, pulse_us))


def carbon_timing(separation_hz):
    if not 0.0 < separation_hz < float("inf"):
        raise ValueError("The carbon peak separation must be positive and finite.")
    ideal_us = 15e6 / separation_hz
    rounded_us = int(ideal_us) + (ideal_us % 1 > 0.5)

    # Preserve the original search order, floating-point test, and fallback.
    for pulse_us in (rounded_us, rounded_us + 1, rounded_us - 1):
        for points in range(470, 550):
            dwell_ticks = float(pulse_us) / points / DWELL_TICK_US
            if dwell_ticks % 1 == 0:
                return ideal_us, pulse_us, points
    return ideal_us, rounded_us - 1, 500


def carbon(acquire):
    run_command("rpar whisky_carbon all")
    run_command("getprosol")
    if acquire:
        run_command("zgwait")
        sleep(0.5)
        EFP()
        APK0()

    upper_ppm, lower_ppm = pick_peaks(CARBON_WINDOWS, "1", "30", "0", "0", 2, 2)
    separation_ppm = abs(upper_ppm - lower_ppm)
    separation_hz = separation_ppm * float(GETPAR("SFO1"))
    midpoint_ppm = lower_ppm + separation_ppm / 2
    ideal_us, pulse_us, points = carbon_timing(separation_hz)

    run_command("st generate Rectangle %d 100 filename=CarbonShape" % points)
    run_command("st manipulate CarbonShape cosm2 %d %s" % (pulse_us, separation_hz / 2))
    PUTPAR("O2P", str(midpoint_ppm))
    PUTPAR("SPNAM 24", "CarbonShape")
    PUTPAR("P 24", str(pulse_us))

    with open(processing_file("debugfile"), "w") as handle:
        handle.write("#O2P\tOriginalTime\tNewTime\tPoints\n")
        handle.write("  %s\t%s\t%s\t%s\n" % (midpoint_ppm, ideal_us, pulse_us, points))


def check_attenuation(name, value, minimum):
    if not minimum <= float(value) < float("inf"):
        raise ValueError("Aborting acquisition: %s is %s, expected at least %d dB."
                         % (name, value, minimum))


def final():
    dataset = current_dataset()
    try:
        p1, water_ppm, water_power = read_parameters(dataset, "10", ("P 1", "O1P", "PLdB 22"))
        p23, sp23, ethanol_ppm = read_parameters(dataset, "11", ("P 23", "SPdB 23", "O3P"))
        carbon_ppm, p24 = read_parameters(dataset, "12", ("O2P", "P 24"))
    finally:
        select_dataset(dataset)

    for name, value in (("P 1", p1), ("P 0", p1), ("P 23", p23), ("SPdB 23", sp23),
                        ("O1P", ethanol_ppm), ("O3P", water_ppm), ("PLdB 22", water_power),
                        ("O2P", carbon_ppm), ("P 24", p24), ("PCPD 2", p24)):
        PUTPAR(name, value)
    run_command("pulse_whiskey 12.5KHZ")
    run_command("pulsec180_whiskey %sus" % p24)

    check_attenuation("SPdB24", GETPAR("SPdB 24"), 10)
    check_attenuation("SPdB23", sp23, 50)
    run_command("zgwait")
    FP()
    run_command("apk0f")


def main(args):
    args = list(args)
    if args in (["water"], ["water", "high-abv"]):
        current_dataset()
        water(len(args) == 2)
    elif args in (["ethanol"], ["ethanol", "acq"]):
        current_dataset()
        ethanol(len(args) == 2)
    elif args in (["carbon"], ["carbon", "acq"]):
        current_dataset()
        carbon(len(args) == 2)
    elif args == ["final"]:
        final()
    else:
        raise ValueError(USAGE)


try:
    main(globals().get("_whisky_args", sys.argv[1:]))
except ValueError as error:
    MSG(str(error))
    EXIT()
