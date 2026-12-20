// Porte + empreintes (tout-en-un) : la porte marche toute seule, et on ajoute ou supprime des empreintes
// depuis le Serial Monitor, sans changer de programme (un seul Upload).
// الباب كيخدم وحدو. باش تزيد بصمة: كتب الرقم فـ Serial Monitor (115200 و New Line) وبرك Entrée.
// الأوامر: 5 = تسجيل البصمة رقم 5، liste = الأرقام المسجلة، -5 = مسح البصمة 5، effacer = مسح كلشي، aide = المساعدة
#include <Adafruit_Fingerprint.h>

const int LED_VERTE = 32;    // بصمة معروفة / تسجلات
const int LED_JAUNE = 25;    // كيشعل ملي كنسجلو بصمة
const int LED_ROUGE = 33;    // بصمة ما معروفاش / غلط
const int BUZZER = 27;
const int RELAIS = 26;       // الريلي ديال القفل 12V
// الريلي ديالكم كيخدم بـ GND وما كيطفاش بـ 3.3V: باش يطفى، G26 كيولي «مقطوع» (INPUT).
// إلا كان الريلي كيخدم بـ HIGH (فـ test_relais، «h» هي اللي كدير «تاك» ماشي «l»): بدلو هادي لـ true
const bool RELAIS_DECLENCHE_HAUT = false;
const bool RELAIS_SUR_3V3 = true;            // VCC ديال الريلي فـ 3V3 (الريلي بلا جمبر): باش يطفى، G26 = 3.3V
const bool BUZZER_PASSIF = false;            // true إلا كان البوزر كيدير غير «تيك»
const unsigned long OUVERTURE_MS = 5000;     // القفل كيتحل 5 ثواني فقط
const unsigned long ATTENTE_DOIGT_MS = 20000;  // فالتسجيل: 20 ثانية باش يحط الصبع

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

void refuser() {                 // الأحمر و 3 ديال البيب
  digitalWrite(LED_ROUGE, HIGH);
  bips(3);
  delay(1500);
  digitalWrite(LED_ROUGE, LOW);
}

void signal(bool ok) {           // جواب قصير فالتسجيل
  int led = ok ? LED_VERTE : LED_ROUGE;
  digitalWrite(led, HIGH);
  bips(ok ? 1 : 3);
  delay(700);
  digitalWrite(led, LOW);
}

void aide() {
  Serial.println();
  Serial.println("=== Porte BioSchool ID ===");
  Serial.println("Pose un doigt : la porte s'ouvre si l'empreinte est connue.");
  Serial.println("Commandes (tape puis Entree) :");
  Serial.println("  5        -> enregistrer une empreinte au numero 5");
  Serial.println("  liste    -> voir les numeros deja utilises");
  Serial.println("  -5       -> supprimer l'empreinte numero 5");
  Serial.println("  effacer  -> supprimer TOUTES les empreintes");
  Serial.println("  aide     -> afficher cette aide");
  Serial.println();
}

String lireLigne(unsigned long delaiMax) {     // كيتسنى سطر من Serial Monitor
  unsigned long debut = millis();
  while (!Serial.available()) {
    if (millis() - debut > delaiMax) return "";
    delay(10);
  }
  String s = Serial.readStringUntil('\n');
  s.trim();
  return s;
}

// كيتسنى الصبع (حتى 20 ثانية) وكيحول التصويرة لقالب فالخانة buffer
bool prendreImage(uint8_t buffer) {
  unsigned long debut = millis();
  int r;
  do {
    r = capteur.getImage();
    if (millis() - debut > ATTENTE_DOIGT_MS) {
      Serial.println("Temps depasse : personne n'a pose le doigt.");
      return false;
    }
  } while (r == FINGERPRINT_NOFINGER);
  return r == FINGERPRINT_OK && capteur.image2Tz(buffer) == FINGERPRINT_OK;
}

void attendreRetrait() {         // كيتسنى حتى يتحيد الصبع
  delay(400);
  while (capteur.getImage() != FINGERPRINT_NOFINGER) delay(50);
}

