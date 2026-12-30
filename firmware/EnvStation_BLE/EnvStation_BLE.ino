/*
  Environmental Monitoring Station - FireBeetle ESP32
  DHT11 + turbidity + TDS -> OLED + Bluetooth (BLE) dashboard + flash logging

  Pins and calibration can be changed from the dashboard (Configuration page).
  They are saved on the ESP32 and stay after power off.

  Libraries (Library Manager):  U8g2 (oliver), DHT sensor library (Adafruit)
  BLE and LittleFS come with the ESP32 board package.

  Tools > Board            : ESP32 Dev Module
  Tools > Partition Scheme : Huge APP (3MB No OTA/1MB SPIFFS)
*/
#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <DHT.h>
#include <LittleFS.h>
#include <Preferences.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include <sys/time.h>
#include <time.h>

// ---------- Settings (these are only the starting values) ----------
// Change them from the dashboard. A saved change wins over the values here.
struct Config {
  uint8_t sda     = 21;     // OLED SDA
  uint8_t scl     = 22;     // OLED SCL
  uint8_t turb    = 39;     // turbidity signal, A1, through the 10k/20k divider
  uint8_t tds     = 34;     // TDS signal, A2
  uint8_t dht     = 27;     // DHT11 data, D4
  float   divider = 1.5;    // 10k + 20k divider
  float   clearV  = 4.20;   // turbidity voltage in clean water
  float   waterC  = 25.0;   // water temperature in C, for TDS
  uint8_t est     = 1;      // 1 = estimate turbidity from TDS, 0 = use the turbidity sensor
  float   factor  = 0.05;   // estimate: NTU for each ppm of TDS (a placeholder, not a measured value)
};
Config cfg;
const size_t OLD_CONFIG_SIZE = 20;   // settings saved before the estimate option was added

// GPIOs that are safe to use on an ESP32-WROOM board (no flash, serial or boot pins)
const uint8_t DIGITAL_PINS[] = {4, 5, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33};
const uint8_t ANALOG_PINS[]  = {32, 33, 34, 35, 36, 39};

// ---------- Timing and logging ----------
const uint32_t SAMPLE_MS   = 2000;  // live reading every 2 s
const uint32_t LOG_EVERY_S = 600;   // save one average every 10 min
const uint32_t SEG_RECORDS = 4320;  // 30 days per file, 2 files = 30 to 60 days kept
const int      PENDING_MAX = 1008;  // 7 days held in RAM while the clock is not set

// ---------- Bluetooth (must match the dashboard) ----------
#define DEVICE_NAME  "EnvStation"
#define SERVICE_UUID "7e570001-5b1f-4c8e-9a55-3f1c2d9b7a10"
#define LIVE_UUID    "7e570002-5b1f-4c8e-9a55-3f1c2d9b7a10"
#define HIST_UUID    "7e570003-5b1f-4c8e-9a55-3f1c2d9b7a10"
#define CMD_UUID     "7e570004-5b1f-4c8e-9a55-3f1c2d9b7a10"
#define CFG_UUID     "7e570005-5b1f-4c8e-9a55-3f1c2d9b7a10"

const int16_t  NO_TEMP  = -32768;   // "no reading" markers
const uint16_t NO_VALUE = 0xFFFF;
const uint16_t EST_FLAG = 0x8000;    // marks a turbidity value as estimated, not measured

struct __attribute__((packed)) Record {   // 12 bytes, saved to flash
  uint32_t t;      // Unix time (or uptime while the clock is not set)
  int16_t  temp;   // C x 10
  uint16_t hum;    // % x 10
  uint16_t ntu;
  uint16_t tds;    // ppm
};

struct __attribute__((packed)) LivePacket {   // 18 bytes, fits any BLE link
  Record   r;
  uint16_t turbMv;
  uint16_t tdsMv;
  uint16_t logged;
};

struct Average {
  float    sum = 0;
  uint32_t n   = 0;
  void  add(float v) { if (!isnan(v)) { sum += v; n++; } }
  float get() { return n ? sum / n : NAN; }
  void  reset() { sum = 0; n = 0; }
};

// If your OLED only worked with SSD1306, change SH1106 to SSD1306 here
typedef U8G2_SH1106_128X64_NONAME_F_HW_I2C OledType;
OledType* oled = nullptr;   // created in setup(), after the saved pins are loaded
DHT*      dht  = nullptr;
Preferences prefs;

