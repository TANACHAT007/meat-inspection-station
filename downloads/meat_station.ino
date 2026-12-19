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
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>

// Every line the board prints goes to USB serial AND into a ring buffer that the WiFi link polls (/poll).
class OutTee : public Print {
 public:
  static const int N = 48;
  String ring[N]; uint32_t seq = 0; String cur;
  size_t write(uint8_t c) override {
    Serial.write(c);
    if (c == '\n') { if (cur.length()) { ring[seq % N] = cur; seq++; } cur = ""; }
    else if (c != '\r' && cur.length() < 400) cur += (char)c;
    return 1;
  }
  size_t write(const uint8_t *b, size_t n) override { for (size_t i = 0; i < n; i++) write(b[i]); return n; }
};
static OutTee OUT;

enum State { S_IDLE, S_FEED, S_TO_CAM, S_AT_CAM, S_TO_SEN, S_AT_SEN, S_CLEAR, S_ESTOP };

// ------------------------------------------------------------------ pins (ESP32-DevKitC)
static const int PIN_PWM = 26;       // Cytron MD10C/MDD10A PWM (speed, 20 kHz)
static const int PIN_DIR = 27;       // Cytron MD10C/MDD10A DIR (plain digital output: HIGH = forward)
static const int PIN_IR = 25;        // E18-D80NK open-collector output (moved from 34 to 25 on 2026-12-19: wired there). INPUT only - never drive this pin. 10 k pull-up to 3V3 + internal pull-up, LOW = object present
static const int PIN_START = 32;     // START button to GND (internal pull-up)
static const int PIN_ESTOP_OK = 33;  // HIGH = 12 V present (E-stop released), through optocoupler or 100k/47k divider
static const int PIN_LED_W = 16;     // single-channel RELAY module IN: white COB 12 V (on/off only, no dimming)
static const bool LAMP_ON_NC = true;        // lamp wired to the relay's NC contact: lamp is ON while the coil is released (also at boot / after a reset), OFF while the coil is pulled in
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
static const uint32_t FOREVER_MAX_MS = 30000;        // safety: a continuous run (JOG) never lasts longer than this (and needs the link watchdog to stay fed)
static const float MAX_DUTY_PCT = 60.0f;             // hard ceiling for the motor power: 12 V / 3 ohm = ~4 A stalled, 60 % keeps the average near 2.4 A (fits a 3 A driver)
static const float JOG_DUTY_PCT = 50.0f;             // continuous run is limited even lower
static const int32_t MOVE_MAX_MS = 15000;            // no single timed move may run longer than this
static float heat = 0;                               // motor duty-time budget: rises with duty, decays when idle; > HEAT_TRIP stops the motor until it cools
static const float HEAT_TRIP = 25.0f, HEAT_OK = 8.0f, HEAT_DECAY = 0.3f;   // per second (100 % duty = +1/s, so ~36 s at 100 %, ~83 s at 60 %)
static bool cooling = false;

static inline void drvEnable(bool) { /* Cytron MD10C has no enable pin; GPIO25 is now the E18 sensor INPUT, so nothing may be driven here */ }
static inline void motorStop() { ledcWrite(PIN_PWM, 0); digitalWrite(PIN_DIR, LOW); drvEnable(false); }

static void motorWrite(float u) {          // u: signed duty, -1023..1023
  last_duty = u;
  drvEnable(true);
  float m = fabsf(u);
  if (m < 1) { motorStop(); return; }
  m = constrain(m + DUTY_MIN, 0.0f, 1023.0f);
  digitalWrite(PIN_DIR, u >= 0 ? HIGH : LOW);             // MD10C/MDD10A: DIR sets the direction, PWM sets the speed (the ramp always passes through 0 before a reversal)
  ledcWrite(PIN_PWM, (uint32_t)m);
}

static float speedNow() { return max(1.0f, k_full * duty_pct / 100.0f); }   // mm/s at the current duty

