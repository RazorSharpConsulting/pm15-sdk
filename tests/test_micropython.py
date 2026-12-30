"""Run on CPython with no hardware or third-party modules."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"micropython"))
import pm15

class Bus:
    p = bytes.fromhex("50 04 02 9F 1C E8 0E 74 FF 06 01 2C 23 28 1D 4C 00 49 03 00 00 14 02 FF 09 05")
    written = None
    def readfrom(self, addr, n):
        assert (addr,n) == (0x6B,26)
        return self.p
    def writeto(self, addr, packet):
        assert addr == 0x6B
        self.written=packet
        return len(packet)

bus=Bus()
s=pm15.snapshot(bus)
assert bus.written is None and s['source_V']==9 and s['rail_target_A']==5
assert s["battery_mV"]==7400 and s["battery_mA"]==-250
assert s["charger_die_C"]==36.5 and s["usb_mV"]==9000 and s["midpoint_mV"]==3700
assert s["watchdog_armed"] and s["fast_active"] and s["limit_mA"]==2000
assert s["wake"]=="watchdog" and s["sequence"]==255 and s["charge"]=="constant current"
for func,n,cmd in [(pm15.sleep_for,5,1),(pm15.watchdog,43200,2),(pm15.disarm,0,3)]:
    if n: func(bus,n)
    else: func(bus)
    a,b,c,d,e=bus.written
    assert a==165 and b==cmd and c*256+d==n and a^b^c^d^e==0
for x in (-5,0,4,30.0,43201):
    try: pm15.sleep_for(bus,x)
    except ValueError: continue
    raise AssertionError(x)
for bad in (b"", bytes(26),bus.p[:24], b'P\x03'+bus.p[2:],bus.p[:25]+bytes([3]),bus.p[:22],b"P\x02"+bus.p[2:],bus.p[:2]+bytes([3])+bus.p[3:]):
    bus.p=bad
    try: pm15.snapshot(bus)
    except ValueError: continue
    raise AssertionError(bad)
print("Frame decoding, signed fields, three timer packets and rejection cases passed.")



pm15.sleep = lambda _: None
class ChargeBus:
    def __init__(self, cells=1, vin=9000, reply=True, flags=7):
        self.frame = bytearray(Bus.p)
        self.frame[2] = cells
        self.frame[24] = 15 if vin>=13000 else 9 if vin>6000 else 5
        self.frame[25] = (0,3,5)[cells]
        self.frame[3] = flags | (8 if cells == 2 else 0)
        self.frame[12:14] = vin.to_bytes(2, 'big')
        self.frame[21] = 10
        self.written = None
        self.reply = reply
    def readfrom(self, addr, n):
        assert addr==0x6B and n==26
        return bytes(self.frame)
    def writeto(self, addr, packet):
        assert addr==0x6B
        self.written=packet
        a,b,c,d,e=packet
        assert a==0xA5 and b==4 and (a^b^c^d)==e
        if self.reply:
            self.frame[21]=d
            self.frame[3]=(self.frame[3]&127)|(128 if d>10 else 0)
            self.frame[23]=(self.frame[23]+1)%256
        return len(packet)

assert pm15.set_charge_limit(ChargeBus(2,15000),2000)['source_V']==15
for n, ma in [(1,3000),(1,2000),(2,2000)]:
    b=ChargeBus(n)
    assert pm15.set_charge_limit(b,ma)["fast_active"]
    assert b.written[2:4]==bytes([n,ma//100])
    assert not pm15.set_charge_limit(b,1000)["fast_active"]
    assert b.written[2:4]==bytes([0,10])
for b,ma in [(ChargeBus(2),3000),(ChargeBus(),4000),(ChargeBus(),2000.0),
             (ChargeBus(0),2000),(ChargeBus(1,5000),3000),(ChargeBus(1,9800),2000),(ChargeBus(2,16300),2000),
             (ChargeBus(flags=39),3000),(ChargeBus(flags=71),2000)]:
    try: pm15.set_charge_limit(b,ma)
    except (ValueError,OSError):
        assert b.written is None
        continue
    raise AssertionError(ma)
try: pm15.set_charge_limit(ChargeBus(reply=False),2000)
except OSError: pass
else: raise AssertionError("stale reply accepted")
print("Fast mode, 1 A restore, 2S cap, version mismatch, input limits and stale reply checks passed.")
pm15.prepare_battery_swap(bus)
assert bus.written==bytes([0xA5,5,0x53,0x57,0xA5^5^0x53^0x57])
print("Battery-swap frame checked.")


bus = Bus()
bus.p = bytes([*Bus.p[:3], Bus.p[3] & ~4, *Bus.p[4:]])
try:
    pm15.snapshot(bus)
except ValueError:
    pass
else:
    raise AssertionError("Inconsistent rail flag")

class ShortBus(Bus):
    def writeto(self, addr, packet):
        return 4

try:
    pm15.disarm(ShortBus())
except OSError:
    pass
else:
    raise AssertionError("Short write")