BLEServer*         server   = nullptr;
BLECharacteristic* liveChar = nullptr;
BLECharacteristic* histChar = nullptr;
BLECharacteristic* cfgChar  = nullptr;

volatile bool     connected    = false;
volatile bool     timeWaiting  = false;
volatile bool     histWaiting  = false;
volatile bool     cfgWaiting   = false;
char              cfgText[96];
volatile uint32_t newTime      = 0;
volatile uint32_t histSince    = 0;
bool wasConnected = false;

const char* SEG[2] = {"/log_a.bin", "/log_b.bin"};
int  activeSeg = 0;
bool fsOk      = false;
bool clockSet  = false;

Record  pending[PENDING_MAX];
int     pendingCount = 0;
Average avgT, avgH, avgN, avgD;
uint32_t lastSample = 0;
uint32_t lastLog    = 0;

uint32_t uptimeSec() { return (uint32_t)(esp_timer_get_time() / 1000000ULL); }

// ==================== Settings ====================
bool inList(int pin, const uint8_t* list, size_t n) {
  for (size_t i = 0; i < n; i++) if (list[i] == pin) return true;
  return false;
}

// Returns nullptr if the settings are fine, otherwise a short error code
const char* checkConfig(const Config& c) {
  if (!inList(c.sda, DIGITAL_PINS, sizeof(DIGITAL_PINS)) ||
      !inList(c.scl, DIGITAL_PINS, sizeof(DIGITAL_PINS)) ||
      !inList(c.dht, DIGITAL_PINS, sizeof(DIGITAL_PINS)) ||
      !inList(c.turb, ANALOG_PINS, sizeof(ANALOG_PINS)) ||
      !inList(c.tds, ANALOG_PINS, sizeof(ANALOG_PINS))) return "Epin";
  uint8_t p[5] = {c.sda, c.scl, c.turb, c.tds, c.dht};
  for (int i = 0; i < 5; i++)
    for (int j = i + 1; j < 5; j++)
      if (p[i] == p[j]) return "Esame";
  if (!(c.divider >= 1 && c.divider <= 10) || !(c.clearV >= 1 && c.clearV <= 5) ||
      !(c.waterC >= 0 && c.waterC <= 60) || c.est > 1 ||
      !(c.factor >= 0.001 && c.factor <= 10)) return "Evalue";
  return nullptr;
}

void loadConfig() {
  Config saved;
  prefs.begin("envstation", false);
  size_t len = prefs.getBytesLength("cfg");
  if ((len == sizeof(Config) || len == OLD_CONFIG_SIZE) &&
      prefs.getBytes("cfg", &saved, len) == len &&
      checkConfig(saved) == nullptr) cfg = saved;
}

// Lets the dashboard read the settings:  sda,scl,turb,tds,dht,divider,clearV,waterC,est,factor
void publishConfig() {
  char b[96];
  int n = snprintf(b, sizeof(b), "%d,%d,%d,%d,%d,%.4f,%.3f,%.1f,%d,%.4f", cfg.sda, cfg.scl,
                   cfg.turb, cfg.tds, cfg.dht, cfg.divider, cfg.clearV, cfg.waterC,
                   cfg.est, cfg.factor);
  cfgChar->setValue((uint8_t*)b, n);
}

void replyConfig(const char* msg) {
  cfgChar->setValue((uint8_t*)msg, strlen(msg));
  cfgChar->notify();
  publishConfig();
}

// ==================== Sensors ====================
float readVoltage(int pin) {   // median of 31 readings, in volts
  const int N = 31;
  int v[N];
  for (int i = 0; i < N; i++) {
    // With no signal the ESP32 still reports about 142 mV, so treat raw 0-20 as 0 V
    v[i] = analogRead(pin) <= 20 ? 0 : analogReadMilliVolts(pin);
    delay(5);
  }
  for (int i = 1; i < N; i++) {
    int key = v[i];
    int j = i - 1;
    while (j >= 0 && v[j] > key) { v[j + 1] = v[j]; j--; }
    v[j + 1] = key;
  }
  return v[N / 2] / 1000.0;
}

float getNTU(float volts) {
  if (volts < 0.2) return NAN;   // no signal: sensor unplugged or no 5V
  float v = volts * (4.20 / cfg.clearV);
  if (v >= 4.20) return 0;
  if (v < 2.5) return 3000;
  float ntu = -1120.4 * v * v + 5742.3 * v - 4352.9;
  return constrain(ntu, 0.0f, 3000.0f);
}

