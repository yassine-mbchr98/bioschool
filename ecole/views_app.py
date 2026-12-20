"""تطبيق الهاتف: الأساس. التوكن والأدوار، الجواب بـ JSON، الروابط المؤقتة ديال الملفات، والعدادات.
الإدارة فـ views_app_admin.py، والأستاذ وولي الأمر فـ views_app_espaces.py، والروابط فـ urls_app.py.
كل جواب بالعربية (التطبيق بالعربية)، والقواعد هي نفس القواعد ديال الموقع (نفس الفونكسيونات)."""
import json
import time
from datetime import date
from functools import wraps

from django.contrib.auth.models import User
from django.core import signing
from django.http import Http404, JsonResponse
from django.utils import translation
from django.utils.translation import gettext
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import (AbsenceProf, AlerteProf, Classe, DemandeRetard, Justificatif, MesureAbsence, Notification,
                     OuverturePorte)
from .porte import autorisation, demander, en_ligne, etat, historique, nom
from .presence_profs import alertes_a_justifier, verifier_si_besoin
from .procedure_absences import synchroniser_si_besoin
from .mot_de_passe import MotDePasseForm, changer, compter_echec, trop_d_essais
from .views_api import ARABE, creer_token, en_json, role, utilisateur

SEL_FICHIER = "bioschool-fichier"
DUREE_LIEN = 2 * 60 * 60          # الرابط ديال ملف (مبرر، وثيقة، صورة، Excel) صالح ساعتين
DUREE_IMPRESSION = 15 * 60       # الرابط ديال أوراق الدخول (فيها كلمات المرور): 15 دقيقة فقط


def repondre(donnees, status=200):
    return JsonResponse(donnees, status=status, json_dumps_params=ARABE)


def erreur(code, message, status=400):
    """خطأ: code للكود، و message للمستخدم (التطبيق كيبينها كما هي)."""
    return repondre({"erreur": code, "message": message}, status)


def api(*roles):
    """كل رابط ديال التطبيق: التوكن ضروري، والدور خاصو يكون من roles. من بعد request.user هو مول التوكن."""
    def decorateur(vue):
        @csrf_exempt                    # التطبيق ما عندوش CSRF: كيتعرف بالتوكن
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            with translation.override("ar"):
                user = utilisateur(request)
                if user is None or role(user) is None:
                    return erreur("token", gettext("انتهت صلاحية الدخول. سجّل الدخول من جديد."), 401)
                if role(user) not in roles:
                    return erreur("role", gettext("هذه الصفحة غير متاحة لحسابك."), 403)
                request.user = user
                return vue(request, *args, **kwargs)
        return enveloppe
    return decorateur


def donnees(request):
    """البيانات اللي صيفط التطبيق: JSON، ولا formulaire (مع ملف)."""
    if request.content_type == "application/json":
        try:
            d = json.loads(request.body or b"{}")
        except ValueError:
            return {}
        return d if isinstance(d, dict) else {}
    return request.POST


def formulaire_invalide(form):
    """الأخطاء ديال الفورم: كل خانة والأخطاء ديالها، والخطأ الأول فـ message."""
    erreurs = {champ: [str(m) for m in liste] for champ, liste in form.errors.items()}
    premier = next((liste[0] for liste in erreurs.values() if liste), gettext("تحقق من المعلومات."))
    return repondre({"erreur": "formulaire", "message": premier, "erreurs": erreurs}, 400)


def entier(valeur):
    """'12' → 12، وأي حاجة أخرى → None."""
    return int(valeur) if str(valeur).isdigit() else None


def jour_demande(request):
    """?date=2026-12-03 → date، اليوم إلا ما كانتش، ولا None إلا كانت غالطة."""
    try:
        return date.fromisoformat(request.GET["date"]) if request.GET.get("date") else date.today()
    except ValueError:
        return None


# ---------------------------------------------------------------- الملفات (روابط مؤقتة)
def lien(user, type_fichier, pk, **plus):
    """رابط مؤقت لملف: التيليفون كيحلو فالمتصفح بلا توكن. type_fichier: justificatif، absence، visage، rapport."""
    jeton = signing.dumps({"t": type_fichier, "pk": pk, "u": user.pk, **plus}, salt=SEL_FICHIER, compress=True)
    return f"/api/app/fichier/{jeton}/"


def lien_identifiants(user, voir, classe=None, ids=None):
    """رابط مؤقت (15 دقيقة) لصفحة الطباعة ديال أوراق الدخول: voir = profs / parents، classe، ids (لائحة)."""
    return lien(user, "identifiants", 0, voir=voir, classe=getattr(classe, "pk", classe) or "",
                ids=",".join(str(i) for i in ids or []), exp=int(time.time()) + DUREE_IMPRESSION)


@require_GET
def fichier(request, jeton):
    """الملف ديال رابط مؤقت. الشروط هي نفس الشروط ديال الموقع: كنعيطو للصفحة ديال الموقع بمول الرابط.
    الرابط هو الساروت ديالو (مؤقت)، إذن نقدرو نخليو أي صفحة تقراه (CORS): التطبيق فالمتصفح كيحتاجها للصور."""
    reponse = _fichier(request, jeton)
    reponse["Access-Control-Allow-Origin"] = "*"
    return reponse


