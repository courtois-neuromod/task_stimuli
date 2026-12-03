"""Stimulation hardware layer: shock trigger, audio marker, shock copy, scanner TTL (Arduino).

One byte per serial write, which sets all 8 lines at once (bit k-1 of the byte = code channel k):

    Box label   Code channel   Byte to raise it   Arduino pin   What it carries
    D0          1              1                  9             DS8R shock trigger, 10 ms pulse
    D1          2              2                  10            audio marker, high while audio plays
    D2          3              4                  2             copy of each shock, same pulse as D0
    (code channels 4-8 = pins 3-7, unused; pin 8 = scanner TTL input, never driven)

The "box label" is what is written on the Arduino box; the "code channel" is the number used
in this file (DEFAULT_CHANNELS). Two lines at once = sum of their bytes: a shock sends 1+4 = 5.

Shocks and audio never overlap, so a shock pulse simply writes "channels 1+3" then 0.

The task only uses roles, never channel numbers:

    open()         connect (called from Task._setup)
    fire_shock()   pulse channels 1+3
    audio_on()     raise channel 2          audio_off()   lower it
    poll_ttl()     number of scanner TTLs received since the last call
    all_off()      every line low           close()       lines low (port stays open)
    shutdown()     release the port (also registered at Python exit)

To rewire: ArduinoDigitimer(port="/dev/ttyACM0", channels={"audio": 4}).
Another device: subclass Stimulator and implement `_write(mask)`.

SAFETY: opening the serial port resets the Arduino. Keep the DS8R output disabled until
"Connected to Arduino" has been printed.
"""
import atexit
import sys
import time

from psychopy import core, event

# Channel numbers are 1-8 (the way you say "channel 1"). Change them only if you rewire.
DEFAULT_CHANNELS = {"shock": 1, "audio": 2, "shock_copy": 3}


class Stimulator:
    """Base class: what the task can ask of the hardware, independent of the device.

    It knows the channel map and builds the bytes (which lines go high); it never talks
    to a device itself. Subclasses only implement `_write(mask)` = send one byte.
    """

    pulse_dur = 0.010  # seconds a pulse stays high

    def __init__(self, channels=None):
        self.channels = {**DEFAULT_CHANNELS, **(channels or {})}
        numbers = list(self.channels.values())
        if not all(isinstance(n, int) and 1 <= n <= 8 for n in numbers):
            raise ValueError(f"Arduino channels must be integers from 1 to 8, got {self.channels}")
        if len(set(numbers)) != len(numbers):
            raise ValueError(f"Two roles use the same channel: {self.channels}")

    # ---- what the task uses -------------------------------------------------
    def open(self):
        """Connect to the device (called once by the task's setup)."""

    def fire_shock(self):
        """Pulse shock + shock_copy together (never call this while audio is on)."""
        self._write(self._bit("shock") | self._bit("shock_copy"))
        core.wait(self.pulse_dur)
        self._write(0)

    def audio_on(self):
        self._write(self._bit("audio"))

    def audio_off(self):
        self._write(0)

    def poll_ttl(self):
        """Number of scanner TTLs received since the last call. Only READS them: the
        stimulator never waits for a TTL; what to do with them is decided by the task
        (see `start_sync` in the session file)."""
        return 0

    def all_off(self):
        """Every line low (safe state)."""
        self._write(0)

    def close(self):
        """End of a task: lines low."""
        self.all_off()

    def shutdown(self):
        """Release the device for good (nothing to release here)."""

    # ---- labels for the events file -----------------------------------------
    @property
    def shock_label(self):
        return f"ch{self.channels['shock']}+ch{self.channels['shock_copy']}"

    @property
    def audio_label(self):
        return f"ch{self.channels['audio']}"

    # ---- internals ----------------------------------------------------------
    def _bit(self, role):
        return 1 << (self.channels[role] - 1)

    def _write(self, mask):
        raise NotImplementedError

    def _lines(self, mask):
        names = [f"ch{n}" for n in range(1, 9) if mask & (1 << (n - 1))]
        return "+".join(names) if names else "none"


class DryRunStimulator(Stimulator):
    """For development without the Arduino/DS8R: prints each byte instead of sending it.

    Pressing a scanner-sync key (the keys listed in fmri.MR_settings["sync"],
    e.g. '5') emulates a TTL.
    """

    def _write(self, mask):
        print(f"[DRY RUN] Arduino byte={mask} -> lines high: {self._lines(mask)}")

    def poll_ttl(self):
        # imported here (not at the top) so that this file can still be run as a
        # plain script for the hardware self-test below
        from . import fmri, utils

        utils.poll_windows()
        return len(event.getKeys(fmri.MR_settings["sync"]))


class ArduinoDigitimer(Stimulator):
    """The real hardware: sends the bytes to the Arduino over USB serial (DS8R trigger,
    audio marker, shock copy) and counts the b'T' the Arduino sends back for each scanner TTL.
    The serial port is set when the object is created, in the session file.

    The port is opened once (first task that needs it) and stays open between tasks,
    because every re-opening resets the Arduino. `close()` only drives the lines low;
    the port is released by `shutdown()` at Python exit.
    """

    def __init__(self, port="/dev/ttyACM0", baudrate=115200, pulse_dur=0.010, channels=None):
        super().__init__(channels)
        self.port, self.baudrate, self.pulse_dur = port, baudrate, pulse_dur
        self.arduino = None  # opened later, in open(), NOT at import time

    def open(self):
        if self.arduino is not None:
            return
        import serial

        try:
            self.arduino = serial.Serial(
                port=self.port, baudrate=self.baudrate, timeout=0.001
            )
        except Exception as e:
            raise RuntimeError(f"Could not open the Arduino on {self.port}: {e}") from e
        time.sleep(2)  # the Arduino resets when the serial port is opened
        self.arduino.reset_input_buffer()
        atexit.register(self.shutdown)
        print(f"[SUCCESS] Connected to Arduino on {self.port}")

    def _write(self, mask):
        if self.arduino is None:
            raise RuntimeError("Arduino not open: call open() first (Task._setup does it)")
        self.arduino.write(bytes([mask]))

    def poll_ttl(self):
        waiting = self.arduino.in_waiting
        if not waiting:
            return 0
        return self.arduino.read(waiting).count(b"T")

    def all_off(self):
        if self.arduino is not None:
            self._write(0)

    def shutdown(self):
        if self.arduino is not None:
            self.all_off()
            self.arduino.close()
            self.arduino = None


if __name__ == "__main__":
    # Hardware self-test, independent of the task architecture:
    #   python src/shared/stimulator.py /dev/ttyACM0
    # Audio line high for 2 s, then 3 shocks. Prints any TTL seen.
    # Put an oscilloscope / the physio recorder on channels 1, 2 and 3 to check the wiring.
    # Make sure the DS8R output is NOT connected to a participant.
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
    stim = ArduinoDigitimer(port=port)
    stim.open()

    def wait(seconds):
        t_end = core.getTime() + seconds
        while core.getTime() < t_end:
            n = stim.poll_ttl()
            if n:
                print(f"  TTL x{n}")
            core.wait(0.001)

    try:
        print("audio line HIGH for 2 s")
        stim.audio_on()
        wait(2)
        stim.audio_off()
        for i in range(3):
            wait(1)
            stim.fire_shock()
            print(f"  shock {i + 1}/3 (channels 1 and 3)")
        wait(1)
    finally:
        stim.shutdown()