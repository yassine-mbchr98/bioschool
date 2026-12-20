// Etape 4 : enregistrer les empreintes dans le capteur (eleves et professeurs).
// الرقم اللي كتكتب هو نفس «رقم البصمة» اللي فالموقع (صفحة «أرقام البصمات»، ولا صفحة الأستاذ).
// البصمة كتبقى فالحساس AS608. اللي كيتسجل فقاعدة البيانات هو الرقم فقط.
#include <Adafruit_Fingerprint.h>

const int LED_VERTE = 32;
const int LED_ROUGE = 33;
const int BUZZER = 27;
const bool BUZZER_PASSIF = false;   // true إلا كان البوزر كيدير غير «تيك» (buzzer passif)

const int CAPTEUR_RX = 34;   // G34: الخيط TX ديال الحساس (الـ ESP32 كيسمع منو)
const int CAPTEUR_TX = 14;   // G14: الخيط RX ديال الحساس (الـ ESP32 كيصيفط ليه)
// v10: قبل كانو G16 و G17. دابا فالجهة اليسرى ديال الـ ESP32، باش يبقاو عندهم ثقبة خاوية فالعمود a.
HardwareSerial serieCapteur(2);
Adafruit_Fingerprint capteur(&serieCapteur);

void bips(int n) {
  for (int i = 0; i < n; i++) {
    if (BUZZER_PASSIF) tone(BUZZER, 2000); else digitalWrite(BUZZER, HIGH);
    delay(110);
    if (BUZZER_PASSIF) noTone(BUZZER); else digitalWrite(BUZZER, LOW);
    delay(110);
  }
}

void signal(bool ok) {               // أخضر وبيب واحد، ولا أحمر و 3 ديال البيب
  int led = ok ? LED_VERTE : LED_ROUGE;
  digitalWrite(led, HIGH);
  bips(ok ? 1 : 3);
  delay(700);
  digitalWrite(led, LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  serieCapteur.begin(57600, SERIAL_8N1, CAPTEUR_RX, CAPTEUR_TX);   // الأول البنات، ومن بعد المكتبة
  capteur.begin(57600);
  if (!capteur.verifyPassword()) {
    Serial.println("Capteur introuvable : verifie VCC (3V3), GND, TX du capteur -> G34, RX du capteur -> G14.");
    while (true) delay(1000);
  }
  capteur.getParameters();
  capteur.getTemplateCount();
  Serial.print("Capteur pret. Capacite : ");
  Serial.print(capteur.capacity);
  Serial.print(" | empreintes deja enregistrees : ");
  Serial.println(capteur.templateCount);
  Serial.println("Tape le numero d'empreinte (comme sur le site), puis Entree.");
}

int lireNumero() {
  while (!Serial.available()) delay(10);
  int n = Serial.parseInt();
  while (Serial.available()) Serial.read();   // كنخويو باقي السطر
  return n;
}

bool prendreImage(uint8_t buffer) {           // كيتسنى الصبع، وكيحول التصويرة لقالب
  int r;
  do {
    r = capteur.getImage();
  } while (r == FINGERPRINT_NOFINGER);
  return r == FINGERPRINT_OK && capteur.image2Tz(buffer) == FINGERPRINT_OK;
}

void attendreRetrait() {                      // كيتسنى حتى يتحيد الصبع
  delay(400);
  while (capteur.getImage() != FINGERPRINT_NOFINGER) delay(50);
}

void loop() {
  int id = lireNumero();
  if (id < 1 || id >= capteur.capacity) {
    Serial.print("Numero invalide : il faut entre 1 et ");
    Serial.println(capteur.capacity - 1);
    return;
  }
  if (capteur.loadModel(id) == FINGERPRINT_OK) {
    Serial.println("Attention : ce numero a deja une empreinte, elle sera remplacee.");
  }

  Serial.print("#");
  Serial.print(id);
  Serial.println(" : pose le doigt...");
  if (!prendreImage(1)) {
    Serial.println("Image ratee, recommence ce numero.");
    signal(false);
    return;
  }
  // واش هاد الصبع مسجل من قبل برقم آخر؟ (تلميذ واحد = رقم واحد)
  if (capteur.fingerSearch(1) == FINGERPRINT_OK && capteur.fingerID != id) {
    Serial.print("Ce doigt est deja enregistre sous le numero ");
    Serial.print(capteur.fingerID);
    Serial.println(" : rien n'est change.");
    signal(false);
    attendreRetrait();
    return;
  }
  Serial.println("Retire le doigt.");
  attendreRetrait();

  Serial.println("Pose le meme doigt encore une fois...");
  if (!prendreImage(2)) {
    Serial.println("Image ratee, recommence ce numero.");
    signal(false);
    return;
  }
  if (capteur.createModel() != FINGERPRINT_OK) {
    Serial.println("Les deux images ne correspondent pas, recommence ce numero.");
    signal(false);
    attendreRetrait();
    return;
  }
  if (capteur.storeModel(id) != FINGERPRINT_OK) {
    Serial.println("Erreur d'enregistrement dans le capteur.");
    signal(false);
    return;
  }
  Serial.print("Empreinte #");
  Serial.print(id);
  Serial.println(" enregistree ! Retire le doigt.");
  signal(true);
  attendreRetrait();

  Serial.println("Verification : pose le doigt une derniere fois...");
  if (prendreImage(1) && capteur.fingerSearch(1) == FINGERPRINT_OK && capteur.fingerID == id) {
    Serial.print("OK : le capteur reconnait #");
    Serial.println(id);
    signal(true);
  } else {
    Serial.println("Pas reconnu : recommence ce numero.");
    signal(false);
  }
  attendreRetrait();
  Serial.println("Tape le numero suivant.");
}
