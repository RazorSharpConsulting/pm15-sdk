// SPDX-License-Identifier: MIT
// Razor Sharp Consulting PM15 Rev D1, protocol 4. Engineering preview.
#pragma once
#include <Arduino.h>
#include <Wire.h>

class PM15 {
public:
    static const uint8_t Address = 0x6B;
    static const uint8_t FrameSize = 26;
    enum Flag : uint8_t {
        UsbGood = 1, Charging = 2, RailRequested = 4, TapReturn = 8,
        Watchdog = 16, PackLock = 32, CommError = 64, Fast = 128
    };
    enum Result : uint8_t {
        Ok, TransportError, InvalidFrame, InvalidArgument, NotReady, Unconfirmed
    };
    struct Status {
        uint8_t cells, flags;
        uint16_t battery_mV, midpoint_mV, usb_mV, system_mV, limit_mA;
        int16_t battery_mA, usb_mA;
        float charger_die_C;
        uint8_t charge, fault0, fault1, wake, sequence, source_V, rail_target_A;
        bool has(Flag f) const { return (flags & f) != 0; }
    };

    // The caller owns bus setup, clock speed and pin selection.
    explicit PM15(TwoWire &wire = Wire) : bus(wire) {}

    static Result decode(const uint8_t *p, size_t n, Status &out) {
        if (!p || n != FrameSize || p[0] != 0x50 || p[1] != 4 ||
            p[2] > 2 || p[18] > 7 || p[22] > 2 ||
            !(p[24] == 0 || p[24] == 5 || p[24] == 9 || p[24] == 15) ||
            (p[25] && !((p[2] == 1 && p[25] == 3) || (p[2] == 2 && p[25] == 5))) ||
            bool(p[3] & RailRequested) != bool(p[25])) return InvalidFrame;
        out.cells = p[2];
        out.flags = p[3];
        out.battery_mV = u16(p+4);
        out.midpoint_mV = p[2] == 2 ? u16(p+6) : 0;
        out.battery_mA = s16(p+8);
        out.usb_mA = s16(p+10);
        out.usb_mV = u16(p+12);
        out.system_mV = u16(p+14);
        out.charger_die_C = s16(p+16) * 0.5f;
        out.charge = p[18];
        out.fault0 = p[19];
        out.fault1 = p[20];
        out.limit_mA = uint16_t(p[21]) * 100u;
        out.wake = p[22];
        out.sequence = p[23];
        out.source_V = p[24];
        out.rail_target_A = p[25];
        return Ok;
    }

    Result read(Status &out) {
        uint8_t p[FrameSize];
        if (bus.requestFrom(Address, FrameSize) != FrameSize) return TransportError;
        for (uint8_t i = 0; i < FrameSize; ++i) {
            int value = bus.read();
            if (value < 0) return TransportError;
            p[i] = uint8_t(value);
        }
        return decode(p, sizeof p, out);
    }

    // Save state first. A successful transmission cannot confirm power-off.
    Result sleepFor(uint32_t seconds) { return timer(1, seconds); }
    Result watchdog(uint32_t seconds) { return timer(2, seconds); }
    Result disarm() { return send(3, 0); }
    Result prepareBatterySwap() { return send(5, 0x5357); }

    // Only request elevated charging for a qualified pack with a matched
    // external sensor and verified source. This blocks for 300 ms on success.
    Result setChargeLimit(uint32_t mA, Status &out) {
        if (mA != 1000 && mA != 2000 && mA != 3000) return InvalidArgument;
        Status before;
        Result r = read(before);
        if (r != Ok) return r;
        bool fast = mA > 1000;
        if (fast && (!before.cells || (mA == 3000 && before.cells != 1)))
            return InvalidArgument;
        if (fast && !qualified(before)) return NotReady;
        uint16_t value = uint16_t(mA / 100);
        if (fast) value |= uint16_t(before.cells) << 8;
        if (send(4, value) != Ok) return TransportError;
        delay(300);
        Status after;
        if (read(after) != Ok || after.sequence == before.sequence ||
            after.has(CommError) || after.limit_mA != mA || after.has(Fast) != fast ||
            (fast && (after.cells != before.cells || !qualified(after))))
            return Unconfirmed;
        out = after;
        return Ok;
    }

private:
    TwoWire &bus;
    static uint16_t u16(const uint8_t *p) {
        return (uint16_t(p[0]) << 8) | p[1];
    }
    static int16_t s16(const uint8_t *p) {
        uint16_t v = u16(p);
        return int16_t(v < 32768u ? int32_t(v) : int32_t(v) - 65536L);
    }
    static bool qualified(const Status &s) {
        bool pd = (s.source_V == 9 && s.usb_mV >= 8350 && s.usb_mV <= 9650) ||
                  (s.source_V == 15 && s.usb_mV >= 13900 && s.usb_mV <= 16000);
        return pd && s.has(UsbGood) && s.has(Charging) && s.has(RailRequested) &&
            !s.has(CommError) && !s.has(PackLock) && !s.fault0 && !s.fault1 &&
            (s.cells == 1 || (s.cells == 2 && s.has(TapReturn)));
    }
    Result send(uint8_t op, uint16_t value) {
        uint8_t p[5] = {0xA5, op, uint8_t(value >> 8), uint8_t(value), 0};
        p[4] = p[0] ^ p[1] ^ p[2] ^ p[3];
        bus.beginTransmission(Address);
        size_t n = bus.write(p, sizeof p);
        uint8_t result = bus.endTransmission();
        return n == sizeof p && !result ? Ok : TransportError;
    }
    Result timer(uint8_t op, uint32_t seconds) {
        if (seconds < 5 || seconds > 43200) return InvalidArgument;
        return send(op, uint16_t(seconds));
    }
};
