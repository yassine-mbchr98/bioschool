// Test 3 : le relais et la serrure 12V. Serial Monitor : 115200 baud et « New Line ».
// كتبي حرف فـ Serial Monitor وبركي Entrée، وسمعي واش الريلي كيدير «تاك» (والضو الصغير ديالو كيشعل):
//   l  -> G26 = GND 3 ثواني    (الريلي اللي كيخدم بـ GND: هو اللي عندكم فالغالب)
//   h  -> G26 = 3.3V 3 ثواني   (الريلي اللي كيخدم بـ HIGH)
//   o  -> القفل كيتحل 5 ثواني (بحال pointage، بالإعداد RELAIS_DECLENCHE_HAUT)
//   m  -> القفل كيتحل 8 ثواني: الوقت باش تقيسي 12V على القفل بالمولتيميتر
// اللي دار «تاك» (l ولا h) هو النوع ديال الريلي ديالكم. إلا كان h: RELAIS_DECLENCHE_HAUT = true هنا وفـ pointage.ino.

const int RELAIS = 26;
const int LED_VERTE = 32;
const int LED_ROUGE = 33;
const int BUZZER = 27;
const bool RELAIS_DECLENCHE_HAUT = false;   // نفس الإعداد ديال pointage.ino
const bool RELAIS_SUR_3V3 = true;            // VCC ديال الريلي فـ 3V3 (الريلي بلا جمبر): باش يطفى، G26 = 3.3V

void relaisBas(bool marche) {      // كيخدم بـ GND: باش يطفى، G26 كيولي «مقطوع» (INPUT)
  if (marche) {
    pinMode(RELAIS, OUTPUT);
    digitalWrite(RELAIS, LOW);
  } else {
    if (RELAIS_SUR_3V3) {            // الريلي فـ 3V3: G26 = 3.3V كيطفيه مزيان
      pinMode(RELAIS, OUTPUT);
      digitalWrite(RELAIS, HIGH);
    } else {
      pinMode(RELAIS, INPUT);
    }
  }
}

void relaisHaut(bool marche) {     // كيخدم بـ HIGH: 3.3V خدام، GND طافي
  pinMode(RELAIS, OUTPUT);
  digitalWrite(RELAIS, marche ? HIGH : LOW);
}

void relais(bool marche) {
  if (RELAIS_DECLENCHE_HAUT) relaisHaut(marche);
  else relaisBas(marche);
}

void bip(int n) {
  for (int i = 0; i < n; i++) {
    digitalWrite(BUZZER, HIGH);
    delay(100);
    digitalWrite(BUZZER, LOW);
    delay(100);
  }
}

void compter(int secondes) {
  for (int s = secondes; s > 0; s--) {
    Serial.print("  ");
    Serial.print(s);
    Serial.println(" ...");
    delay(1000);
  }
}

void essai(char mode, int secondes) {
  relais(false);
  delay(300);
  digitalWrite(LED_VERTE, HIGH);
  bip(1);
  if (mode == 'l') {
    Serial.println("Essai LOW : G26 = GND. Tu entends « tac » ? Le petit voyant du relais s'allume ?");
    relaisBas(true);
  } else if (mode == 'h') {
    Serial.println("Essai HIGH : G26 = 3.3V. Tu entends « tac » ? Le petit voyant du relais s'allume ?");
    relaisHaut(true);
  } else {
    Serial.print("Serrure ouverte ");
    Serial.print(secondes);
    Serial.println(" s (comme pointage). Mesure entre les 2 fils de la serrure : environ 12 V.");
    relais(true);
  }
  compter(secondes);
  if (mode == 'l') relaisBas(false);
  else if (mode == 'h') relaisHaut(false);
  relais(false);                     // au repos selon le reglage
  digitalWrite(LED_VERTE, LOW);
  Serial.println("Relais coupe (deuxieme « tac »). Serrure fermee.");
  Serial.println();
}

void aide() {
  Serial.println();
  Serial.println("=== Test du relais et de la serrure ===");
  Serial.println("Tape une lettre puis Entree :");
  Serial.println("  l  -> relais declenche par GND, 3 s");
  Serial.println("  h  -> relais declenche par HIGH (3.3V), 3 s");
  Serial.println("  o  -> ouvrir la serrure 5 s (reglage RELAIS_DECLENCHE_HAUT)");
  Serial.println("  m  -> ouvrir 8 s pour mesurer 12 V sur la serrure au multimetre");
  Serial.print("Reglage actuel : RELAIS_DECLENCHE_HAUT = ");
  Serial.println(RELAIS_DECLENCHE_HAUT ? "true (HIGH)" : "false (GND)");
  Serial.println();
}

void setup() {
  relais(false);                     // القفل مسدود من الأول
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  Serial.begin(115200);
  delay(500);
  aide();
  digitalWrite(LED_ROUGE, HIGH);     // ESP32 خدام: الأحمر كيشعل ثانية
  bip(1);
  delay(1000);
  digitalWrite(LED_ROUGE, LOW);
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c >= 'A' && c <= 'Z') c = c - 'A' + 'a';
    if (c == 'l' || c == 'h') essai(c, 3);
    else if (c == 'o') essai('o', 5);
    else if (c == 'm') essai('o', 8);  // ما تخليش القفل يخدم كثر من 10 ثواني
    else if (c != '\n' && c != '\r' && c != ' ') aide();
  }
  delay(20);
}
