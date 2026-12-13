// Meat inspection belt station — ESP32 firmware (ESP32-DevKitC, Arduino-ESP32 core 3.x)
// COMPACT demo belt: the belt only moves while a tray is being processed; after CLEAR it stops and waits (pick the tray up at the exit, then load the next).
// Belt: 12 V DC right-angle worm gearmotor with Hall quadrature encoder (JGY-370 class, ~66 rpm, self-locking) + BTS7960 (IBT-2 type) driver (RPWM + LPWM, R_EN/L_EN tied to 5 V) on a Ø32 roller;
// position comes from the encoder (closed loop), there is no stepper.  Station sequence (stop-and-capture):
//   FEED (belt runs slowly) → IR sees the tray → advance D_CAM → AT_CAM (host captures the images) → advance D_SEN → AT_SEN (read AS7341 / MLX90614 / MQ-137)
//   → advance D_CLEAR (tray leaves the tunnel) → FEED
// Host protocol: 115200 baud, one command per line, one JSON object per line back.  See ../README.md.
// Safety: the E-stop cuts the 12 V rail (BTS7960 driver + servo buck + LED); GPIO ESTOP_OK reads the 12 V rail through an optocoupler/divider:
// LOW = power cut → the motor command is zeroed here as well and the station stays in ESTOP until the START button is pressed with power back.
// NOT a certified safety function — the E-stop is a hardware power cut only.
#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
#include <Adafruit_AS7341.h>
#include <Adafruit_MLX90614.h>
#include "esp_timer.h"

enum State { S_IDLE, S_FEED, S_TO_CAM, S_AT_CAM, S_TO_SEN, S_AT_SEN, S_CLEAR, S_ESTOP };

// ------------------------------------------------------------------ pins (ESP32-DevKitC)
static const int PIN_PWM = 26;       // BTS7960 RPWM (forward, 20 kHz)
static const int PIN_DIR = 27;       // BTS7960 LPWM (reverse, 20 kHz)
static const int PIN_IR = 34;        // E18-D80NK open-collector output + 10 k pull-up to 3V3 (input-only pin), LOW = object present
static const int PIN_START = 32;     // START button to GND (internal pull-up)
static const int PIN_ESTOP_OK = 33;  // HIGH = 12 V present (E-stop released), through optocoupler or 100k/47k divider
static const int PIN_LED_W = 16;     // single-channel RELAY module IN: white COB 12 V (on/off only, no dimming)
static const bool RELAY_ACTIVE_LOW = true;  // most 1-ch relay modules pull in when IN = LOW. Set false if yours turns on with HIGH
static const int PIN_BUZZER = 19;
static const int PIN_SDA = 21;
static const int PIN_SCL = 22;
static const int PIN_MQ = 35;        // MQ-137 AO through a 10 k/20 k divider (module AO swings to 5 V), input-only pin

// ------------------------------------------------------------------ mechanics / sequence (mm)
// k_full = belt speed in mm/s at 100 % duty (no encoder). Placeholder 100 mm/s (60 rpm x 32 mm roller); the real value comes from CAL (ADV 100, measure, CAL <measured mm>).
static float k_full = 100.0f;
static float duty_pct = 60.0f;                                   // motor power during moves (20..100 %)
static float D_CAM = 35.0f;      // IR (x 140) → camera station (x 175)
static float D_SEN = 65.0f;      // camera → spectral/thermal station (x 240)
static float D_CLEAR = 100.0f;   // sensors → tray is out of the tunnel (compact belt: stays on the belt, waiting to be picked up)
static const uint32_t CAM_TIMEOUT_MS = 12000;   // host did not answer NEXT → continue and flag
static const uint32_t SEN_SETTLE_MS = 1200;
static const uint32_t IR_DEBOUNCE_MS = 30;

// ------------------------------------------------------------------ DC motor, OPEN LOOP (no encoder): distance = time x speed
// Plain DC gearmotor with no feedback: a move of N mm runs for N / speed seconds at a fixed PWM duty. Accuracy depends on load and battery/PSU voltage,
// so run CAL once (ADV 100, measure the real travel, CAL <measured mm>). A stalled belt cannot be detected — the IR sensor + timeouts are the safety net.
static esp_timer_handle_t ctlTimer;
static volatile bool moving = false;
static volatile bool run_forever = false;
static volatile bool motor_on = false;
static volatile bool stalled = false;               // kept for the state machine, never set without feedback
static volatile float last_duty = 0;
static float cur_duty = 0;                           // ramped duty, signed 0..1023
static volatile int32_t move_ms_left = 0;
static volatile int8_t move_dir = 1;
static uint32_t run_ms = 0;
static float last_adv_mm = 0;
static const float RAMP_PER_MS = 1023.0f / 250.0f;   // 0 → full in 250 ms
static const float DUTY_MIN = 60;                    // stiction compensation
static const uint32_t FOREVER_MAX_MS = 30000;        // safety: free-run (FEED) never lasts longer than this