float getTDS(float volts) {
  float v = volts / (1.0 + 0.02 * (cfg.waterC - 25.0));
  return (133.42 * v * v * v - 255.86 * v * v + 857.39 * v) * 0.5;
}

// Rough guess only. TDS counts dissolved salts and turbidity is caused by floating
// particles, so clear salty water reads too high and muddy fresh water too low.
float estimateNTU(float tds) {
  if (isnan(tds) || tds <= 0) return NAN;
  return constrain(tds * cfg.factor, 0.0f, 3000.0f);
}

Record makeRecord(uint32_t t, float temp, float hum, float ntu, float tds) {
  Record r;
  r.t    = t;
  r.temp = isnan(temp) ? NO_TEMP  : (int16_t)lroundf(temp * 10);
  r.hum  = isnan(hum)  ? NO_VALUE : (uint16_t)lroundf(hum * 10);
  r.ntu  = isnan(ntu)  ? NO_VALUE : ((uint16_t)lroundf(ntu) | (cfg.est ? EST_FLAG : 0));
  r.tds  = isnan(tds)  ? NO_VALUE : (uint16_t)lroundf(tds);
  return r;
}

// ==================== Flash log ====================
uint32_t segCount(int s) {
  if (!fsOk || !LittleFS.exists(SEG[s])) return 0;
  File f = LittleFS.open(SEG[s], FILE_READ);
  uint32_t n = f ? f.size() / sizeof(Record) : 0;
  if (f) f.close();
  return n;
}

uint32_t segFirstTime(int s) {
  if (segCount(s) == 0) return 0;
  Record r;
  File f = LittleFS.open(SEG[s], FILE_READ);
  bool ok = f.read((uint8_t*)&r, sizeof(r)) == sizeof(r);
  f.close();
  return ok ? r.t : 0;
}

void saveRecord(const Record& r) {
  if (!fsOk) return;
  if (segCount(activeSeg) >= SEG_RECORDS) {   // file full: reuse the older one
    activeSeg = 1 - activeSeg;
    if (LittleFS.exists(SEG[activeSeg])) LittleFS.remove(SEG[activeSeg]);
  }
  File f = LittleFS.open(SEG[activeSeg], FILE_APPEND);
  if (!f) { Serial.println("Log write failed"); return; }
  f.write((const uint8_t*)&r, sizeof(r));
  f.close();
}

void logAverages() {
  Record r = makeRecord(clockSet ? (uint32_t)time(nullptr) : uptimeSec(),
                        avgT.get(), avgH.get(), avgN.get(), avgD.get());
  avgT.reset(); avgH.reset(); avgN.reset(); avgD.reset();
  if (clockSet) {
    saveRecord(r);
  } else {                                    // keep in RAM until time is known
    if (pendingCount == PENDING_MAX) {
      memmove(pending, pending + 1, sizeof(Record) * (PENDING_MAX - 1));
      pendingCount--;
    }
    pending[pendingCount++] = r;
  }
}

void setClock(uint32_t epoch) {
  struct timeval tv;
  tv.tv_sec  = epoch;
  tv.tv_usec = 0;
  settimeofday(&tv, nullptr);
  if (!clockSet) {
    clockSet = true;
    uint32_t bootTime = epoch - uptimeSec();
    for (int i = 0; i < pendingCount; i++) {
      pending[i].t += bootTime;
      saveRecord(pending[i]);
    }
    pendingCount = 0;
  }
  Serial.println("Clock set from dashboard");
}

// ==================== Bluetooth ====================
class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* s)    { connected = true; }
  void onDisconnect(BLEServer* s) { connected = false; }
};

// Commands from the dashboard:  T<unix time>  sets the clock
//                               H<unix time>  asks for the log after that time
//                               C<settings>   changes the pins and calibration
class CommandCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) {
    auto v = c->getValue();
    if (v.length() < 2) return;
    if (v[0] == 'C') {
      if (cfgWaiting) return;
      strncpy(cfgText, v.c_str() + 1, sizeof(cfgText) - 1);
      cfgText[sizeof(cfgText) - 1] = 0;
      cfgWaiting = true;
      return;
    }
    uint32_t number = strtoul(v.c_str() + 1, nullptr, 10);
    if (v[0] == 'T' && number > 1700000000UL) { newTime = number; timeWaiting = true; }
    if (v[0] == 'H') { histSince = number; histWaiting = true; }
  }
};

