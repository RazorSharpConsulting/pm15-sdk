#include "PM15.h"
TwoWire Wire;
#define CHECK(expr) do { if (!(expr)) return __LINE__; } while (0)

int main() {
    PM15 p;
    PM15::Status s;
    const uint8_t bytes[] = {0x50,4,2,15,28,232,14,116,255,6,1,44,35,40,29,76,0,73,3,0,0,10,0,255,9,5};
    for (unsigned i = 0; i < 26; ++i) Wire.frame[i] = bytes[i];
    Wire.size = 26;
    CHECK(p.read(s) == PM15::Ok);
    CHECK(s.cells == 2 && s.battery_mV == 7400 && s.midpoint_mV == 3700);
    CHECK(s.battery_mA == -250 && s.usb_mA == 300 && s.usb_mV == 9000);
    CHECK(s.charger_die_C == 36.5f && s.rail_target_A == 5);
    CHECK(PM15::decode(bytes, 25, s) == PM15::InvalidFrame);
    CHECK(p.setChargeLimit(3000, s) == PM15::InvalidArgument && Wire.target == 0);
    Wire.echo = true;
    CHECK(p.setChargeLimit(2000, s) == PM15::Ok && s.sequence == 0 && s.has(PM15::Fast));
    CHECK(p.setChargeLimit(1000, s) == PM15::Ok && !s.has(PM15::Fast));
    Wire.frame[3] &= ~PM15::TapReturn;
    CHECK(p.setChargeLimit(2000, s) == PM15::NotReady);
    Wire.frame[2] = 1;
    Wire.frame[25] = 3;
    CHECK(p.setChargeLimit(3000, s) == PM15::Ok);
    Wire.echo = false;
    CHECK(p.setChargeLimit(1000, s) == PM15::Unconfirmed);
    CHECK(p.sleepFor(4) == PM15::InvalidArgument && p.watchdog(43201) == PM15::InvalidArgument);
    CHECK(p.watchdog(43200) == PM15::Ok && Wire.packet[1] == 2);
    CHECK(p.disarm() == PM15::Ok && Wire.packet[1] == 3);
    CHECK(p.sleepFor(5) == PM15::Ok && Wire.packet[3] == 5);
    CHECK(p.prepareBatterySwap() == PM15::Ok);
    CHECK(Wire.packet[0] == 0xA5 && Wire.packet[1] == 5 && Wire.packet[2] == 0x53);
    CHECK(Wire.packet[3] == 0x57 && Wire.packet[4] == 0xA4);
    Wire.fail = true;
    CHECK(p.disarm() == PM15::TransportError);
    Wire.size = 25;
    CHECK(p.read(s) == PM15::TransportError);
    Wire.size = 26;
    Wire.frame[1] = 3;
    CHECK(p.read(s) == PM15::InvalidFrame);
    return 0;
}
