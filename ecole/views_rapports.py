from calendar import monthrange
from datetime import date, timedelta

from django.http import HttpResponse
from django.shortcuts import render
from django.utils.dates import MONTHS
from django.utils.translation import gettext as _
from openpyxl import Workbook

from .models import Classe, Pointage
from .outils import admin_requis
from .statistiques import absences_periode


def lignes_du_mois(mois):
    """سطر لكل قسم: [القسم، التأخرات، مجموع الدقائق، الغيابات]"""
    aujourdhui = date.today()
    annee = aujourdhui.year if mois <= aujourdhui.month else aujourdhui.year - 1
    debut = date(annee, mois, 1)
    fin = min(debut + timedelta(days=monthrange(annee, mois)[1]), aujourdhui)
    retards = Pointage.objects.filter(minutes_retard__gt=0, date_heure__year=annee, date_heure__month=mois)
    lignes = []
    for c in Classe.objects.all():
        r = retards.filter(eleve__classe=c)
        absences, _jours, _prevues = absences_periode(c, debut, fin)
        lignes.append([c.nom, r.count(), sum(p.minutes_retard for p in r), absences])
    return lignes


@admin_requis
def rapports(request):
    mois = int(request.GET.get("mois", date.today().month))
    lignes = lignes_du_mois(mois)
    return render(request, "rapports.html", {
        "lignes": lignes, "mois": mois, "mois_liste": MONTHS.items(),
        "total": sum(ligne[1] for ligne in lignes), "minutes": sum(ligne[2] for ligne in lignes),
        "absences": sum(ligne[3] for ligne in lignes),
    })


@admin_requis
def export_excel(request):
    mois = int(request.GET.get("mois", date.today().month))
    wb = Workbook()
    ws = wb.active
    ws.title = _("التأخرات")
    ws.sheet_view.rightToLeft = request.LANGUAGE_CODE == "ar"    # من اليمين لليسار بالعربية
    ws.append([_("القسم"), _("عدد التأخرات"), _("مجموع الدقائق"), _("ساعات الغياب")])
    for ligne in lignes_du_mois(mois):
        ws.append(ligne)
    reponse = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    reponse["Content-Disposition"] = f'attachment; filename="retards-{mois}.xlsx"'
    wb.save(reponse)
    return reponse
