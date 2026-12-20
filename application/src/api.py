"""الربط مع Django: كل طلب للسيرفر كيدوز من هنا. كل فونكسيون كتاخد التوكن الأول.
الروابط القدام (/api/demandes/، /api/classes/) باقيين، والجداد كلهم فـ /api/app/ (ecole/urls_app.py فالموقع)."""
import requests

import config


class ErreurApi(Exception):
    """رسالة واضحة للمستخدم ملي كيوقع مشكل.
    expire: التوكن سالا (خاص الدخول من جديد). erreurs: الأخطاء ديال الفورم {"cne": ["..."]}."""

    def __init__(self, message, expire=False, erreurs=None):
        super().__init__(message)
        self.expire = expire
        self.erreurs = erreurs or {}


def adresse(chemin):
    """/api/... → http://192.168.1.184:8000/api/..."""
    return chemin if chemin.startswith("http") else config.SERVEUR.rstrip("/") + chemin


def _appel(methode, chemin, token=None, connexion=False, timeout=10, **kwargs):
    entetes = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        reponse = requests.request(methode, adresse(chemin), headers=entetes, timeout=timeout, **kwargs)
    except requests.RequestException:
        raise ErreurApi("تعذر الاتصال بالخادم. تأكد من الشبكة وعنوان الحاسوب.") from None
    try:
        donnees = reponse.json()
    except ValueError:
        donnees = {}
    if not isinstance(donnees, dict):
        donnees = {}
    if reponse.status_code == 401:
        if connexion:
            raise ErreurApi("اسم المستخدم أو كلمة المرور غير صحيحة.")
        raise ErreurApi("انتهت صلاحية الدخول. سجّل الدخول من جديد.", expire=True)
    if reponse.status_code >= 400:
        message = donnees.get("message") or {403: "هذه العملية غير متاحة لحسابك.", 404: "غير موجود."}.get(
            reponse.status_code, f"خطأ في الخادم ({reponse.status_code}).")
        raise ErreurApi(message, erreurs=donnees.get("erreurs"))
    return donnees


def _get(token, chemin, **params):
    return _appel("GET", chemin, token, params={k: v for k, v in params.items() if v not in (None, "")})


def _post(token, chemin, donnees=None):
    return _appel("POST", chemin, token, json=donnees or {})


TYPES = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
         "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def _envoyer(token, chemin, champs, nom_champ, nom, contenu):
    """POST avec un fichier (multipart): photo، وثيقة، ولا Excel. كياخد الوقت (التحليل ديال الوجه)."""
    type_fichier = TYPES.get(nom.rsplit(".", 1)[-1].lower(), "application/octet-stream")
    return _appel("POST", chemin, token, timeout=60, data=champs, files={nom_champ: (nom, contenu, type_fichier)})


# ---------------------------------------------------------------- الدخول والجديد
def connexion(username, password):
    return _appel("POST", "/api/connexion/", connexion=True, json={"username": username, "password": password})


def compteurs(token):
    """الجديد: الإدارة {demandes, justificatifs, absences_profs, mesures, profs}، الأستاذ {decisions, alertes}،
    ولي الأمر {notifications}."""
    return _get(token, "/api/app/compteurs/")


def porte_ouvrir(token):
    """v7: «فتح الباب» (الإدارة والأستاذ) → {id, en_ligne, message}."""
    return _post(token, "/api/app/porte/ouvrir/", {})


def porte_etat(token, id_ouverture):
    """{etat: attente | ouverte | expiree}."""
    return _get(token, f"/api/app/porte/ouvrir/{id_ouverture}/")


def changer_mot_de_passe(token, valeurs):
    """{old_password, new_password1, new_password2} → {token (الجديد), message}. كل حساب."""
    return _post(token, "/api/app/mot-de-passe/", valeurs)


# ---------------------------------------------------------------- الإدارة
def tableau(token):
    return _get(token, "/api/app/tableau/")


def demandes(token, statut=None, jour=None):
    """طلبات الباب ديال نهار (اليوم إلا ما كانش jour). statut: en_attente، accepte، refuse، ولا الكل."""
    return _get(token, "/api/demandes/", statut=statut, date=jour)


def decider(token, id_demande, decision):
    """decision: "accepter" ولا "refuser"."""
    return _post(token, f"/api/demandes/{id_demande}/{decision}/")