static float out_duty = 0;                           // second smoothing stage (rounds the corners of the trapezoid → S-curve)
static const int32_t RAMP_MS = 250;
static void ctlCallback(void *) {          // runs every 1 ms
  if (!motor_on) { cur_duty = 0; out_duty = 0; motorStop(); return; }
  float target = 0;
  if (moving) {
    float d = min(duty_pct, run_forever ? JOG_DUTY_PCT : MAX_DUTY_PCT);
    target = move_dir * d / 100.0f * 1000.0f;
    if (run_forever) { if (++run_ms > FOREVER_MAX_MS) { moving = false; run_forever = false; } }
    else {
      if (move_ms_left > 0) move_ms_left--;
      if (move_ms_left <= RAMP_MS) target = 0;                       // brake early so the belt comes to rest softly at the end
      if (move_ms_left == 0 && fabsf(cur_duty) < 1.0f && fabsf(out_duty) < 2.0f) { moving = false; cur_duty = 0; out_duty = 0; motorStop(); return; }
    }
  }
  if (cur_duty < target) cur_duty = min(cur_duty + RAMP_PER_MS, target); else if (cur_duty > target) cur_duty = max(cur_duty - RAMP_PER_MS, target);
  out_duty += (cur_duty - out_duty) * 0.03f;                         // ≈ 33 ms smoothing
  motorWrite(out_duty);
}

static void startMove(float mm, bool forever = false) {
  if (moving) return;
  if (cooling) { OUT.println("{\"ev\":\"error\",\"msg\":\"motor cooling down\"}"); return; }
  motor_on = true; stalled = false; run_ms = 0;
  run_forever = forever;
  move_dir = mm < 0 ? -1 : 1;
  move_ms_left = forever ? 0 : min((int32_t)(fabsf(mm) / speedNow() * 1000.0f) + RAMP_MS, MOVE_MAX_MS);   // + RAMP_MS: the soft start and soft stop each lose about half a ramp of travel
  moving = true;
}

static void stopMove() {
  moving = false; run_forever = false; cur_duty = 0; out_duty = 0; motorStop();      // STOP is immediate (safety), not eased
}
static void motorEnable(bool on) { motor_on = on; if (!on) { cur_duty = 0; out_duty = 0; motorStop(); } }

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
  OUT.printf("{\"ev\":\"state\",\"state\":\"%s\",\"id\":%lu}\n", stateName(s), (unsigned long)tray_id);
}

static void beep(int ms) { digitalWrite(PIN_BUZZER, HIGH); delay(ms); digitalWrite(PIN_BUZZER, LOW); }

static bool irActive() { return digitalRead(PIN_IR) == LOW; }
static bool powerOk() { return digitalRead(PIN_ESTOP_OK) == HIGH; }

static bool led_on = false;
static void relayWrite(bool on) { led_on = on; bool pull = (on != LAMP_ON_NC); digitalWrite(PIN_LED_W, (pull != RELAY_ACTIVE_LOW) ? HIGH : LOW); }   // pull = coil energised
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
  OUT.printf("{\"ev\":\"sensors\",\"id\":%lu,\"t_obj\":%s,\"t_amb\":%s,\"mq137_raw\":%ld,\"as\":", (unsigned long)tray_id, jn(to).c_str(), jn(ta).c_str(), mq);
  if (have_as && as7341.readAllChannels()) {
    // F1 415, F2 445, F3 480, F4 515, F5 555, F6 590, F7 630, F8 680 nm, Clear, NIR
    OUT.printf("[%u,%u,%u,%u,%u,%u,%u,%u,%u,%u]",
                  as7341.getChannel(AS7341_CHANNEL_415nm_F1), as7341.getChannel(AS7341_CHANNEL_445nm_F2),
                  as7341.getChannel(AS7341_CHANNEL_480nm_F3), as7341.getChannel(AS7341_CHANNEL_515nm_F4),
                  as7341.getChannel(AS7341_CHANNEL_555nm_F5), as7341.getChannel(AS7341_CHANNEL_590nm_F6),
                  as7341.getChannel(AS7341_CHANNEL_630nm_F7), as7341.getChannel(AS7341_CHANNEL_680nm_F8),
                  as7341.getChannel(AS7341_CHANNEL_CLEAR), as7341.getChannel(AS7341_CHANNEL_NIR));
  } else {
    OUT.print("null");
  }
  OUT.println("}");
}

