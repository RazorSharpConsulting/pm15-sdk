# SPDX-License-Identifier: MIT
"""Razor Sharp Consulting PM15 Rev D1. MicroPython engineering preview.
Use one trusted 3.3 V host at 50 kHz with clock stretching.
Set the charge limit only for a known pack, thermal sensor and source.
Timer commands can cut power.
"""
from time import sleep

ADDR = 0x6B
STATES = ("idle", "trickle", "precharge", "constant current",
          "constant voltage", "reserved", "top-off", "done")
WAKE = ("startup", "timer", "watchdog")


def snapshot(bus):
    """Read a single frozen frame. Wait for the project rails before polling."""
    p = bus.readfrom(ADDR, 26)
    if len(p) != 26 or p[:2] != b"P\x04" or p[2] > 2 or p[18] > 7 or p[22] > 2:
        raise ValueError("Missing or incompatible PM15 Rev D1 frame")

    if (p[24] not in (0, 5, 9, 15) or p[25] not in (0, (0, 3, 5)[p[2]])
            or bool(p[3] & 4) != bool(p[25])):
        raise ValueError("Inconsistent supply or rail request")

    def u(i):
        return (p[i] << 8) | p[i+1]

    def signed(i):
        v = u(i)
        return v if v < 32768 else v-65536

    f = p[3]
    return dict(cells=p[2], usb_good=bool(f & 1), charge_enabled=bool(f & 2),
                rail_requested=bool(f & 4), tap_return=bool(f & 8),
                watchdog_armed=bool(f & 16), pack_lock=bool(f & 32),
                comm_error=bool(f & 64), fast_active=bool(f & 128),
                battery_mV=u(4), midpoint_mV=u(6) if p[2] == 2 else None,
                battery_mA=signed(8), usb_mA=signed(10), usb_mV=u(12),
                system_mV=u(14), charger_die_C=signed(16)/2,
                charge=STATES[p[18]], fault0=p[19], fault1=p[20],
                limit_mA=p[21]*100, wake=WAKE[p[22]], sequence=p[23],
                source_V=p[24], rail_target_A=p[25])


def _send(bus, op, hi, lo):
    packet = bytes((0xA5, op, hi, lo, 0xA5 ^ op ^ hi ^ lo))
    if bus.writeto(ADDR, packet) != len(packet):
        raise OSError("Incomplete PM15 command")


def _qualified(s):
    pd = ((s["source_V"] == 9 and 8350 <= s["usb_mV"] <= 9650) or
          (s["source_V"] == 15 and 13900 <= s["usb_mV"] <= 16000))
    return (pd and s["usb_good"] and s["charge_enabled"] and s["rail_requested"]
            and not (s["comm_error"] or s["pack_lock"] or s["fault0"] or s["fault1"])
            and (s["cells"] == 1 or (s["cells"] == 2 and s["tap_return"])))


def set_charge_limit(bus, milliamps):
    """Request 1000, 2000 or 3000 mA and return a verified status sample.

    3000 mA is 1S only. Higher rates require a qualified pack, pack NTC
    and verified 15 V or 9 V, 3 A adapter. Allow two seconds after connecting.
    A dropped reply leaves the actual state unknown. Re-read before retry.
    """
    if type(milliamps) is not int or milliamps not in (1000, 2000, 3000):
        raise ValueError("Expected 1000, 2000 or 3000 mA")
    s = snapshot(bus)
    cells = s["cells"]
    fast = milliamps > 1000
    if fast:
        if cells not in (1, 2) or (cells == 2 and milliamps > 2000):
            raise ValueError("Charge limit not available for this cell count")
        if not _qualified(s):
            raise OSError("Check the PD supply, pack and charger status")
    _send(bus, 4, cells if fast else 0, milliamps // 100)
    sleep(0.30)
    result = snapshot(bus)
    if (result["sequence"] == s["sequence"] or result["comm_error"]
            or result["limit_mA"] != milliamps or result["fast_active"] != fast
            or (fast and (result["cells"] != cells or not _qualified(result)))):
        raise OSError("Charge request unconfirmed. Check a fresh snapshot.")
    return result


def _timer(bus, op, seconds):
    if type(seconds) is not int or not (seconds == 0 if op == 3 else 5 <= seconds <= 43200):
        raise ValueError("Timer requires 5 to 43200 whole seconds")
    _send(bus, op, seconds >> 8, seconds & 255)


def sleep_for(bus, seconds):
    """Shut both rails off after STOP. Flush storage first. Cold boot on wake."""
    _timer(bus, 1, seconds)


def watchdog(bus, seconds):
    """Arm or refresh. Expiry cuts both rails for about 5 s, then disarms."""
    _timer(bus, 2, seconds)


def disarm(bus):
    """Cancel a pending watchdog while the rails are still up."""
    _timer(bus, 3, 0)


def prepare_battery_swap(bus):
    """Request a clean power-off for pack replacement (D1 guard firmware).

    Save work first. Disconnect USB for at least three seconds while running
    from a healthy battery. Confirm that both rails go off before disconnecting
    the pack. The write alone cannot confirm shutdown or flash completion.
    """
    _send(bus, 5, 0x53, 0x57)
