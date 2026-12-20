from datetime import date

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from .models import AlerteProf, DemandeRetard
from .outils import admin_requis
from .parents import etat_justificatif
from .presence_profs import verifier_si_besoin
from .procedure_absences import synchroniser_si_besoin
from .views_presence_profs import alerte_json
from .services import decider

ARABE = {"ensure_ascii": False}


def en_json(d):
    return {
        "id": d.pk, "eleve": str(d.eleve), "classe": d.eleve.classe.nom, "type": d.type,
        "heure": d.heure_arrivee.strftime("%H:%M"), "minutes_retard": d.minutes_retard,
        "nb_absences": d.nb_absences, "statut": d.statut,
        "justificatif": etat_justificatif(d.eleve) if d.type == "absences" else "",
    }


@admin_requis
def demandes(request):
    """كل الطلبات ديال نهار: اللي كيتسناو، المقبولين والمرفوضين."""
    jour = request.GET.get("date") or date.today().isoformat()
    statut = request.GET.get("statut", "")
    du_jour = DemandeRetard.objects.select_related("eleve__classe", "traite_par").filter(heure_arrivee__date=jour)
    liste = du_jour.filter(statut=statut) if statut else du_jour
    return render(request, "demandes.html", {
        "liste": liste, "jour": jour, "statut": statut,
        "nb": {s: du_jour.filter(statut=s).count() for s in ("en_attente", "accepte", "refuse")},
    })


@admin_requis
@require_POST
def decider_demande(request, pk, decision):
    demande = get_object_or_404(DemandeRetard.objects.select_related("eleve__classe"), pk=pk)
    decider(demande, decision == "accepter", request.user)
    if request.headers.get("X-Requested-With") == "fetch":
        return JsonResponse(en_json(demande), json_dumps_params=ARABE)
    if demande.statut == "accepte":
        messages.success(request, gettext("تم قبول %(nom)s: الباب يُفتح.") % {"nom": demande.eleve})
    else:
        messages.warning(request, gettext("تم رفض %(nom)s: الباب يبقى مغلقاً.") % {"nom": demande.eleve})
    return redirect(request.POST.get("suivant") or "demandes")


@admin_requis
def notifications(request):
    """الصفحات ديال الإدارة كيسولو هنا كل 3 ثواني: واش كاين شي واحد واقف قدام الباب؟"""
    attente = (DemandeRetard.objects.select_related("eleve__classe")
               .filter(statut="en_attente", heure_arrivee__date=date.today()))
    verifier_si_besoin()                     # واش شي أستاذ ما جاش لحصة ديالو؟
    synchroniser_si_besoin()                 # مسطرة الغياب (مرة فـ 10 دقائق)
    profs = (AlerteProf.objects.select_related("prof__user", "horaire__classe")
             .filter(jour=date.today(), vu=False))
    return JsonResponse({"demandes": [en_json(d) for d in attente], "profs": [alerte_json(a) for a in profs]},
                        json_dumps_params=ARABE)