static inline void motorStop() { ledcWrite(PIN_PWM, 0); ledcWrite(PIN_DIR, 0); }

static void motorWrite(float u) {          // u: signed duty, -1023..1023
  last_duty = u;
  float m = fabsf(u);
  if (m < 1) { motorStop(); return; }
  m = constrain(m + DUTY_MIN, 0.0f, 1023.0f);
  ledcWrite(u >= 0 ? PIN_DIR : PIN_PWM, 0);               // opposite half-bridge off first
  ledcWrite(u >= 0 ? PIN_PWM : PIN_DIR, (uint32_t)m);
}

static float speedNow() { return max(1.0f, k_full * duty_pct / 100.0f); }   // mm/s at the current duty

static void ctlCallback(void *) {          // runs every 1 ms
  if (!motor_on) { cur_duty = 0; motorStop(); return; }
  float target = 0;
  if (moving) {
    target = move_dir * duty_pct / 100.0f * 1000.0f;
    if (run_forever) { if (++run_ms > FOREVER_MAX_MS) { moving = false; run_forever = false; } }
    else if (--move_ms_left <= 0) { moving = false; cur_duty = 0; motorStop(); return; }
  }
  if (cur_duty < target) cur_duty = min(cur_duty + RAMP_PER_MS, target); else if (cur_duty > target) cur_duty = max(cur_duty - RAMP_PER_MS, target);
  motorWrite(cur_duty);
}

static void startMove(float mm, bool forever = false) {
  if (moving) return;
  motor_on = true; stalled = false; run_ms = 0;
  run_forever = forever;
  move_dir = mm < 0 ? -1 : 1;
  move_ms_left = forever ? 0 : (int32_t)(fabsf(mm) / speedNow() * 1000.0f);
  moving = true;
}

static void stopMove() {
  moving = false; run_forever = false; cur_duty = 0; motorStop();
}
static void motorEnable(bool on) { motor_on = on; if (!on) { cur_duty = 0; motorStop(); } }

// ------------------------------------------------------------------ sensors
static Adafruit_AS7341 as7341;
static Adafruit_MLX90614 mlx;
static bool have_as = false, have_mlx = false;

// ------------------------------------------------------------------ state machine
static State state = S_IDLE;
static const char *stateName(State s) {
  switch (s) {
    case S_IDLE: return "idle"; case S_FEED: return "feed"; case S_TO_CAM: return "to_cam"; case S_AT_CAM: return "at_cam";
    case S_TO_SEN: return "to_sen"; case S_AT_SEN: return "at_sen"; case S_CLEAR: return "clear"; default: return "estop";
  }
}
static uint32_t t_state = 0;
static uint32_t tray_id = 0;
static bool cam_timed_out = false;
static bool auto_mode = true;
static bool ir_prev = false;
static uint32_t ir_change = 0;
static Preferences prefs;

static void setState(State s) {
  state = s; t_state = millis();
  Serial.printf("{\"ev\":\"state\",\"state\":\"%s\",\"id\":%lu}\n", stateName(s), (unsigned long)tray_id);
}

static void beep(int ms) { digitalWrite(PIN_BUZZER, HIGH); delay(ms); digitalWrite(PIN_BUZZER, LOW); }

static bool irActive() { return digitalRead(PIN_IR) == LOW; }
static bool powerOk() { return digitalRead(PIN_ESTOP_OK) == HIGH; }

static void relayWrite(bool on) { digitalWrite(PIN_LED_W, (on != RELAY_ACTIVE_LOW) ? HIGH : LOW); }
static void setLed(const String &ch, int v) {
  v = constrain(v, 0, 255);
  if (ch == "W") relayWrite(v > 0);
}
static void allLedOff() { relayWrite(false); }

