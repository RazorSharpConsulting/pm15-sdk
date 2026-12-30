#pragma once
#include "Arduino.h"
class TwoWire {
public:
    uint8_t frame[26], packet[5], size, target, index;
    bool echo, fail;
    uint8_t requestFrom(uint8_t address, uint8_t n) {
        index = 0;
        return (address == 0x6B && n == 26) ? size : 0;
    }
    int read() { return index < size ? frame[index++] : -1; }
    void beginTransmission(uint8_t addr) { target = addr; }
    size_t write(const uint8_t *data, size_t n) {
        if (n != 5) return 0;
        for (unsigned i = 0; i < 5; i++) packet[i] = data[i];
        return n;
    }
    uint8_t endTransmission() {
        if (fail || target != 0x6B) return 1;
        if (echo && packet[1] == 4) {
            frame[21] = packet[3];
            frame[3] = (frame[3] & 127) | (packet[3] > 10 ? 128 : 0);
            frame[23]++;
        }
        return 0;
    }
};
extern TwoWire Wire;
