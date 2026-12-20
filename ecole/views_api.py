import json
from datetime import date

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core import signing
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Classe, DemandeRetard
from .services import decider as decider_demande
from .statistiques import statistiques

SEL = "bioschool-app"
DUREE = 60 * 60 * 24 * 30                 # التوكن صالح 30 يوم
ARABE = {"ensure_ascii": False}            # الأسماء العربية كيف هي


def creer_token(user):
    """التوكن ديال التطبيق: فيه بصمة ديال كلمة المرور. إلا تبدلات كلمة المرور (مولاها ولا الإدارة)،
    التوكنات القدام كيسالاو: التيليفونات الأخرى كيخرجو."""
    return signing.dumps({"id": user.pk, "h": user.get_session_auth_hash()}, salt=SEL)


def utilisateur(request):
    """المستخدم ديال التوكن (Authorization: Bearer ...)، ولا None."""
    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return None
    try:
        donnees = signing.loads(entete[7:], salt=SEL, max_age=DUREE)
    except signing.BadSignature:
        return None
    if not isinstance(donnees, dict):
        return None
    user = User.objects.filter(pk=donnees.get("id"), is_active=True).first()
    if user is None or not constant_time_compare(str(donnees.get("h", "")), user.get_session_auth_hash()):
        return None                     # كلمة المرور تبدلات من بعد هاد التوكن
    return user


def role(user):
    """admin (الإدارة)، prof (الأستاذ)، parent (ولي الأمر)، ولا None (حساب بلا فضاء)."""
    if user.is_staff:
        return "admin"
    if hasattr(user, "professeur"):
        return "prof"
    if hasattr(user, "parent"):
        return "parent"
    return None


def en_json(d):
    qui = d.traite_par
    return {
        "id": d.pk,
        "eleve": str(d.eleve),
        "classe": d.eleve.classe.nom,
        "heure": d.heure_arrivee.strftime("%H:%M"),
        "minutes_retard": d.minutes_retard,
        "type": d.type,                         # retard ولا absences
        "nb_absences": d.nb_absences,
        "statut": d.statut,
        "traite_par": (qui.get_full_name() or qui.username) if qui else "",
    }


@csrf_exempt
@require_POST
def connexion(request):
    try:
        d = json.loads(request.body)
        user = authenticate(username=d["username"], password=d["password"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"erreur": "json"}, status=400)
    if user is None or role(user) is None:
        return JsonResponse({"erreur": "identifiants"}, status=401)
    return JsonResponse({
        "token": creer_token(user),
        "role": role(user),
        "nom": user.get_full_name() or user.username,
    }, json_dumps_params=ARABE)


@require_GET
def demandes(request):                  # طلبات الباب: غير الإدارة. ?date=2026-12-03 (اليوم إلا ما كانتش)
    user = utilisateur(request)
    if user is None or role(user) is None:
        return JsonResponse({"erreur": "token"}, status=401)
    if role(user) != "admin":
        return JsonResponse({"erreur": "admin"}, status=403)
    try:
        jour = date.fromisoformat(request.GET["date"]) if request.GET.get("date") else date.today()
    except ValueError:
        return JsonResponse({"erreur": "date"}, status=400)
    du_jour = (DemandeRetard.objects.select_related("eleve__classe", "traite_par")
               .filter(heure_arrivee__date=jour).order_by("-heure_arrivee"))
    liste = du_jour.filter(statut=request.GET["statut"]) if request.GET.get("statut") else du_jour
    return JsonResponse({"demandes": [en_json(d) for d in liste], "date": jour.isoformat(),
                         "nb": {s: du_jour.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")}},
                        json_dumps_params=ARABE)


@csrf_exempt
@require_POST
def decider(request, pk, decision):
    user = utilisateur(request)
    if user is None or role(user) is None:
        return JsonResponse({"erreur": "token"}, status=401)
    if role(user) != "admin":
        return JsonResponse({"erreur": "admin"}, status=403)
    d = DemandeRetard.objects.select_related("eleve__classe").filter(pk=pk).first()
    if d is None:
        return JsonResponse({"erreur": "introuvable"}, status=404)
    decider_demande(d, decision == "accepter", user)     # القبول كيسجل الدخول وكيحل الباب
    return JsonResponse(en_json(d), json_dumps_params=ARABE)


def classes_de(user):
    """الأستاذ: الأقسام اللي عندو فاستعمال الزمن. الإدارة: كل الأقسام."""
    if role(user) == "admin":
        return Classe.objects.all()
    return Classe.objects.filter(horaire__prof=user.professeur).distinct()


@require_GET
def mes_classes(request):
    user = utilisateur(request)
    if user is None or role(user) is None:
        return JsonResponse({"erreur": "token"}, status=401)
    if role(user) not in ("admin", "prof"):
        return JsonResponse({"erreur": "prof"}, status=403)
    return JsonResponse({"classes": [statistiques(c) for c in classes_de(user)]}, json_dumps_params=ARABE)


@require_GET
def classe_detail(request, pk):
    user = utilisateur(request)
    if user is None or role(user) is None:
        return JsonResponse({"erreur": "token"}, status=401)
    if role(user) not in ("admin", "prof"):
        return JsonResponse({"erreur": "prof"}, status=403)
    classe = classes_de(user).filter(pk=pk).first()
    if classe is None:                  # ماشي القسم ديالو، ولا ما كاينش
        return JsonResponse({"erreur": "introuvable"}, status=404)
    return JsonResponse(statistiques(classe, avec_eleves=True), json_dumps_params=ARABE)