static void printStatus() {
  OUT.printf("{\"ev\":\"status\",\"state\":\"%s\",\"id\":%lu,\"moving\":%d,\"ir\":%d,\"power_ok\":%d,\"k_full\":%.1f,\"duty_pct\":%.0f,\"speed\":%.1f,\"d_cam\":%.1f,\"d_sen\":%.1f,\"d_clear\":%.1f,\"as7341\":%d,\"mlx90614\":%d,\"auto\":%d,\"led\":%d}\n",
                stateName(state), (unsigned long)tray_id, (int)moving, (int)irActive(), (int)powerOk(), k_full, duty_pct, speedNow(),
                D_CAM, D_SEN, D_CLEAR, (int)have_as, (int)have_mlx, (int)auto_mode, (int)led_on);
}

// ------------------------------------------------------------------ WiFi link (optional; USB serial keeps working at the same time)
// Joins the WiFi saved with `WIFI <ssid> <password>`; if there is none (or it fails for 15 s) it opens its own hotspot "MeatStation-XXXX".
// The 8-digit KEY (print it with `NET` over USB) is the hotspot password AND the access key of every HTTP call.  This is a simple shared secret on a local network, not real security.
static WebServer web(80);
static Preferences netPrefs;
static String net_key, net_ssid, net_pass, net_ssid2, net_pass2;
static int net_slot = 0, net_tries = 0;
static bool net_ap = false, net_mdns = false, net_web = false;
static uint32_t net_t0 = 0;
static void handleCommand(String cmd);

static String apName() { uint64_t m = ESP.getEfuseMac(); char b[24]; snprintf(b, sizeof b, "MeatStation-%02X%02X", (unsigned)((m >> 32) & 0xFF), (unsigned)((m >> 40) & 0xFF)); return String(b); }
static void netReport() {
  bool sta = WiFi.status() == WL_CONNECTED;
  OUT.printf("{\"ev\":\"net\",\"mode\":\"%s\",\"ssid\":\"%s\",\"ip\":\"%s\",\"ap\":\"%s\",\"key\":\"%s\",\"rssi\":%d}\n",
             sta ? (net_ap ? "sta+ap" : "sta") : (net_ap ? "ap" : "off"), net_ssid.c_str(),
             sta ? WiFi.localIP().toString().c_str() : (net_ap ? WiFi.softAPIP().toString().c_str() : ""),
             net_ap ? apName().c_str() : "", net_key.c_str(), sta ? WiFi.RSSI() : 0);
}
static void startAp() { WiFi.mode((net_ssid.length() || net_ssid2.length()) ? WIFI_AP_STA : WIFI_AP); WiFi.softAP(apName().c_str(), net_key.c_str()); net_ap = true; }
static void netBegin() {
  net_ap = false; net_mdns = false; net_t0 = millis();
  WiFi.persistent(false); WiFi.setHostname("meat-station");
  net_slot = 0; net_tries = 0;
  if (net_ssid.length()) { WiFi.mode(WIFI_STA); WiFi.begin(net_ssid.c_str(), net_pass.c_str()); }
  else if (net_ssid2.length()) { net_slot = 1; WiFi.mode(WIFI_STA); WiFi.begin(net_ssid2.c_str(), net_pass2.c_str()); }
  else startAp();
}
static void cors() {
  web.sendHeader("Access-Control-Allow-Origin", "*");
  web.sendHeader("Access-Control-Allow-Private-Network", "true");
  web.sendHeader("Access-Control-Allow-Methods", "GET,OPTIONS");
  web.sendHeader("Access-Control-Allow-Headers", "*");
}
static bool authed() { if (web.arg("k") == net_key) return true; cors(); web.send(401, "application/json", "{\"ok\":0,\"msg\":\"bad key\"}"); return false; }
static String jesc(const String &t) { String o; for (size_t i = 0; i < t.length(); i++) { char c = t[i]; if (c == '"' || c == '\\') { o += '\\'; o += c; } else if (c >= 32) o += c; } return o; }

