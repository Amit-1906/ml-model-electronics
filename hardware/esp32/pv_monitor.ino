/*
 * Photovoltaic Monitoring - ESP32 Firmware (Arduino / C++)
 * Solar PV Fault Detection Platform
 *
 * Components: educational PV panel, ESP32, INA219 (V/I), DS18B20 (temp),
 *             analog irradiance sensor.
 *
 * SAFETY: Use ONLY low-voltage educational PV panels. Never create physical
 * short/open circuits on an energised string to "simulate" a fault. The
 * platform detects faults from normal electrical behaviour.
 *
 * MQTT topics (must match backend):
 *   pv/{site_id}/{device_id}/telemetry
 *   pv/{site_id}/{device_id}/status
 *   pv/{site_id}/{device_id}/alerts   (server -> device, informational only)
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Wire.h>
#include <Adafruit_INA219.h>

const char* WIFI_SSID     = "YOUR_SSID";
const char* WIFI_PASSWORD = "YOUR_PASSWORD";
const char* MQTT_HOST     = "broker.hivemq.com";
const uint16_t MQTT_PORT  = 1883;
const char* MQTT_USER     = "";
const char* MQTT_PASS     = "";
const char* SITE_ID    = "site-001";
const char* DEVICE_ID  = "esp32-001";
const char* FW_VERSION = "0.1.0";

#define ONE_WIRE_BUS    4
#define IRRADIANCE_PIN  34

OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature tempSensor(&oneWire);
Adafruit_INA219 ina219;

struct Calibration { float v_scale = 1.0; float i_scale = 1.0; float irrad_slope = 1.2; float irrad_offset = -50.0; };
Calibration cal;
WiFiClient espClient;
PubSubClient client(espClient);
unsigned long lastTelemetry = 0;
const unsigned long TELEMETRY_INTERVAL_MS = 5000;

void setup_wifi() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println(); Serial.print("WiFi IP: "); Serial.println(WiFi.localIP());
}

void mqtt_callback(char* topic, byte* payload, unsigned int length) {
  Serial.print("Alert received: ");
  for (unsigned int i = 0; i < length; i++) Serial.write(payload[i]);
  Serial.println();
}

String topic(const char* suffix) {
  return "pv/" + String(SITE_ID) + "/" + String(DEVICE_ID) + "/" + suffix;
}

void reconnect_mqtt() {
  while (!client.connected()) {
    Serial.print("MQTT connecting... ");
    String clientId = String("esp32-") + String((uint32_t)ESP.getEfuseMac(), HEX);
    boolean ok = (strlen(MQTT_USER) > 0) ? client.connect(clientId.c_str(), MQTT_USER, MQTT_PASS) : client.connect(clientId.c_str());
    if (ok) {
      Serial.println("connected");
      String alertTopic = "pv/" + String(SITE_ID) + "/" + String(DEVICE_ID) + "/alerts";
      client.subscribe(alertTopic.c_str());
      publish_status("online");
    } else {
      Serial.print("failed, rc="); Serial.print(client.state()); Serial.println(" retry in 5s");
      delay(5000);
    }
  }
}

float read_voltage_V() { return ina219.getBusVoltage_V() * cal.v_scale; }
float read_current_A() { return (ina219.getCurrent_mA() / 1000.0) * cal.i_scale; }
float read_temperature_C() { tempSensor.requestTemperatures(); return tempSensor.getTempCByIndex(0); }
float read_irradiance_Wm2() { return analogRead(IRRADIANCE_PIN) * cal.irrad_slope + cal.irrad_offset; }

void publish_telemetry() {
  float v = read_voltage_V(); float i = read_current_A();
  float p = v * i; float t = read_temperature_C(); float g = read_irradiance_Wm2();
  StaticJsonDocument<256> doc;
  doc["timestamp"] = millis(); doc["device_id"] = DEVICE_ID; doc["site_id"] = SITE_ID;
  doc["voltage"] = v; doc["current"] = i; doc["power"] = p; doc["temperature"] = t;
  doc["irradiance"] = g; doc["source"] = "live";
  char buf[256]; serializeJson(doc, buf);
  client.publish(topic("telemetry").c_str(), buf, true);
  Serial.printf("T: V=%.2f I=%.3f P=%.2f T=%.1f G=%.0f\n", v, i, p, t, g);
}

void publish_status(const char* state) {
  StaticJsonDocument<128> doc;
  doc["device_id"] = DEVICE_ID; doc["state"] = state; doc["firmware"] = FW_VERSION; doc["wifi_rssi"] = WiFi.RSSI();
  char buf[128]; serializeJson(doc, buf);
  client.publish(topic("status").c_str(), buf, true);
}

void setup() {
  Serial.begin(115200); Wire.begin(21, 22); tempSensor.begin();
  if (!ina219.begin()) Serial.println("INA219 not found - check wiring");
  setup_wifi();
  client.setServer(MQTT_HOST, MQTT_PORT); client.setCallback(mqtt_callback); client.setBufferSize(512);
}

void loop() {
  if (!client.connected()) reconnect_mqtt();
  client.loop();
  unsigned long now = millis();
  if (now - lastTelemetry >= TELEMETRY_INTERVAL_MS) { lastTelemetry = now; publish_telemetry(); }
}
