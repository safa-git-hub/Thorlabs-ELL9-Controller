"""Window, timing and USB helpers for filter_sequence.py."""
import math                       # Reject invalid times such as infinity.
import queue                      # Pass messages safely from the motor to the window.
import threading                  # Keep the Stop button responsive during a move.
import time                       # Measure elapsed time with a steady clock.
import tkinter as tk              # Create the Mac desktop window.
from tkinter import ttk           # Provide drop-down menus, buttons and labels.
import serial                     # Communicate over the USB serial cable.

# Importing these helpers does not open the old controller or move the slider.
from controller import exchange
from find_slider import find_port

clock = time.monotonic            # Wall-clock adjustments cannot change a countdown.


def seconds(text):
    """Convert a typed duration to seconds. For half a second, enter 0.5."""
    value = float(text)
    if not math.isfinite(value) or not 0 <= value <= 86400:
        raise ValueError
    return value


class Slider:
    """Keep track of the last confirmed hole and when another move is allowed."""

    def __init__(self):
        self.hole = None          # We need Home before we know our starting point.
        self.pitch = None         # Difference in reported position between holes.
        self.ready = 0            # Earliest permitted time for the next command.
        self.stop = threading.Event()  # The window sets this flag when Stop is pressed.
        self.messages = queue.Queue()  # Only the window thread updates the display.

    def log(self, line):
        # Put each result on the screen in the same order it happened.
        self.messages.put(("log", line))

    def wait(self, requested, label):
        # Hold and cooling happen together. Use the longer duration, not their sum.
        start = clock()
        end = max(start + requested, self.ready)
        if end > start:
            self.messages.put(("countdown", (label, end)))
        # Event.wait wakes up immediately if the user presses Stop.
        if self.stop.wait(max(0, end - clock())):
            return False
        if requested or end - start > 0.01:
            self.log(f"{label}: {clock()-start:.3f} s elapsed (requested {requested:g} s)")
        return True

    def move(self, link, target):
        # Target zero is reserved for the Home button. Physical holes are 1–4.
        home = target == 0
        if not home and self.hole == target:
            self.log(f"Already at filter {target} • no move")
            return True
        origin = self.hole
        first_command = None
        # Move one hole at a time so every intermediate reply can be checked.
        while home or self.hole != target:
            if not self.wait(0, "Cooling"):
                return False
            if home:
                command, destination, label = b"ho0", 1, "Home → 1"
            else:
                # Read the position before moving. Stop if someone moved it manually.
                expected = (self.hole - 1) * (self.pitch or 0)
                if exchange(link, b"gp") != expected:
                    raise ValueError("Position changed. Click Home again.")
                forward = target > self.hole
                command = b"fw" if forward else b"bw"
                destination = self.hole + (1 if forward else -1)
                label = f"{self.hole} → {destination}"
            if self.stop.is_set():
                return False
            self.messages.put(("status", "Moving  " + label))
            # Measure from sending the command until the position reply arrives.
            start = clock()
            if first_command is None:
                first_command = start
            actual = exchange(link, command)
            finish = clock()
            duration = finish - start
            # Conservative rest between moves, including across separate runs.
            self.ready = finish + max(1.2, 1.6 * duration)
            # Home defines zero. Learn the reporting units on the first forward step.
            if home:
                self.pitch = None
            elif self.pitch is None:
                if actual not in (1, 31):
                    raise ValueError(f"Unexpected first step {actual}. Check the slider.")
                self.pitch = actual
            # Never start a hold or another move after an unexpected reply.
            if actual != (destination - 1) * (self.pitch or 0):
                raise ValueError(f"Unexpected position {actual}. Check the slider.")
            self.hole = destination
            self.log(f"{label}   •   {duration*1000:.0f} ms to position reply")
            if home:
                break
        # For a longer trip, include intermediate cooling in the total travel time.
        if not home and abs(target-origin) > 1:
            self.log(f"Total {origin} → {target}: {finish-first_command:.3f} s including pauses")
        return True

    def run(self, plan, sequence):
        # This function runs in a background thread. None means Home only.
        result = "Stopped"
        try:
            with serial.Serial(find_port(), 9600, timeout=6, write_timeout=1) as link:
                exchange(link, b"in")  # Confirm the device identifies itself as ELL9.
                if plan is None:
                    if self.move(link, 0):
                        result = "Homed"
                elif sequence(self, link, *plan):
                    result = "Complete"
        except (OSError, ValueError) as error:
            # After a communication failure, do not guess where the carriage stopped.
            self.hole = None
            self.ready = clock() + 10
            self.log(str(error))
            result = "Check connection and Home again"
        finally:
            # Closing the serial port releases it for the next run.
            self.messages.put(("done", result))