static const char PAGE[] PROGMEM = R"HTML(<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Meat station</title>
<style>body{font:16px system-ui;margin:14px;max-width:520px}button{font:inherit;padding:10px 14px;margin:3px;border-radius:8px;border:1px solid #888;background:#fff}#s{padding:8px;background:#eee;border-radius:8px;font:13px monospace}pre{font-size:12px;white-space:pre-wrap}</style>
<h3>สถานีตรวจเนื้อ (WiFi)</h3><div id=s>…</div>
<p><button onclick="c('LED W 255')">ไฟขาว เปิด</button><button onclick="c('LED W 0')">ปิด</button><button onclick="c('ALLOFF')">ปิดไฟทั้งหมด</button>
<p>กำลังมอเตอร์ <input id=sp type=range min=20 max=100 value=60 onchange="c('SPEED '+this.value)">
<p><button onclick="c('ADV 20')">ไป 20 มม.</button><button onclick="c('ADV 100')">ไป 100 มม.</button><button onclick="c('ADV -20')">ถอย 20</button><button onclick="c('STOP')">หยุด</button>
<p><button onclick="c('READ')">อ่านเซนเซอร์</button><button onclick="c('RUN')">RUN</button>
<pre id=l></pre>
<script>
var K=localStorage.k||prompt('รหัส 8 หลัก (สั่ง NET ทาง USB)');localStorage.k=K;var since=0,s=document.getElementById('s'),l=document.getElementById('l');
function c(x){fetch('/cmd?k='+K+'&c='+encodeURIComponent(x)).catch(function(){})}
function p(){fetch('/poll?k='+K+'&since='+since).then(function(r){if(r.status==401){localStorage.k='';location.reload()}return r.json()}).then(function(j){since=j.seq;j.lines.forEach(function(t){var o;try{o=JSON.parse(t)}catch(e){return}
if(o.ev=='status'){s.textContent='state '+o.state+' · 12V '+(o.power_ok?'ok':'ไม่มี')+' · ถาด '+(o.ir?'มี':'ว่าง')+' · กำลัง '+o.duty_pct+'%'}else l.textContent=(t+'\n'+l.textContent).slice(0,1500)})}).catch(function(){})}
setInterval(p,500);setInterval(function(){c('STATUS')},2000);c('STATUS')
</script>)HTML";

static void netRoutes() {
  web.on("/", HTTP_GET, []() { web.send_P(200, "text/html; charset=utf-8", PAGE); });
  web.on("/hello", HTTP_GET, []() { cors(); web.send(200, "application/json", "{\"ev\":\"hello\",\"fw\":\"meat_station 1.8\",\"safe\":1}"); });
  web.on("/cmd", HTTP_GET, []() {
    if (!authed()) return;
    String c = web.arg("c"); c.trim();
    if (c.length() == 0 || c.length() > 80) { cors(); web.send(400, "application/json", "{\"ok\":0}"); return; }
    handleCommand(c);
    cors(); web.send(200, "application/json", "{\"ok\":1,\"seq\":" + String(OUT.seq) + "}");
  });
  web.on("/poll", HTTP_GET, []() {
    if (!authed()) return;
    uint32_t since = (uint32_t)web.arg("since").toInt();
    if (since > OUT.seq) since = 0;                          // board rebooted
    if (OUT.seq - since > OutTee::N) since = OUT.seq - OutTee::N;
    String o = "{\"seq\":" + String(OUT.seq) + ",\"lines\":[";
    for (uint32_t i = since; i < OUT.seq; i++) { if (i > since) o += ','; o += '"' + jesc(OUT.ring[i % OutTee::N]) + '"'; }
    o += "]}";
    cors(); web.send(200, "application/json", o);
  });
  web.onNotFound([]() { cors(); if (web.method() == HTTP_OPTIONS) web.send(204); else web.send(404, "text/plain", "not found"); });
}
static void netLoop() {
  if (!net_web) { netRoutes(); web.begin(); net_web = true; }
  web.handleClient();
  bool sta = WiFi.status() == WL_CONNECTED;
  if (!sta && !net_ap && (net_ssid.length() || net_ssid2.length()) && millis() - net_t0 > 10000) {   // 10 s per network, then the other one, then the hotspot
    int n = (net_ssid.length() ? 1 : 0) + (net_ssid2.length() ? 1 : 0);
    if (++net_tries >= n * 2) { startAp(); netReport(); }
    else if (n == 2) { net_slot ^= 1; const String &a = net_slot ? net_ssid2 : net_ssid; const String &b = net_slot ? net_pass2 : net_pass; WiFi.disconnect(); WiFi.begin(a.c_str(), b.c_str()); net_t0 = millis(); }
    else { WiFi.disconnect(); WiFi.begin((net_ssid.length() ? net_ssid : net_ssid2).c_str(), (net_ssid.length() ? net_pass : net_pass2).c_str()); net_t0 = millis(); }
  }
  if (sta && !net_mdns) { net_mdns = MDNS.begin("meat-station"); if (net_mdns) MDNS.addService("http", "tcp", 80); netReport(); }
}

