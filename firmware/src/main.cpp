#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Arduino.h>
#include <U8g2_for_Adafruit_GFX.h>
#include <Wire.h>

#include "hud.h"
#include "protocol.h"
#include "mobile_ble.h"

#ifndef HUD_OLED_ADDRESS
#define HUD_OLED_ADDRESS 0x3C
#endif
#ifndef HUD_OLED_SDA
#define HUD_OLED_SDA 21
#endif
#ifndef HUD_OLED_SCL
#define HUD_OLED_SCL 22
#endif
#ifndef HUD_OLED_WIDTH
#define HUD_OLED_WIDTH 64
#endif
#ifndef HUD_OLED_HEIGHT
#define HUD_OLED_HEIGHT 32
#endif

#ifdef HEARVIS_BLE
static_assert(HUD_OLED_SDA == 4 && HUD_OLED_SCL == 3,
              "User-requested BLE trial requires SDA GPIO4 and SCL GPIO3");
static_assert(HUD_OLED_ADDRESS == 0x3C, "Current OLED address must be 0x3C");
#endif

Adafruit_SSD1306 display(HUD_OLED_WIDTH, HUD_OLED_HEIGHT, &Wire, -1);
U8G2_FOR_ADAFRUIT_GFX unicodeText;
SoundGuardHUD hud(display, unicodeText);
HUDProtocolParser protocol(hud);

#ifdef HEARVIS_BLE
bool oledReady = false;
const char* oledBootStatus = "OLED startup pending";
void logOledStatus() {
  // Never wait for a USB monitor; repeat the result for monitors opened later.
  if (Serial) Serial.println(oledBootStatus);
}
#endif

void setup() {
  Serial.begin(115200);
#ifdef HEARVIS_BLE
  // Preserve the prior OLED initialization sequence with replacement wiring.
  if (!Wire.begin(HUD_OLED_SDA, HUD_OLED_SCL, 100000)) {
    oledBootStatus = "ERROR Wire.begin(4,3,100000); BLE not started";
    logOledStatus();
    return;
  }
  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C, true, false)) {
    oledBootStatus = "ERROR display.begin; BLE not started";
    logOledStatus();
    return;
  }
  // Check the address after initialization, not as a one-shot pre-init gate.
  Wire.beginTransmission(0x3C);
  const uint8_t ack = Wire.endTransmission();
  if (ack != 0) {
    oledBootStatus = "ERROR no ACK 0x3C after OLED init; BLE not started";
    if (Serial) Serial.printf("I2C endTransmission=%u\n", ack);
    logOledStatus();
    return;
  }
  oledReady = true;
  oledBootStatus = "ACK 0x3C; OLED initialized; SDA4 SCL3; Wire init 100000 Hz";
  logOledStatus();
#else
  // Preserve the USB recovery initialization path and its original pin flags.
  Wire.begin(HUD_OLED_SDA, HUD_OLED_SCL);
  if (!display.begin(SSD1306_SWITCHCAPVCC, HUD_OLED_ADDRESS)) {
    while (true) delay(1000);
  }
#endif
  hud.begin();
#ifdef HEARVIS_BLE
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(11, 6);
  display.println("HEARVIS");
  display.setCursor(11, 18);
  display.print("OLED OK");
  display.display();
  delay(3000); // Visible OLED boot screen precedes BLE initialization.
  mobileBegin(hud, protocol);
#endif
}

void loop() {
#ifdef HEARVIS_BLE
  static uint32_t lastOledLog = 0;
  if (millis() - lastOledLog >= 5000) {
    lastOledLog = millis();
    logOledStatus();
  }
  if (!oledReady) { delay(10); return; }
  mobilePoll();
  if (!mobileOwnsDisplay()) protocol.poll(Serial, &Serial);
  else while (Serial.available()) Serial.read();
#else
  protocol.poll(Serial, &Serial);
#endif
  hud.update();
  delay(1);
}
