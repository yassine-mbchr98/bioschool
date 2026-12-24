import json

from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import demo
from .models import DemandeRetard, Eleve, OuverturePorte, Professeur
from .porte import nom, noter_contact, prendre_commande
from .presence_profs import entree_prof
from .services import entree_eleve

ARABE = {"ensure_ascii": False}


def appareil_autorise(request):
    ok = request.headers.get("X-Device-Key") == settings.CLE_APPAREIL
    if ok:
        noter_contact()      # v10: أي سؤال من الجهاز (البصمة، قرار الإدارة، الوجه...) = الباب متصل
    return ok


@csrf_exempt          # الجهاز ما عندوش CSRF: كيتعرف بالساروت X-Device-Key
@require_POST
def pointage_appareil(request):
    """الجهاز كيصيفط رقم البصمة، و Django كيقول ليه شنو يدير."""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    try:
        empreinte_id = int(json.loads(request.body)["empreinte_id"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False, "erreur": "json"}, status=400)

    meme = Q(empreinte_id=empreinte_id) | Q(empreinte2_id=empreinte_id)      # v10: البصمة الأولى ولا الثانية
    prof = Professeur.objects.select_related("user").filter(meme).first()
    if prof:                                   # الأستاذ: الباب كيتحل ليه ديما، والحضور ديالو كيتسجل
        entree_prof(prof)
        return JsonResponse({"ok": True, "type": "prof", "action": "ouvrir", "nom": str(prof)},
                            json_dumps_params=ARABE)

    admin = demo.admin_par_empreinte(empreinte_id)
    if admin:                                  # v10: بصمة الإدارة: الباب كيتحل، وكيتسجل فسجل فتح الباب
        OuverturePorte.objects.create(par=admin, source="empreinte", executee_le=timezone.now())
        # type "prof": حتى البرنامج القديم ديال الجهاز كيحل الباب. role كيخلي البرنامج الجديد يكتب «الإدارة».
        return JsonResponse({"ok": True, "type": "prof", "role": "admin", "action": "ouvrir",
                             "nom": demo.nom_admin(admin)}, json_dumps_params=ARABE)

    eleve = Eleve.objects.select_related("classe").filter(meme).first()
    if eleve is None:
        return JsonResponse({"ok": False, "erreur": "inconnu", "action": "refuse"}, status=404)

    r = entree_eleve(eleve)
    demande = r.get("demande")
    return JsonResponse({
        "ok": True,
        "type": "eleve",
        "action": r["action"],                 # ouvrir، attendre (أصفر)، bloque (أحمر)، refuse
        "eleve": str(eleve),
        "classe": eleve.classe.nom,
        "demande": demande.pk if demande else None,
        "minutes_retard": demande.minutes_retard if demande else 0,
        "absences": demande.nb_absences if demande else 0,
        "deja": r.get("deja", False),
        "raison": r.get("raison", ""),          # v8: action "prof": prof_absent ولا pas_de_seance
        "debut": r["seance"].debut.strftime("%H:%M") if r.get("seance") else "",
    }, status=201 if r.get("nouveau") else 200, json_dumps_params=ARABE)


@require_GET
def etat_demande(request, pk):
    """الجهاز كيسول كل 2 ثواني: واش الإدارة قبلات ولا رفضات؟"""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    demande = DemandeRetard.objects.filter(pk=pk).first()
    if demande is None:
        return JsonResponse({"ok": False, "erreur": "introuvable"}, status=404)
    return JsonResponse({"ok": True, "statut": demande.statut})


@require_GET
def commande_porte(request):
    """v7: الجهاز كيسول كل 2 ثواني: واش شي أستاذ (ولا الإدارة) ضغط «فتح الباب» فالتطبيق ولا الموقع؟"""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    o = prendre_commande()
    if o is None:
        return JsonResponse({"ok": True, "ouvrir": False})
    return JsonResponse({"ok": True, "ouvrir": True, "par": nom(o)}, json_dumps_params=ARABE)