// ------------------------------------------------------------------ host commands
static String line;
// ---- safety: a move that came from the host / web (RUN) is only allowed while commands keep arriving (PING / STATUS every ≤ 2.5 s)
static const uint32_t LINK_TIMEOUT_MS = 6000;
static uint32_t last_cmd_ms = 0;
static bool link_run = false;
static bool ir_armed = false;             // a tray edge counts only after the beam was seen clear for 300 ms (an unplugged / floating sensor never arms)
static uint32_t ir_clear_t = 0;
static void handleCommand(String cmd) {
  cmd.trim();
  if (!cmd.length()) return;
  last_cmd_ms = millis();
  String up = cmd; up.toUpperCase();
  int sp = cmd.indexOf(' ');
  String a1 = sp > 0 ? cmd.substring(sp + 1) : "";
  a1.trim();
  if (up == "PING") { OUT.println("{\"ev\":\"pong\"}"); }
  else if (up == "STATUS") { printStatus(); }
  else if (up.startsWith("RUN")) { if (powerOk()) { link_run = true; ir_armed = false; ir_clear_t = 0; setState(S_FEED); } else OUT.println("{\"ev\":\"error\",\"msg\":\"power off (E-stop)\"}"); }
  else if (up == "STOP") { stopMove(); motorEnable(false); link_run = false; setState(S_IDLE); }
  else if (up.startsWith("SPEED ")) { duty_pct = constrain(a1.toFloat(), 20.0f, MAX_DUTY_PCT); prefs.putFloat("duty", duty_pct); printStatus(); }   // motor power %
  else if (up.startsWith("DIST ")) {                          // DIST cam sen clear
    float c = a1.toFloat(); int s2 = a1.indexOf(' ');
    if (s2 > 0) { String r = a1.substring(s2 + 1); r.trim(); float s3 = r.toFloat(); int s4 = r.indexOf(' ');
      if (s4 > 0) { String r2 = r.substring(s4 + 1); r2.trim(); D_CLEAR = r2.toFloat(); }
      D_CAM = c; D_SEN = s3; }
    printStatus();
  }
  else if (up == "JOG" || up.startsWith("JOG ")) {            // JOG [1|-1] = turn the belt continuously until STOP / link lost / 120 s
    if (powerOk()) { stopMove(); link_run = true; startMove(a1.toInt() < 0 ? -1.0f : 1.0f, true); OUT.println("{\"ev\":\"jog_start\"}"); }
    else OUT.println("{\"ev\":\"error\",\"msg\":\"power off (E-stop)\"}");
  }
  else if (up.startsWith("ADV ")) { if (powerOk()) { stopMove(); float mm = constrain(a1.toFloat(), -500.0f, 500.0f); last_adv_mm = fabsf(mm); startMove(mm); OUT.println("{\"ev\":\"adv_start\"}"); } }   // max 500 mm per command
  else if (up.startsWith("LED ")) { int s2 = a1.indexOf(' '); if (s2 > 0) { String ch = a1.substring(0, s2); ch.toUpperCase(); setLed(ch, a1.substring(s2 + 1).toInt()); OUT.println("{\"ev\":\"led_ok\"}"); } }
  else if (up == "ALLOFF") { allLedOff(); }
  else if (up == "READ") { readSensors(); }
  else if (up == "NEXT") { if (state == S_AT_CAM) { allLedOff(); setState(S_TO_SEN); startMove(D_SEN); } }
  else if (up.startsWith("AUTO ")) { auto_mode = a1.toInt() != 0; printStatus(); }
  else if (up.startsWith("CAL ")) { float m = a1.toFloat(); if (m > 5 && m < 2000 && last_adv_mm > 5) { k_full = constrain(k_full * m / last_adv_mm, 5.0f, 400.0f); prefs.putFloat("kfull", k_full); } printStatus(); }   // CAL <measured mm of the last ADV>
  else if (up == "PINS") { int mv = (int)analogReadMilliVolts(PIN_ESTOP_OK); pinMode(PIN_ESTOP_OK, INPUT); OUT.printf("{\"ev\":\"pins\",\"estop_ok_mv\":%d,\"estop_ok_digital\":%d,\"ir\":%d,\"start\":%d}\n", mv, digitalRead(PIN_ESTOP_OK), digitalRead(PIN_IR), digitalRead(PIN_START)); }
  else if (up == "NET") { netReport(); }
  else if (up.startsWith("WIFI ")) {                           // WIFI <ssid> <password>  |  WIFI OFF
    if (up == "WIFI OFF") { net_ssid = ""; net_pass = ""; net_ssid2 = ""; net_pass2 = ""; }
    else if (up.startsWith("WIFI 2 ")) { String r = a1.substring(2); r.trim(); int s2 = r.indexOf(' '); net_ssid2 = s2 > 0 ? r.substring(0, s2) : r; net_pass2 = s2 > 0 ? r.substring(s2 + 1) : ""; net_pass2.trim(); }   // WIFI 2 <ssid> <password> = second network
    else { int s2 = a1.indexOf(' '); net_ssid = s2 > 0 ? a1.substring(0, s2) : a1; net_pass = s2 > 0 ? a1.substring(s2 + 1) : ""; net_pass.trim(); }
    netPrefs.putString("ssid", net_ssid); netPrefs.putString("pass", net_pass); netPrefs.putString("ssid2", net_ssid2); netPrefs.putString("pass2", net_pass2);
    WiFi.disconnect(true); WiFi.softAPdisconnect(true); netBegin(); netReport();
  }
  else { OUT.println("{\"ev\":\"error\",\"msg\":\"unknown command\"}"); }
}