class Window:
    def __init__(self, root, rows, sequence):
        self.sequence = sequence  # Experiment steps defined in filter_sequence.py.
        self.root = root
        self.slider = Slider()
        self.busy = False
        self.countdown = None
        root.title("ELL9  •  Filter sequence")
        box = ttk.Frame(root, padding=20)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text="Filter sequence", font=("Helvetica", 21, "bold")).pack(anchor="w")
        ttk.Label(box, text="Clear the full travel path before homing. Filter 1 is home.").pack(anchor="w", pady=6)
        grid = ttk.Frame(box)
        grid.pack(anchor="w", pady=8)
        self.holes, self.times = [], []
        # Build the three rows from the example. Change any selection before Start.
        for row, (title, hole, delay) in enumerate(rows):
            ttk.Label(grid, text=title, width=15).grid(row=row, column=0, sticky="w")
            menu = ttk.Combobox(grid, values=(1,2,3,4), width=4, state="readonly")
            menu.set(str(hole))
            menu.grid(row=row, column=1, padx=8, pady=5)
            self.holes.append(menu)
            if delay is not None:
                ttk.Label(grid, text="Hold for").grid(row=row, column=2)
                entry = ttk.Entry(grid, width=9)
                entry.insert(0, str(delay))
                entry.grid(row=row, column=3, padx=6)
                self.times.append(entry)
                ttk.Label(grid, text="seconds").grid(row=row, column=4)
            else:
                ttk.Label(grid, text="Then stop").grid(row=row, column=2, columnspan=3, sticky="w")
        ttk.Label(box, text="Cooling can extend short holds. Minimum rest is 1.2 s per move.").pack(anchor="w")
        bar = ttk.Frame(box)
        bar.pack(pady=12)
        self.home = ttk.Button(bar, text="Home", command=lambda: self.begin(True))
        self.start = ttk.Button(bar, text="Start sequence", command=lambda: self.begin(False))
        self.cancel = ttk.Button(bar, text="Stop", command=self.stop)
        for button in (self.home, self.start, self.cancel):
            button.pack(side="left", padx=4)
        self.status = tk.StringVar(value="Click Home to establish filter 1.")
        ttk.Label(box, textvariable=self.status).pack(anchor="w", pady=5)
        self.output = tk.Text(box, width=66, height=14, font=("Menlo", 12), state="disabled")
        self.output.pack(fill="both", expand=True)
        # A close request during motion stops the sequence before closing the port.
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.controls()
        self.poll()

    def controls(self):
        # Lock the selected settings during a run so the displayed plan stays accurate.
        for field in self.holes:
            field.configure(state="disabled" if self.busy else "readonly")
        for field in self.times + [self.home]:
            field.configure(state="disabled" if self.busy else "normal")
        self.start.configure(state="disabled" if self.busy or self.slider.hole is None else "normal")
        self.cancel.configure(state="normal" if self.busy else "disabled")

    def begin(self, home):
        plan = None
        if not home:
            # Validate both waits before sending any command to the hardware.
            a, b, final = [int(field.get()) for field in self.holes]
            try:
                x, y = [seconds(field.get()) for field in self.times]
            except ValueError:
                self.status.set("Use seconds from 0 to 86400, for example 5 or 10.5.")
                return
            if a == b:
                self.status.set("Choose different first and second filters.")
                return
            plan = (a, x, b, y, final)
        self.busy = True
        self.controls()
        self.slider.stop.clear()
        self.status.set("Checking ELL9…")
        self.slider.log("— Home —" if home else f"— {a} ({x:g} s) → {b} ({y:g} s) → {final} —")
        threading.Thread(target=self.slider.run, args=(plan, self.sequence)).start()

    def stop(self):
        # Cancel waits and future commands. An already-sent move can still finish.
        self.slider.stop.set()
        self.countdown = None
        self.status.set("Stopping after any move already in progress…")

    def close(self):
        if self.busy:
            self.stop()
            self.root.after(100, self.close)
        else:
            self.root.destroy()

    def poll(self):
        # Read background messages without blocking the window or the countdown.
        while True:
            try:
                kind, value = self.slider.messages.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.output.configure(state="normal")
                self.output.insert("end", value + "\n")
                self.output.see("end")
                self.output.configure(state="disabled")
            elif kind == "done":
                self.countdown = None
                self.busy = False
                self.controls()
                hole = self.slider.hole
                self.status.set(value + (f"  •  Filter {hole}" if hole else ""))
            elif kind == "countdown":
                self.countdown = value
            else:
                self.countdown = None
                self.status.set(value)
        if self.countdown:
            label, end = self.countdown
            self.status.set(f"{label}  •  {max(0, end-clock()):.1f} s left")
        self.root.after(50, self.poll)


def launch(rows, sequence):
    """Build the controls and listen for button clicks."""
    root = tk.Tk()
    Window(root, rows, sequence)
    root.mainloop()
