from datetime import date

from django.shortcuts import render

from .models import Pointage
from .outils import admin_requis


@admin_requis
def pointages(request):
    jour = request.GET.get("date") or date.today().isoformat()
    liste = Pointage.objects.filter(date_heure__date=jour).select_related("eleve__classe")
    return render(request, "pointages.html", {
        "pointages": liste, "jour": jour,
        "nb_retards": liste.filter(minutes_retard__gt=0).count(),
    })
