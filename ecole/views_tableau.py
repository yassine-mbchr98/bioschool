from datetime import date, timedelta

from django.shortcuts import redirect, render

from .models import Classe, DemandeRetard, Eleve, Horaire, Pointage
from .outils import admin_requis
from .statistiques import absences_annee, absences_periode, bloque


def accueil(request):
    """/: الزوار كيشوفو صفحة الاستقبال، الأستاذ كيمشي لفضاءه، والإدارة للوحة التحكم."""
    if not request.user.is_authenticated:
        return render(request, "landing.html")
    if not request.user.is_staff and hasattr(request.user, "professeur"):
        return redirect("prof_accueil")
    if not request.user.is_staff and hasattr(request.user, "parent"):
        return redirect("parent_accueil")
    return tableau_de_bord(request)


def donnees_tableau(aujourdhui=None):
    """الأرقام ديال لوحة التحكم (الموقع والتطبيق كيستعملو نفس الحساب)."""
    aujourdhui = aujourdhui or date.today()
    entrees = Pointage.objects.filter(date_heure__date=aujourdhui)
    classes_du_jour = Horaire.objects.filter(jour=aujourdhui.isoweekday()).values("classe")
    attendus = Eleve.objects.filter(classe__in=classes_du_jour).count()
    presents = entrees.filter(eleve__classe__in=classes_du_jour).values("eleve").distinct().count()
    graphe = {"classes": [], "taux": []}                 # نسبة الغياب ديال آخر 30 يوم، لكل قسم
    for c in Classe.objects.all():
        absences, _jours, prevues = absences_periode(c, aujourdhui - timedelta(days=30), aujourdhui)
        total = prevues * c.eleve_set.count()             # الساعات المبرمجة لكل التلاميذ
        graphe["classes"].append(c.nom)
        graphe["taux"].append(round(100 * absences / total, 1) if total else 0)
    bloques = [(e, n) for c in Classe.objects.all() for e, n in absences_annee(c, aujourdhui).items() if bloque(n)]
    return {
        "aujourdhui": aujourdhui,
        "nb_eleves": Eleve.objects.count(),
        "nb_classes": Classe.objects.count(),
        "presents": entrees.values("eleve").distinct().count(),
        "pas_encore": max(attendus - presents, 0),
        "retards": entrees.filter(minutes_retard__gt=0).values("eleve").distinct().count(),
        "en_attente": DemandeRetard.objects.select_related("eleve__classe")
                                           .filter(statut="en_attente", heure_arrivee__date=aujourdhui),
        "derniers": entrees.select_related("eleve__classe")[:7],
        "bloques": sorted(bloques, key=lambda x: -x[1])[:6],
        "nb_bloques": len(bloques),
        "graphe": graphe,
    }


@admin_requis
def tableau_de_bord(request):
    return render(request, "dashboard.html", donnees_tableau())
