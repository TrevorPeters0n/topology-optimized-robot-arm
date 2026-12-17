// The node logic as a DLL, so Python can drive it with simulated time and frames.
#include "../firmware/base_node/base_logic.h"
#include "../firmware/base_node/gripper_logic.h"
#define X extern "C" __declspec(dllexport)
X BaseNode* base_new() { return new BaseNode(); }
X int base_step(BaseNode* b, uint32_t ms, int open, uint16_t mv, uint8_t* o) { Frame f[4]; int n = b->step(ms, open != 0, mv, f); for (int i = 0; i < n; i++) { o[i * 11] = f[i].id >> 8; o[i * 11 + 1] = (uint8_t)f[i].id; o[i * 11 + 2] = f[i].n; for (int k = 0; k < 8; k++) o[i * 11 + 3 + k] = f[i].d[k]; } return n; }
X void base_rx(BaseNode* b, uint32_t ms, uint16_t id, uint8_t n, const uint8_t* d) { Frame f = {id, n, {}}; for (int i = 0; i < n && i < 8; i++) f.d[i] = d[i]; b->receive(ms, f); }
X int base_out(BaseNode* b) { return (int)b->relay | b->duty[0] << 8 | b->duty[1] << 16 | (int)b->latched << 24; }
X GripperNode* grip_new() { return new GripperNode(); }
X int grip_step(GripperNode* g, uint32_t ms, float mA, uint8_t* o) { GFrame f; int n = g->step(ms, mA, &f); if (n) for (int k = 0; k < 8; k++) o[k] = f.d[k]; return n; }
X void grip_rx(GripperNode* g, uint16_t id, uint8_t n, const uint8_t* d) { GFrame f = {id, n, {}}; for (int i = 0; i < n && i < 8; i++) f.d[i] = d[i]; g->receive(f); }
X float grip_pos(GripperNode* g) { return g->pos; }
X float grip_us(GripperNode* g) { return g->pulse_us(); }
