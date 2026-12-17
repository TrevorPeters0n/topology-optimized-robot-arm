// Gripper node logic: position ramp, current limit, stop freeze. No Arduino calls (see base_logic.h).
#pragma once
#include <stdint.h>
#ifndef ARM_FRAME
#define ARM_FRAME
struct GFrame { uint16_t id; uint8_t n; uint8_t d[8]; };
static inline uint8_t g_crc(uint16_t id, const uint8_t* d, int n) { uint32_t s = id; for (int i = 0; i < n; i++) s += d[i]; return (uint8_t)s; }
#endif

class GripperNode {
 public:
  static const uint16_t ID = 0x020, ID_TX = 0x120;
  // geometry: module 1, 18-tooth pinion between two racks, so the opening changes 2 x 9 mm per radian
  static constexpr float MM_PER_RAD = 18.0f, US_PER_RAD = 636.6f /* 500-2500 us over 180 deg; a 270 deg servo needs 424.4 */, US_CLOSED = 1000.0f, SPEED = 60.0f, I_FULL_MA = 2000.0f;
  float target = 40.0f, pos = 40.0f, limit_mA = 900.0f, i_filt = 0.0f; bool enabled = false;   // the servo stays limp until the first command, then starts from fully open

  float pulse_us() const { return US_CLOSED + pos / MM_PER_RAD * US_PER_RAD; }

  int step(uint32_t ms, float mA, GFrame* out) {
    const float dt = started ? (ms - t) * 1e-3f : 0.0f; if (!started) t_tx = ms; started = true; t = ms;
    i_filt += (mA - i_filt) * (dt > 0.05f ? 1.0f : dt / 0.05f);
    if (enabled) {
      const float v = SPEED * dt;
      if (i_filt > limit_mA && target < pos) pos += 0.1f * v;                    // squeezing too hard: ease the jaws open slowly
      else if (i_filt > 0.9f * limit_mA && target < pos) {}                      // at the limit: hold
      else pos += pos < target ? (target - pos < v ? target - pos : v) : (pos - target < v ? target - pos : -v);
    }
    if (ms - t_tx < 100) return 0;
    t_tx = ms; const uint16_t p = (uint16_t)(pos * 100 + 0.5f), c = (uint16_t)(i_filt < 0 ? 0 : i_filt);
    GFrame f = {ID_TX, 6, {0xA0, (uint8_t)(p >> 8), (uint8_t)p, (uint8_t)(c >> 8), (uint8_t)c, 0}}; f.d[5] = g_crc(ID_TX, f.d, 5); out[0] = f; return 1;
  }

  void receive(const GFrame& f) {
    if (f.n < 2 || g_crc(f.id, f.d, f.n - 1) != f.d[f.n - 1]) return;
    if (f.id == 0 && f.d[0] == 0xF7) { if (pos < target) target = pos; }         // stop: no opening. An object in the jaws stays held
    else if (f.id == ID && f.d[0] == 0x20 && f.n == 5) {
      const float mm = (f.d[1] << 8 | f.d[2]) * 0.01f; target = mm > 40 ? 40 : mm; enabled = true;
      limit_mA = I_FULL_MA * (f.d[3] > 100 ? 100 : f.d[3]) / 100.0f;
    }
  }
 private:
  bool started = false; uint32_t t = 0, t_tx = 0;
};
