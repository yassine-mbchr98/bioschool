"""الرمز السري (PIN): التلميذ كيدخل بيه فالباب إلا ما خدماتش البصمة ولا الوجه.
كل تلميذ عندو رمز من 6 أرقام (كيتعطى بوحدو). الإدارة كتشوفهم وكتطبعهم فصفحة «الرموز السرية»."""
import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Classe, Eleve, Professeur, nouveau_pin
from .outils import admin_requis
from .presence_profs import entree_prof
from .services import entree_eleve
from .views_appareil import ARABE, appareil_autorise


@admin_requis
def codes(request):
    """الرموز السرية ديال قسم (ولا ديال الأساتذة): الإدارة كتعطي لكل واحد الرمز ديالو (ولا كتطبع ورقة لكل واحد)."""
    classes = list(Classe.objects.all())
    voir = request.GET.get("voir", "")
    profs = voir == "profs"
    classe = None
    if profs:
        personnes = list(Professeur.objects.select_related("user").order_by("user__last_name", "user__first_name"))
    else:
        classe = next((c for c in classes if str(c.pk) == voir), classes[0] if classes else None)
        personnes = list(classe.eleve_set.order_by("nom", "prenom")) if classe else []
    for p in personnes:
        if not p.code_pin:           # بلا رمز (تزاد بطريقة خاصة): كياخد رمز دابا
            p.save()
    return render(request, "codes.html", {"classes": classes, "classe": classe, "profs": profs,
                                          "eleves": personnes})


def _nouveau_code(request, personne):
    personne.code_pin = nouveau_pin()
    personne.save(update_fields=["code_pin"])
    messages.success(request, gettext("رمز سري جديد لـ %(nom)s: %(pin)s") % {"nom": personne, "pin": personne.code_pin})
    suivant = request.POST.get("suivant", "")
    if url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        return redirect(suivant)
    return redirect("codes")


@admin_requis
@require_POST
def code_nouveau(request, pk):
    """رمز جديد لتلميذ (مثلاً عرفو تلميذ آخر)."""
    return _nouveau_code(request, get_object_or_404(Eleve, pk=pk))


@admin_requis
@require_POST
def code_nouveau_prof(request, pk):
    """رمز جديد لأستاذ."""
    return _nouveau_code(request, get_object_or_404(Professeur.objects.select_related("user"), pk=pk))


@csrf_exempt          # الجهاز ما عندوش CSRF: كيتعرف بالساروت X-Device-Key
@require_POST
def pin_appareil(request):
    """الباب: التلميذ كتب الرمز السري فشاشة التيليفون. الجواب بحال api/pointages (نفس القواعد)."""
    if not appareil_autorise(request):
        return JsonResponse({"ok": False, "erreur": "cle"}, status=403)
    try:
        pin = str(json.loads(request.body)["pin"]).strip()
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"ok": False, "erreur": "json"}, status=400)
    eleve = None
    if pin.isdigit() and len(pin) == 6:
        prof = Professeur.objects.select_related("user").filter(code_pin=pin).first()
        if prof:                                     # الأستاذ: الباب كيتحل ليه ديما (بحال البصمة)
            entree_prof(prof)
            return JsonResponse({"ok": True, "type": "prof", "action": "ouvrir", "nom": str(prof)},
                                json_dumps_params=ARABE)
        eleve = Eleve.objects.select_related("classe").filter(code_pin=pin).first()
    if eleve is None:
        return JsonResponse({"ok": False, "erreur": "pin_inconnu", "action": "refuse"}, status=404)
    r = entree_eleve(eleve)                          # فالوقت، متأخر، ولا ممنوع: بحال البصمة
    demande = r.get("demande")
    return JsonResponse({
        "ok": True,
        "type": "eleve",
        "action": r["action"],
        "eleve": str(eleve),
        "classe": eleve.classe.nom,
        "demande": demande.pk if demande else None,
        "minutes_retard": demande.minutes_retard if demande else 0,
        "absences": demande.nb_absences if demande else 0,
        "deja": r.get("deja", False),
        "raison": r.get("raison", ""),          # v8: action "prof": prof_absent ولا pas_de_seance
        "debut": r["seance"].debut.strftime("%H:%M") if r.get("seance") else "",
    }, status=201 if r.get("nouveau") else 200, json_dumps_params=ARABE)
