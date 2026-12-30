# PM15 host interface

[Quick start](../README.md) · Rev D1 · protocol 4

## Read a snapshot

Read 26 bytes in one transaction at 7-bit address `0x6B`, then issue STOP. Do not write a register number first. A complete frame is frozen at the read address phase. Multi-byte values are big-endian. Signed fields use two's complement. The supervisor normally updates about eight times per second.

| Byte | Field | Meaning |
|---|---|---|
| 0–1 | Header | `50 04` in hexadecimal |
| 2 | cells | 0 unknown, 1 for 1S, 2 for 2S |
| 3 | flags | Bits below, least significant first |
| 4–5 | battery_mV | Pack voltage |
| 6–7 | midpoint_mV | 2S midpoint relative to board ground. Ignore for 1S |
| 8–9 | battery_mA | Signed, positive during charging |
| 10–11 | usb_mA | Signed charger input current |
| 12–13 | usb_mV | Charger input voltage after input protection |
| 14–15 | system_mV | Internal SYS rail |
| 16–17 | charger_die_C | Signed raw count × 0.5 °C. This is the charger junction temperature |
| 18 | charge | 0 idle, 1 trickle, 2 precharge, 3 constant current, 4 constant voltage, 5 reserved, 6 top-off, 7 done |
| 19–20 | fault0, fault1 | Raw [BQ25792](https://www.ti.com/lit/ds/symlink/bq25792.pdf) registers 0x20 and 0x21 |
| 21 | limit_mA | Raw count × 100 mA, zero if unverified |
| 22 | wake | 0 startup, 1 timer, 2 watchdog |
| 23 | sequence | Wrapping counter, 255 followed by 0 is normal |
| 24 | source_V | 0 unqualified, 5 fallback, 9 or 15 fixed PD class |
| 25 | rail_target_A | 0 off, 3 on 1S or 5 on 2S. Requested mode only |

| Bit | MicroPython key | Arduino flag via `s.has(PM15::…)` |
|---:|---|---|
| 0 | usb_good | UsbGood |
| 1 | charge_enabled | Charging |
| 2 | rail_requested | RailRequested |
| 3 | tap_return | TapReturn |
| 4 | watchdog_armed | Watchdog |
| 5 | pack_lock | PackLock |
| 6 | comm_error | CommError |
| 7 | fast_active | Fast |

MicroPython returns strings for charge and wake. Arduino returns their numeric codes. For 1S the midpoint is `None` in Python and zero in C++. Discard stale samples and frames with communication errors. Investigate any lock or charger faults. Current output, pack temperature, actual state of charge and reset-guard history are not available in this frame. A missing reply can mean the project rails are off.

## Commands

Write exactly five bytes ending with STOP. Send `A5`, opcode, argument high, argument low and the XOR of the first four bytes. Leave at least 250 ms between commands. Only one can be pending. An ACK confirms transport only. After a timeout, check a fresh snapshot before deciding what to do. Never blindly retry an operation that might remove power.

| Op | MicroPython | Arduino | Argument |
|---:|---|---|---|
| 1 | `sleep_for(bus, seconds)` | `pm.sleepFor(seconds)` | 5 to 43200 whole seconds |
| 2 | `watchdog(bus, seconds)` | `pm.watchdog(seconds)` | Same range, refresh before expiry |
| 3 | `disarm(bus)` | `pm.disarm()` | Zero |
| 4 | `set_charge_limit(bus, mA)` | `pm.setChargeLimit(mA, status)` | See charge ceilings |
| 5 | `prepare_battery_swap(bus)` | `pm.prepareBatterySwap()` | 0x5357, guard firmware only |

Save data and close files before sending power commands. Both project rails and the J4 pull-ups go off during sleep. The one-shot watchdog cycles power for about five seconds if refresh stops. Ordinary timer wake and watchdog recovery retain the supervisor's guard.

### Planned battery change

The guard-enabled firmware accepts `A5 05 53 57 A4` only while running with healthy cells above the startup floor and verified USB absence. Earlier protocol 4 firmware ignores this extension. Save state, unplug USB, wait at least three seconds, then send the command. Check that the rails turn off and wait another second before removing the pack. If the command is rejected, do not hot-swap. The controller stays parked until power is removed. A fresh pack can then start on battery alone. Use USB recovery if the shutdown was interrupted.

### Charge ceilings

The board starts at a 1 A ceiling. A configured ceiling cannot establish safe cell ratings or delivered current. The SDK cannot detect a correctly fitted pack temperature sensor. Use only a qualified pack with independent protection, a matched external thermistor and verified 9 V or 15 V fixed PD source rated at 3 A before requesting an elevated ceiling. Allow at least two seconds of stable input. 5 V fallback does not support elevated requests. No example enables fast charging.

| Ceiling | Cells | Raw word |
|---|---|---|
| 1 A | Either | 0x000A |
| 2 A | 1S | 0x0114 |
| 3 A | 1S | 0x011E |
| 2 A | 2S | 0x0214 |

The helper waits 300 ms and checks a fresh reading. In MicroPython, invalid arguments or frames raise `ValueError`. A denied or unconfirmed request raises `OSError`. Arduino reports `InvalidArgument`, `InvalidFrame`, `TransportError`, `NotReady` or `Unconfirmed`. A failed readback leaves the device state unknown. Use only an updated statement of charge permission, source class, pack count and faults when deciding whether to proceed.