def _fichier(request, jeton):
    from .identifiants import lire_ids
    from .views_espace_prof import fichier_absence_prof
    from .views_identifiants import page_fiches
    from .views_parents import fichier_justificatif
    from .views_procedure import courrier, rapport_mensuel
    from .views_rapports import export_excel
    from .views_visages import visage_photo

    try:
        d = signing.loads(jeton, salt=SEL_FICHIER, max_age=DUREE_LIEN)
    except signing.BadSignature:                  # غالط ولا فات الوقت ديالو
        raise Http404
    user = User.objects.filter(pk=d.get("u"), is_active=True).first()
    if user is None:
        raise Http404
    request.user = user
    with translation.override("ar"):
        request.LANGUAGE_CODE = "ar"
        if d.get("t") == "justificatif":
            return fichier_justificatif(request, d["pk"])
        if d.get("t") == "absence":
            return fichier_absence_prof(request, d["pk"])
        if d.get("t") == "visage" and user.is_staff:
            return visage_photo(request, d["pk"])
        if d.get("t") == "identifiants" and user.is_staff and time.time() <= d.get("exp", 0):
            classe = Classe.objects.filter(pk=d["classe"]).first() if str(d.get("classe", "")).isdigit() else None
            reponse = page_fiches(request, "profs" if d.get("voir") == "profs" else "parents", classe,
                                  lire_ids(d.get("ids")))
            reponse["Cache-Control"] = "no-store"                    # فيها كلمات المرور
            return reponse
        if d.get("t") == "rapport" and user.is_staff:
            request.GET = request.GET.copy()
            request.GET["mois"] = str(d.get("mois", date.today().month))
            return export_excel(request)
        if d.get("t") == "courrier" and user.is_staff:              # مسطرة الغياب: المراسلة (للطباعة)
            return courrier(request, d["pk"])
        if d.get("t") == "rapport_absences" and user.is_staff:      # مسطرة الغياب: التقرير الشهري (للطباعة)
            request.GET = request.GET.copy()
            request.GET["mois"] = str(d.get("mois", ""))
            return rapport_mensuel(request)
    raise Http404


# ---------------------------------------------------------------- كلمة المرور (كل حساب)
@api("admin", "prof", "parent")
@require_POST
def mot_de_passe(request):
    """old_password، new_password1، new_password2 (بحال الموقع). التيليفونات الأخرى كيخرجو،
    وهاد التيليفون كياخد توكن جديد (token) باش يبقى داخل."""
    if trop_d_essais(request.user):
        return erreur("essais", gettext("محاولات كثيرة بكلمة مرور خاطئة. حاول بعد 15 دقيقة."), 429)
    form = MotDePasseForm(request.user, donnees(request))
    if not form.is_valid():
        compter_echec(form)
        return formulaire_invalide(form)
    user = changer(form)
    return repondre({"token": creer_token(user), "message": gettext("تم تغيير كلمة المرور.")})


# ---------------------------------------------------------------- فتح الباب عن بعد (v7)
def infos_porte(user):
    """للشاشات: واش يقدر يحل الباب (ولا علاش لا)، واش الجهاز متصل، وآخر الفتحات (الإدارة)."""
    ok, raison = autorisation(user)
    d = {"autorise": ok, "raison": raison, "en_ligne": en_ligne()}
    if user.is_staff:
        d["historique"] = [{"nom": nom(o), "quand": o.cree_le.strftime("%d/%m %H:%M"), "etat": etat(o),
                            "source": str(o.get_source_display())} for o in historique()]
    return d


@api("admin", "prof")
@require_POST
def porte_ouvrir(request):
    """«فتح الباب»: الجهاز كياخد الأمر فـ 2 ثواني ويحل القفل 5 ثواني. التطبيق كيتبع /porte/ouvrir/<id>/."""
    ok, raison = autorisation(request.user)
    if not ok:
        return erreur("interdit", raison, 403)
    o = demander(request.user, "app")
    return repondre({"id": o.pk, "en_ligne": en_ligne(), "message": gettext("جاري فتح الباب...")}, 201)


@api("admin", "prof")
@require_GET
def porte_etat(request, pk):
    o = OuverturePorte.objects.filter(pk=pk, par=request.user).first()
    if o is None:
        return erreur("introuvable", gettext("غير موجود."), 404)
    return repondre({"etat": etat(o)})


# ---------------------------------------------------------------- العدادات (كل 10 ثواني)
@api("admin", "prof", "parent")
@require_GET
def compteurs(request):
    """الجديد: الإدارة (شكون قدام الباب، المبررات، غياب الأساتذة، مسطرة الغياب، الأساتذة اللي ما جاوش)،
    الأستاذ (القرارات، والحصص اللي خاصو يبررها)، ولي الأمر (الإشعارات)."""
    u = request.user
    if role(u) == "admin":
        from .views_presence_profs import alerte_json
        verifier_si_besoin()                     # واش شي أستاذ ما جاش لحصة ديالو؟ (بحال الموقع)
        attente = (DemandeRetard.objects.select_related("eleve__classe", "traite_par")
                   .filter(statut="en_attente", heure_arrivee__date=date.today()))
        synchroniser_si_besoin()                 # مسطرة الغياب (مرة فـ 10 دقائق، بحال الموقع)
        alertes = AlerteProf.objects.select_related("prof__user", "horaire__classe").filter(jour=date.today(), vu=False)
        return repondre({"demandes": [en_json(d) for d in attente],
                         "justificatifs": Justificatif.objects.filter(statut="en_attente").count(),
                         "absences_profs": AbsenceProf.objects.filter(statut="en_attente").count(),
                         "mesures": MesureAbsence.objects.filter(fait=False).count(),
                         "profs": [alerte_json(a) for a in alertes]})
    if role(u) == "prof":
        verifier_si_besoin()
        return repondre({"decisions": AbsenceProf.objects.filter(prof=u.professeur, vu_par_prof=False).count(),
                         "alertes": len(alertes_a_justifier(u.professeur))})       # خاصو يبرر فـ 24 ساعة
    return repondre({"notifications": Notification.objects.filter(parent=u.parent, lu=False).count()})
