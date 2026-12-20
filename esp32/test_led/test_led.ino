// Test 1 : les 3 LEDs et le buzzer.
// الخضرا ثم الصفرا ثم الحمرا كيشعلو بالتناوب، والبوزر كيصوني مع الخضرا.

const int LED_VERTE = 32;
const int LED_JAUNE = 25;
const int LED_ROUGE = 33;
const int BUZZER = 27;
const bool BUZZER_PASSIF = false;   // true إلا كان البوزر كيدير غير «تيك» (buzzer passif)

void setup() {
  Serial.begin(115200);
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_JAUNE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  Serial.println("Test LED : OK");
}

void allumer(int led, int duree) {
  digitalWrite(led, HIGH);
  delay(duree);
  digitalWrite(led, LOW);
}

void loop() {
  if (BUZZER_PASSIF) tone(BUZZER, 2000); else digitalWrite(BUZZER, HIGH);
  allumer(LED_VERTE, 150);
  if (BUZZER_PASSIF) noTone(BUZZER); else digitalWrite(BUZZER, LOW);
  delay(350);
  allumer(LED_JAUNE, 500);
  allumer(LED_ROUGE, 500);
}