void setup() {
  /* GPIO25 = E18 input (see PIN_IR); no driver-enable output with the MD10C */                                                                 // driver disabled first of all
  pinMode(PIN_PWM, OUTPUT); digitalWrite(PIN_PWM, LOW); pinMode(PIN_DIR, OUTPUT); digitalWrite(PIN_DIR, LOW);   // driver inputs LOW first, before anything else can take time
  Serial.begin(115200);
  ledcAttach(PIN_PWM, 20000, 10);
  motorStop();
  motorEnable(false);
  pinMode(PIN_IR, INPUT_PULLUP); pinMode(PIN_START, INPUT_PULLUP); pinMode(PIN_ESTOP_OK, INPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_LED_W, RELAY_ACTIVE_LOW ? HIGH : LOW); pinMode(PIN_LED_W, OUTPUT);   // relay OFF before anything else
  allLedOff();
  analogReadResolution(12);
  Wire.begin(PIN_SDA, PIN_SCL);
  have_as = as7341.begin();
  if (have_as) { as7341.setATIME(100); as7341.setASTEP(999); as7341.setGain(AS7341_GAIN_64X); }
  have_mlx = mlx.begin();
  prefs.begin("meatqa", false);
  k_full = prefs.getFloat("kfull", k_full); duty_pct = min(prefs.getFloat("duty", duty_pct), MAX_DUTY_PCT);
  netPrefs.begin("meatnet", false);
  net_ssid = netPrefs.getString("ssid", ""); net_pass = netPrefs.getString("pass", ""); net_key = netPrefs.getString("key", "");
  net_ssid2 = netPrefs.getString("ssid2", ""); net_pass2 = netPrefs.getString("pass2", "");
  if (net_key.length() != 8) { net_key = String((uint32_t)(10000000 + esp_random() % 90000000)); netPrefs.putString("key", net_key); }
  netBegin();
  esp_timer_create_args_t args = {};
  args.callback = &ctlCallback;
  args.name = "ctl";
  esp_timer_create(&args, &ctlTimer);
  esp_timer_start_periodic(ctlTimer, 1000);
  OUT.println("{\"ev\":\"boot\",\"fw\":\"meat_station 1.8\"}");
  printStatus();
  netReport();
  if (!powerOk()) setState(S_ESTOP);
}