def eleves(token, q="", classe="", bloques=False):
    return _get(token, "/api/app/eleves/", q=q, classe=classe, bloques="1" if bloques else "")


def eleve(token, id_eleve):
    return _get(token, f"/api/app/eleves/{id_eleve}/")


def enregistrer_eleve(token, donnees, id_eleve=None):
    return _post(token, f"/api/app/eleves/{id_eleve}/" if id_eleve else "/api/app/eleves/", donnees)


def supprimer_eleve(token, id_eleve):
    return _post(token, f"/api/app/eleves/{id_eleve}/supprimer/")


def debloquer(token, id_eleve):
    return _post(token, f"/api/app/eleves/{id_eleve}/debloquer/")


def importer_massar(token, nom, contenu, classe=""):
    return _envoyer(token, "/api/app/eleves/importer/", {"classe": classe}, "fichier", nom, contenu)


def classes_admin(token):
    return _get(token, "/api/app/classes/")


def ajouter_classe(token, niveau, nom):
    return _post(token, "/api/app/classes/", {"niveau": niveau, "nom": nom})


def classe_admin(token, id_classe):
    return _get(token, f"/api/app/classes/{id_classe}/")


def numeroter(token, id_classe):
    """«ترقيم تلقائي»: أرقام البصمات للتلاميذ اللي ما عندهمش."""
    return _post(token, f"/api/app/classes/{id_classe}/empreintes/")


def profs(token):
    return _get(token, "/api/app/profs/")["profs"]


def enregistrer_prof(token, donnees, id_prof=None):
    return _post(token, f"/api/app/profs/{id_prof}/" if id_prof else "/api/app/profs/", donnees)


def emploi(token, classe=None):
    return _get(token, "/api/app/emploi/", classe=classe)


def ajouter_seance(token, donnees):
    return _post(token, "/api/app/emploi/", donnees)


def pointages(token, jour=None):
    return _get(token, "/api/app/pointages/", date=jour)


def rapports(token, mois=None):
    return _get(token, "/api/app/rapports/", mois=mois)


def parents(token):
    return _get(token, "/api/app/parents/")["parents"]


def enregistrer_parent(token, donnees, id_parent=None):
    return _post(token, f"/api/app/parents/{id_parent}/" if id_parent else "/api/app/parents/", donnees)


def justificatifs(token, statut="en_attente"):
    return _appel("GET", "/api/app/justificatifs/", token, params={"statut": statut})


def decider_justificatif(token, id_justificatif, decision, remarque=""):
    return _post(token, f"/api/app/justificatifs/{id_justificatif}/{decision}/", {"remarque": remarque})


# ---------------------------------------------------------------- مسطرة الغياب (v6)
def procedure(token, statut="a_faire", classe=None, eleve=None):
    """المراحل (a_faire، fait، tout) والتتبع ديال التلاميذ، بحال صفحة «مسطرة الغياب» فالموقع."""
    return _get(token, "/api/app/procedure/", statut=statut, classe=classe, eleve=eleve)


def mesure_fait(token, id_mesure, note=""):
    return _post(token, f"/api/app/procedure/{id_mesure}/fait/", {"note": note})


def rapport_absences(token, mois=None):
    """التقرير الشهري (mois = "2026-12")، مع رابط مؤقت للطباعة."""
    return _get(token, "/api/app/procedure/rapport/", mois=mois)


def absences_profs(token, statut="en_attente"):
    return _appel("GET", "/api/app/absences-profs/", token, params={"statut": statut})


def decider_absence(token, id_absence, decision, remarque=""):
    return _post(token, f"/api/app/absences-profs/{id_absence}/{decision}/", {"remarque": remarque})


def visages(token, voir=None):
    return _get(token, "/api/app/visages/", voir=voir)


def ajouter_visage(token, type_personne, id_personne, nom, contenu):
    """type_personne: "eleve" ولا "prof"."""
    return _envoyer(token, "/api/app/visages/ajouter/", {type_personne: id_personne}, "photo", nom, contenu)


def supprimer_visage(token, id_visage):
    return _post(token, f"/api/app/visages/{id_visage}/supprimer/")


def tester_visage(token, nom, contenu):
    return _envoyer(token, "/api/app/visages/tester/", {}, "photo", nom, contenu)


