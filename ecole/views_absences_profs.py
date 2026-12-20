"""فضاء الإدارة: طلبات الغياب ديال الأساتذة (القبول ولا الرفض)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from .absences_profs import decider_absence, seances_concernees
from .models import AbsenceProf
from .outils import admin_requis


@admin_requis
def absences_profs(request):
    statut = request.GET.get("statut", "en_attente")
    tous = AbsenceProf.objects.select_related("prof__user", "traite_par")
    liste = list((tous.filter(statut=statut) if statut else tous)[:200])
    for a in liste:
        a.classes = sorted({s.classe.nom for s in seances_concernees(a)})
    return render(request, "absences_profs.html", {
        "liste": liste, "statut": statut,
        "nb": {s: tous.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")},
    })


@admin_requis
@require_POST
def decider_absence_prof(request, pk, decision):
    a = decider_absence(get_object_or_404(AbsenceProf, pk=pk), decision == "accepter", request.user,
                        request.POST.get("remarque", "")[:200])
    nom = a.prof
    if a.statut == "accepte":
        messages.success(request, gettext("تم قبول غياب %(nom)s، وأُرسل إشعار إلى الأستاذ وأولياء الأمور.") % {"nom": nom})
    else:
        messages.warning(request, gettext("تم رفض طلب غياب %(nom)s.") % {"nom": nom})
    return redirect(request.POST.get("suivant") or "absences_profs")
