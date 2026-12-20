// Porte simple (sans WiFi ni site) : la meme porte, pour tester le montage et les empreintes.
// بصمة معروفة: الضو الأخضر + بيب + القفل كيتحل 5 ثواني.  بصمة ما معروفاش: الضو الأحمر + 3 ديال البيب.
// البصمات كيتسجلو قبل بـ enregistrer_empreinte، وكيبقاو فالحساس حتى ملي كتبدل البرنامج.
#include <Adafruit_Fingerprint.h>

const int LED_VERTE = 32;    // بصمة معروفة
const int LED_ROUGE = 33;    // بصمة ما معروفاش
const int BUZZER = 27;
const int RELAIS = 26;       // الريلي ديال القفل 12V
const int BOUTON = 13;       // زر داخل القسم: كيحل الباب
// الريلي ديالكم كيخدم بـ GND وما كيطفاش بـ 3.3V: باش يطفى، G26 كيولي «مقطوع» (INPUT).
// إلا كان الريلي كيخدم بـ HIGH (فـ test_relais، «h» هي اللي كدير «تاك» ماشي «l»): بدلو هادي لـ true
const bool RELAIS_DECLENCHE_HAUT = false;
const bool RELAIS_SUR_3V3 = true;            // VCC ديال الريلي فـ 3V3 (الريلي بلا جمبر): باش يطفى، G26 = 3.3V
const bool BUZZER_PASSIF = false;            // true إلا كان البوزر كيدير غير «تيك»
const unsigned long OUVERTURE_MS = 5000;     // القفل كيتحل 5 ثواني فقط

const int CAPTEUR_RX = 34;   // G34: الخيط TX ديال الحساس (الـ ESP32 كيسمع منو)
const int CAPTEUR_TX = 14;   // G14: الخيط RX ديال الحساس (الـ ESP32 كيصيفط ليه)
// v10: قبل كانو G16 و G17. دابا فالجهة اليسرى ديال الـ ESP32، باش يبقاو عندهم ثقبة خاوية فالعمود a.
HardwareSerial serieCapteur(2);
Adafruit_Fingerprint capteur(&serieCapteur);

void relais(bool marche) {
  if (RELAIS_DECLENCHE_HAUT) {     // ريلي كيخدم بـ HIGH: G26 = 3.3V خدام، G26 = GND طافي
    pinMode(RELAIS, OUTPUT);
    digitalWrite(RELAIS, marche ? HIGH : LOW);
  } else if (marche) {
    pinMode(RELAIS, OUTPUT);
    digitalWrite(RELAIS, LOW);     // G26 = GND: الريلي كيخدم والقفل كيتحل
  } else {
    if (RELAIS_SUR_3V3) {            // الريلي فـ 3V3: G26 = 3.3V كيطفيه مزيان
      pinMode(RELAIS, OUTPUT);
      digitalWrite(RELAIS, HIGH);
    } else {
      pinMode(RELAIS, INPUT);        // G26 «مقطوع»: الريلي كيطفى والقفل مسدود
    }
  }
}

void bips(int n) {
  for (int i = 0; i < n; i++) {
    if (BUZZER_PASSIF) tone(BUZZER, 2000); else digitalWrite(BUZZER, HIGH);
    delay(110);
    if (BUZZER_PASSIF) noTone(BUZZER); else digitalWrite(BUZZER, LOW);
    delay(110);
  }
}

void ouvrirPorte() {             // الأخضر، بيب واحد، والقفل كيتحل 5 ثواني
  digitalWrite(LED_VERTE, HIGH);
  bips(1);
  relais(true);
  delay(OUVERTURE_MS);
  relais(false);
  digitalWrite(LED_VERTE, LOW);
}

void refuser() {                 // الأحمر و 3 ديال البيب، والباب يبقى مسدود
  digitalWrite(LED_ROUGE, HIGH);
  bips(3);
  delay(1500);
  digitalWrite(LED_ROUGE, LOW);
}

// كترجع: رقم البصمة إلا كانت معروفة، 0 إلا ما معروفاش، و -1 إلا ما كاين حتى صبع
int lireEmpreinte() {
  if (capteur.getImage() != FINGERPRINT_OK) return -1;
  if (capteur.image2Tz() != FINGERPRINT_OK) return 0;      // التصويرة ما مزيانةش: كتعتبر ما معروفاش
  if (capteur.fingerSearch() != FINGERPRINT_OK) return 0;
  return capteur.fingerID;
}

void setup() {
  relais(false);                                     // القفل مسدود من الأول
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(BOUTON, INPUT_PULLUP);
  Serial.begin(115200);

  serieCapteur.begin(57600, SERIAL_8N1, CAPTEUR_RX, CAPTEUR_TX);   // الأول البنات، ومن بعد المكتبة
  capteur.begin(57600);
  if (!capteur.verifyPassword()) {
    Serial.println("Capteur introuvable : verifie VCC (3V3), GND, TX du capteur -> G34, RX du capteur -> G14.");
    while (true) refuser();
  }
  capteur.getTemplateCount();
  Serial.print("Capteur pret. Empreintes enregistrees : ");
  Serial.println(capteur.templateCount);
  if (capteur.templateCount == 0) {
    Serial.println("Aucune empreinte : enregistre-les d'abord avec enregistrer_empreinte.");
  }
  Serial.println("Pose un doigt.");
}

void loop() {
  if (digitalRead(BOUTON) == LOW) {                  // الزر ديال الداخل
    Serial.println("Bouton : ouverture");
    ouvrirPorte();
    while (digitalRead(BOUTON) == LOW) delay(20);
  }

  int id = lireEmpreinte();
  if (id > 0) {
    Serial.print("Empreinte #");
    Serial.print(id);
    Serial.print(" reconnue (confiance ");
    Serial.print(capteur.confidence);
    Serial.println(") : la porte s'ouvre");
    ouvrirPorte();
  } else if (id == 0) {
    Serial.println("Empreinte inconnue : la porte reste fermee");
    refuser();
  }
  if (id >= 0) {
    while (capteur.getImage() != FINGERPRINT_NOFINGER) delay(50);   // يستنى حتى يتحيد الصبع
  }
  delay(50);
}