void enregistrer(int id) {
  digitalWrite(LED_JAUNE, HIGH);
  if (capteur.loadModel(id) == FINGERPRINT_OK) {
    Serial.println("Attention : ce numero a deja une empreinte, elle sera remplacee.");
  }
  Serial.print("#");
  Serial.print(id);
  Serial.println(" : pose le doigt...");
  bool ok = false;
  if (!prendreImage(1)) {
    Serial.println("Image ratee, recommence ce numero.");
  } else if (capteur.fingerSearch(1) == FINGERPRINT_OK && capteur.fingerID != id) {
    Serial.print("Ce doigt est deja enregistre sous le numero ");
    Serial.print(capteur.fingerID);
    Serial.println(" : rien n'est change.");
    attendreRetrait();
  } else {
    Serial.println("Retire le doigt.");
    attendreRetrait();
    Serial.println("Pose le meme doigt encore une fois...");
    if (!prendreImage(2)) {
      Serial.println("Image ratee, recommence ce numero.");
    } else if (capteur.createModel() != FINGERPRINT_OK) {
      Serial.println("Les deux images ne correspondent pas, recommence ce numero.");
      attendreRetrait();
    } else if (capteur.storeModel(id) != FINGERPRINT_OK) {
      Serial.println("Erreur d'enregistrement dans le capteur.");
    } else {
      Serial.print("Empreinte #");
      Serial.print(id);
      Serial.println(" enregistree ! Retire le doigt.");
      ok = true;
      attendreRetrait();
    }
  }
  digitalWrite(LED_JAUNE, LOW);
  signal(ok);
}

void liste() {
  capteur.getTemplateCount();
  Serial.print("Empreintes enregistrees : ");
  Serial.println(capteur.templateCount);
  Serial.print("Numeros utilises : ");
  int trouves = 0;
  for (int id = 1; id < capteur.capacity; id++) {
    if (capteur.loadModel(id) == FINGERPRINT_OK) {
      Serial.print(id);
      Serial.print(" ");
      trouves++;
    }
  }
  Serial.println(trouves ? "" : "aucun");
}

void supprimer(int id) {
  if (capteur.loadModel(id) != FINGERPRINT_OK) {
    Serial.print("Le numero ");
    Serial.print(id);
    Serial.println(" est deja vide.");
  } else if (capteur.deleteModel(id) == FINGERPRINT_OK) {
    Serial.print("Empreinte #");
    Serial.print(id);
    Serial.println(" supprimee.");
    signal(true);
  } else {
    Serial.println("Erreur : suppression impossible.");
    signal(false);
  }
}

void toutEffacer() {
  Serial.println("Supprimer TOUTES les empreintes ? Tape OUI puis Entree (15 secondes).");
  String reponse = lireLigne(15000);
  if (reponse == "OUI" || reponse == "oui") {
    if (capteur.emptyDatabase() == FINGERPRINT_OK) {
      Serial.println("Toutes les empreintes sont supprimees. Le capteur est vide.");
      signal(true);
    } else {
      Serial.println("Erreur : effacement impossible.");
      signal(false);
    }
  } else {
    Serial.println("Annule : rien n'est supprime.");
  }
}

void traiterCommande(String cmd) {
  if (cmd.length() == 0) return;
  String c = cmd;
  c.toLowerCase();
  if (c == "aide" || c == "help") {
    aide();
  } else if (c == "liste") {
    liste();
  } else if (c == "effacer") {
    toutEffacer();
  } else if (c.startsWith("-")) {
    int id = c.substring(1).toInt();
    if (id >= 1 && id < capteur.capacity) supprimer(id);
    else Serial.println("Numero invalide.");
  } else {
    int id = c.toInt();
    if (id >= 1 && id < capteur.capacity) {
      enregistrer(id);
    } else {
      Serial.print("Commande inconnue : ");
      Serial.print(cmd);
      Serial.println(" (tape aide)");
    }
  }
}

// كترجع: رقم البصمة إلا كانت معروفة، 0 إلا ما معروفاش، و -1 إلا ما كاين حتى صبع
int lireEmpreinte() {
  if (capteur.getImage() != FINGERPRINT_OK) return -1;
  if (capteur.image2Tz() != FINGERPRINT_OK) return 0;
  if (capteur.fingerSearch() != FINGERPRINT_OK) return 0;
  return capteur.fingerID;
}

void setup() {
  relais(false);                                     // القفل مسدود من الأول
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_JAUNE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  Serial.begin(115200);
  Serial.setTimeout(200);

  serieCapteur.begin(57600, SERIAL_8N1, CAPTEUR_RX, CAPTEUR_TX);   // الأول البنات، ومن بعد المكتبة
  capteur.begin(57600);
  if (!capteur.verifyPassword()) {
    Serial.println("Capteur introuvable : verifie VCC (3V3), GND, TX du capteur -> G34, RX du capteur -> G14.");
    while (true) refuser();
  }
  capteur.getParameters();
  capteur.getTemplateCount();
  Serial.print("Capteur pret. Capacite : ");
  Serial.print(capteur.capacity);
  Serial.print(" | empreintes enregistrees : ");
  Serial.println(capteur.templateCount);
  aide();
  Serial.println("Pose un doigt.");
}

void loop() {
  if (Serial.available()) {                          // أمر من Serial Monitor
    traiterCommande(lireLigne(200));
    Serial.println("Pose un doigt.");
    return;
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
