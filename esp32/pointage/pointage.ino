// BioSchool ID : la porte de la classe, reliee au site (ESP32).
// فوقت الدخول (مثلاً 7:55 حتى 8:05) الباب محلول: التلميذ كيحط صبعو، الحضور كيتسجل، الضو الخضر والبيب، والقفل ما كيتحركش.
// من بعد (متأخر): الضو الأصفر، والإدارة كتقرر. ملي كتسمح ليه، القفل كيتحل 5 ثواني. الأستاذ كيحل الباب ديما.
// الشاشة: أي تيليفون فنفس الـ WiFi كيحل http://<IP ديال ESP32> وكيبان فيه شنو وقع (الحضور، التأخر، الرفض...).
// الدخول بالوجه: التيليفون كيصور (الكاميرا المباشرة، ولا الزر «الدخول بالوجه»)، الـ ESP32 كيصيفط التصويرة للموقع، والموقع كيعرف الوجه.
// تسجيل الوجه بحال البصمة: فـ Serial Monitor كتب v5، والتيليفون كيصور جوج تصاور للشخص اللي عندو البصمة 5.
// الرمز السري: إلا ما خدماتش البصمة ولا الوجه، التلميذ كيكتب الرمز ديالو (6 أرقام) فالتيليفون، وكيبان نجيمات.
// الصوت (v13): التيليفون كيقول الرسالة اللي كتبان فالشاشة بأصوات التلاميذ: الجملة العربية (static/voix/<اسم>.mp3)،
//   من بعد السمية بصوت التيليفون، ومن بعد الجملة الفرنسية (static/voix/fr/<اسم>.mp3).
//   إلا ما كانش التسجيل الفرنسي ديال شي جملة، التيليفون كيقولها هو بالفرنسية بحال قبل.
//   مرة وحدة ملي كتحل الشاشة: اضغط «شغّل الصوت» (المتصفح ما كيخليش الصوت يخرج بلا ما تضغط). الصوت والسرعة: اضغط على الزر ديال الصوت.
//   تجربة بلا بصمة: كتب sons فـ Serial Monitor.
// وكتقدر تسجل البصمات من Serial Monitor بلا ما تبدل البرنامج: كتب aide (115200 و New Line).
// قبل البرمجة: عمّر secrets.h (الـ WiFi، العنوان ديال الحاسوب، والساروت).
#include <WiFi.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <Preferences.h>     // الذاكرة: الـ WiFi اللي اخترتي والعنوان ديال الحاسوب
#include <ArduinoJson.h>
#include <Adafruit_Fingerprint.h>
#include "secrets.h"      // WIFI_NOM, WIFI_MOT_DE_PASSE, (WIFI2_NOM, WIFI2_MOT_DE_PASSE), SERVEUR, CLE_APPAREIL

const int LED_VERTE = 32;    // دخل
const int LED_JAUNE = 25;    // كيتسنى الإدارة (متأخر)، ولا كنسجلو بصمة، ولا كيقلب على الـ WiFi
const int LED_ROUGE = 33;    // ممنوع، مرفوض، ولا الموقع ما جاوبش
const int BUZZER = 27;
const int RELAIS = 26;       // الريلي ديال القفل 12V
const int BOUTON = 13;       // زر داخل القسم (اختياري): كيحل الباب
// الريلي ديالكم كيخدم بـ GND وما كيطفاش بـ 3.3V: باش يطفى، G26 كيولي «مقطوع» (INPUT).
// إلا كان الريلي كيخدم بـ HIGH (فـ test_relais، «h» هي اللي كدير «تاك» ماشي «l»): بدلو هادي لـ true
const bool RELAIS_DECLENCHE_HAUT = false;
const bool RELAIS_SUR_3V3 = true;            // VCC ديال الريلي فـ 3V3 (الريلي بلا جمبر): باش يطفى، G26 = 3.3V
const bool BUZZER_PASSIF = false;              // true إلا كان البوزر كيدير غير «تيك» (buzzer passif)
const int LED_BLOQUE = LED_ROUGE;              // التلميذ اللي عندو 3 غيابات: بدلها لـ LED_JAUNE إلا بغيتو الأصفر
const bool OUVRIR_A_L_HEURE = false;           // التلميذ اللي جا فالوقت: غير الحضور والضو والبيب. true: حتى القفل كيتحل ليه 5 ثواني
const unsigned long OUVERTURE_MS = 5000;       // الأستاذ (ولا الإدارة قبلات): القفل كيتحل 5 ثواني فقط (ما كيتحملش أكثر من 10 ثواني)
const unsigned long PRESENCE_MS = 1000;        // التلميذ اللي جا فالوقت: الضو الخضر والبيب، والباب واجد للتالي من بعد ثانية
const unsigned long REFUS_MS = 1000;           // مرفوض (بصمة غلط...): الضو الحمر ثانية، ومن بعد التالي
const unsigned long ATTENTE_MAX_MS = 180000;   // كنتسناو الإدارة 3 دقائق
const unsigned long ATTENTE_DOIGT_MS = 20000;  // فالتسجيل: 20 ثانية باش يحط الصبع
const unsigned long WIFI_MAX_MS = 20000;       // فالبداية: 20 ثانية باش يتصل بالـ WiFi
const unsigned long AFFICHAGE_MS = 6000;       // الشاشة: الرسالة كتبقى 6 ثواني، ومن بعد «ضع إصبعك»
const size_t PHOTO_MAX = 150000;               // الدخول بالوجه: التصويرة (JPEG) 150 Ko على الأكثر

const int CAPTEUR_RX = 34;   // G34: الخيط TX ديال الحساس (الـ ESP32 كيسمع منو)
const int CAPTEUR_TX = 14;   // G14: الخيط RX ديال الحساس (الـ ESP32 كيصيفط ليه)
// v10: قبل كانو G16 و G17. دابا فالجهة اليسرى ديال الـ ESP32، باش يبقاو عندهم ثقبة خاوية فالعمود a.
HardwareSerial serieCapteur(2);
Adafruit_Fingerprint capteur(&serieCapteur);
bool wifiAvant = false;                         // باش نكتبو «WiFi connecte» ملي يرجع
unsigned long dernierEssaiWifi = 0;
String base;                                    // SERVEUR بلا «/» فالأخير (ولا العنوان اللي لقى الـ ESP32)
Preferences memoire;
String reseauxNoms[4], reseauxCodes[4];          // الشبكات المعروفة: المحفوظة (الأمر wifi)، ومن بعد secrets.h
int nbReseaux = 0;
String reseauxVus[20];                           // الشبكات اللي قريبة (آخر بحث)
int forceVus[20];
int nbVus = 0;
bool aChercherSite = false;                      // الموقع ما جاوبش: كنقلبو على الحاسوب فالشبكة
unsigned long dernierRecherche = 0;
unsigned long intervalleRecherche = 60000;     // 1 دقيقة، و 5 دقائق إلا ما لقاش الحاسوب
WiFiClient clientHttp;                          // الموقع فالحاسوب: http://192.168.x.x:8000
WiFiClientSecure clientHttps;                   // الموقع فالأنترنيت: https://xxx.pythonanywhere.com

// ------------------------------------------------------------------ الشاشة (تيليفون فنفس الـ WiFi)
WebServer ecran(80);
bool ecranDemarre = false;
unsigned long numeroEtat = 1;                   // كيتبدل مع كل رسالة جديدة
String etatCouleur = "repos";                   // repos، vert، jaune، rouge
String etatTitre = "ضع إصبعك على الحساس";
String etatNom = "";
String etatDetail = "";
unsigned long etatDebut = 0;
unsigned long etatDuree = 0;                    // 0 = كتبقى حتى تجي رسالة أخرى
bool siteOk = false;

// الدخول بالوجه: التيليفون كيصيفط التصويرة للـ ESP32، والـ ESP32 كيصيفطها للموقع (هو اللي كيعرف الوجه)
uint8_t* photo = nullptr;
size_t photoTaille = 0;
size_t photoAttendue = 0;
bool photoPrete = false;          // وصلات كاملة: loop() غادي يصيفطها للموقع
bool photoAMoi = false;           // هاد الإرسال هو اللي حجز الذاكرة
int photoErreur = 0;              // 409 الباب مشغول، 413 كبيرة بزاف، 507 الذاكرة ما كافياش
bool occupe = false;              // الباب كيتعامل دابا مع شي واحد (بصمة، وجه، ولا أمر)
bool photoAuto = false;           // التصويرة جات من الكاميرا المباشرة (بلا زر)
int inscription = 0;              // v5: رقم البصمة اللي كنسجلو ليه الوجه دابا (0 = والو)
unsigned long visageNumero = 0;   // رقم آخر تصويرة وصلات من التيليفون
unsigned long visageTraite = 0;   // رقم آخر تصويرة سالينا معاها
String visageResultat = "";       // الجواب ديالها: ok، vide، petit، plusieurs، inconnu، erreur
// الرمز السري (PIN) من شاشة التيليفون: 3 ديال الغلطات ← كيتسد دقيقة (باش ما يجربش شي واحد الرموز)
String pinEnAttente = "";
bool pinPret = false;
int pinErreurs = 0;
unsigned long pinBloqueJusqua = 0;

struct Occupe {                   // occupe = true حتى تسالي الدالة اللي فيها
  Occupe() { occupe = true; }
  ~Occupe() { occupe = false; }
};

// الدوال اللي كنستعملوها قبل ما نكتبوهم
bool wifiOk();
void recevoirPhotoBouton();
void recevoirPhotoAuto();
void finPhoto();
void recevoirPin();
bool pinBloque();
void traiterReponse(int code, const String& reponse, int numero);
bool chercherSite();
bool siteRepond(int32_t delai);
bool verifierServeur();
String lireLigne(unsigned long delaiMax);

const char PAGE_ECRAN[] PROGMEM = R"rawliteral(<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#070B14">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="BioSchool">
<link rel="icon" href="data:,">
<title>BioSchool ID</title>
<style>
*{box-sizing:border-box;margin:0}
html,body{height:100%;background:#070B14;color:#fff;font-family:system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif}
body{display:flex;flex-direction:column;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}
header{display:flex;justify-content:space-between;align-items:center;padding:14px 18px 10px;font-weight:800;font-size:20px}
header b{color:#F6C45F}
#heure{color:#C3CCE2;font-weight:600;font-variant-numeric:tabular-nums;direction:ltr}
.outils{display:flex;align-items:center;gap:10px;min-width:0}
header>span:first-child{white-space:nowrap;margin-left:8px}
#son{border:0;border-radius:999px;padding:6px 13px;font:inherit;font-size:15px;font-weight:800;display:inline-flex;align-items:center;
 gap:6px;cursor:pointer;background:#F6C45F;color:#1D1405;white-space:nowrap}
#son[hidden]{display:none}
#son.actif,#son.coupe{background:rgba(255,255,255,.1);color:#C3CCE2;padding:6px 9px}
#son.coupe{color:#8A93A6}
#son.manque{background:#3A1F28;color:#FCA5A5}
#son span{max-width:42vw;overflow:hidden;text-overflow:ellipsis}
#son svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
#reglage{position:fixed;inset:0;z-index:11;background:rgba(7,11,20,.92);display:flex;align-items:flex-end;justify-content:center}
#reglage[hidden]{display:none}
#reglage .feuille{width:min(100%,520px);max-height:88vh;overflow:auto;background:#141C2E;border-radius:26px 26px 0 0;
 padding:20px 18px calc(18px + env(safe-area-inset-bottom))}
#reglage h2{font-size:24px;font-weight:800;margin-bottom:6px}
#reglage h3{font-size:15px;color:#8A93A6;font-weight:700;margin:16px 0 8px}
.liste,#vitesse{display:flex;flex-wrap:wrap;gap:8px}
#reglage .feuille button{border:2px solid #3A4766;background:transparent;color:#fff;border-radius:14px;padding:10px 14px;font:inherit;
 font-size:16px;font-weight:700;cursor:pointer}
