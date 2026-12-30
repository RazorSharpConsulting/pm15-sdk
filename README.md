# PM15 SDK

**Razor Sharp Consulting** · Rev D1 · I²C protocol 4 · [MIT](LICENSE)

Read battery voltage, signed battery current, charger temperature and USB status from a PM15 project power module. Optional commands handle timed shutdown, a host watchdog, battery changes and charge limits.

**Engineering preview.** The drivers have been tested against simulated traffic. Hardware validation is pending. Start with the offline example. For electrical bring-up, use a reviewed, current-limited battery simulator. Leave real cells disconnected.

## Try it without a board

Run `python3 micropython/offline.py` from the repository. It decodes a simulated 2S frame using the same driver as the hardware example.

```text
Simulated 2S reading
Battery 7400 mV, -250 mA
USB input class 9 V
Requested output 5 A
```

Here the battery is discharging at 250 mA. The last line shows the requested 5 V mode. The PM15 does not measure the current your project draws at J2.

## Connect a host

Use one trusted **3.3 V** I²C controller with clock stretching. Start at **50 kHz**. J4 uses 7-bit address **0x6B**.

| Host | J4 | Raspberry Pi Pico example |
|---|---|---|
| Ground | 1 · G | GND |
| SCL | 3 · SCL | GP1 |
| SDA | 4 · SDA | GP0 |

With an independently powered host, leave J4 pin 2 open. Leave INT and EN unconnected for this example. The PM15 supplies the pull-ups when the project rails are on. Prevent backfeeding through USB or signal pins when the module turns off. Keep 5 V logic away from J4. Never put a second I²C controller on the private charger bus.

## MicroPython

Copy [pm15.py](micropython/pm15.py) to the device. With a Pico, try the [read-only monitor](micropython/read_status.py) or use the REPL.

```python
from machine import I2C, Pin
import pm15

bus = I2C(0, sda=Pin(0), scl=Pin(1), freq=50000)
s = pm15.snapshot(bus)
if s["cells"] and not (s["comm_error"] or s["pack_lock"] or s["fault0"] or s["fault1"]):
    print(s["battery_mV"], s["battery_mA"], s["charge"])
```

An incomplete transaction raises `OSError` and an incompatible status packet raises `ValueError`. Wait for the rails to be active before reading. Avoid polling an unpowered board.

## Arduino

[Download the SDK ZIP](https://github.com/RazorSharpConsulting/pm15-sdk/archive/refs/heads/main.zip). In the Arduino IDE choose **Sketch → Include Library → Add .ZIP Library**. Open **File → Examples → Razor Sharp PM15 → ReadStatus**. Adjust the I²C pins if needed. Open the serial monitor at 115200 baud.

```cpp
#include <Wire.h>
#include <PM15.h>

PM15 pm;

void setup() {
    Serial.begin(115200);
    Wire.begin();
    Wire.setClock(50000);
}

void loop() {
    PM15::Status s;
    if (pm.read(s) == PM15::Ok && !s.has(PM15::CommError) &&
        !s.has(PM15::PackLock) && s.cells && !s.fault0 && !s.fault1)
        Serial.println(s.battery_mV);
    delay(1000);
}
```

Use the output structure only after `PM15::Ok`. See the [complete sketch](examples/ReadStatus/ReadStatus.ino) and [API and protocol reference](docs/protocol.md).

## If the output stays off

A fresh module can start on battery alone. The reset guard holds the output off after unexpected power loss, even if the battery voltage rebounds. Remove the heavy load and connect USB. Allow about ten seconds **after** the board accepts charging and each cell reaches 3.70 V. If a retry was already spent, leave the pack connected, unplug USB for three seconds and reconnect it. A pack mismatch or persistent fault requires investigation.

For a planned battery change with the guard firmware, save your work, remove USB for at least three seconds and use the [swap command](docs/protocol.md#planned-battery-change) while the project is still running. Without a host, plan on USB recovery after a battery change.

## Development

No extra Python packages are required for the offline checks. From the repository root, run the following on a computer with Python 3 and a C++11 compiler.

```sh
python3 tests/test_micropython.py
c++ -std=c++11 -Wall -Wextra -Itests/mock -Isrc tests/test_arduino.cpp -o test-pm15
./test-pm15
```

The [MicroPython driver](micropython/pm15.py) and [Arduino library](src/PM15.h) implement the host protocol. This repository contains no device firmware or manufacturing files.