def lien_camera(token, type_personne, id_personne):
    """رابط صفحة الكاميرا (فالمتصفح ديال التيليفون، 15 دقيقة)."""
    return _get(token, "/api/app/visages/camera/", **{type_personne: id_personne})


def codes(token, voir=None):
    return _get(token, "/api/app/codes/", voir=voir)


def nouveau_code(token, id_eleve):
    return _post(token, f"/api/app/codes/{id_eleve}/nouveau/")


def nouveau_code_prof(token, id_prof):
    return _post(token, f"/api/app/codes/prof/{id_prof}/nouveau/")


# ---------------------------------------------------------------- حسابات الدخول (v5)
def identifiants(token, voir="parents", classe=None):
    """voir: profs / parents (classe: غير أولياء أمور تلاميذ هاد القسم). mot_de_passe = None: غير معروفة."""
    return _get(token, "/api/app/identifiants/", voir=voir, classe=classe)


def nouveau_identifiant(token, genre, id_personne):
    """genre: prof / parent. كترجع {mot_de_passe, username, impression, message}."""
    return _post(token, f"/api/app/identifiants/{genre}/{id_personne}/nouveau/")


def nouveaux_identifiants(token, voir, classe=None):
    return _post(token, "/api/app/identifiants/nouveaux/", {"voir": voir, "classe": classe or ""})


def lien_impression(token, voir, classe=None, ids=None):
    """الرابط المؤقت (15 دقيقة) ديال أوراق الدخول: كيتحل فالمتصفح وكيطبع."""
    return _get(token, "/api/app/identifiants/imprimer/", voir=voir, classe=classe,
                ids=",".join(str(i) for i in ids) if ids else None)["url"]


# ---------------------------------------------------------------- الإحصائيات، حضور الأساتذة، العطل (v5)
def statistiques(token):
    return _get(token, "/api/app/statistiques/")


def presence_profs(token, jour=None):
    return _get(token, "/api/app/presence-profs/", date=jour)


def vacances(token):
    return _get(token, "/api/app/vacances/")["vacances"]


def enregistrer_vacance(token, donnees, id_vacance=None):
    return _post(token, f"/api/app/vacances/{id_vacance}/" if id_vacance else "/api/app/vacances/", donnees)


def supprimer_vacance(token, id_vacance):
    return _post(token, f"/api/app/vacances/{id_vacance}/supprimer/")


# ---------------------------------------------------------------- الأستاذ
def classes(token):
    """الأقسام ديال الأستاذ مع الإحصائيات ديال الغياب."""
    return _get(token, "/api/classes/")["classes"]


def classe(token, id_classe):
    """قسم واحد: الإحصائيات واللائحة ديال التلاميذ."""
    return _get(token, f"/api/classes/{id_classe}/")


def prof_accueil(token):
    return _get(token, "/api/app/prof/")


def absences_prof(token):
    """{absences: الطلبات ديالو, alertes: الحصص اللي خاصو يبررها}."""
    return _get(token, "/api/app/prof/absences/")


def demander_absence(token, debut, fin, motif, nom, contenu):
    """debut و fin: "2026-12-21". الوثيقة ضرورية (بحال الموقع)."""
    return _envoyer(token, "/api/app/prof/absences/", {"date_debut": debut, "date_fin": fin, "motif": motif},
                    "fichier", nom, contenu)


# ---------------------------------------------------------------- ولي الأمر
def parent_accueil(token):
    return _get(token, "/api/app/parent/")


def notifications(token):
    """آخر الإشعارات (من بعد كيتحسبو تقراو)."""
    return _get(token, "/api/app/parent/notifications/")["notifications"]


def enfant(token, id_eleve):
    return _get(token, f"/api/app/parent/enfants/{id_eleve}/")


def envoyer_justificatif(token, id_eleve, motif, nom, contenu):
    return _envoyer(token, f"/api/app/parent/enfants/{id_eleve}/justificatif/", {"motif": motif}, "fichier", nom, contenu)


def historique_assistant(token):
    return _get(token, "/api/app/parent/assistant/")["historique"]


def assistant(token, message):
    return _appel("POST", "/api/app/parent/assistant/", token, timeout=90, json={"message": message})


def effacer_assistant(token):
    return _post(token, "/api/app/parent/assistant/", {"effacer": True})
