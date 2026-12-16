# Thorlabs ELL9 Controller

Control a four-position Thorlabs Elliptec ELL9 filter slider from Python. Choose two filters, set an independent hold time for each and select a final position. A live countdown and timing log show what happened during the run.

**Example** · Filter 2 for 5 seconds → filter 3 for 10 seconds → return to filter 2 and stop.

## What you need

- An ELL9 with its powered interface board, ribbon cable and USB connection. The code uses device address 0.
- Desktop Python 3.12 with Tkinter and pip. The only additional package is pySerial.
- Optional [VS Code](https://code.visualstudio.com/) with the Microsoft Python extension.

This independent project uses the [Elliptec serial protocol](https://www.thorlabs.com/Software/Elliptec/Communications_Protocol/ELLx%20modules%20protocol%20manual_Issue7.pdf). Kinesis is not required.

## Install

Choose **Code → Download ZIP** on GitHub and extract the folder. In VS Code, choose **File → Open Folder** and select the folder containing this README. Open **Terminal → New Terminal**. Run the commands for your system one line at a time.

### macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_slider.py
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_slider.py
```

The first two commands are one-time setup. The third asks for the model without moving the slider. Continue only when you see **Model confirmed: ELL9**.

If you already use a Conda environment, run `python -m pip install -r requirements.txt` and `python check_slider.py` in that environment instead.

## Run a sequence

1. Open **Python: Select Interpreter** in the VS Code command palette and choose the environment used above.
2. Open `filter_sequence.py` and click **Run Python File**. Alternatively, run `.venv/bin/python filter_sequence.py` on macOS or `.\.venv\Scripts\python.exe filter_sequence.py` on Windows.
3. Secure the slider and clear its entire travel path. **Home** moves the carriage and defines filter 1. Verify the physical filter order before an experiment.
4. Choose two different filters, enter both holds in seconds and choose the return filter. Click **Start sequence**.
5. **Stop** cancels waits and future commands. A move already sent can finish. For manual positioning or automatic 1 ↔ 2 switching, close the sequence window and run `controller.py` separately.

## Read the timing log

Each move is timed from the USB command to the position reply. This includes communication overhead and does not measure optical settling. Holds begin after the reply. The program allows at least 1.2 seconds of rest or 1.6 times the preceding movement duration, whichever is longer. This rest overlaps the requested hold and can extend short waits. Longer trips use individual steps and include intermediate pauses in the total.

## Connection troubleshooting

Close any other program using the adapter. Check power and the ribbon cable if no reply arrives. The program looks for one FT230X USB adapter. If several are attached or the adapter differs, list ports with `python -m serial.tools.list_ports -v` using the same Python environment.

Set the correct port in your terminal, replacing the example below. Run the check and launch the program from that same terminal.

| System | Example override |
| --- | --- |
| macOS | `export ELL9_PORT=/dev/cu.usbserial-EXAMPLE` |
| Windows PowerShell | `$env:ELL9_PORT = "COM7"` |

If a position check fails, inspect the carriage and home again before restarting. After transfer to another computer, repeat the connection check and verify one adjacent move before running an experiment.

## Code guide

| File | Purpose |
| --- | --- |
| `filter_sequence.py` | Editable defaults and the sequence of moves and waits |
| `slider_controls.py` | Window, countdown, background execution and timing log |
| `controller.py` | Manual controller and serial command decoder |
| `find_slider.py` | USB adapter selection |
| `check_slider.py` | Identification query without motion |
