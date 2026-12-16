"""Ask the Elliptec slider for its identity. No movement commands."""
import serial

from find_slider import find_port

try:
    with serial.Serial(find_port(), 9600, timeout=2, write_timeout=2) as slider:
        slider.write(b"0in")  # Request information at address 0.
        reply = slider.readline().strip()
    if reply.startswith(b"0IN") and len(reply) >= 5:
        print("Slider replied:", reply.decode("ascii", errors="replace"))
        if reply[3:5] == b"09":
            print("Model confirmed: ELL9")
    elif reply:
        print("Unexpected reply:", reply)
    else:
        print("No reply. Check power, ribbon cable and device address.")
except (serial.SerialException, ValueError) as error:
    print("Check the USB cable and close other serial programs.", error)
