/*
 * Cold Chain Monitoring — Firmware capteur ESP8266 / ESP32 + DHT11
 * Envoi HTTPS/HTTP vers POST /api/releves/ protégé par X-API-Key,
 * lecture dynamique de la période renvoyée par le serveur et nouvel essai sur échec.
 */

#if defined(ESP8266)
  #include <ESP8266WiFi.h>
  #include <ESP8266HTTPClient.h>
  #include <WiFiClientSecureBearSSL.h>
#elif defined(ESP32)
  #include <WiFi.h>
  #include <HTTPClient.h>
  #include <WiFiClientSecure.h>
#else
  #error "Carte non supportée : sélectionnez ESP8266 ou ESP32."
#endif

#include <DHT.h>

// ===================== CONFIGURATION À ADAPTER =====================
const char* WIFI_SSID = "VOTRE_SSID_WIFI";
const char* WIFI_PASSWORD = "VOTRE_MOT_DE_PASSE_WIFI";

// Exemple PythonAnywhere : "https://votrecompte.pythonanywhere.com/api/releves/"
// Exemple local LAN      : "http://192.168.1.50:8000/api/releves/"
const char* SERVER_URL = "https://votrecompte.pythonanywhere.com/api/releves/";
const char* SENSOR_API_KEY = "VOTRE_CLE_API_CAPTEUR";
const char* DEVICE_UID = "esp8266-001";

#define DHTPIN 2          // GPIO2 (D4 sur NodeMCU ESP8266)
#define DHTTYPE DHT11
#define MAX_HTTP_RETRIES 3
#define RETRY_DELAY_MS 3000
// =================================================================

DHT dht(DHTPIN, DHTTYPE);
unsigned long measurementPeriodMs = 1200UL * 1000UL; // 20 minutes par défaut

void ensureWifiConnected() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startAttempt) < 20000UL) {
    delay(500);
  }
}

void updatePeriodFromResponse(const String& body) {
  int keyIndex = body.indexOf("\"periode\"");
  if (keyIndex < 0) {
    return;
  }
  int colonIndex = body.indexOf(':', keyIndex);
  if (colonIndex < 0) {
    return;
  }
  long parsedSeconds = body.substring(colonIndex + 1).toInt();
  if (parsedSeconds >= 10 && parsedSeconds <= 86400) {
    measurementPeriodMs = (unsigned long)parsedSeconds * 1000UL;
  }
}

bool sendMeasurementWithRetry(float temperature, float humidity) {
  String payload = String("{\"temperature\":") + String(temperature, 2) +
                   ",\"humidity\":" + String(humidity, 2) +
                   ",\"device_uid\":\"" + String(DEVICE_UID) + "\"}";

  for (int attempt = 1; attempt <= MAX_HTTP_RETRIES; attempt++) {
    ensureWifiConnected();
    if (WiFi.status() != WL_CONNECTED) {
      delay(RETRY_DELAY_MS);
      continue;
    }

    HTTPClient http;
    int statusCode = -1;
    String responseBody = "";

    if (String(SERVER_URL).startsWith("https://")) {
      #if defined(ESP8266)
        BearSSL::WiFiClientSecure client;
        client.setInsecure(); // À remplacer par empreinte / CA en production critique
        http.begin(client, SERVER_URL);
      #else
        WiFiClientSecure client;
        client.setInsecure();
        http.begin(client, SERVER_URL);
      #endif
    } else {
      WiFiClient client;
      http.begin(client, SERVER_URL);
    }

    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-API-Key", SENSOR_API_KEY);
    statusCode = http.POST(payload);
    if (statusCode > 0) {
      responseBody = http.getString();
    }
    http.end();

    if (statusCode >= 200 && statusCode < 300) {
      updatePeriodFromResponse(responseBody);
      return true;
    }

    if (attempt < MAX_HTTP_RETRIES) {
      delay(RETRY_DELAY_MS);
    }
  }
  return false;
}

void setup() {
  Serial.begin(115200);
  dht.begin();
  ensureWifiConnected();
}

void loop() {
  float humidity = dht.readHumidity();
  float temperature = dht.readTemperature();

  if (!isnan(temperature) && !isnan(humidity)) {
    bool ok = sendMeasurementWithRetry(temperature, humidity);
    Serial.println(ok ? "Releve envoye." : "Echec envoi apres retries.");
  } else {
    Serial.println("Erreur lecture DHT11.");
  }

  delay(measurementPeriodMs);
}