#reglage .feuille button.choisi{border-color:#F6C45F;color:#F6C45F}
#reglage .vide{color:#FCA5A5;font-size:16px;line-height:1.7}
#reglage .bas{display:flex;gap:8px;margin-top:20px}
#reglage .bas button{flex:1;padding:12px 6px;font-size:15px;white-space:nowrap}
#reglage #essai{background:#F6C45F;color:#1D1405;border-color:#F6C45F}
#diag{font-size:14px;line-height:1.9;color:#C3CCE2;background:#0E1424;border-radius:12px;padding:10px 12px}
#diag b{color:#fff}
#diag .ua{font-size:11px;line-height:1.5;color:#6B7487;margin-top:6px;word-break:break-all}
main{flex:1;margin:0 14px 12px;border-radius:28px;display:flex;flex-direction:column;align-items:center;justify-content:center;
 text-align:center;padding:24px 18px;background:#141C2E;transition:background-color .25s,opacity .25s}
main.vert{background:#15803D}
main.jaune{background:#F4B000;color:#1D1405}
main.rouge{background:#C81E1E}
main.analyse{background:#1E2A44}
main.nouveau{animation:pop .4s ease-out}
@keyframes pop{0%{transform:scale(.94)}60%{transform:scale(1.02)}100%{transform:scale(1)}}
main.analyse #icone{color:#F6C45F;animation:pouls 1.2s ease-in-out infinite}
@keyframes pouls{50%{transform:scale(.9);opacity:.6}}
#actions{display:flex;gap:10px;margin:0 14px 12px}
#actions button{flex:1;min-width:0;border-radius:22px;padding:min(4vw,2.6vh,18px) 8px;font:inherit;font-size:min(5vw,4.2vh,26px);
 font-weight:800;display:flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;white-space:nowrap;overflow:hidden}
#actions button[hidden]{display:none}
#actions button:active{transform:scale(.98)}
#actions svg,#touches svg{width:1.25em;height:1.25em;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
#camera{border:0;background:#F6C45F;color:#1D1405}
#pin{border:2px solid #F6C45F;background:transparent;color:#F6C45F}
#pin:disabled{opacity:.45}
body.direct #camera{display:none}
#clavier{position:fixed;inset:0;z-index:10;background:rgba(7,11,20,.97);display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:min(4vh,24px);padding:20px}
#clavier[hidden]{display:none}
#clavier h2{font-size:min(8vw,5vh,40px);font-weight:800}
#cases{display:flex;gap:10px;direction:ltr}
#cases span{width:min(11vw,7vh,56px);height:min(14vw,9vh,70px);border-radius:14px;border:2px solid #3A4766;display:flex;
 align-items:center;justify-content:center;font-size:min(12vw,8vh,60px);font-weight:800;color:#F6C45F;line-height:1;padding-top:.25em}
#cases span.plein{border-color:#F6C45F}
#touches{display:grid;grid-template-columns:repeat(3,1fr);gap:min(3vw,1.8vh,14px);direction:ltr;width:min(86vw,52vh,420px)}
#touches button{aspect-ratio:1.6;padding:min(3vw,2vh,14px) 0;border:0;border-radius:18px;background:#1E2A44;color:#fff;font:inherit;
 font-size:min(9vw,5.5vh,44px);font-weight:700;cursor:pointer;display:flex;align-items:center;justify-content:center}
#touches button:active{background:#2B3A5C}
#touches .annuler{background:#3A1F28;color:#FCA5A5;font-size:min(5.5vw,3.5vh,26px)}
#video{display:none;width:min(64vw,40vh,320px);height:min(64vw,40vh,320px);object-fit:cover;border-radius:30px;transform:scaleX(-1);
 border:4px solid #F6C45F;margin-bottom:min(5vw,3vh,22px);background:#000}
body.video #video{display:block}
body.video #icone{display:none}
main.jaune #video{border-color:#1D1405}
#indice{font-size:min(5.2vw,3.8vh,26px);font-weight:700;margin-top:10px;color:#F6C45F}
main.jaune #indice{color:#1D1405}
#indice:empty{display:none}
#icone{width:min(34vw,26vh,170px);height:min(34vw,26vh,170px);border-radius:50%;display:flex;align-items:center;justify-content:center;
 background:rgba(255,255,255,.16);margin-bottom:min(5vw,3vh,24px)}
#icone svg{width:58%;height:58%;fill:none;stroke:currentColor;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
main.jaune #icone{background:rgba(0,0,0,.1)}
main.repos #icone{background:rgba(246,196,95,.14);color:#F6C45F}
#titre{font-size:min(10vw,7.5vh,56px);font-weight:800;line-height:1.3}
#nom{font-size:min(8vw,6vh,44px);font-weight:700;margin-top:min(4vw,2.5vh,18px)}
#detail{font-size:min(5.5vw,4.2vh,28px);margin-top:8px;opacity:.92}
#nom:empty,#detail:empty{display:none}
footer{display:flex;justify-content:space-between;gap:12px;padding:0 18px 14px;color:#8A93A6;font-size:15px}
.point{display:inline-block;width:10px;height:10px;border-radius:50%;background:#16A34A;margin-left:7px}
body.hors .point{background:#DC2626}
body.hors main{opacity:.35;filter:grayscale(1)}
@media (prefers-reduced-motion:reduce){main.nouveau,main.analyse #icone{animation:none}}
</style></head><body>
<header><span>BioSchool <b>ID</b></span><span class="outils"><button id="son" type="button" aria-label="شغّل الصوت"></button><span id="heure"></span></span></header>
<main id="cadre" class="repos"><video id="video" playsinline muted autoplay></video><div id="icone"></div><div id="titre">...</div><div id="nom"></div><div id="detail"></div><div id="indice"></div></main>
<div id="actions"><button id="pin" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="7.5" cy="15.5" r="4"/><path d="M10.5 12.5L20 3M16 7l3 3M14 9l2 2"/></svg><span id="pintexte">الرمز السري</span></button><button id="camera" hidden><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 8.5A1.5 1.5 0 0 1 4.5 7h2.3l1.5-2.2h7.4L17.2 7h2.3A1.5 1.5 0 0 1 21 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/><circle cx="12" cy="13" r="3.6"/></svg><span id="camtexte">الدخول بالوجه</span></button></div>
<input id="fichier" type="file" accept="image/*" capture="user" hidden>
<div id="clavier" hidden><h2>أدخل الرمز السري</h2><div id="cases"><span></span><span></span><span></span><span></span><span></span><span></span></div>
<div id="touches"><button data-k="1">1</button><button data-k="2">2</button><button data-k="3">3</button><button data-k="4">4</button><button data-k="5">5</button><button data-k="6">6</button><button data-k="7">7</button><button data-k="8">8</button><button data-k="9">9</button><button data-k="x" class="annuler">إلغاء</button><button data-k="0">0</button><button data-k="&lt;" aria-label="مسح"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5h11v14H9l-6-7z"/><path d="M12 9l5 6M17 9l-5 6"/></svg></button></div></div>
<div id="reglage" hidden><div class="feuille"><h2>الصوت</h2><h3>الصوت الفرنسي (الأسماء والترجمة)</h3><div id="listeFr" class="liste"></div><h3>الصوت العربي (للأسماء المكتوبة بالعربية)</h3><div id="listeAr" class="liste"></div><h3>السرعة</h3><div id="vitesse"><button data-v="0.85">بطيء</button><button data-v="1">عادي</button><button data-v="1.15">سريع</button></div><h3>حالة الصوت</h3><div id="diag"></div><div class="bas"><button id="essai">تجربة</button><button id="couper">إيقاف الصوت</button><button id="fermer">إغلاق</button></div></div></div>
<footer><span><span class="point"></span><span id="lien">...</span></span><span id="site"></span></footer>
<script>
var dernier="",echecs=0,envoi=false,etat={},direct=false,video=null,pctx=null,prec=null,ref=null,calme=0,vol=false,
 attendu=0,essai=0,tEnvoi=0,ICONES={
 repos:'<path d="M3.5 15.5V12a8.5 8.5 0 0 1 17 0v1.5"/><path d="M7 19.5V12a5 5 0 0 1 10 0v2c0 2-.4 3.8-1.2 5.5"/><path d="M12 11v3.5c0 2.6-.8 5-2.2 7"/>',
 vert:'<path d="M5 12.5l4.5 4.5L19 7.5"/>',
 jaune:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
 rouge:'<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
 analyse:'<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"/><path d="M9 10h.01M15 10h.01"/><path d="M9.5 15a3.5 3.5 0 0 0 5 0"/>'};
function $(i){return document.getElementById(i)}
function icone(c){$("icone").innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+(ICONES[c]||"")+'</svg>'}
function indice(t){$("indice").textContent=t||"";}
// الصوت: الجملة العربية بصوت التلاميذ (static/voix/<اسم>.mp3)، ومن بعد السمية بصوت التيليفون، ومن بعد الجملة الفرنسية
// بصوت التلاميذ (static/voix/fr/<اسم>.mp3). المتصفح ما كيخليش الصوت يخرج حتى يضغط شي واحد مرة وحدة: الزر «شغّل الصوت».
var parole=window.speechSynthesis||null,lecteur=null,srv="",etapes=[],garde=0,tour=0,minuteur=0,gardes=[],voixFr=null,voixAr=null,
 listeFr=[],listeAr=[],sonVoulu=true,sonOk=false,sonVu=-1,vitesse=1,nomFr="",nomAr="",derniere="لم تتم أي قراءة بعد",
 dernierFichier="—",VERSION="v13",SILENCE="data:audio/mpeg;base64,/+M4wAAAAAAAAAAAAEluZm8AAAAPAAAABAAAAfgAkpKSkpKSkpKSkpKSkpKSkpKSkpKSkpKStra2tra2tra2tra2tra2tra2tra2tra2ttvb29vb29vb29vb29vb29vb29vb29vb29v/////////////////////////////////AAAAAExhdmM2MC4zMQAAAAAAAAAAAAAAACQDAAAAAAAAAAH4QRp1GwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/+MYxAAAAANIAAAAAExBTUUzLjEwMFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV/+MYxDsAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV/+MYxHYAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV/+MYxLEAAANIAAAAAFVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV",
 HP='<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/>',
 ICSON='<svg viewBox="0 0 24 24" aria-hidden="true">'+HP+'<path d="M15.5 9a4 4 0 0 1 0 6M18.2 6.5a7.5 7.5 0 0 1 0 11"/></svg>',
 ICMUET='<svg viewBox="0 0 24 24" aria-hidden="true">'+HP+'<path d="M16 9.5l5 5M21 9.5l-5 5"/></svg>',
 // النص اللي فالشاشة ← التسجيل (static/voix/<اسم>.mp3)
 AR={"تم تسجيل الحضور":"presence","الحضور مسجل من قبل":"deja","متأخر: انتظر قرار الإدارة":"retard",
  "الدخول ممنوع: انتظر قرار الإدارة":"interdit","سمحت الإدارة بالدخول":"autorise","لم تسمح الإدارة بالدخول":"refuse",
  "لا يوجد رد من الإدارة":"sansreponse","توجه إلى الإدارة":"administration","مرحباً":"bonjour","الباب مفتوح":"ouverte",
  "بصمة غير معروفة":"inconnue","هذه البصمة غير مسجلة في الموقع":"nonsite","الرمز السري غير صحيح":"code",
  "لم يتم التعرف على الوجه":"visage","أعد المحاولة":"reessayer","لا يظهر أي وجه في الصورة":"aucunvisage",
  "الوجه بعيد عن الكاميرا":"loin","تظهر عدة وجوه في الصورة":"plusieurs","الصورة غير صالحة":"photo","استعمل البصمة":"empreinte",
  "لا يوجد اتصال بالشبكة":"reseau","لا يوجد اتصال بالموقع":"site","خطأ في الموقع":"erreursite",
  "الباب مشغول، انتظر قليلاً":"occupe","ضع إصبعك على الحساس":"doigt","أعد المحاولة، أو استعمل البصمة":["reessayer","empreinte"],
  "لم يتم التسجيل، أعد المحاولة":"reessayer","اقترب وأعد المحاولة":"reessayer",
  "انتظر وصول الأستاذ":"prof","لا توجد حصة الآن":"pasdecours",
  "ارفع إصبعك":"leve","ضع نفس الإصبع مرة أخرى":"meme","تم تسجيل البصمة":"enregistree",
  "لم يتم تسجيل البصمة":"nonenregistree","هذا الإصبع مسجل من قبل":"dejadoigt"},
 // الجمل اللي عندها حتى تسجيل بالفرنسية (static/voix/fr/<اسم>.mp3)، بأصوات التلاميذ
 FRV={presence:1,deja:1,retard:1,autorise:1,sansreponse:1,bonjour:1,ouverte:1,inconnue:1,nonsite:1,code:1,visage:1,
  reessayer:1,aucunvisage:1,loin:1,plusieurs:1,reseau:1,site:1,erreursite:1,occupe:1,doigt:1,leve:1,meme:1,
  enregistree:1,nonenregistree:1,dejadoigt:1},
 // النص اللي فالشاشة ← بالفرنسية
 FR={"تم تسجيل الحضور":"Présence enregistrée","الحضور مسجل من قبل":"Présence déjà enregistrée",
  "متأخر: انتظر قرار الإدارة":"En retard. Attendez la décision de l'administration",
  "الدخول ممنوع: انتظر قرار الإدارة":"Entrée interdite. Attendez la décision de l'administration",
  "سمحت الإدارة بالدخول":"L'administration autorise l'entrée","لم تسمح الإدارة بالدخول":"L'administration refuse l'entrée",
  "لا يوجد رد من الإدارة":"Pas de réponse de l'administration","توجه إلى الإدارة":"Présentez-vous à l'administration",
  "مرحباً":"Bonjour","الباب مفتوح":"La porte est ouverte","بصمة غير معروفة":"Empreinte inconnue",
  "انتظر وصول الأستاذ":"Attendez l'arrivée du professeur","لا توجد حصة الآن":"Pas de cours maintenant",
  "هذه البصمة غير مسجلة في الموقع":"Cette empreinte n'est pas enregistrée sur le site",
  "هذه البصمة غير مسجلة في الجهاز":"Cette empreinte n'est pas enregistrée dans l'appareil",
  "الرمز السري غير صحيح":"Code secret incorrect","لم يتم التعرف على الوجه":"Visage non reconnu","أعد المحاولة":"Réessayez",
  "أعد المحاولة، أو استعمل البصمة":"Réessayez, ou utilisez l'empreinte","لم يتم التسجيل، أعد المحاولة":"Non enregistré. Réessayez",
  "اقترب وأعد المحاولة":"Approchez-vous et réessayez","صوّر وجهك من الأمام":"Photographiez votre visage de face",
  "شخص واحد فقط أمام الكاميرا":"Une seule personne devant la caméra","لا يظهر أي وجه في الصورة":"Aucun visage sur la photo",
  "الوجه بعيد عن الكاميرا":"Le visage est trop loin de la caméra","تظهر عدة وجوه في الصورة":"Plusieurs visages sur la photo",
  "الصورة غير صالحة":"Photo non valide","استعمل البصمة":"Utilisez l'empreinte","لا يوجد اتصال بالشبكة":"Pas de connexion au réseau",
  "لا يوجد اتصال بالموقع":"Pas de connexion au site","خطأ في الموقع":"Erreur du site",
  "الباب مشغول، انتظر قليلاً":"La porte est occupée, patientez un peu","ضع إصبعك على الحساس":"Posez votre doigt sur le capteur",
  "ارفع إصبعك":"Retirez votre doigt","ضع نفس الإصبع مرة أخرى":"Reposez le même doigt","تم تسجيل البصمة":"Empreinte enregistrée",
  "لم يتم تسجيل البصمة":"Empreinte non enregistrée","هذا الإصبع مسجل من قبل":"Ce doigt est déjà enregistré",
  "3 محاولات: انتظر دقيقة":"Trois essais. Attendez une minute","تعذر إرسال الصورة":"Impossible d'envoyer la photo",
  "تعذرت قراءة الصورة":"Impossible de lire la photo","الصورة كبيرة جداً":"La photo est trop grande",
  "انتظر دقيقة ثم أعد المحاولة":"Attendez une minute, puis réessayez","تعذر إرسال الرمز":"Impossible d'envoyer le code"},
 FEMME=/(female|femme|amélie|amelie|audrey|aurélie|aurelie|marie|julie|hortense|denise|eloise|vivienne|céline|celine|virginie|chantal|sylvie|google français|-x-fra-|-x-frc-|-x-vlf-)/i,
 HOMME=/(\bmale\b|homme|thomas|jacques|paul|henri|claude|nicolas|daniel|-x-frb-|-x-frd-)/i;
try{sonVoulu=localStorage.getItem("bs_son")!=="0";nomFr=localStorage.getItem("bs_voixfr")||"";nomAr=localStorage.getItem("bs_voix")||"";
 vitesse=parseFloat(localStorage.getItem("bs_vitesse"))||1;}catch(x){}
function garderSon(){try{localStorage.setItem("bs_son",sonVoulu?"1":"0");localStorage.setItem("bs_voixfr",nomFr);
 localStorage.setItem("bs_voix",nomAr);localStorage.setItem("bs_vitesse",String(vitesse));}catch(x){}}
function langue(v){return (v.lang||"").toLowerCase().replace("_","-")}
function voix(){try{return parole?parole.getVoices()||[]:[]}catch(x){return []}}
function noteFr(v){var n=v.name+" "+(v.voiceURI||""),s=0;if(FEMME.test(n))s+=4;else if(HOMME.test(n))s-=4;
 if(v.localService)s+=2;if(langue(v)==="fr-fr")s+=1;return s;}     // صوت امرأة، فالتيليفون، فرنسا: هو الأول
function choisirVoix(){if(!parole)return;var v=voix(),i;listeFr=[];listeAr=[];voixFr=null;voixAr=null;
 for(i=0;i<v.length;i++){if(langue(v[i]).indexOf("fr")===0)listeFr.push(v[i]);if(langue(v[i]).indexOf("ar")===0)listeAr.push(v[i]);}
 listeFr.sort(function(a,b){return noteFr(b)-noteFr(a)});
 listeAr.sort(function(a,b){return (b.localService?1:0)-(a.localService?1:0)});
 for(i=0;i<listeFr.length;i++)if(listeFr[i].name===nomFr)voixFr=listeFr[i];
 for(i=0;i<listeAr.length;i++)if(listeAr[i].name===nomAr)voixAr=listeAr[i];
 if(!voixFr)voixFr=listeFr[0]||null;if(!voixAr)voixAr=listeAr[0]||null;
 boutonSon();if(!$("reglage").hidden)remplir();}
function boutonSon(){var b=$("son");
 if(!parole){b.className="manque";b.innerHTML=ICMUET+"<span>لا يوجد صوت</span>";return;}
 var manque=!voixFr&&voix().length>0;
 b.className=!sonVoulu?"coupe":!sonOk?"":manque?"manque":"actif";
 b.innerHTML=(sonVoulu?ICSON:ICMUET)+(!sonVoulu?"":!sonOk?"<span>شغّل الصوت</span>":manque?"<span>لا يوجد صوت فرنسي</span>":"");
 b.setAttribute("aria-label",!sonVoulu?"الصوت متوقف":!sonOk?"شغّل الصوت":"إعدادات الصوت");}
function noter(t){derniere=t;diag();}
function morceau(texte,fin){    // صوت التيليفون: السمية (ولا الفرنسية إلا ما كانش التسجيل)، وملي كيسالي كنكملو
 var arabe=/[؀-ۿ]/.test(texte),u=new SpeechSynthesisUtterance(texte),v=arabe?voixAr:voixFr;
 if(v){u.voice=v;u.lang=v.lang;}else u.lang=arabe?"ar-SA":"fr-FR";
 u.rate=vitesse;u.volume=1;
 u.onstart=function(){noter("الهاتف يقرأ ✓");};
 u.onend=function(){var i=gardes.indexOf(u);if(i>=0)gardes.splice(i,1);if(fin)fin();};
 u.onerror=function(e){var i=gardes.indexOf(u),c=(e&&e.error)||"?";if(i>=0)gardes.splice(i,1);
  if(c==="interrupted"||c==="canceled")return;
  noter("خطأ: "+c);if(c==="not-allowed"){sonOk=false;boutonSon();}if(fin)fin();};
 gardes.push(u);parole.speak(u);}
function cles(t){var k=t?AR[t]:null;return !k?[]:typeof k==="string"?[k]:k.slice();}
function enFrancais(t){if(!t)return "";if(FR[t])return FR[t];var m;
 if(t==="التأخر: دقيقة واحدة")return "Retard : une minute";
 if(t==="التأخر: دقيقتان")return "Retard : deux minutes";
 if((m=/^التأخر: (\d+)/.exec(t)))return "Retard : "+m[1]+" minutes";
 if((m=/^الغيابات: (\d+)/.exec(t)))return "Absences : "+m[1];
 if((m=/^رقم البصمة: (\d+)/.exec(t)))return "Empreinte numéro "+m[1];
 return "";}
function arreter(){tour++;etapes=[];clearTimeout(minuteur);clearTimeout(garde);
 if(lecteur){lecteur.onended=null;lecteur.onerror=null;try{lecteur.pause()}catch(x){}}
 if(parole&&(parole.speaking||parole.pending))parole.cancel();}
function secours(e){if(!e.s)return;        // التسجيل الفرنسي ما كاينش: التيليفون كيقول الجملة كاملة بالفرنسية
 while(etapes.length&&etapes[0].g===e.g)etapes.shift();
 etapes.unshift({t:e.s});}
function sansFichiers(){var r=[],vu={},i,e;  // المتصفح منع التسجيلات: غير صوت التيليفون
 for(i=0;i<etapes.length;i++){e=etapes[i];if(e.t)r.push(e);else if(e.s&&!vu[e.g]){vu[e.g]=1;r.push({t:e.s});}}
 etapes=r;}
function etape(){                // خطوة بخطوة: تسجيل (عربي ولا فرنسي) ولا صوت التيليفون (السمية)
 clearTimeout(garde);if(!etapes.length)return;
 var e=etapes.shift(),moi=tour,fait=false;
 function apres(){if(fait||moi!==tour)return;fait=true;clearTimeout(garde);etape();}
 if(e.f){
  if(!srv||!lecteur){secours(e);apres();return;}
  lecteur.onended=apres;
  lecteur.onerror=function(){dernierFichier="ما تلقاش: "+e.f;diag();secours(e);apres();};
  lecteur.src=srv+"/static/voix/"+e.f+".mp3";dernierFichier=e.f;
  var p=lecteur.play();
  if(p&&p.catch)p.catch(function(x){if(moi!==tour)return;if(x&&x.name==="NotAllowedError"){secours(e);sansFichiers();apres();}});
  garde=setTimeout(apres,12000);  // حتى تسجيل ما كيدوزش 12 ثانية
 }else{
  if(!parole||!e.t){apres();return;}
  noter("أُرسل النص للقراءة، ولم يبدأ الهاتف بعد");try{parole.resume()}catch(x){}
  morceau(e.t,apres);
  garde=setTimeout(apres,3000+e.t.length*120/vitesse);   // إلا التيليفون ما قالش «ساليت»
 }}
function francais(k,texte,g){    // الفرنسية: تسجيلات التلاميذ إلا كانو كاملين، وإلا صوت التيليفون
 if(!texte)return;var tous=k.length>0,i;
 for(i=0;i<k.length;i++)if(!FRV[k[i]])tous=false;
 if(tous){for(i=0;i<k.length;i++)etapes.push({f:"fr/"+k[i],s:texte,g:g});}else etapes.push({t:texte});}
function dire(t,nom,d){if(!sonVoulu||!sonOk)return;
 arreter();
 var ft=enFrancais(t),fd=d&&!/[A-Za-z]/.test(d)?enFrancais(d):"",kt=cles(t),kd=d?cles(d):[],i;
 for(i=0;i<kt.length;i++)etapes.push({f:kt[i]});
 for(i=0;i<kd.length;i++)etapes.push({f:kd[i]});
 if(nom)etapes.push({t:nom});
 francais(kt,ft,1);
 if(fd&&fd!==ft)francais(kd,fd,2);
 etape();}
function deverrouiller(){        // داخل الضغطة: كنحلو المشغل (iPhone) والصوت ديال التيليفون
 if(!lecteur){lecteur=new Audio();lecteur.preload="auto";}
 if(!etapes.length&&lecteur.paused){lecteur.src=SILENCE;var p=lecteur.play();if(p&&p.catch)p.catch(function(){});}
 if(parole){var u=new SpeechSynthesisUtterance(" ");u.volume=0;u.lang="fr-FR";gardes.push(u);parole.speak(u);}}
function debloquer(ev){if(!sonVoulu||sonOk)return;      // أول ضغطة فالصفحة كتحل الصوت
 if(ev&&ev.target&&ev.target.closest&&ev.target.closest("#son"))return;
 deverrouiller();sonOk=true;choisirVoix();}
function echapper(x){return String(x).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function diag(){var el=$("diag");if(!el||$("reglage").hidden)return;var v=voix();
 el.innerHTML="<div>الإصدار: <b dir='ltr'>"+VERSION+"</b></div>"
  +"<div>التسجيلات من الموقع: <b dir='ltr'>"+(srv?echapper(srv)+"/static/voix/":"—")+"</b></div>"
  +"<div>آخر تسجيل: <b dir='auto'>"+echapper(dernierFichier)+"</b></div>"
  +"<div>القراءة بالصوت في هذا المتصفح: <b>"+(parole?"مدعومة":"غير مدعومة")+"</b></div>"
  +"<div>الأصوات في الهاتف: <b>"+v.length+"</b>، فرنسية: <b>"+listeFr.length+"</b>، عربية: <b>"+listeAr.length+"</b></div>"
  +"<div>الصوت الفرنسي: <b dir='auto'>"+(voixFr?echapper(voixFr.name):"لا شيء")+"</b></div>"
  +"<div>آخر قراءة: <b>"+derniere+"</b></div>"
  +"<div class='ua' dir='ltr'>"+echapper(navigator.userAgent)+"</div>";}
function boutons(liste,choisi){var h="";
 for(var i=0;i<liste.length;i++)h+='<button data-i="'+i+'" dir="auto"'+(liste[i]===choisi?' class="choisi"':'')+'>'+echapper(liste[i].name)+'</button>';
 return h;}
function remplir(){var b=$("vitesse").children,i;
 $("listeFr").innerHTML=!parole?'<p class="vide">هذا المتصفح لا يقرأ بالصوت. افتح الصفحة في Google Chrome، وليس من داخل واتساب أو فيسبوك.</p>'
  :listeFr.length?boutons(listeFr,voixFr):'<p class="vide">لا يوجد صوت فرنسي في هذا الهاتف. أضفه من إعدادات الهاتف: «تحويل النص إلى كلام» ثم «تثبيت بيانات الصوت».</p>';
 $("listeAr").innerHTML=listeAr.length?boutons(listeAr,voixAr):'<p class="vide">لا يوجد (ليس ضرورياً إذا كانت الأسماء بالحروف اللاتينية).</p>';
 for(i=0;i<b.length;i++)b[i].className=Math.abs(parseFloat(b[i].getAttribute("data-v"))-vitesse)<0.01?"choisi":"";
 diag();}
function essayer(){sonVoulu=true;sonOk=true;garderSon();boutonSon();dire("تم تسجيل الحضور","Amine Alaoui","");}
$("son").onclick=function(){
 if(!sonOk||!sonVoulu){sonVoulu=true;sonOk=true;garderSon();deverrouiller();choisirVoix();dire("مرحباً","","");boutonSon();return;}
 $("reglage").hidden=false;remplir();};
$("listeFr").onclick=function(ev){var b=ev.target.closest?ev.target.closest("button"):null;if(!b)return;
 voixFr=listeFr[+b.getAttribute("data-i")]||voixFr;if(voixFr)nomFr=voixFr.name;remplir();essayer();};
$("listeAr").onclick=function(ev){var b=ev.target.closest?ev.target.closest("button"):null;if(!b)return;
 voixAr=listeAr[+b.getAttribute("data-i")]||voixAr;if(voixAr)nomAr=voixAr.name;remplir();garderSon();};
$("vitesse").onclick=function(ev){var b=ev.target.closest?ev.target.closest("button"):null;if(!b)return;
 vitesse=parseFloat(b.getAttribute("data-v"))||1;remplir();essayer();};
$("essai").onclick=essayer;
$("couper").onclick=function(){sonVoulu=false;arreter();garderSon();boutonSon();$("reglage").hidden=true;};
$("fermer").onclick=function(){$("reglage").hidden=true;boutonSon();};
["click","touchend","keydown"].forEach(function(t){document.addEventListener(t,debloquer,true);});
if(parole){if(parole.addEventListener)parole.addEventListener("voiceschanged",choisirVoix);else parole.onvoiceschanged=choisirVoix;}
function montrer(c,t,nom,d){var m=$("cadre");m.className=c;if(c!=="repos"){void m.offsetWidth;m.className=c+" nouveau";}
 if(direct&&c==="repos")t="انظر إلى الكاميرا أو ضع إصبعك";
 icone(c);$("titre").textContent=t;$("nom").textContent=nom||"";$("detail").textContent=d||"";
 document.body.classList.toggle("video",direct&&(c==="repos"||(etat.ins>0&&c==="jaune")));
 if(!(etat.ins>0))indice("");}
function lire(){
 var ctl=window.AbortController?new AbortController():null,minuteur=setTimeout(function(){if(ctl)ctl.abort()},5000);
 fetch("/etat",{cache:"no-store",signal:ctl?ctl.signal:undefined}).then(function(r){return r.json()}).then(function(e){
  echecs=0;etat=e;if(e.srv)srv=String(e.srv).replace(/\/+$/,"");document.body.classList.remove("hors");$("lien").textContent="متصل بالباب";
  $("site").textContent=e.site?"الموقع: متصل":"الموقع: غير متصل";
  $("camera").hidden=!e.cam||envoi;
  $("camtexte").textContent=e.ins>0?"صوّر وجهك للتسجيل":"الدخول بالوجه";
  $("pin").hidden=!(e.pin||e.pinb>0)||envoi||e.ins>0;
  $("pin").disabled=e.pinb>0;
  $("pintexte").textContent=e.pinb>0?"انتظر "+e.pinb+" ث":"الرمز السري";
  if(attendu&&e.vn>=attendu)resultat(e.vr);
  if(envoi)return;
  if(sonVu<0)sonVu=e.n;                              // أول جواب: الرسالة القديمة ما كتتقراش
  else if(e.n!==sonVu){sonVu=e.n;if(e.c!=="repos"&&e.c!=="analyse")dire(e.t,e.nom,e.d);}   // رسالة جديدة: كتتقرا مرة وحدة
  var cle=[e.n,e.c,e.t,e.nom,e.d,e.ins].join("|");
  if(cle!==dernier){dernier=cle;montrer(e.c,e.t,e.nom,e.d);
   if(e.ins>0)indice(direct?"انظر إلى الكاميرا":"اضغط على الزر الأصفر وصوّر وجهك");}
 }).catch(function(){if(++echecs>=3){document.body.classList.add("hors");$("camera").hidden=true;$("pin").hidden=true;
  $("lien").textContent="لا يوجد اتصال بالباب";}
 }).then(function(){clearTimeout(minuteur);setTimeout(lire,700)});
}
// الكاميرا المباشرة (بلا زر): كتخدم غير إلا سمح المتصفح بالكاميرا (Chrome: الإعداد ديال 172.20.10.4)
function demarrerCamera(){
 if(!(window.isSecureContext&&navigator.mediaDevices&&navigator.mediaDevices.getUserMedia))return;
 navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:"user",width:{ideal:640},height:{ideal:480}}}).then(function(s){
  video=$("video");video.srcObject=s;var p=video.play();if(p&&p.catch)p.catch(function(){});
  var c=document.createElement("canvas");c.width=32;c.height=24;pctx=c.getContext("2d",{willReadFrequently:true});
  s.getVideoTracks()[0].onended=function(){direct=false;document.body.classList.remove("direct","video");dernier="";};
  direct=true;document.body.classList.add("direct");dernier="";setInterval(surveiller,300);eveil();
 }).catch(function(){});
}
function eveil(){if(navigator.wakeLock)navigator.wakeLock.request("screen").catch(function(){});}
document.addEventListener("visibilitychange",function(){if(!document.hidden&&direct)eveil();});
function signature(){pctx.drawImage(video,0,0,32,24);var d=pctx.getImageData(0,0,32,24).data,g=[];
 for(var i=0;i<768;i++)g.push((d[i*4]*3+d[i*4+1]*4+d[i*4+2])>>3);return g;}
function ecart(a,b){var s=0;for(var i=0;i<768;i++)s+=Math.abs(a[i]-b[i]);return s/768;}
// كل 0.3 ثانية: إلا وقف شي واحد قدام الكاميرا (الصورة تبدلات ومن بعد ثبتات)، كنصيفطو تصويرة وحدة
function surveiller(){
 if(!direct||vol||envoi||document.hidden||!etat.cam||!video.videoWidth||!$("clavier").hidden)return;
 if(attendu&&Date.now()-tEnvoi>10000){attendu=0;indice("");}
 if(attendu)return;
 var g=signature(),m=prec?ecart(g,prec):99;prec=g;calme=m<5?calme+1:0;
 if(calme<2)return;
 if(etat.ins>0){if(Date.now()-tEnvoi>2500)envoyer(g);return;}
 if(ref&&ecart(g,ref)<10)return;                    // نفس الشخص باقي قدام الكاميرا
 envoyer(g);
}
function envoyer(g){
 var w=video.videoWidth,h=video.videoHeight,s=Math.min(1,480/Math.max(w,h)),c=document.createElement("canvas");
 c.width=Math.round(w*s);c.height=Math.round(h*s);c.getContext("2d").drawImage(video,0,0,c.width,c.height);
 ref=g;tEnvoi=Date.now();vol=true;if(!(etat.ins>0))indice("جاري التعرف...");
 c.toBlob(function(b){if(!b){vol=false;return;}
  fetch("/visage/auto",{method:"POST",headers:{"Content-Type":"image/jpeg"},body:b})
  .then(function(r){return r.ok?r.json():null}).then(function(j){vol=false;if(j&&j.n)attendu=j.n;else indice("");})
  .catch(function(){vol=false;indice("");});},"image/jpeg",0.8);
}
// الجواب على التصويرة: ما كاين حتى وجه → ما كنديرو والو. بعيد، بزاف، ولا ما تعرفش → كنعاودو مرة وحدة من بعد 3 ثواني
function resultat(r){attendu=0;if(etat.ins>0)return;
 indice(r==="petit"?"اقترب من الكاميرا":r==="plusieurs"?"شخص واحد فقط أمام الكاميرا":"");
 if(r==="petit"||r==="plusieurs"||r==="inconnu"){if(essai<1){essai++;setTimeout(function(){ref=null;},3000);}}
 else essai=0;
}
// الدخول بالوجه: التيليفون كيصور، وكنصغرو التصويرة (600 بيكسل) قبل ما نصيفطوها للباب
function reduire(f,fin){var url=URL.createObjectURL(f),im=new Image();
 im.onload=function(){var s=Math.min(1,600/Math.max(im.naturalWidth,im.naturalHeight)),c=document.createElement("canvas");
  c.width=Math.round(im.naturalWidth*s);c.height=Math.round(im.naturalHeight*s);
  c.getContext("2d").drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(url);c.toBlob(fin,"image/jpeg",0.82);};
 im.onerror=function(){URL.revokeObjectURL(url);fin(null);};
 im.src=url;}
function echec(t){montrer("rouge",t,"","أعد المحاولة");dire(t,"","أعد المحاولة");setTimeout(function(){envoi=false;dernier="";},4000);}
$("camera").onclick=function(){$("fichier").value="";$("fichier").click();};
$("fichier").onchange=function(){var f=this.files&&this.files[0];if(!f)return;
 envoi=true;$("camera").hidden=true;montrer("analyse","جاري إرسال الصورة...","","");
 reduire(f,function(b){if(!b){echec("تعذرت قراءة الصورة");return;}
  fetch("/visage",{method:"POST",headers:{"Content-Type":"image/jpeg"},body:b}).then(function(r){
   if(r.ok){envoi=false;dernier="";return;}
   echec(r.status==409?"الباب مشغول، انتظر قليلاً":r.status==413?"الصورة كبيرة جداً":"تعذر إرسال الصورة");
  }).catch(function(){echec("تعذر إرسال الصورة");});});};
// الرمز السري: 6 أرقام، كيبانو نجيمات (*)
var pin="",minPin=0,pinEnvoi=false;
function cases(){var s=$("cases").children;for(var i=0;i<6;i++){s[i].textContent=i<pin.length?"*":"";s[i].className=i<pin.length?"plein":"";}}
function garder(){clearTimeout(minPin);minPin=setTimeout(fermerPin,20000);}
function ouvrirPin(){pin="";cases();$("clavier").hidden=false;garder();}
function fermerPin(){$("clavier").hidden=true;pin="";clearTimeout(minPin);}
$("pin").onclick=ouvrirPin;
$("touches").onclick=function(ev){var b=ev.target.closest?ev.target.closest("button"):null;if(!b||pinEnvoi)return;
 var k=b.getAttribute("data-k");garder();
 if(k==="x"){fermerPin();return;}
 if(k==="<"){pin=pin.slice(0,-1);cases();return;}
 if(pin.length<6){pin+=k;cases();}
 if(pin.length===6){pinEnvoi=true;var p=pin;setTimeout(function(){fermerPin();pinEnvoi=false;envoyerPin(p);},200);}};
function envoyerPin(p){envoi=true;$("pin").hidden=true;$("camera").hidden=true;montrer("analyse","جاري التحقق من الرمز...","","");
 fetch("/pin",{method:"POST",headers:{"Content-Type":"text/plain"},body:p}).then(function(r){
  if(r.ok){envoi=false;dernier="";return;}
  echec(r.status==429?"انتظر دقيقة ثم أعد المحاولة":r.status==409?"الباب مشغول، انتظر قليلاً":"تعذر إرسال الرمز");
 }).catch(function(){echec("تعذر إرسال الرمز");});}
function horloge(){var d=new Date();$("heure").textContent=("0"+d.getHours()).slice(-2)+":"+("0"+d.getMinutes()).slice(-2)}
setInterval(horloge,1000);horloge();icone("repos");choisirVoix();boutonSon();lire();demarrerCamera();
</script></body></html>)rawliteral";

// كتبدل الرسالة اللي فالشاشة. duree = 0: كتبقى حتى تجي رسالة أخرى
void afficher(const char* couleur, const String& titre, const String& nom, const String& detail, unsigned long duree) {
  etatCouleur = couleur;
  etatTitre = titre;
  etatNom = nom;
  etatDetail = detail;
  etatDebut = millis();
  etatDuree = duree;
  numeroEtat++;
}

void repos() {
  afficher("repos", "ضع إصبعك على الحساس", "", "", 0);
}

void envoyerPage() {
  ecran.send_P(200, "text/html; charset=utf-8", PAGE_ECRAN);
}

void envoyerEtat() {
  if (etatDuree && etatCouleur != "repos" && millis() - etatDebut >= etatDuree) repos();
  JsonDocument doc;
  doc["n"] = numeroEtat;
  doc["c"] = etatCouleur;
  doc["t"] = etatTitre;
  doc["nom"] = etatNom;
  doc["d"] = etatDetail;
  doc["srv"] = base;                           // التسجيلات ديال الصوت: <SERVEUR>/static/voix/...
  doc["site"] = siteOk;
  doc["cam"] = (!occupe || inscription) && !photoPrete && wifiOk();   // الباب فارغ (ولا كنسجلو وجه): صيفط التصويرة
  doc["ins"] = inscription;
  doc["vn"] = visageTraite;
  doc["vr"] = visageResultat;
  doc["pin"] = !occupe && !photoPrete && !pinPret && !inscription && !pinBloque() && wifiOk();
  doc["pinb"] = pinBloque() ? (pinBloqueJusqua - millis()) / 1000 + 1 : 0;   // ثواني باقية بعد 3 غلطات
  String json;
  serializeJson(doc, json);
  ecran.sendHeader("Cache-Control", "no-store");
  ecran.send(200, "application/json; charset=utf-8", json);
}

void demarrerEcran() {           // من بعد WiFi.mode: الشاشة كتجاوب على http://<IP>/
  if (ecranDemarre) return;
  ecran.on("/", envoyerPage);
  ecran.on("/etat", envoyerEtat);
  ecran.on("/visage", HTTP_POST, finPhoto, recevoirPhotoBouton);     // التصويرة ديال الوجه (الزر)
  ecran.on("/visage/auto", HTTP_POST, finPhoto, recevoirPhotoAuto);  // الكاميرا المباشرة
  ecran.on("/pin", HTTP_POST, recevoirPin);                          // الرمز السري
  ecran.begin();
  ecranDemarre = true;
}

// ------------------------------------------------------------------ الدخول بالوجه: التصويرة من التيليفون
void libererPhoto() {
  free(photo);
  photo = nullptr;
  photoTaille = 0;
  photoAttendue = 0;
  photoPrete = false;
  photoAMoi = false;
}

void recevoirPhoto(bool automatique) {   // التصويرة كتوصل بالطراف (1436 octets)
  HTTPRaw& r = ecran.raw();
  if (r.status == RAW_START) {
    photoErreur = 0;
    if ((occupe && !inscription) || photoPrete || photoAMoi) {   // الباب مشغول بشي واحد آخر
      photoErreur = 409;
      return;
    }
    photoAuto = automatique;
    photoAttendue = ecran.clientContentLength();
    if (photoAttendue == 0 || photoAttendue > PHOTO_MAX) {
      photoErreur = 413;
      return;
    }
    if (photoAttendue + 30000 > ESP.getMaxAllocHeap()) {
      photoErreur = 507;
      return;
    }
    photo = (uint8_t*)malloc(photoAttendue);
    if (!photo) {
      photoErreur = 507;
      return;
    }
    photoAMoi = true;
    photoTaille = 0;
  } else if (r.status == RAW_WRITE && photoAMoi && !photoErreur) {
    size_t n = min(r.currentSize, photoAttendue - photoTaille);
    memcpy(photo + photoTaille, r.buf, n);
    photoTaille += n;
  } else if (r.status == RAW_ABORTED && photoAMoi && !photoPrete) {
    libererPhoto();                                  // التيليفون قطع الإرسال
  }
}

bool pinBloque() {
  return pinBloqueJusqua && (long)(pinBloqueJusqua - millis()) > 0;
}

void recevoirPin() {             // الرمز السري من شاشة التيليفون (6 أرقام)، loop() هو اللي كيصيفطو للموقع
  String pin = ecran.arg("plain");
  pin.trim();
  bool chiffres = pin.length() == 6;
  for (unsigned int i = 0; i < pin.length(); i++) {
    if (!isDigit(pin[i])) chiffres = false;
  }
  if (!chiffres) {
    ecran.send(400, "application/json", "{\"ok\":false}");
  } else if (pinBloque()) {
    ecran.send(429, "application/json", "{\"ok\":false}");
  } else if (occupe || photoPrete || pinPret || inscription) {
    ecran.send(409, "application/json", "{\"ok\":false}");
  } else {
    pinEnAttente = pin;
    pinPret = true;
    afficher("analyse", "جاري التحقق من الرمز...", "", "", 0);
    ecran.send(200, "application/json", "{\"ok\":true}");
  }
}

void recevoirPhotoBouton() {
  recevoirPhoto(false);
}

void recevoirPhotoAuto() {
  recevoirPhoto(true);
}

void finPhoto() {                // كنجاوبو التيليفون: loop() (ولا التسجيل) هو اللي غادي يصيفطها للموقع
  if (!photoErreur && photoAMoi && photoTaille == photoAttendue && !photoPrete) {
    photoPrete = true;
    visageNumero++;
    if (!photoAuto && !inscription) afficher("analyse", "جاري التعرف على الوجه...", "", "", 0);
    ecran.send(200, "application/json", "{\"ok\":true,\"n\":" + String(visageNumero) + "}");
    return;
  }
  if (photoAMoi && !photoPrete) libererPhoto();
  ecran.send(photoErreur ? photoErreur : 400, "application/json", "{\"ok\":false}");
}

void adresseEcran() {
  if (WiFi.status() != WL_CONNECTED) return;
  Serial.print("Ecran : ouvre http://");
  Serial.print(WiFi.localIP());
  Serial.println(" sur un telephone connecte au meme WiFi.");
}

void pause(unsigned long ms) {   // بحال delay، ولكن الشاشة كتبقى تجاوب
  unsigned long debut = millis();
  while (millis() - debut < ms) {
    if (ecranDemarre) ecran.handleClient();
    delay(5);
  }
}

// ------------------------------------------------------------------ الأضواء، البوزر والقفل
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
    pause(110);
    if (BUZZER_PASSIF) noTone(BUZZER); else digitalWrite(BUZZER, LOW);
    pause(110);
  }
}

void eteindre() {
  digitalWrite(LED_VERTE, LOW);
  digitalWrite(LED_JAUNE, LOW);
  digitalWrite(LED_ROUGE, LOW);
}

void ouvrirPorte() {             // الضو الخضر، والقفل كيتحل 5 ثواني
  eteindre();
  digitalWrite(LED_VERTE, HIGH);
  bips(1);
  Serial.println("  -> Serrure ouverte 5 s (relais G26). Pas de « tac » ? Voir test_relais.");
  relais(true);
  pause(OUVERTURE_MS);
  relais(false);
  digitalWrite(LED_VERTE, LOW);
}

void presence() {                // فالوقت: الحضور تسجل، الضو الخضر والبيب، والقفل ما كيتحركش
  eteindre();
  digitalWrite(LED_VERTE, HIGH);
  bips(1);                       // 0.22 ثانية
  pause(PRESENCE_MS > 220 ? PRESENCE_MS - 220 : 0);
  digitalWrite(LED_VERTE, LOW);
}

void patienter() {               // v12: الأستاذ مازال ما دخلش: الضو الأصفر وجوج بيبات، والباب يبقى مسدود
  eteindre();
  digitalWrite(LED_JAUNE, HIGH);
  bips(2);
  pause(REFUS_MS);
  digitalWrite(LED_JAUNE, LOW);
}

void refuser() {                 // الضو الحمر، والباب يبقى مسدود
  eteindre();
  digitalWrite(LED_ROUGE, HIGH);
  bips(3);                       // 0.66 ثانية
  pause(REFUS_MS > 660 ? REFUS_MS - 660 : 0);
  digitalWrite(LED_ROUGE, LOW);
}

void signal(bool ok) {           // جواب قصير: تسجيل البصمة ولا مسحها
  int led = ok ? LED_VERTE : LED_ROUGE;
  digitalWrite(led, HIGH);
  bips(ok ? 1 : 3);
  pause(700);
  digitalWrite(led, LOW);
}

// ------------------------------------------------------------------ الـ WiFi والموقع
bool wifiOk() {
  return WiFi.status() == WL_CONNECTED;
}

String lireMemoire(const char* cle) {
  memoire.begin("bioschool", true);
  String v = memoire.getString(cle, "");
  memoire.end();
  return v;
}

void ecrireMemoire(const char* cle, const String& valeur) {
  memoire.begin("bioschool", false);
  memoire.putString(cle, valeur);
  memoire.end();
}

void effacerMemoire(const char* cle) {
  memoire.begin("bioschool", false);
  memoire.remove(cle);
  memoire.end();
}

void ajouterReseau(const String& nom, const String& code) {
  String n = nom;
  n.trim();
  if (n.length() == 0 || nbReseaux >= 4) return;
  for (int i = 0; i < nbReseaux; i++) {
    if (reseauxNoms[i] == n) return;
  }
  reseauxNoms[nbReseaux] = n;
  reseauxCodes[nbReseaux] = code;
  nbReseaux++;
}

void chargerReseaux() {          // الأول: اللي اخترتي بالأمر wifi، ومن بعد اللي فـ secrets.h
  nbReseaux = 0;
  ajouterReseau(lireMemoire("wifi_nom"), lireMemoire("wifi_code"));
  ajouterReseau(WIFI_NOM, WIFI_MOT_DE_PASSE);
#ifdef WIFI2_NOM
  ajouterReseau(WIFI2_NOM, WIFI2_MOT_DE_PASSE);
#endif
}

int scannerReseaux() {           // الشبكات اللي قريبة (الـ ESP32 كيشوف غير 2.4 GHz)
  int n = WiFi.scanNetworks();
  nbVus = 0;
  for (int i = 0; i < n && nbVus < 20; i++) {
    String nom = WiFi.SSID(i);
    if (nom.length() == 0) continue;
    bool deja = false;
    for (int j = 0; j < nbVus; j++) {
      if (reseauxVus[j] == nom) deja = true;
    }
    if (deja) continue;
    reseauxVus[nbVus] = nom;
    forceVus[nbVus] = WiFi.RSSI(i);
    nbVus++;
  }
  WiFi.scanDelete();
  return nbVus;
}

int reseauConnu() {              // أول شبكة معروفة كاينة قريبة، ولا -1
  for (int i = 0; i < nbReseaux; i++) {
    for (int j = 0; j < nbVus; j++) {
      if (reseauxVus[j] == reseauxNoms[i]) return i;
    }
  }
  return -1;
}

void montrerReseaux() {          // الأمر wifi: الشبكات اللي قريبة، بالأرقام
  Serial.println("Reseaux WiFi visibles (l'ESP32 voit seulement le 2.4 GHz) :");
  int n = scannerReseaux();
  if (n == 0) Serial.println("  (aucun)");
  for (int i = 0; i < n; i++) {
    Serial.print("  ");
    Serial.print(i + 1);
    Serial.print(". ");
    Serial.print(reseauxVus[i]);
    Serial.print("   (");
    Serial.print(forceVus[i]);
    Serial.println(" dBm)");
  }
  Serial.print("Reseaux connus : ");
  for (int i = 0; i < nbReseaux; i++) {
    if (i) Serial.print(", ");
    Serial.print("\"");
    Serial.print(reseauxNoms[i]);
    Serial.print("\"");
  }
  Serial.println();
  if (wifiOk()) {
    Serial.print("Connecte a : ");
    Serial.println(WiFi.SSID());
  }
  Serial.println("Pour choisir un reseau : wifi <numero> (exemple : wifi 1), puis tape son mot de passe.");
  Serial.println("iPhone : Reglages > Partage de connexion > active « Maximiser la compatibilite » (sinon l'ESP32 ne le voit pas).");
}

void expliquerWifi() {
  if (reseauConnu() < 0) {
    Serial.println("  -> Aucun reseau connu n'est visible. Tape wifi pour voir les reseaux et en choisir un.");
    Serial.println("  -> iPhone : active « Maximiser la compatibilite » (2.4 GHz) dans Partage de connexion.");
  } else {
    Serial.println("  -> Connexion impossible : mot de passe faux ? Tape wifi pour le retaper.");
  }
  Serial.println("  -> Sans WiFi la porte reste fermee, mais tu peux enregistrer des empreintes (tape aide).");
}

void lancerWifi() {              // كيبدا الاتصال بالشبكة المعروفة اللي قريبة (بلا ما يتسنى)
  chargerReseaux();
  scannerReseaux();
  int i = reseauConnu();
  if (i < 0) i = 0;                                  // ما بانتش فالبحث: كنجربو الأولى على كل حال
  if (nbReseaux == 0) return;
  WiFi.disconnect();
  WiFi.begin(reseauxNoms[i].c_str(), reseauxCodes[i].c_str());
  Serial.print("WiFi \"");
  Serial.print(reseauxNoms[i]);
  Serial.print("\" ");
}

bool attendreWifi() {            // حتى 20 ثانية، والضو الأصفر كيرمش
  unsigned long debut = millis();
  bool allume = false;
  while (!wifiOk() && millis() - debut < WIFI_MAX_MS) {
    allume = !allume;
    digitalWrite(LED_JAUNE, allume ? HIGH : LOW);
    Serial.print(".");
    pause(500);
  }
  digitalWrite(LED_JAUNE, LOW);
  return wifiOk();
}

void connecterWifi() {           // فالبداية: كيتصل بشبكة معروفة قريبة (20 ثانية)
  WiFi.mode(WIFI_STA);
  lancerWifi();
  if (nbReseaux == 0) {
    Serial.println("WiFi : aucun reseau dans secrets.h. Tape wifi pour en choisir un.");
  } else if (attendreWifi()) {
    Serial.print(" connecte. IP de l'ESP32 : ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println(" ECHEC");
    expliquerWifi();
  }
  wifiAvant = wifiOk();
  dernierEssaiWifi = millis();
}

void choisirWifi(const String& nom) {   // الأمر wifi <رقم>: كيطلب الكود، كيجرب، وإلا خدم كيحفظ
  Serial.print("Mot de passe du WiFi \"");
  Serial.print(nom);
  Serial.println("\", puis Entree :");
  String code = lireLigne(120000);
  if (code.length() == 0) {
    Serial.println("Rien recu : annule.");
    return;
  }
  WiFi.disconnect();
  WiFi.begin(nom.c_str(), code.c_str());
  Serial.print("WiFi \"");
  Serial.print(nom);
  Serial.print("\" ");
  if (attendreWifi()) {
    ecrireMemoire("wifi_nom", nom);
    ecrireMemoire("wifi_code", code);
    chargerReseaux();
    Serial.print(" connecte. IP de l'ESP32 : ");
    Serial.println(WiFi.localIP());
    Serial.println("Reseau enregistre : l'ESP32 s'y connectera tout seul, meme apres un redemarrage.");
    wifiAvant = true;
    if (!siteRepond(3000)) chercherSite();
    verifierServeur();
    adresseEcran();
  } else {
    Serial.println(" ECHEC : mot de passe faux, ou reseau trop loin. Rien n'est enregistre.");
    lancerWifi();                                    // كنرجعو للشبكة اللي كانت
    Serial.println();
    wifiAvant = false;
    dernierEssaiWifi = millis();
  }
}

void surveillerWifi() {          // إلا طاح الـ WiFi، كيعاود يتصل وحدو كل 30 ثانية
  bool ok = wifiOk();
  if (ok && !wifiAvant) {
    Serial.print("WiFi connecte (");
    Serial.print(WiFi.SSID());
    Serial.print("). IP de l'ESP32 : ");
    Serial.println(WiFi.localIP());
    adresseEcran();
    aChercherSite = true;                            // شبكة جديدة: يمكن الحاسوب تبدل العنوان ديالو
    dernierRecherche = 0;
  }
  wifiAvant = ok;
  if (ok || millis() - dernierEssaiWifi < 30000) return;
  dernierEssaiWifi = millis();
  Serial.println("Pas de WiFi : nouvel essai...");
  lancerWifi();
  Serial.println();
}

bool enLigne() {
  return base.startsWith("https://");
}

// كيوجد الطلب للموقع، مع الساروت ديال الجهاز
void preparer(HTTPClient& http, const String& chemin) {
  if (enLigne()) http.begin(clientHttps, base + chemin);
  else http.begin(clientHttp, base + chemin);
  http.setTimeout(10000);
  http.addHeader("X-Device-Key", CLE_APPAREIL);
}

// جواب سريع بلا كتابة: واش BioSchool كيجاوب فهاد العنوان (403 = هو، ولكن الساروت ماشي هو)
bool siteRepond(int32_t delai) {
  if (!wifiOk()) return false;
  HTTPClient http;
  preparer(http, "/api/demandes/0/etat/");
  http.setConnectTimeout(delai);
  http.setTimeout(delai);
  int code = http.GET();
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  return (code == 404 && reponse.indexOf("introuvable") >= 0) || code == 403;
}

int portSite() {                 // «http://192.168.1.184:8000» ← 8000
  int d = base.indexOf("://");
  String h = d >= 0 ? base.substring(d + 3) : base;
  int s = h.indexOf('/');
  if (s >= 0) h = h.substring(0, s);
  int p = h.lastIndexOf(':');
  return p >= 0 ? h.substring(p + 1).toInt() : 80;
}

// كيقلب على الحاسوب فالشبكة: العنوان المحفوظ، ومن بعد كل عنوان فالشبكة (نفس البورت ديال SERVEUR).
// إلا لقاه، كيخدم بيه وكيحفظو (حتى بعد ما يتطفى). الموقع فالأنترنيت (https): ما كاين ما يتقلب.
bool chercherSite() {
  if (enLigne() || !wifiOk()) return false;
  String ancien = base;
  String sauve = lireMemoire("site");
  if (sauve.length() && sauve != base) {
    base = sauve;
    if (siteRepond(3000)) {
      Serial.print("Site : adresse enregistree ");
      Serial.println(base);
      return true;
    }
    base = ancien;
  }
  int port = portSite();
  IPAddress moi = WiFi.localIP();
  IPAddress masque = WiFi.subnetMask();
  int debut = moi[3] & masque[3];
  int nb = (masque[0] == 255 && masque[1] == 255 && masque[2] == 255) ? 256 - masque[3] : 256;
  int delai = nb <= 32 ? 500 : 200;                  // شبكة صغيرة (iPhone: 14 عنوان): كنتسناو كثر
  Serial.print("Recherche du PC (site BioSchool, port ");
  Serial.print(port);
  Serial.print(") sur ");
  Serial.print(nb - 2);
  Serial.println(" adresses...");
  afficher("analyse", "جاري البحث عن الحاسوب...", "", "", 0);
  for (int h = debut + 1; h < debut + nb - 1 && h < 255; h++) {
    if (h == moi[3]) continue;
    if (ecranDemarre) ecran.handleClient();
    IPAddress ip(moi[0], moi[1], moi[2], h);
    WiFiClient sonde;
    if (!sonde.connect(ip, port, delai)) continue;  // ما كاين حتى حاسوب فهاد العنوان (ولا البورت مسدود)
    sonde.stop();
    base = "http://" + ip.toString() + ":" + String(port);
    if (siteRepond(4000)) {
      ecrireMemoire("site", base);
      Serial.print("  -> PC trouve : ");
      Serial.println(base);
      repos();
      return true;
    }
  }
  base = ancien;
  Serial.println("  -> PC introuvable sur ce WiFi. Verifie : le site tourne (runserver 0.0.0.0:8000), le PC est sur");
  Serial.println("     le meme WiFi, et le pare-feu laisse passer Python (reseau Prive ET Public).");
  repos();
  return false;
}

// كيجرب الموقع: واش كيجاوب، وواش الساروت مزيان (الطلب رقم 0 ما كاينش: الموقع كيجاوب 404 «introuvable»)
bool verifierServeur() {
  Serial.print("Site : ");
  Serial.println(base);
  if (!wifiOk()) {
    Serial.println("  -> Pas de WiFi : impossible de tester le site.");
    siteOk = false;
    refuser();
    return false;
  }
  HTTPClient http;
  preparer(http, "/api/demandes/0/etat/");
  int code = http.GET();
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  if (code == 404 && reponse.indexOf("introuvable") >= 0) {
    Serial.println("  -> OK : le site BioSchool repond et la cle est acceptee.");
    siteOk = true;
    for (int i = 0; i < 2; i++) {                    // الأخضر كيرمش جوج مرات: كلشي مزيان
      digitalWrite(LED_VERTE, HIGH);
      pause(150);
      digitalWrite(LED_VERTE, LOW);
      pause(150);
    }
    return true;
  }
  siteOk = false;
  if (code == 403) {
    Serial.println("  -> Cle refusee : CLE_APPAREIL dans secrets.h n'est pas la meme que dans config/settings.py.");
  } else if (code == 301 || code == 302 || code == 307 || code == 308) {
    Serial.println("  -> Le site redirige : ecris https:// (et non http://) au debut de SERVEUR dans secrets.h.");
  } else if (code < 0 && enLigne()) {
    Serial.println("  -> Le site en ligne ne repond pas : verifie l'adresse dans SERVEUR, et que ce WiFi a internet.");
  } else if (code < 0) {
    Serial.println("  -> Le site ne repond pas. Verifie :");
    Serial.println("     1. le site tourne avec : python manage.py runserver 0.0.0.0:8000");
    Serial.println("     2. le PC et l'ESP32 sont sur le meme WiFi (l'ESP32 cherche le PC tout seul)");
    Serial.println("     3. le pare-feu Windows laisse passer Python, reseau Prive ET Public");
  } else {
    Serial.print("  -> Reponse inattendue (code ");
    Serial.print(code);
    Serial.println(") : SERVEUR ne pointe pas vers le site BioSchool ?");
  }
  refuser();
  return false;
}

// ------------------------------------------------------------------ الباب
// كترجع رقم البصمة، 0 إلا ما كايناش فالحساس، و -1 إلا ما كاين حتى صبع
int lireEmpreinte() {
  if (capteur.getImage() != FINGERPRINT_OK) return -1;
  if (capteur.image2Tz() != FINGERPRINT_OK) return -1;
  if (capteur.fingerSearch() != FINGERPRINT_OK) return 0;
  return capteur.fingerID;
}

// كيسول الموقع كل 2 ثواني: واش الإدارة قبلات ولا رفضات؟
void attendreDecision(int demande, int led, const String& nom) {
  eteindre();
  digitalWrite(led, HIGH);
  bips(2);
  Serial.println("En attente de l'administration (site ou application)...");
  unsigned long debut = millis(), dernier = millis();
  while (millis() - debut < ATTENTE_MAX_MS) {
    if (digitalRead(BOUTON) == LOW) {               // الزر ديال الداخل خدام حتى وهو كيتسنى
      ouvrirPorte();
      while (digitalRead(BOUTON) == LOW) pause(20);
      digitalWrite(led, HIGH);
    }
    if (millis() - dernier < 2000) {                // كنسولو الموقع كل 2 ثواني
      pause(50);
      continue;
    }
    dernier = millis();
    HTTPClient http;
    preparer(http, "/api/demandes/" + String(demande) + "/etat/");
    int code = http.GET();
    String reponse = code > 0 ? http.getString() : "";
    http.end();
    siteOk = code > 0;
    if (code != 200) continue;
    JsonDocument doc;
    if (deserializeJson(doc, reponse)) continue;
    String statut = doc["statut"] | "";
    if (statut == "accepte") {
      Serial.println("L'administration accepte");
      afficher("vert", "سمحت الإدارة بالدخول", nom, "الباب مفتوح", AFFICHAGE_MS);
      ouvrirPorte();
      return;
    }
    if (statut == "refuse") {
      Serial.println("L'administration refuse");
      afficher("rouge", "لم تسمح الإدارة بالدخول", nom, "", AFFICHAGE_MS);
      refuser();
      return;
    }
  }
  Serial.println("Pas de reponse : la demande reste chez l'administration");
  afficher("rouge", "لا يوجد رد من الإدارة", nom, "توجه إلى الإدارة", AFFICHAGE_MS);
  refuser();
}

String enMinutes(int n) {         // للشاشة: «دقيقتان»، «5 دقائق»، «12 دقيقة»
  if (n == 1) return "دقيقة واحدة";
  if (n == 2) return "دقيقتان";
  if (n >= 3 && n <= 10) return String(n) + " دقائق";
  return String(n) + " دقيقة";
}

bool pasDeWifi() {               // بلا WiFi: لا البصمة لا الوجه
  if (wifiOk()) return false;
  Serial.println("Pas de WiFi : la porte reste fermee.");
  afficher("rouge", "لا يوجد اتصال بالشبكة", "", "لم يتم التسجيل، أعد المحاولة", AFFICHAGE_MS);
  refuser();
  return true;
}

void envoyer(int id) {           // البصمة
  Occupe o;
  if (pasDeWifi()) return;
  HTTPClient http;
  preparer(http, "/api/pointages/");
  http.addHeader("Content-Type", "application/json");
  int code = http.POST("{\"empreinte_id\": " + String(id) + "}");
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  traiterReponse(code, reponse, id);
}

// ------------------------------------------------------------------ v11: فتح الباب من التطبيق ولا الموقع
// الأستاذ (اللي دخل اليوم) ولا الإدارة كيضغطو «فتح الباب». الجهاز كيسول الموقع كل 2 ثواني: إلا كاين أمر، القفل كيتحل 5 ثواني.
const unsigned long COMMANDE_MS = 2000;
unsigned long prochaineCommande = 0;
int echecsCommande = 0;

void verifierCommande() {
  if (occupe || !siteOk || !wifiOk() || (long)(millis() - prochaineCommande) < 0) return;
  prochaineCommande = millis() + COMMANDE_MS;
  HTTPClient http;
  preparer(http, "/api/porte/commande/");
  http.setConnectTimeout(1500);
  http.setTimeout(1500);
  int code = http.GET();
  String reponse = code == 200 ? http.getString() : "";
  http.end();
  if (code < 0) {                                    // الموقع ما جاوبش: من بعد 3 مرات، كنقلبو على الحاسوب
    prochaineCommande = millis() + 5000;
    if (++echecsCommande >= 3) {
      echecsCommande = 0;
      siteOk = false;
      aChercherSite = true;
    }
    return;
  }
  echecsCommande = 0;
  if (code != 200) {                                 // 404: الموقع قديم (بلا هاد الخدمة). 403: الساروت
    prochaineCommande = millis() + 60000;
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, reponse) || !(doc["ouvrir"] | false)) return;
  String nom = doc["par"] | "";
  Serial.print("Ouverture a distance (application / site) : ");
  Serial.println(nom);
  afficher("vert", "الباب مفتوح", nom, "فُتح عن بعد (التطبيق أو الموقع)", AFFICHAGE_MS);
  ouvrirPorte();
}

String erreurSite(int code, const String& reponse) {   // "erreur" ديال الجواب ديال الموقع ("" إلا مزيان)
  if (code >= 200 && code < 300) return "";
  JsonDocument doc;
  if (code > 0 && !deserializeJson(doc, reponse)) return doc["erreur"] | "erreur";
  return "erreur";
}

String sorteVisage(int code, const String& erreur) {   // للتيليفون: شنو وقع لهاد التصويرة
  if (code >= 200 && code < 300) return "ok";
  if (erreur == "pas_de_visage") return "vide";
  if (erreur == "visage_petit") return "petit";
  if (erreur == "plusieurs_visages") return "plusieurs";
  if (erreur == "visage_inconnu") return "inconnu";
  return "erreur";
}

void traiterPhoto() {            // الوجه: كنصيفطو التصويرة للموقع، وهو كيقول شكون
  Occupe o;
  bool automatique = photoAuto;
  unsigned long numero = visageNumero;
  if (!automatique) {
    Serial.print("Photo du visage recue (");
    Serial.print(photoTaille / 1024);
    Serial.print(" Ko, memoire libre ");
    Serial.print(ESP.getFreeHeap() / 1024);
    Serial.println(" Ko) : envoi au site...");
  }
  if (pasDeWifi()) {
    libererPhoto();
    visageResultat = "erreur";
    visageTraite = numero;
    return;
  }
  HTTPClient http;
  preparer(http, "/api/visage/");
  http.addHeader("Content-Type", "image/jpeg");
  int code = http.POST(photo, photoTaille);
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  libererPhoto();                                    // الذاكرة ترجع قبل ما نتسناو الإدارة
  String sorte = sorteVisage(code, erreurSite(code, reponse));
  visageResultat = sorte;                            // التيليفون كيعرف النتيجة ديال التصويرة ديالو
  visageTraite = numero;
  if (automatique && (sorte == "vide" || sorte == "petit" || sorte == "plusieurs")) {
    siteOk = code > 0;                               // الكاميرا المباشرة: ما كاين حتى واحد قدامها، ولا بعيد
    Serial.print("Camera : ");
    Serial.println(sorte == "vide" ? "personne" : sorte == "petit" ? "visage trop loin" : "plusieurs visages");
    return;
  }
  traiterReponse(code, reponse, 0);
}

void traiterPin() {              // الرمز السري: الموقع كيقول شكون التلميذ
  Occupe o;
  String pin = pinEnAttente;
  pinEnAttente = "";
  pinPret = false;
  Serial.println("Code secret recu (6 chiffres).");  // ما كنكتبوش الرمز
  if (pasDeWifi()) return;
  HTTPClient http;
  preparer(http, "/api/pin/");
  http.addHeader("Content-Type", "application/json");
  int code = http.POST("{\"pin\": \"" + pin + "\"}");
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  if (code == 404 && erreurSite(code, reponse) == "pin_inconnu") {
    siteOk = true;
    pinErreurs++;
    Serial.print("  -> Code faux (");
    Serial.print(pinErreurs);
    Serial.println("/3).");
    if (pinErreurs >= 3) {                           // 3 غلطات: الرمز ما كيتقبلش حتى دقيقة
      pinErreurs = 0;
      pinBloqueJusqua = millis() + 60000;
      if (!pinBloqueJusqua) pinBloqueJusqua = 1;
      afficher("rouge", "الرمز السري غير صحيح", "", "3 محاولات: انتظر دقيقة", AFFICHAGE_MS);
    } else {
      afficher("rouge", "الرمز السري غير صحيح", "", "أعد المحاولة", AFFICHAGE_MS);
    }
    refuser();
    return;
  }
  pinErreurs = 0;
  traiterReponse(code, reponse, -1);                 // بحال البصمة: فالوقت، متأخر، ممنوع
}

// الجواب ديال الموقع، بنفس القواعد للبصمة (numero = رقم البصمة)، للوجه (numero = 0) وللرمز السري (numero = -1)
void traiterReponse(int code, const String& reponse, int numero) {
  siteOk = code > 0;
  Serial.print("Serveur : ");
  Serial.print(code);
  Serial.print(" ");
  Serial.println(reponse);

  JsonDocument doc;
  bool json = code > 0 && !deserializeJson(doc, reponse);
  if (!json || code < 200 || code >= 300) {          // الموقع ما جاوبش، ولا جاوب بغلط
    String erreur = json ? (doc["erreur"] | "") : "";
    if (code < 0) {
      Serial.println("  -> Le site ne repond pas : l'ESP32 va chercher le PC sur le WiFi (tape serveur pour tester).");
      aChercherSite = true;
      afficher("rouge", "لا يوجد اتصال بالموقع", "", "لم يتم التسجيل، أعد المحاولة", AFFICHAGE_MS);
    } else if (code == 403) {
      Serial.println("  -> Cle refusee : CLE_APPAREIL different de config/settings.py.");
      afficher("rouge", "الجهاز غير مرخص له", "", "تحقق من CLE_APPAREIL", AFFICHAGE_MS);
    } else if (erreur == "inconnu") {
      Serial.println("  -> Ce numero n'est donne a aucun eleve ni professeur sur le site.");
      afficher("rouge", "هذه البصمة غير مسجلة في الموقع", "", "رقم البصمة: " + String(numero), AFFICHAGE_MS);
    } else if (erreur == "visage_inconnu") {
      Serial.println("  -> Visage pas reconnu : ajoute sa photo sur le site (page التعرف بالوجه).");
      afficher("rouge", "لم يتم التعرف على الوجه", "", "أعد المحاولة، أو استعمل البصمة", AFFICHAGE_MS);
    } else if (erreur == "pas_de_visage") {
      afficher("rouge", "لا يظهر أي وجه في الصورة", "", "صوّر وجهك من الأمام", AFFICHAGE_MS);
    } else if (erreur == "visage_petit") {
      afficher("rouge", "الوجه بعيد عن الكاميرا", "", "اقترب وأعد المحاولة", AFFICHAGE_MS);
    } else if (erreur == "plusieurs_visages") {
      afficher("rouge", "تظهر عدة وجوه في الصورة", "", "شخص واحد فقط أمام الكاميرا", AFFICHAGE_MS);
    } else if (erreur == "image") {
      afficher("rouge", "الصورة غير صالحة", "", "أعد المحاولة", AFFICHAGE_MS);
    } else if (erreur == "moteur") {
      Serial.println("  -> Le site n'a pas OpenCV ou les modeles : ouvre la page التعرف بالوجه sur le site.");
      afficher("rouge", "الدخول بالوجه غير جاهز", "", "استعمل البصمة", AFFICHAGE_MS);
    } else if (numero == 0 && code == 404) {
      Serial.println("  -> Le site ne connait pas /api/visage/ : mets a jour le site (fichiers du visage).");
      afficher("rouge", "الدخول بالوجه غير متوفر في الموقع", "", "استعمل البصمة", AFFICHAGE_MS);
    } else {
      afficher("rouge", "خطأ في الموقع", "", "لم يتم التسجيل، أعد المحاولة", AFFICHAGE_MS);
    }
    refuser();
    return;
  }
  String action = doc["action"] | "refuse";
  String type = doc["type"] | "";
  String nom = type == "prof" ? (doc["nom"] | "") : (doc["eleve"] | "");
  String classe = doc["classe"] | "";
  int demande = doc["demande"] | 0;
  int retard = doc["minutes_retard"] | 0;
  int absences = doc["absences"] | 0;
  bool deja = doc["deja"] | false;                   // عاود حط صبعو من بعد دقيقة: الحضور ديجا مسجل
  if (action == "ouvrir" && type == "prof") {
    afficher("vert", "مرحباً", nom, "الباب مفتوح", AFFICHAGE_MS);
    ouvrirPorte();                                   // الأستاذ: القفل كيتحل ديما
  } else if (action == "ouvrir") {
    afficher("vert", deja ? "الحضور مسجل من قبل" : "تم تسجيل الحضور", nom, classe, AFFICHAGE_MS);
    if (OUVRIR_A_L_HEURE) {
      ouvrirPorte();                                 // OUVRIR_A_L_HEURE = true: حتى القفل كيتحل
    } else {
      Serial.println("  -> A l'heure : presence enregistree.");
      presence();                                    // فالوقت: الباب محلول، غير الضو والبيب
    }
  } else if (action == "attendre" && demande) {
    String detail = classe;
    if (retard > 0) detail = "التأخر: " + enMinutes(retard);
    afficher("jaune", "متأخر: انتظر قرار الإدارة", nom, detail, 0);
    attendreDecision(demande, LED_JAUNE, nom);       // متأخر: الضو الأصفر
  } else if (action == "bloque" && demande) {
    afficher("rouge", "الدخول ممنوع: انتظر قرار الإدارة", nom, "الغيابات: " + String(absences), 0);
    attendreDecision(demande, LED_BLOQUE, nom);      // 3 غيابات: الضو الأحمر حتى تقرر الإدارة
  } else if (action == "prof") {                     // v12: النظام كيتسنى الأستاذ ديال الحصة (ولا ما كايناش حصة دابا)
    String raison = doc["raison"] | "";
    String debut = doc["debut"] | "";
    if (raison == "pas_de_seance") {
      Serial.println("  -> Pas de cours maintenant pour cette classe : presence non enregistree.");
      afficher("jaune", "لا توجد حصة الآن", nom, classe, AFFICHAGE_MS);
    } else {
      Serial.println("  -> Le professeur n'est pas encore entre : presence non enregistree.");
      afficher("jaune", "انتظر وصول الأستاذ", nom, debut.length() ? "الحصة: " + debut : classe, AFFICHAGE_MS);
    }
    patienter();
  } else {
    afficher("rouge", "لم تسمح الإدارة بالدخول", nom, classe, AFFICHAGE_MS);
    refuser();                                       // الإدارة رفضات قبل شوية
  }
}

// ------------------------------------------------------------------ تسجيل البصمات من Serial Monitor
void aide() {
  Serial.println();
  Serial.println("=== Porte BioSchool ID (avec le site) ===");
  Serial.println("Pose un doigt : vert = present (a l'heure), jaune = en retard (l'administration decide),");
  Serial.println("rouge = porte fermee. Le professeur ouvre toujours la porte.");
  Serial.println("Visage : le telephone de la porte (camera directe, ou bouton « الدخول بالوجه »). Enregistrer : v5.");
  Serial.println("Code secret (6 chiffres) : bouton « الرمز السري » sur le telephone. Les codes sont sur le site (الرموز السرية).");
  Serial.println("A distance : bouton « فتح الباب » (site ou application), pour l'administration et le professeur entre aujourd'hui.");
  Serial.println("Eleves : la porte attend que le professeur de la seance soit entre (sinon : jaune « انتظر وصول الأستاذ »).");
  Serial.println("Commandes (tape puis Entree) :");
  Serial.println("  5        -> enregistrer une empreinte au numero 5 (le meme numero que sur le site)");
  Serial.println("  liste    -> voir les numeros deja utilises");
  Serial.println("  -5       -> supprimer l'empreinte numero 5");
  Serial.println("  effacer  -> supprimer TOUTES les empreintes");
  Serial.println("  v5       -> enregistrer le VISAGE du numero 5 (le telephone de la porte prend 2 photos)");
  Serial.println("  -v5      -> supprimer les visages du numero 5");
  Serial.println("  ouvrir   -> tester la serrure 5 secondes (sans empreinte)");
  Serial.println("  sons     -> tester la voix du telephone (4 messages lus a voix haute)");
  Serial.println("  wifi     -> voir les reseaux WiFi et en choisir un (wifi 2), sans changer le code");
  Serial.println("  serveur  -> tester le WiFi et le site");
  Serial.println("  ecran    -> l'adresse de l'ecran (telephone)");
  Serial.println("  aide     -> afficher cette aide");
  Serial.println();
}

String lireLigne(unsigned long delaiMax) {     // كيتسنى سطر من Serial Monitor
  unsigned long debut = millis();
  while (!Serial.available()) {
    if (millis() - debut > delaiMax) return "";
    pause(10);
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
    if (ecranDemarre) ecran.handleClient();
    r = capteur.getImage();
    if (millis() - debut > ATTENTE_DOIGT_MS) {
      Serial.println("Temps depasse : personne n'a pose le doigt.");
      return false;
    }
  } while (r == FINGERPRINT_NOFINGER);
  return r == FINGERPRINT_OK && capteur.image2Tz(buffer) == FINGERPRINT_OK;
}

void attendreRetrait() {         // كيتسنى حتى يتحيد الصبع
  pause(400);
  while (capteur.getImage() != FINGERPRINT_NOFINGER) pause(50);
}

void enregistrer(int id) {
  String numero = "تسجيل البصمة رقم " + String(id);
  digitalWrite(LED_JAUNE, HIGH);
  if (capteur.loadModel(id) == FINGERPRINT_OK) {
    Serial.println("Attention : ce numero a deja une empreinte, elle sera remplacee.");
  }
  Serial.print("#");
  Serial.print(id);
  Serial.println(" : pose le doigt...");
  afficher("jaune", "ضع إصبعك على الحساس", "", numero, 0);
  bool ok = false;
  if (!prendreImage(1)) {
    Serial.println("Image ratee, recommence ce numero.");
  } else if (capteur.fingerSearch(1) == FINGERPRINT_OK && capteur.fingerID != id) {
    Serial.print("Ce doigt est deja enregistre sous le numero ");
    Serial.print(capteur.fingerID);
    Serial.println(" : rien n'est change.");
    afficher("rouge", "هذا الإصبع مسجل من قبل", "", "رقم " + String(capteur.fingerID), AFFICHAGE_MS);
    attendreRetrait();
    digitalWrite(LED_JAUNE, LOW);
    signal(false);
    return;
  } else {
    Serial.println("Retire le doigt.");
    afficher("jaune", "ارفع إصبعك", "", numero, 0);
    attendreRetrait();
    Serial.println("Pose le meme doigt encore une fois...");
    afficher("jaune", "ضع نفس الإصبع مرة أخرى", "", numero, 0);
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
      Serial.println("  -> Sur le site, donne ce numero a l'eleve ou au professeur (champ « رقم البصمة »).");
      ok = true;
      afficher("vert", "تم تسجيل البصمة", "", "رقم " + String(id), AFFICHAGE_MS);
      attendreRetrait();
    }
  }
  if (!ok) afficher("rouge", "لم يتم تسجيل البصمة", "", "أعد المحاولة: " + numero, AFFICHAGE_MS);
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
    if (ecranDemarre) ecran.handleClient();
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

// ------------------------------------------------------------------ تسجيل الوجه بحال البصمة (v5)
// التيليفون ديال الباب كيصور جوج تصاور (بوحدو بالكاميرا المباشرة، ولا بالزر الأصفر)،
// والموقع كيسجلهم للتلميذ ولا الأستاذ اللي عندو البصمة رقم 5.
void inscrireVisage(int id) {
  if (!wifiOk()) {
    Serial.println("Pas de WiFi : impossible d'enregistrer un visage (tape serveur).");
    return;
  }
  Serial.print("Visage #");
  Serial.print(id);
  Serial.println(" : la personne regarde le telephone de la porte (2 photos). Tape une lettre pour annuler.");
  adresseEcran();
  if (photoPrete) libererPhoto();                    // تصويرة قديمة ما تحسبش
  String titre = "تسجيل الوجه رقم " + String(id);
  String nom = "";
  String conseil = "";
  int reussies = 0;
  bool fini = false;
  unsigned long limite = millis() + 120000;          // دقيقتين على الأكثر
  inscription = id;
  while (!fini && reussies < 2) {
    String etape = String(reussies + 1) + " / 2";
    afficher("jaune", titre, nom, conseil.length() ? conseil + " (" + etape + ")" : "الصورة " + etape, 0);
    while (!photoPrete && (long)(limite - millis()) > 0 && !Serial.available()) pause(20);
    if (Serial.available()) {
      lireLigne(50);
      Serial.println("Annule.");
      afficher("rouge", "تم إلغاء تسجيل الوجه", nom, "", AFFICHAGE_MS);
      break;
    }
    if (!photoPrete) {
      Serial.println("Temps depasse : pas de photo. Ouvre l'ecran sur le telephone (tape ecran).");
      afficher("rouge", "لم يتم تسجيل الوجه", nom, "انتهى الوقت", AFFICHAGE_MS);
      signal(false);
      break;
    }
    unsigned long numero = visageNumero;
    HTTPClient http;
    preparer(http, "/api/visage/inscrire/?empreinte=" + String(id));
    http.addHeader("Content-Type", "image/jpeg");
    int code = http.POST(photo, photoTaille);
    String reponse = code > 0 ? http.getString() : "";
    http.end();
    libererPhoto();
    siteOk = code > 0;
    String erreur = erreurSite(code, reponse);
    visageResultat = sorteVisage(code, erreur);
    visageTraite = numero;
    JsonDocument doc;
    if (code > 0) (void)deserializeJson(doc, reponse);
    if (code == 201) {
      nom = doc["nom"] | "";
      reussies++;
      conseil = reussies == 1 ? "حرّك رأسك قليلاً" : "";
      Serial.print("  Photo ");
      Serial.print(reussies);
      Serial.print("/2 enregistree : ");
      Serial.println(nom);
      if (doc["differente"] | false) Serial.println("  Attention : elle ne ressemble pas aux autres photos de cette personne.");
      String ressemble = doc["ressemble"] | "";
      if (ressemble.length()) {
        Serial.print("  Attention : ce visage ressemble a ");
        Serial.println(ressemble);
      }
      signal(true);
    } else if (erreur == "pas_de_visage" || erreur == "visage_petit" || erreur == "plusieurs_visages") {
      // التصويرة ما صلحاتش: كنقولو علاش، وكنتسناو تصويرة أخرى
      conseil = erreur == "pas_de_visage" ? "انظر إلى الكاميرا" : erreur == "visage_petit" ? "اقترب من الكاميرا" : "شخص واحد فقط أمام الكاميرا";
      Serial.print("  Photo refusee : ");
      Serial.println(erreur == "pas_de_visage" ? "pas de visage" : erreur == "visage_petit" ? "visage trop loin" : "plusieurs visages");
    } else {
      String detail = "خطأ في الموقع";
      if (code < 0) {
        Serial.println("  -> Le site ne repond pas (tape serveur).");
        detail = "لا يوجد اتصال بالموقع";
      } else if (code == 403) {
        Serial.println("  -> Cle refusee : CLE_APPAREIL different de config/settings.py.");
        detail = "الجهاز غير مرخص له";
      } else if (erreur == "inconnu") {
        Serial.println("  -> Ce numero n'est donne a aucun eleve ni professeur sur le site.");
        detail = "رقم البصمة غير مسجل في الموقع";
      } else if (erreur == "doublon") {
        String autre = doc["autre"] | "";
        Serial.print("  -> Ce visage est deja enregistre pour : ");
        Serial.println(autre);
        detail = "الوجه مسجل من قبل باسم " + autre;
      } else if (erreur == "trop") {
        Serial.println("  -> Deja 5 photos : supprime-les d'abord (-v" + String(id) + ").");
        detail = "5 صور على الأكثر";
      } else if (erreur == "moteur") {
        Serial.println("  -> Le site n'a pas OpenCV ou les modeles (page التعرف بالوجه).");
        detail = "التعرف بالوجه غير جاهز في الموقع";
      } else if (code == 404) {
        Serial.println("  -> Le site ne connait pas /api/visage/inscrire/ : mets a jour le site.");
        detail = "حدّث الموقع";
      } else {
        Serial.print("  -> Erreur du site (code ");
        Serial.print(code);
        Serial.println(").");
      }
      afficher("rouge", "لم يتم تسجيل الوجه", nom, detail, AFFICHAGE_MS);
      signal(false);
      fini = true;
    }
  }
  inscription = 0;
  if (photoPrete) libererPhoto();                    // تصويرة وصلات فالأخير: ما تحسبش دخول
  if (reussies == 2) {
    Serial.print("Visage #");
    Serial.print(id);
    Serial.print(" enregistre : ");
    Serial.print(nom);
    Serial.println(" (2 photos).");
    afficher("vert", "تم تسجيل الوجه", nom, "رقم " + String(id), AFFICHAGE_MS);
  } else if (reussies == 1) {
    Serial.println("Une seule photo enregistree : ca marche, mais refais v" + String(id) + " pour en ajouter une autre.");
  }
}

void supprimerVisage(int id) {   // -v5: كيمسح الصور ديال الوجه ديال الرقم 5 فالموقع
  if (!wifiOk()) {
    Serial.println("Pas de WiFi (tape serveur).");
    return;
  }
  HTTPClient http;
  preparer(http, "/api/visage/supprimer/?empreinte=" + String(id));
  int code = http.POST("");
  String reponse = code > 0 ? http.getString() : "";
  http.end();
  JsonDocument doc;
  if (code > 0) (void)deserializeJson(doc, reponse);
  if (code == 200) {
    String nom = doc["nom"] | "";
    int n = doc["supprimees"] | 0;
    Serial.print("Visage #");
    Serial.print(id);
    Serial.print(" (");
    Serial.print(nom);
    Serial.print(") : ");
    Serial.print(n);
    Serial.println(" photo(s) supprimee(s).");
    signal(true);
  } else if (code == 404 && erreurSite(code, reponse) == "inconnu") {
    Serial.println("Ce numero n'est donne a aucun eleve ni professeur sur le site.");
    signal(false);
  } else {
    Serial.print("Erreur du site (code ");
    Serial.print(code);
    Serial.println(").");
    signal(false);
  }
}

void traiterCommande(String cmd) {
  if (cmd.length() == 0) return;
  Occupe o;
  String c = cmd;
  c.toLowerCase();
  if (c == "aide" || c == "help") {
    aide();
  } else if (c == "liste") {
    liste();
  } else if (c == "effacer") {
    toutEffacer();
  } else if (c == "serveur" || c == "site") {
    if (!wifiOk()) connecterWifi();
    if (wifiOk() && !enLigne() && !siteRepond(3000)) chercherSite();
    verifierServeur();
    adresseEcran();
  } else if (c == "wifi") {                                   // الشبكات اللي قريبة، باش تختاري وحدة
    montrerReseaux();
  } else if (c == "wifi oublier") {
    effacerMemoire("wifi_nom");
    effacerMemoire("wifi_code");
    chargerReseaux();
    Serial.println("Reseau enregistre oublie : l'ESP32 utilise ceux de secrets.h.");
  } else if (c.startsWith("wifi ")) {                          // wifi 2: الشبكة رقم 2 من اللايحة
    int n = c.substring(5).toInt();
    if (n < 1 || n > nbVus) Serial.println("Numero inconnu : tape d'abord wifi pour voir la liste.");
    else choisirWifi(reseauxVus[n - 1]);
  } else if (c == "ecran") {
    if (wifiOk()) adresseEcran();
    else Serial.println("Pas de WiFi : l'ecran ne marche pas (tape serveur).");
  } else if (c == "sons" || c == "son" || c == "voix") {      // تجربة الصوت فالتيليفون، بلا بصمة
    Serial.println("Test : 4 messages sur le telephone, lus a voix haute (appuie d'abord sur « شغّل الصوت »).");
    afficher("vert", "تم تسجيل الحضور", "Amine Alaoui", "1APIC-1", 6000);
    pause(6500);
    afficher("jaune", "متأخر: انتظر قرار الإدارة", "سارة بناني", "التأخر: 5 دقائق", 7000);
    pause(7500);
    afficher("rouge", "لم تسمح الإدارة بالدخول", "سارة بناني", "", 6000);
    pause(6500);
    afficher("rouge", "بصمة غير معروفة", "", "هذه البصمة غير مسجلة في الجهاز", 6000);
    pause(6500);
    repos();
  } else if (c == "ouvrir" || c == "porte") {                 // تجربة القفل بلا بصمة
    Serial.println("Test : la serrure s'ouvre 5 secondes.");
    ouvrirPorte();
  } else if (c.startsWith("v") || c.startsWith("-v")) {        // الوجه: v5 ولا -v5
    bool effacer = c.startsWith("-");
    int id = c.substring(effacer ? 2 : 1).toInt();
    if (id < 1) Serial.println("Numero invalide (exemple : v5).");
    else if (effacer) supprimerVisage(id);
    else inscrireVisage(id);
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

// ------------------------------------------------------------------ البداية والدورة
void setup() {
  relais(false);                                     // القفل مسدود من الأول
  Serial.begin(115200);
  Serial.setTimeout(200);
  pinMode(LED_VERTE, OUTPUT);
  pinMode(LED_JAUNE, OUTPUT);
  pinMode(LED_ROUGE, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(BOUTON, INPUT_PULLUP);

  serieCapteur.begin(57600, SERIAL_8N1, CAPTEUR_RX, CAPTEUR_TX);   // الأول البنات، ومن بعد المكتبة
  capteur.begin(57600);
  if (!capteur.verifyPassword()) {
    Serial.println("Capteur introuvable : verifie VCC (3V3), GND, TX du capteur -> G34, RX du capteur -> G14.");
    while (true) {                                 // الحساس ماشي موصول: الضو الحمر كيرمش
      refuser();
      pause(2000);
    }
  }
  capteur.getParameters();
  capteur.getTemplateCount();
  Serial.println();
  Serial.print("Capteur pret. Capacite : ");
  Serial.print(capteur.capacity);
  Serial.print(" | empreintes enregistrees : ");
  Serial.println(capteur.templateCount);

  base = SERVEUR;                                    // «http://192.168.1.20:8000/» ← بلا «/» فالأخير
  base.trim();
  while (base.endsWith("/")) base.remove(base.length() - 1);
  clientHttps.setInsecure();                         // https: ما كنتحققوش من الشهادة ديال الموقع
  connecterWifi();
  demarrerEcran();
  if (wifiOk() && !enLigne() && !siteRepond(3000)) chercherSite();   // الحاسوب تبدل العنوان؟ كنقلبو عليه
  verifierServeur();
  adresseEcran();
  aide();
  repos();
  Serial.println("Pret : pose un doigt.");
}

void loop() {
  ecran.handleClient();                              // الشاشة (التيليفون)
  if (photoPrete) {                                  // الدخول بالوجه: التصويرة وصلات من التيليفون
    traiterPhoto();
    return;
  }
  if (pinPret) {                                     // الرمز السري من شاشة التيليفون
    traiterPin();
    return;
  }
  if (Serial.available()) {                          // أمر من Serial Monitor
    traiterCommande(lireLigne(200));
    Serial.println("Pret : pose un doigt.");
    return;
  }
  surveillerWifi();
  if (aChercherSite && wifiOk() && !enLigne() && (!dernierRecherche || millis() - dernierRecherche > intervalleRecherche)) {
    aChercherSite = false;                           // الموقع ما جاوبش: كنقلبو على الحاسوب
    bool trouve = siteRepond(3000) || chercherSite();
    if (trouve) siteOk = true;
    dernierRecherche = millis();
    intervalleRecherche = trouve ? 60000 : 300000;   // ما لقاهش: ما كنعاودوش قبل 5 دقائق
  }

  verifierCommande();                                // v11: «فتح الباب» من التطبيق ولا الموقع

  if (digitalRead(BOUTON) == LOW) {                  // الزر داخل القسم
    Serial.println("Bouton : ouverture");
    afficher("vert", "الباب مفتوح", "", "زر الداخل", AFFICHAGE_MS);
    ouvrirPorte();
    while (digitalRead(BOUTON) == LOW) pause(20);
  }

  int id = lireEmpreinte();
  if (id > 0) {
    Serial.print("Empreinte #");
    Serial.println(id);
    envoyer(id);
  } else if (id == 0) {
    Serial.println("Empreinte inconnue : elle n'est pas dans le capteur (enregistre-la : tape aide)");
    afficher("rouge", "بصمة غير معروفة", "", "هذه البصمة غير مسجلة في الجهاز", AFFICHAGE_MS);
    refuser();
  }
  if (id >= 0) {
    while (capteur.getImage() != FINGERPRINT_NOFINGER) pause(50);   // يستنى حتى يتحيد الصبع
  }
  pause(20);
}
