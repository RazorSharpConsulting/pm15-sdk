// Read-only PM15 Rev D1 example. Use a 3.3 V bus with clock stretching.
#include <Wire.h>
#include <PM15.h>

PM15 pm;

void setup() {
    Serial.begin(115200);
    Wire.begin();            // Use your board's default SDA and SCL pins
    Wire.setClock(50000);
}

void loop() {
    PM15::Status s;
    if (pm.read(s) != PM15::Ok) {
        Serial.println("Check PM15 power, wiring and firmware");
    } else if (s.has(PM15::CommError) || s.has(PM15::PackLock) ||
               !s.cells || s.fault0 || s.fault1) {
        Serial.println("Check pack and charger status");
    } else {
        Serial.print(s.cells);
        Serial.print("S  pack mV = ");
        Serial.print(s.battery_mV);
        Serial.print("  battery mA = ");
        Serial.print(s.battery_mA);
        Serial.print("  requested rail A = ");
        Serial.println(s.rail_target_A);
    }
    delay(1000);
}