void loop() {
  netLoop();
  // serial commands
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') { handleCommand(line); line = ""; }
    else if (c != '\r' && line.length() < 80) line += c;
  }
  { static uint32_t t_heat = 0; uint32_t nowh = millis();            // motor duty-time budget (replaces the missing encoder/current sense)
    if (nowh - t_heat >= 100) { t_heat = nowh; float f = fabsf(out_duty) / 1023.0f; heat = max(0.0f, heat + (f - HEAT_DECAY) * 0.1f);
      if (!cooling && heat > HEAT_TRIP) { cooling = true; stopMove(); link_run = false; OUT.println("{\"ev\":\"error\",\"msg\":\"motor overheat guard: stopped, cooling\"}"); }
      else if (cooling && heat < HEAT_OK) { cooling = false; OUT.println("{\"ev\":\"info\",\"msg\":\"motor cooled\"}"); } } }
  if (stalled) { stalled = false; allLedOff(); OUT.println("{\"ev\":\"error\",\"msg\":\"motor stall\"}"); beep(400); setState(S_IDLE); }
  // E-stop / power loss: the hardware already cut the 12 V, make the firmware agree
  if (!powerOk() && state != S_ESTOP) {
    stopMove(); motorEnable(false); allLedOff(); setState(S_ESTOP); beep(200);
  }
  // START button (active low): must stay pressed 60 ms and be released before it can act again (noise on a long wire cannot toggle it)
  static uint32_t btn_low_since = 0; static bool btn_armed = true;
  if (digitalRead(PIN_START) != LOW) { btn_low_since = 0; btn_armed = true; }
  else {
    if (!btn_low_since) btn_low_since = millis();
    if (btn_armed && millis() - btn_low_since >= 60) {
      btn_armed = false;
      link_run = false;                                       // a button start is a local decision, not tied to the link watchdog
      if (state == S_ESTOP) { if (powerOk()) { setState(S_IDLE); beep(60); } }
      else if (state == S_IDLE) { ir_armed = false; ir_clear_t = 0; setState(S_FEED); beep(60); }
      else { stopMove(); motorEnable(false); allLedOff(); setState(S_IDLE); beep(60); }
    }
  }
  // link watchdog: host/web started a run but stopped talking → stop everything
  if (link_run && ((state != S_IDLE && state != S_ESTOP) || moving) && millis() - last_cmd_ms > LINK_TIMEOUT_MS) {
    stopMove(); motorEnable(false); allLedOff(); link_run = false; setState(S_IDLE);
    OUT.println("{\"ev\":\"error\",\"msg\":\"link lost: stopped\"}"); beep(150);
  }
  // IR debounce
  bool ir = irActive();
  if (ir) ir_clear_t = 0; else { if (!ir_clear_t) ir_clear_t = millis(); if (millis() - ir_clear_t >= 300) ir_armed = true; }
  if (ir != ir_prev && millis() - ir_change > IR_DEBOUNCE_MS) {
    ir_prev = ir; ir_change = millis();
    if (ir && state == S_FEED && auto_mode && ir_armed) {      // leading edge of a tray
      ir_armed = false; tray_id++; cam_timed_out = false;
      stopMove();
      setState(S_TO_CAM);
      startMove(D_CAM);
    }
  }
  // sequence
  switch (state) {
    case S_TO_CAM:
      if (!moving) { setState(S_AT_CAM); OUT.printf("{\"ev\":\"at_cam\",\"id\":%lu}\n", (unsigned long)tray_id); }
      break;
    case S_AT_CAM:
      if (millis() - t_state > CAM_TIMEOUT_MS) { cam_timed_out = true; OUT.println("{\"ev\":\"error\",\"msg\":\"host timeout at camera\"}"); allLedOff(); setState(S_TO_SEN); startMove(D_SEN); }
      break;
    case S_TO_SEN:
      if (!moving) { setState(S_AT_SEN); }
      break;
    case S_AT_SEN:
      if (millis() - t_state > SEN_SETTLE_MS) { readSensors(); setState(S_CLEAR); startMove(D_CLEAR); }
      break;
    case S_CLEAR:
      if (!moving) { OUT.printf("{\"ev\":\"tray_done\",\"id\":%lu,\"cam_timeout\":%d}\n", (unsigned long)tray_id, (int)cam_timed_out); setState(S_FEED); }
      break;
    default: break;
  }
  delay(1);
}
