// Test 2 : le capteur d'empreinte (R307 / AS608).
#include <Adafruit_Fingerprint.h>

const int CAPTEUR_RX = 34;   // G34: الخيط TX ديال الحساس (الـ ESP32 كيسمع منو)
const int CAPTEUR_TX = 14;   // G14: الخيط RX ديال الحساس (الـ ESP32 كيصيفط ليه)
// v10: قبل كانو G16 و G17. دابا فالجهة اليسرى ديال الـ ESP32، باش يبقاو عندهم ثقبة خاوية فالعمود a.
HardwareSerial serieCapteur(2);               // UART2 ديال ESP32
Adafruit_Fingerprint capteur(&serieCapteur);

void setup() {
  Serial.begin(115200);
  // هاد الجوج سطور بهاد الترتيب: الأول البنات (G34 و G14)، ومن بعد المكتبة
  serieCapteur.begin(57600, SERIAL_8N1, CAPTEUR_RX, CAPTEUR_TX);    // RX = G34, TX = G14
  capteur.begin(57600);

  if (capteur.verifyPassword()) {
    Serial.println("Capteur trouve !");
    capteur.getParameters();
    capteur.getTemplateCount();
    Serial.print("Capacite : ");
    Serial.println(capteur.capacity);
    Serial.print("Empreintes enregistrees : ");
    Serial.println(capteur.templateCount);
  } else {
    Serial.println("Capteur introuvable : verifie VCC (3V3), GND, TX du capteur -> G34, RX du capteur -> G14.");
  }
}

void loop() {
  if (capteur.getImage() == FINGERPRINT_OK) {
    Serial.println("Doigt detecte");
    delay(1000);
  }
}
