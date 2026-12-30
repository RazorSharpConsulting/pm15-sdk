"""Read-only PM15 example for a Raspberry Pi Pico running MicroPython."""
from machine import I2C, Pin
from time import sleep
import pm15

# Pico GP0 to J4 SDA, GP1 to J4 SCL. Connect ground and use 3.3 V logic.
bus = I2C(0, sda=Pin(0), scl=Pin(1), freq=50000)
while True:
    try:
        s = pm15.snapshot(bus)
        if (s["comm_error"] or s["pack_lock"] or not s["cells"]
                or s["fault0"] or s["fault1"]):
            print("Check the pack and charger", s["fault0"], s["fault1"])
        else:
            print(s["cells"], "cells", s["battery_mV"], "mV",
                  s["battery_mA"], "mA", s["charge"])
    except (ValueError, OSError) as exc:
        print("PM15 unavailable", exc)
    sleep(1)