// Packet: [type][records][packet no. (2 bytes)][records...]   type 1 = data, 2 = end
void sendHistory(uint32_t since) {
  uint16_t mtu = server->getPeerMTU(server->getConnId());
  if (mtu < 23) mtu = 23;
  int perPacket = constrain((mtu - 3 - 4) / (int)sizeof(Record), 1, 19);

  uint8_t  buf[4 + 19 * sizeof(Record)];
  int      n = 0;
  uint16_t packetNo = 0;
  uint32_t total = 0;

  auto flush = [&]() {
    if (n == 0) return;
    buf[0] = 1;
    buf[1] = n;
    memcpy(buf + 2, &packetNo, 2);
    histChar->setValue(buf, 4 + n * sizeof(Record));
    histChar->notify();
    packetNo++;
    n = 0;
    delay(15);
  };

  for (int k = 0; k < 2 && connected; k++) {
    int s = (k == 0) ? 1 - activeSeg : activeSeg;   // older file first
    if (segCount(s) == 0) continue;
    File f = LittleFS.open(SEG[s], FILE_READ);
    Record r;
    while (connected && f.read((uint8_t*)&r, sizeof(r)) == sizeof(r)) {
      if (r.t <= since) continue;
      memcpy(buf + 4 + n * sizeof(Record), &r, sizeof(r));
      n++;
      total++;
      if (n == perPacket) flush();
    }
    f.close();
  }
  if (!connected) return;
  flush();

  uint8_t endPacket[8] = {2, 0, 0, 0};
  memcpy(endPacket + 4, &total, 4);
  histChar->setValue(endPacket, 8);
  histChar->notify();
  Serial.printf("History sent: %u records\n", (unsigned)total);
}

void applyConfig() {
  int p[5], est = 0;
  Config c;
  const char* error = "Evalue";
  if (sscanf(cfgText, "%d,%d,%d,%d,%d,%f,%f,%f,%d,%f", &p[0], &p[1], &p[2], &p[3], &p[4],
             &c.divider, &c.clearV, &c.waterC, &est, &c.factor) == 10) {
    bool inRange = est == 0 || est == 1;
    c.est = est;
    for (int i = 0; i < 5; i++) if (p[i] < 0 || p[i] > 39) inRange = false;
    c.sda = p[0]; c.scl = p[1]; c.turb = p[2]; c.tds = p[3]; c.dht = p[4];
    error = inRange ? checkConfig(c) : "Evalue";
  }
  if (!error && prefs.putBytes("cfg", &c, sizeof(c)) != sizeof(c)) error = "Esave";
  if (error) {
    Serial.printf("Settings refused: %s\n", error);
    replyConfig(error);
    return;
  }
  bool pinsChanged = c.sda != cfg.sda || c.scl != cfg.scl || c.turb != cfg.turb ||
                     c.tds != cfg.tds || c.dht != cfg.dht;
  if (!pinsChanged) {          // calibration only: use it straight away
    if (c.est != cfg.est) avgN.reset();   // never mix measured and estimated values
    cfg = c;
    replyConfig("L");
    Serial.println("Calibration updated");
    return;
  }
  replyConfig("R");            // new pins: restart so everything starts cleanly
  Serial.println("Pins updated, restarting");
  if (avgT.n || avgN.n || avgD.n) logAverages();
  delay(800);
  ESP.restart();
}

