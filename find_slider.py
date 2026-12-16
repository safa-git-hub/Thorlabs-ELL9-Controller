"""Choose the USB adapter without storing a laboratory-specific identifier."""
import os
from serial.tools import list_ports


def find_port():
    """Use an explicit port or the only FT230X adapter attached to this computer."""
    override = os.environ.get("ELL9_PORT")
    if override:
        return override

    # These IDs identify the USB chip. A separate information query verifies the ELL9.
    ports = [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x0403, 0x6015)]
    if len(ports) != 1:
        # Never guess which of several connected instruments should receive a command.
        raise ValueError("Connect one FT230X adapter or set ELL9_PORT. See README.md.")
    return ports[0]
