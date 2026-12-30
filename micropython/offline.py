"""Try the PM15 decoder on a computer without connecting a board."""
import pm15


class SampleBus:
    frame = bytes.fromhex("50 04 02 0F 1C E8 0E 74 FF 06 01 2C 23 28 1D 4C 00 49 03 00 00 0A 00 41 09 05")

    def readfrom(self, address, count):
        assert address == 0x6B and count == 26
        return self.frame


s = pm15.snapshot(SampleBus())
print("Simulated 2S reading")
print("Battery", s["battery_mV"], "mV,", s["battery_mA"], "mA")
print("USB input class", s["source_V"], "V")
print("Requested output", s["rail_target_A"], "A")
