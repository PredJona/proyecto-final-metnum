#include <ArduinoJson.h>
#include <Arduino_LED_Matrix.h>
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>

#ifndef PROP_BUILD
#define PROP_BUILD manual
#endif
#define STRINGIFY_INNER(x) #x
#define STRINGIFY(x) STRINGIFY_INNER(x)

constexpr uint8_t PIR_PIN = 2, LCD_ADDRESS = 0x27;
constexpr uint32_t WARMUP_MS = 60000, SAMPLE_MS = 100, SEND_MS = 500;
constexpr uint32_t LINK_TIMEOUT_MS = 5000, LCD_MS = 500, PIXEL_MS = 18;
constexpr size_t WINDOW = 100, MAX_LINE = 256;
ArduinoLEDMatrix matrix;
hd44780_I2Cexp lcd(LCD_ADDRESS);
uint8_t samples[WINDOW] = {}, pixels[8][12] = {};
size_t head = 0, count = 0, active = 0, lineSize = 0;
int pir = 0, lit = 0, target = 0;
char line[MAX_LINE + 1];
bool discardLine = false, warmed = false, lcdFound = false, contacted = false, hasResult = false;
uint32_t boot, lastSample, lastSend, lastContact, lastLCD, lastPixel;
double day = 0, infected = 0, beta = 0;
long population = 1;

void sendReady() {
  JsonDocument msg;
  msg["v"] = 1;
  msg["type"] = "ready";
  msg["firmware"] = "utp-movilidad";
  msg["build"] = STRINGIFY(PROP_BUILD);
  msg["lcd"] = lcdFound;
  serializeJson(msg, Serial);
  Serial.println();
}

void receiveLine(uint32_t now) {
  JsonDocument msg;
  if (deserializeJson(msg, line) || !msg["v"].is<int>() || msg["v"] != 1) return;
  if (msg["type"] == "hello") {
    sendReady();
  } else if (msg["type"] == "simulation") {
    if (!msg["day"].is<double>() || !msg["infected"].is<double>() ||
        !msg["population"].is<long>() || !msg["beta"].is<double>()) return;
    double d = msg["day"], i = msg["infected"], b = msg["beta"];
    long n = msg["population"];
    if (!isfinite(d) || !isfinite(i) || !isfinite(b) || d < 0 ||
        n < 1 || i < 0 || i > n || b < 0) return;
    day = d;
    infected = i;
    population = n;
    beta = b;
    target = lround(96.0 * infected / population);
    hasResult = true;
  } else if (msg["type"] != "ping") {
    return;
  }
  contacted = true;
  lastContact = now;
}

void serviceInput(uint32_t now) {
  // El presupuesto por vuelta protege el muestreo ante una trama larga.
  for (int budget = 128; budget > 0 && Serial.available(); --budget) {
    char c = Serial.read();
    if (c == '\n') {
      if (!discardLine && lineSize) {
        line[lineSize] = 0;
        receiveLine(now);
      }
      lineSize = 0;
      discardLine = false;
    } else if (!discardLine) {
      if (lineSize == MAX_LINE || c == 0) discardLine = true;
      else line[lineSize++] = c;
    }
  }
}

void samplePIR(uint32_t now) {
  if (!warmed && now - boot >= WARMUP_MS) warmed = true;
  if (!warmed || now - lastSample < SAMPLE_MS) return;
  // No se inventan muestras para compensar una interrupción larga.
  if (now - lastSample >= 2 * SAMPLE_MS) {
    head = count = active = 0;
    memset(samples, 0, sizeof(samples));
    lastSample = now;
  } else {
    lastSample += SAMPLE_MS;
  }
  pir = digitalRead(PIR_PIN) == HIGH;
  active -= samples[head];
  samples[head] = pir;
  active += pir;
  head = (head + 1) % WINDOW;
  if (count < WINDOW) ++count;
}

void sendSensor(uint32_t now) {
  JsonDocument msg;
  msg["v"] = 1;
  msg["type"] = "sensor";
  msg["timestamp_ms"] = now;
  msg["state"] = !warmed ? "warmup" : count < WINDOW ? "filling" : "ready";
  msg["samples"] = count;
  if (count == WINDOW) {
    msg["pir"] = pir;
    msg["mobility"] = double(active) / WINDOW;
  } else {
    msg["pir"] = nullptr;
    msg["mobility"] = nullptr;
  }
  serializeJson(msg, Serial);
  Serial.println();
}

void updateMatrix(uint32_t now) {
  if (lit == target || now - lastPixel < PIXEL_MS) return;
  lastPixel = now;
  const bool growing = lit < target;
  const int index = growing ? lit : lit - 1;
  pixels[index / 12][index % 12] = growing;
  lit += growing ? 1 : -1;
  matrix.renderBitmap(pixels, 8, 12);
}

void printRow(uint8_t row, const char* value) {
  lcd.setCursor(0, row);
  char padded[17];
  snprintf(padded, sizeof(padded), "%-16.16s", value);
  lcd.print(padded);
}

void updateLCD(uint32_t now) {
  if (!lcdFound || now - lastLCD < LCD_MS) return;
  lastLCD = now;
  char top[40], bottom[40];
  bool linked = contacted && now - lastContact < LINK_TIMEOUT_MS;
  if (!warmed || count < WINDOW) {
    snprintf(top, sizeof(top), "%s", !warmed ? "Estabilizando PIR" : "Ventana de 10 s");
    snprintf(bottom, sizeof(bottom), !warmed ? "Faltan %lu s" : "Muestras %lu/100",
             !warmed ? (unsigned long)((WARMUP_MS - (now - boot) + 999) / 1000) : (unsigned long)count);
  } else if ((now / 3000) % 2 == 0 && hasResult && linked) {
    snprintf(top, sizeof(top), "MOV:%u%% B:%.2f", (unsigned)active, beta);
    snprintf(bottom, sizeof(bottom), "I:%ld/%ld", lround(infected), population);
  } else {
    if (hasResult && linked) snprintf(top, sizeof(top), "Dia: %.2f", day);
    else snprintf(top, sizeof(top), "MOV: %u%%", (unsigned)active);
    snprintf(bottom, sizeof(bottom), "PC: %s", linked ? "conectado" : "sin enlace");
  }
  printRow(0, top);
  printRow(1, bottom);
}

void setup() {
  boot = millis();
  lastSample = boot;
  pinMode(PIR_PIN, INPUT);
  Serial.begin(115200);
  matrix.begin();
  Wire.begin();
  Wire.beginTransmission(LCD_ADDRESS);
  if (Wire.endTransmission() == 0) lcdFound = lcd.begin(16, 2) == 0;
  if (lcdFound) lcd.backlight();
}

void loop() {
  uint32_t now = millis();
  samplePIR(now);
  serviceInput(now);
  if (contacted && now - lastContact >= LINK_TIMEOUT_MS) contacted = false;
  if (now - lastSend >= SEND_MS && Serial) {
    lastSend = now;
    sendSensor(now);
  }
  updateLCD(now);
  updateMatrix(now);
}

