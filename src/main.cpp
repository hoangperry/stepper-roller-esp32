/*
 * Stepper Roller — ESP32-S3 + DRV8825 + FastAccelStepper + Web UI
 *
 * Điều khiển qua WiFi: chỉnh RPM / số vòng / gia tốc / vi bước / chiều / lặp
 * ngay trên trình duyệt để dò tốc độ chạy êm (né cộng hưởng).
 *
 * Chân: STEP=GPIO5, DIR=GPIO6, EN=GPIO7. Truy cập: http://roller.local
 */
#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <FastAccelStepper.h>
#include "credentials.h"
#include "web_page.h"

// --- Chân ---
constexpr uint8_t STEP_PIN   = 5;
constexpr uint8_t DIR_PIN    = 6;
constexpr uint8_t ENABLE_PIN = 7;

// --- Tham số (chỉnh qua web) ---
float    g_rpm   = 60.0f;
int      g_revs  = 10;
uint32_t g_accel = 6000;
int      g_spr   = 1600;    // step/vòng (mặc định 1/8) — PHẢI khớp DIP switch
bool     g_loop  = true;    // lặp + tự đổi chiều
bool     g_cw    = true;    // chiều lượt hiện tại

// --- Trạng thái ---
bool          g_running   = false;
unsigned long g_idleSince = 0;     // mốc bắt đầu nghỉ giữa 2 lượt (non-block)
const unsigned long PAUSE_MS = 400;
String        g_msg = "san sang";

WebServer server(80);
FastAccelStepperEngine engine = FastAccelStepperEngine();
FastAccelStepper *stepper = nullptr;

uint32_t rpmToHz(float rpm, int spr) { return (uint32_t)(rpm / 60.0f * spr); }
long stepsPerMove() { return (long)g_spr * g_revs; }

void beginMove(bool cw) {
  if (!stepper) return;
  stepper->setSpeedInHz(rpmToHz(g_rpm, g_spr));
  stepper->setAcceleration(g_accel);
  long s = stepsPerMove();
  stepper->move(cw ? s : -s);
}

// --- Web handlers ---
void handleRoot() { server.send_P(200, "text/html", INDEX_HTML); }

void handleRun() {
  if (server.hasArg("rpm"))   g_rpm   = server.arg("rpm").toFloat();
  if (server.hasArg("rev"))   g_revs  = server.arg("rev").toInt();
  if (server.hasArg("accel")) g_accel = server.arg("accel").toInt();
  if (server.hasArg("spr"))   g_spr   = server.arg("spr").toInt();
  if (server.hasArg("loop"))  g_loop  = (server.arg("loop") == "1");
  g_cw = !server.hasArg("dir") || server.arg("dir") == "cw";

  g_running = true;
  g_idleSince = 0;
  beginMove(g_cw);
  g_msg = "dang chay";
  server.send(200, "application/json", "{\"ok\":true}");
}

void handleStop() {
  if (stepper) stepper->forceStop();
  g_running = false;
  g_idleSince = 0;
  g_msg = "da dung";
  server.send(200, "application/json", "{\"ok\":true}");
}

void handleStatus() {
  String j = String("{\"running\":") + (g_running ? "true" : "false") +
             ",\"hz\":" + String(rpmToHz(g_rpm, g_spr)) +
             ",\"msg\":\"" + g_msg + "\"}";
  server.send(200, "application/json", j);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\nStepper Roller (FastAccelStepper + Web) khoi dong...");

  engine.init();
  stepper = engine.stepperConnectToPin(STEP_PIN);
  if (stepper) {
    stepper->setDirectionPin(DIR_PIN);
    stepper->setEnablePin(ENABLE_PIN, /*low_active=*/true);
    stepper->setAutoEnable(true);   // nhả dòng khi nghỉ -> mát
  } else {
    Serial.println("LOI: khong gan duoc STEP pin");
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Ket noi WiFi ");
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) {
    delay(300);
    Serial.print(".");
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("\nIP: ");
    Serial.println(WiFi.localIP());
    if (MDNS.begin("roller")) Serial.println("Truy cap: http://roller.local");
  } else {
    Serial.println("\nWiFi FAIL — kiem tra SSID/pass trong credentials.h");
  }

  server.on("/", handleRoot);
  server.on("/run", handleRun);
  server.on("/stop", handleStop);
  server.on("/status", handleStatus);
  server.begin();
  Serial.println("Web server san sang.");
}

void loop() {
  server.handleClient();
  if (!stepper || !g_running) return;

  if (!stepper->isRunning()) {            // vừa xong một lượt
    if (g_idleSince == 0) {
      g_idleSince = millis();
    } else if (millis() - g_idleSince >= PAUSE_MS) {
      g_idleSince = 0;
      if (g_loop) {
        g_cw = !g_cw;                     // đổi chiều lượt kế
        beginMove(g_cw);
      } else {
        g_running = false;
        g_msg = "xong";
      }
    }
  }
}