static String jn(float v) { return isnan(v) ? String("null") : String(v, 2); }   // NaN is not valid JSON
static void readSensors() {
  float to = NAN, ta = NAN;
  if (have_mlx) { to = mlx.readObjectTempC(); ta = mlx.readAmbientTempC(); }
  long mq = 0;
  for (int i = 0; i < 16; i++) { mq += analogRead(PIN_MQ); delay(2); }
  mq /= 16;
  Serial.printf("{\"ev\":\"sensors\",\"id\":%lu,\"t_obj\":%s,\"t_amb\":%s,\"mq137_raw\":%ld,\"as\":", (unsigned long)tray_id, jn(to).c_str(), jn(ta).c_str(), mq);
  if (have_as && as7341.readAllChannels()) {
    // F1 415, F2 445, F3 480, F4 515, F5 555, F6 590, F7 630, F8 680 nm, Clear, NIR
    Serial.printf("[%u,%u,%u,%u,%u,%u,%u,%u,%u,%u]",
                  as7341.getChannel(AS7341_CHANNEL_415nm_F1), as7341.getChannel(AS7341_CHANNEL_445nm_F2),
                  as7341.getChannel(AS7341_CHANNEL_480nm_F3), as7341.getChannel(AS7341_CHANNEL_515nm_F4),
                  as7341.getChannel(AS7341_CHANNEL_555nm_F5), as7341.getChannel(AS7341_CHANNEL_590nm_F6),
                  as7341.getChannel(AS7341_CHANNEL_630nm_F7), as7341.getChannel(AS7341_CHANNEL_680nm_F8),
                  as7341.getChannel(AS7341_CHANNEL_CLEAR), as7341.getChannel(AS7341_CHANNEL_NIR));
  } else {
    Serial.print("null");
  }
  Serial.println("}");
}

static void printStatus() {
  Serial.printf("{\"ev\":\"status\",\"state\":\"%s\",\"id\":%lu,\"moving\":%d,\"ir\":%d,\"power_ok\":%d,\"k_full\":%.1f,\"duty_pct\":%.0f,\"speed\":%.1f,\"d_cam\":%.1f,\"d_sen\":%.1f,\"d_clear\":%.1f,\"as7341\":%d,\"mlx90614\":%d,\"auto\":%d}\n",
                stateName(state), (unsigned long)tray_id, (int)moving, (int)irActive(), (int)powerOk(), k_full, duty_pct, speedNow(),
                D_CAM, D_SEN, D_CLEAR, (int)have_as, (int)have_mlx, (int)auto_mode);
}

// ------------------------------------------------------------------ host commands
static String line;
static void handleCommand(String cmd) {
  cmd.trim();
  if (!cmd.length()) return;
  String up = cmd; up.toUpperCase();
  int sp = cmd.indexOf(' ');
  String a1 = sp > 0 ? cmd.substring(sp + 1) : "";
  a1.trim();
  if (up == "PING") { Serial.println("{\"ev\":\"pong\"}"); }
  else if (up == "STATUS") { printStatus(); }
  else if (up.startsWith("RUN")) { if (powerOk()) { setState(S_FEED); } else Serial.println("{\"ev\":\"error\",\"msg\":\"power off (E-stop)\"}"); }
  else if (up == "STOP") { stopMove(); motorEnable(false); setState(S_IDLE); }
  else if (up.startsWith("SPEED ")) { duty_pct = constrain(a1.toFloat(), 20.0f, 100.0f); prefs.putFloat("duty", duty_pct); printStatus(); }   // motor power %
  else if (up.startsWith("DIST ")) {                          // DIST cam sen clear
    float c = a1.toFloat(); int s2 = a1.indexOf(' ');
    if (s2 > 0) { String r = a1.substring(s2 + 1); r.trim(); float s3 = r.toFloat(); int s4 = r.indexOf(' ');
      if (s4 > 0) { String r2 = r.substring(s4 + 1); r2.trim(); D_CLEAR = r2.toFloat(); }
      D_CAM = c; D_SEN = s3; }
    printStatus();
  }
  else if (up.startsWith("ADV ")) { if (powerOk()) { stopMove(); last_adv_mm = fabsf(a1.toFloat()); startMove(a1.toFloat()); Serial.println("{\"ev\":\"adv_start\"}"); } }
  else if (up.startsWith("LED ")) { int s2 = a1.indexOf(' '); if (s2 > 0) { String ch = a1.substring(0, s2); ch.toUpperCase(); setLed(ch, a1.substring(s2 + 1).toInt()); Serial.println("{\"ev\":\"led_ok\"}"); } }
  else if (up == "ALLOFF") { allLedOff(); }
  else if (up == "READ") { readSensors(); }
  else if (up == "NEXT") { if (state == S_AT_CAM) { allLedOff(); setState(S_TO_SEN); startMove(D_SEN); } }
  else if (up.startsWith("AUTO ")) { auto_mode = a1.toInt() != 0; printStatus(); }
  else if (up.startsWith("CAL ")) { float m = a1.toFloat(); if (m > 5 && m < 2000 && last_adv_mm > 5) { k_full = constrain(k_full * m / last_adv_mm, 5.0f, 400.0f); prefs.putFloat("kfull", k_full); } printStatus(); }   // CAL <measured mm of the last ADV>
  else if (up == "PINS") { int mv = (int)analogReadMilliVolts(PIN_ESTOP_OK); pinMode(PIN_ESTOP_OK, INPUT); Serial.printf("{\"ev\":\"pins\",\"estop_ok_mv\":%d,\"estop_ok_digital\":%d,\"ir\":%d,\"start\":%d}\n", mv, digitalRead(PIN_ESTOP_OK), digitalRead(PIN_IR), digitalRead(PIN_START)); }
  else { Serial.println("{\"ev\":\"error\",\"msg\":\"unknown command\"}"); }
}

