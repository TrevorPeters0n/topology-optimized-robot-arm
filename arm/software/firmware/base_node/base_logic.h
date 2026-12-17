// Base node logic: E-stop latch, heartbeat watchdog, lock coils, motor relay.
// Plain C++ with no Arduino calls, so tests/test_firmware.py compiles and runs the same code on the laptop.
#pragma once
#include <stdint.h>

struct Frame { uint16_t id; uint8_t n; uint8_t d[8]; };
static inline uint8_t mks_crc(uint16_t id, const uint8_t* d, int n) { uint32_t s = id; for (int i = 0; i < n; i++) s += d[i]; return (uint8_t)s; }

class BaseNode {
 public:
  static const uint16_t ID = 0x021, ID_TX = 0x121;
  static const uint32_t HEARTBEAT_MS = 500, PULL_MS = 150, STATUS_MS = 100, BOOT_MS = 1000, DEBOUNCE_MS = 5, POWER_UP_MS = 400, STOP_REPEAT_MS = 20;
  static const uint16_t BUS_MIN_MV = 18000;
  static const uint8_t HOLD_DUTY = 89;                      // 35 % of 255: holds the coil at 12 % of its pull-in heat

  // outputs, read by the sketch after every step()
  bool relay = false; uint8_t duty[2] = {0, 0};
  bool latched = true; bool pc_alive = false;

  // inputs: time, contact A (true = open = pressed or broken wire), motor bus voltage
  // out: frames to send; returns how many (at most 4)
  int step(uint32_t ms, bool button_open, uint16_t bus_mV, Frame* out) {
    int n = 0;
    if (!started) { started = true; t_boot = t_status = t_release = ms; t_beat = ms - HEARTBEAT_MS - 1; }
    if (button_open) { if (!opening) { opening = true; t_open = ms; } } else { if (opening) t_release = ms; opening = false; }
    const bool pressed = opening && ms - t_open >= DEBOUNCE_MS;
    pc_alive = ms - t_beat <= HEARTBEAT_MS;

    if (!booted) {                                          // power the motor bus once the button has been closed for a second
      if (opening) t_boot = ms;
      if (ms - t_boot >= BOOT_MS) { booted = true; latched = false; close_relay(ms); }
    } else if (!latched) {
      if (pressed) trip(ms);
      else if (mask && !pc_alive) trip(ms);                   // nobody is in charge while a lock is open
      else if (ms - t_relay > POWER_UP_MS && bus_mV < BUS_MIN_MV && mask) trip(ms);
    }
    if (stops > 0 && ms - t_stop >= STOP_REPEAT_MS) { t_stop = ms; stops--; Frame f = {0, 2, {0xF7, 0}}; f.d[1] = mks_crc(0, f.d, 1); out[n++] = f; }

    for (int i = 0; i < 2; i++) duty[i] = !(mask >> i & 1) ? 0 : (ms - t_mask < PULL_MS ? 255 : HOLD_DUTY);

    if (ms - t_status >= STATUS_MS) {
      t_status = ms; const bool out_ok = ms - t_mask >= PULL_MS;   // report "released" after the pull-in time
      uint8_t fl = (latched ? 1 : 0) | (relay ? 2 : 0) | (out_ok ? (mask & 3) << 2 : 0) | (pc_alive ? 16 : 0);
      Frame f = {ID_TX, 5, {0x90, fl, (uint8_t)(bus_mV >> 8), (uint8_t)bus_mV, 0}}; f.d[4] = mks_crc(ID_TX, f.d, 4); out[n++] = f;
    }
    return n;
  }

  void receive(uint32_t ms, const Frame& f) {
    if (f.id != ID || f.n < 2 || mks_crc(f.id, f.d, f.n - 1) != f.d[f.n - 1]) return;
    if (f.d[0] == 0x11 && f.n == 3) t_beat = ms;
    else if (f.d[0] == 0x10 && f.n == 3) {
      const uint8_t m = f.d[1] & 3;
      if (!m) mask = 0;
      else if (!latched && relay && ms - t_beat <= HEARTBEAT_MS) { if (m & ~mask) t_mask = ms; mask = m; }
    } else if (f.d[0] == 0x12 && f.n == 2 && booted && latched && !opening && ms - t_release >= 50) { latched = false; close_relay(ms); }
  }

 private:
  void trip(uint32_t ms) {                                  // repeat the stop for 0.5 s: the PC may still be streaming targets
    latched = true; mask = 0; relay = false; stops = 25; t_stop = ms - STOP_REPEAT_MS; t_status = ms - STATUS_MS;
  }
  void close_relay(uint32_t ms) { relay = true; t_relay = ms; }
  bool started = false, booted = false, opening = false; uint8_t mask = 0; int stops = 0;
  uint32_t t_boot = 0, t_open = 0, t_release = 0, t_beat = 0, t_stop = 0, t_status = 0, t_mask = 0, t_relay = 0;
};
