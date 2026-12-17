// Base node for the robot arm: E-stop, locks, motor relay (CAN ID 0x21) and gripper servo (CAN ID 0x20).
//  ESP32 DevKitC (WROOM-32) + SN65HVD230. Arduino-ESP32 core 3.x.
// Wiring: electronics/power_and_safety.md section 7. Protocol: electronics/can_protocol.md.
#include "driver/twai.h"
#include "esp_task_wdt.h"
#include <Wire.h>
#include "base_logic.h"
#include "gripper_logic.h"

const int PIN_TX = 21, PIN_RX = 22, PIN_SENSE = 34, PIN_VMOT = 35, PIN_LOCK[2] = {25, 26}, PIN_RELAY = 27, PIN_SERVO = 13, PIN_SDA = 18, PIN_SCL = 19;
const uint8_t INA = 0x40;             // INA219 in the servo supply, 0.1 ohm shunt
const float DIVIDER = 11.0f;          // 100k / 10k. Calibrate against a multimeter
BaseNode node; GripperNode grip; uint32_t mv_filt = 0, t_ina = 0, t_servo = 0; float mA = 0;

float ina_mA() {                      // shunt voltage register: 10 uV per bit over 0.1 ohm = 0.1 mA per bit
  Wire.beginTransmission(INA); Wire.write(0x01); if (Wire.endTransmission()) return mA;
  if (Wire.requestFrom(INA, (uint8_t)2) != 2) return mA;
  const uint8_t h = Wire.read(), l = Wire.read(); return (int16_t)(h << 8 | l) * 0.1f;
}
void send(uint16_t id, uint8_t n, const uint8_t* d) { twai_message_t o = {}; o.identifier = id; o.data_length_code = n; memcpy(o.data, d, 8); twai_transmit(&o, 0); }

void setup() {
  pinMode(PIN_RELAY, OUTPUT); digitalWrite(PIN_RELAY, LOW);
  for (int p : PIN_LOCK) { ledcAttach(p, 20000, 8); ledcWrite(p, 0); }      // 20 kHz: above hearing
  ledcAttach(PIN_SERVO, 50, 14); ledcWrite(PIN_SERVO, 0);                   // no pulses: the servo is limp until the first command
  Wire.begin(PIN_SDA, PIN_SCL, 400000); Wire.setTimeOut(5);
  pinMode(PIN_SENSE, INPUT); analogSetPinAttenuation(PIN_VMOT, ADC_11db); Serial.begin(115200);
  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT((gpio_num_t)PIN_TX, (gpio_num_t)PIN_RX, TWAI_MODE_NORMAL); g.rx_queue_len = 64; g.tx_queue_len = 16;
  twai_timing_config_t t = TWAI_TIMING_CONFIG_500KBITS();
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  twai_driver_install(&g, &t, &f); twai_start();
  esp_task_wdt_config_t w = {.timeout_ms = 200, .idle_core_mask = 0, .trigger_panic = true}; esp_task_wdt_reconfigure(&w); esp_task_wdt_add(NULL);   // a hang resets the chip; the pull-downs then drop relay and locks
}

void loop() {
  const uint32_t ms = millis(); twai_message_t m;
  while (twai_receive(&m, 0) == ESP_OK) if (!m.extd && !m.rtr) {
    Frame f = {(uint16_t)m.identifier, m.data_length_code, {}}; GFrame g = {f.id, f.n, {}}; memcpy(f.d, m.data, 8); memcpy(g.d, m.data, 8); node.receive(ms, f); grip.receive(g);
  }
  mv_filt += ((uint32_t)(analogReadMilliVolts(PIN_VMOT) * DIVIDER) - (int32_t)mv_filt) / 8;
  Frame out[4]; const int n = node.step(ms, digitalRead(PIN_SENSE) == HIGH, (uint16_t)min<uint32_t>(mv_filt, 65000), out);
  digitalWrite(PIN_RELAY, node.relay); for (int i = 0; i < 2; i++) ledcWrite(PIN_LOCK[i], node.duty[i]);       // outputs first, bus second
  for (int i = 0; i < n; i++) { send(out[i].id, out[i].n, out[i].d); if (out[i].id == 0) { GFrame g = {0, out[i].n, {}}; memcpy(g.d, out[i].d, 8); grip.receive(g); } }   // our own stop also freezes the gripper
  if (ms - t_ina >= 5) { t_ina = ms; mA = ina_mA(); }
  GFrame o; if (grip.step(ms, mA, &o)) send(o.id, o.n, o.d);
  if (grip.enabled && ms - t_servo >= 20) { t_servo = ms; ledcWrite(PIN_SERVO, (uint32_t)(grip.pulse_us() * 16384.0f / 20000.0f)); }
  twai_status_info_t s; if (twai_get_status_info(&s) == ESP_OK) { if (s.state == TWAI_STATE_BUS_OFF) twai_initiate_recovery(); else if (s.state == TWAI_STATE_STOPPED) twai_start(); }
  esp_task_wdt_reset(); delay(1);
}