void setupBLE() {
  BLEDevice::init(DEVICE_NAME);
  BLEDevice::setMTU(247);
  server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());

  BLEService* service = server->createService(SERVICE_UUID);
  liveChar = service->createCharacteristic(LIVE_UUID,
      BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  liveChar->addDescriptor(new BLE2902());
  histChar = service->createCharacteristic(HIST_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  histChar->addDescriptor(new BLE2902());
  BLECharacteristic* cmd = service->createCharacteristic(CMD_UUID, BLECharacteristic::PROPERTY_WRITE);
  cmd->setCallbacks(new CommandCallbacks());
  cfgChar = service->createCharacteristic(CFG_UUID,
      BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  cfgChar->addDescriptor(new BLE2902());
  publishConfig();
  service->start();

  BLEAdvertising* adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

// ==================== OLED ====================
void drawRow(int y, const char* label, const char* value) {
  oled->drawStr(2, y, label);
  oled->drawStr(126 - oled->getStrWidth(value), y, value);
}

void drawValue(int y, const char* label, float v, int decimals, const char* unit) {
  char buf[20];
  if (isnan(v)) snprintf(buf, sizeof(buf), "--");
  else snprintf(buf, sizeof(buf), "%.*f %s", decimals, v, unit);
  drawRow(y, label, buf);
}

void showData(float temp, float hum, float ntu, float tds) {
  oled->clearBuffer();
  oled->setFont(u8g2_font_6x10_tr);
  oled->drawBox(0, 0, 128, 12);
  oled->setDrawColor(0);
  oled->drawStr(3, 9, "SENSORS");
  const char* status = connected ? "BT LINKED" : "BT READY";
  oled->drawStr(125 - oled->getStrWidth(status), 9, status);
  oled->setDrawColor(1);
  drawValue(24, "Temp", temp, 1, "C");
  drawValue(36, "Humidity", hum, 0, "%");
  drawValue(48, cfg.est ? "Turb. est" : "Turbidity", ntu, 0, "NTU");
  drawValue(60, "TDS", tds, 0, "ppm");
  oled->sendBuffer();
}

// ==================== Main ====================
void setup() {
  Serial.begin(115200);
  delay(500);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  loadConfig();
  Serial.printf("Pins: SDA %d, SCL %d, turbidity %d, TDS %d, DHT11 %d\n",
                cfg.sda, cfg.scl, cfg.turb, cfg.tds, cfg.dht);
  dht = new DHT(cfg.dht, DHT11);
  dht->begin();

  oled = new OledType(U8G2_R0, U8X8_PIN_NONE, cfg.scl, cfg.sda);
  // If your OLED was found at 0x3D, uncomment the next line
  // oled->setI2CAddress(0x3D << 1);
  oled->begin();
  oled->setFont(u8g2_font_6x10_tr);
  oled->clearBuffer();
  oled->drawStr(34, 35, "Starting...");
  oled->sendBuffer();

  fsOk = LittleFS.begin(true);   // formats the storage on first run
  if (!fsOk) Serial.println("Storage failed, running without a log");
  activeSeg = segFirstTime(1) > segFirstTime(0) ? 1 : 0;

  setupBLE();
  lastLog = uptimeSec();
  Serial.printf("Ready. Bluetooth name: %s, saved records: %u\n", DEVICE_NAME,
                (unsigned)(segCount(0) + segCount(1)));
}

void loop() {
  if (wasConnected && !connected) {   // let the next device connect
    delay(300);
    BLEDevice::startAdvertising();
  }
  wasConnected = connected;

  if (timeWaiting) { timeWaiting = false; setClock(newTime); }
  if (histWaiting) { histWaiting = false; sendHistory(histSince); }
  if (cfgWaiting)  { applyConfig(); cfgWaiting = false; }

  if (millis() - lastSample >= SAMPLE_MS) {
    lastSample = millis();
    float hum   = dht->readHumidity();
    float temp  = dht->readTemperature();
    float turbV = readVoltage(cfg.turb) * cfg.divider;
    float tdsV  = readVoltage(cfg.tds);
    float tds   = getTDS(tdsV);
    float ntu   = cfg.est ? estimateNTU(tds) : getNTU(turbV);
    avgT.add(temp); avgH.add(hum); avgN.add(ntu); avgD.add(tds);

    showData(temp, hum, ntu, tds);
    Serial.printf("Temp: %.1f C | Hum: %.0f %% | Turbidity: %.2f V, %.0f NTU%s | TDS: %.2f V, %.0f ppm\n",
                  temp, hum, turbV, ntu, cfg.est ? " (estimated from TDS)" : "", tdsV, tds);
    if (turbV < 0.2 && !cfg.est) Serial.printf("  No turbidity signal on GPIO %d: check 5V, GND, divider and A/D switch\n", cfg.turb);
    if (tdsV == 0)   Serial.printf("  No TDS signal on GPIO %d: probe is dry, or check 3V3, GND and signal\n", cfg.tds);

    if (connected) {
      LivePacket p;
      p.r      = makeRecord(clockSet ? (uint32_t)time(nullptr) : 0, temp, hum, ntu, tds);
      p.turbMv = (uint16_t)(turbV * 1000);
      p.tdsMv  = (uint16_t)(tdsV * 1000);
      p.logged = (uint16_t)(segCount(0) + segCount(1));
      liveChar->setValue((uint8_t*)&p, sizeof(p));
      liveChar->notify();
    }
  }

  if (uptimeSec() - lastLog >= LOG_EVERY_S) {
    lastLog += LOG_EVERY_S;
    logAverages();
  }
  delay(10);
}
