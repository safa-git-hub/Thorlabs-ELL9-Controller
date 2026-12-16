"""Thorlabs ELL9. Run in VS Code. No motion until Home is clicked."""
import math
import time
import tkinter as tk
from tkinter import ttk
import serial

from find_slider import find_port


def exchange(link, command):
    """Send an address-0 command and check the identity or decode a hexadecimal position."""
    link.write(b"0" + command)
    reply = link.readline().strip()
    if command == b"in" and reply.startswith(b"0IN09"):
        return
    if command != b"in" and reply.startswith(b"0PO") and len(reply) == 11:
        return int(reply[3:], 16)
    raise ValueError(f"Unexpected response: {reply!r}" if reply else "No reply. Check power and cables.")


class Controller:
    def __init__(self, root):
        self.root = root
        root.title("Thorlabs  •  ELL9")
        frame = ttk.Frame(root, padding=22)
        frame.pack()
        self.position = self.step = None
        self.busy = self.auto = False
        self.ready = 0
        self.timer = None
        self.status = tk.StringVar(value="Clear the full travel path, then click Home.")
        self.timing = tk.StringVar(value="Last switch   —")
        def row():
            panel = ttk.Frame(frame)
            panel.pack(pady=5)
            return panel
        ttk.Label(row(), text="ELL9   /   Filter slider", font=("Helvetica", 20, "bold")).pack()
        ttk.Label(row(), textvariable=self.status, wraplength=430).pack()
        ttk.Label(row(), textvariable=self.timing).pack()
        self.controls = []
        def button(panel, name, action):
            b = ttk.Button(panel, text=name, command=action)
            b.pack(side="left", padx=2)
            self.controls.append(b)
        line = row()
        button(line, "Home", lambda: self.move(1, True))
        button(line, "Previous", lambda: self.move(self.position-1))
        button(line, "Next", lambda: self.move(self.position+1))
        line = row()
        for n in range(1, 5):
            button(line, f"Filter {n}", lambda n=n: self.move(n))
        line = row()
        ttk.Label(line, text="Hold each filter (seconds)").pack(side="left")
        self.hold = ttk.Entry(line, width=8)
        self.hold.insert(0, "2")
        self.hold.pack(side="left", padx=8)
        ttk.Label(line, text="Minimum 1.2 s").pack(side="left")
        line = row()
        button(line, "Start  1 ↔ 2", self.start)
        ttk.Button(line, text="Stop after current move", command=self.stop).pack(side="left")
        ttk.Label(row(), text="Filter 1 = home. Longer moves may extend the cooling pause.").pack()
        self.refresh()

    def refresh(self):
        """Lock conflicting buttons while a motion or automatic cycle is active."""
        for i, b in enumerate(self.controls):
            allowed = not (self.busy or self.auto) and (i == 0 or self.position is not None)
            if (i == 1 and self.position == 1) or (i == 2 and self.position == 4):
                allowed = False
            b.configure(state="normal" if allowed else "disabled")
        self.hold.configure(state="disabled" if self.auto else "normal")

    def stop(self):
        """Cancel the next scheduled step without reversing a move already sent."""
        if self.busy:
            self.root.after_cancel(self.move_timer)
            self.busy = False
        self.auto = False
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if not self.busy and self.position:
            self.status.set(f"Stopped at filter {self.position}")
        self.refresh()

    def start(self):
        """Check the hold time before beginning automatic switching between 1 and 2."""
        try:
            self.delay = float(self.hold.get())
            if not math.isfinite(self.delay) or not 1.2 <= self.delay <= 86400:
                raise ValueError
        except ValueError:
            self.status.set("Enter a hold time from 1.2 to 86400 seconds.")
            return
        self.auto = True
        self.refresh()
        if self.position == 1:
            self.schedule()
        else:
            self.move(1)

    def schedule(self):
        """Overlap the requested dwell with the remaining cooling time."""
        pause = max(self.delay, self.ready-time.monotonic())
        self.status.set(f"Filter {self.position}   •   holding for {pause:.2f} s")
        self.timer = self.root.after(math.ceil(pause*1000), self.advance)

    def advance(self):
        """Subtract the current filter from three to alternate between 1 and 2."""
        self.timer = None
        self.move(3-self.position)

    def move(self, target, home=False):
        """Queue a move after the previous cooling interval ends."""
        if not home and self.position == target:
            return
        self.busy = True
        self.refresh()
        self.pending = (target, home)
        self.status.set("Moving…" if self.ready <= time.monotonic() else "Cooling before move…")
        self.move_timer = self.root.after(max(1, math.ceil((self.ready-time.monotonic())*1000)), self.send)

    def send(self):
        """Confirm the model before motion and verify each reported position."""
        target, home = self.pending
        old = self.position
        self.status.set("Homing…" if home else f"Moving toward filter {target}…")
        try:
            with serial.Serial(find_port(), 9600, timeout=6, write_timeout=1) as link:
                exchange(link, b"in")
                if home:
                    command, dest = b"ho0", 1
                else:
                    direction = 1 if target > old else -1
                    command, dest = (b"fw" if direction == 1 else b"bw"), old+direction
                    if exchange(link, b"gp") != (old-1)*(self.step or 0):
                        raise ValueError("Position changed externally.")
                t = time.monotonic()
                actual = exchange(link, command)
                elapsed = time.monotonic()-t
                self.ready = time.monotonic()+max(1.2, 1.6*elapsed)
                if home:
                    self.step = None
                elif self.step is None and actual in (1, 31):
                    self.step = actual
                if actual != (dest-1)*(self.step or 0) or (dest > 1 and not self.step):
                    raise ValueError(f"Unexpected position {actual}.")
                self.position = dest
                self.timing.set(f"{'Home' if home else f'{old} → {dest}'}   •   command to reply   {elapsed*1000:.0f} ms")
        except (OSError, ValueError) as exc:
            self.position = None
            self.auto = self.busy = False
            self.ready = time.monotonic()+10
            self.status.set(f"{exc} Check slider, then Home.")
            self.refresh()
            return
        self.busy = False
        self.status.set(f"Filter {dest}")
        if dest != target:
            self.move(target)
        elif self.auto:
            self.schedule()
        self.refresh()


if __name__ == "__main__":
    window = tk.Tk()
    Controller(window)
    window.mainloop()