void setup() {
  Serial.begin(115200);
  ledcAttach(PIN_PWM, 20000, 10);
  ledcAttach(PIN_DIR, 20000, 10);
  motorStop();
  motorEnable(false);
  pinMode(PIN_IR, INPUT); pinMode(PIN_START, INPUT_PULLUP); pinMode(PIN_ESTOP_OK, INPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_LED_W, RELAY_ACTIVE_LOW ? HIGH : LOW); pinMode(PIN_LED_W, OUTPUT);   // relay OFF before anything else
  allLedOff();
  analogReadResolution(12);
  Wire.begin(PIN_SDA, PIN_SCL);
  have_as = as7341.begin();
  if (have_as) { as7341.setATIME(100); as7341.setASTEP(999); as7341.setGain(AS7341_GAIN_64X); }
  have_mlx = mlx.begin();
  prefs.begin("meatqa", false);
  k_full = prefs.getFloat("kfull", k_full); duty_pct = prefs.getFloat("duty", duty_pct);
  esp_timer_create_args_t args = {};
  args.callback = &ctlCallback;
  args.name = "ctl";
  esp_timer_create(&args, &ctlTimer);
  esp_timer_start_periodic(ctlTimer, 1000);
  Serial.println("{\"ev\":\"boot\",\"fw\":\"meat_station 1.0\"}");
  printStatus();
  if (!powerOk()) setState(S_ESTOP);
}

void loop() {
  // serial commands
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') { handleCommand(line); line = ""; }
    else if (c != '\r' && line.length() < 80) line += c;
  }
  if (stalled) { stalled = false; allLedOff(); Serial.println("{\"ev\":\"error\",\"msg\":\"motor stall\"}"); beep(400); setState(S_IDLE); }
  // E-stop / power loss: the hardware already cut the 12 V, make the firmware agree
  if (!powerOk() && state != S_ESTOP) {
    stopMove(); motorEnable(false); allLedOff(); setState(S_ESTOP); beep(200);
  }
  // START button (active low, debounced by time)
  static uint32_t t_btn = 0;
  if (digitalRead(PIN_START) == LOW && millis() - t_btn > 400) {
    t_btn = millis();
    if (state == S_ESTOP) { if (powerOk()) { setState(S_IDLE); beep(60); } }
    else if (state == S_IDLE) { setState(S_FEED); beep(60); }
    else { stopMove(); motorEnable(false); allLedOff(); setState(S_IDLE); beep(60); }
  }
  // IR debounce
  bool ir = irActive();
  if (ir != ir_prev && millis() - ir_change > IR_DEBOUNCE_MS) {
    ir_prev = ir; ir_change = millis();
    if (ir && state == S_FEED && auto_mode) {                  // leading edge of a tray
      tray_id++; cam_timed_out = false;
      stopMove();
      setState(S_TO_CAM);
      startMove(D_CAM);
    }
  }
  // sequence
  switch (state) {
    case S_TO_CAM:
      if (!moving) { setState(S_AT_CAM); Serial.printf("{\"ev\":\"at_cam\",\"id\":%lu}\n", (unsigned long)tray_id); }
      break;
    case S_AT_CAM:
      if (millis() - t_state > CAM_TIMEOUT_MS) { cam_timed_out = true; Serial.println("{\"ev\":\"error\",\"msg\":\"host timeout at camera\"}"); allLedOff(); setState(S_TO_SEN); startMove(D_SEN); }
      break;
    case S_TO_SEN:
      if (!moving) { setState(S_AT_SEN); }
      break;
    case S_AT_SEN:
      if (millis() - t_state > SEN_SETTLE_MS) { readSensors(); setState(S_CLEAR); startMove(D_CLEAR); }
      break;
    case S_CLEAR:
      if (!moving) { Serial.printf("{\"ev\":\"tray_done\",\"id\":%lu,\"cam_timeout\":%d}\n", (unsigned long)tray_id, (int)cam_timed_out); setState(S_FEED); }
      break;
    default: break;
  }
  delay(1);
}
