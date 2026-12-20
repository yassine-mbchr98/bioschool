"""الإحصائيات بالمبيانات: نسبة الحضور، التأخر، الغياب بالساعات، وقت الوصول، وحضور الأساتذة."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from django.conf import settings
from django.shortcuts import render
from django.utils.dates import MONTHS
from django.utils.translation import gettext as _

from .models import Classe, Eleve, Justificatif, Pointage
from .outils import admin_requis
from .presence_profs import presence_du_jour
from .statistiques import debut_annee, en_heures, heures_par_eleve

MIN_ARRIVEE, MAX_ARRIVEE = -15, 10          # دقائق قبل/بعد بداية الحصة الأولى (المبيان ديال وقت الوصول)


def debut_semaine(j):
    return j - timedelta(days=j.weekday())


def donnees(aujourdhui):
    debut, fin = debut_annee(aujourdhui), aujourdhui          # حتى البارح (اليوم ما سالاش)
    classes = [c for c in Classe.objects.order_by("nom") if c.eleve_set.exists()]
    semaines = set()
    par_classe = {}                       # nom -> {semaine: [presents, prevus]}
    repartition = {}                      # nom -> Counter(a_l_heure, retard, absent)
    heures_mois = Counter()               # (annee, mois) -> دقائق الغياب
    par_eleve = {}                        # eleve -> دقائق
    arrivees = Counter()                  # دقائق بالنسبة لبداية الحصة الأولى
    retards_mois = Counter()
    for c in classes:
        eleves = list(Eleve.objects.filter(classe=c))
        absences, seances = heures_par_eleve(c, debut, fin, eleves)
        pointages = {}
        for p in Pointage.objects.filter(eleve__in=eleves, date_heure__date__in=list(seances)).order_by("date_heure"):
            pointages.setdefault((p.eleve_id, p.date_heure.date()), p)
        semaine_c = defaultdict(lambda: [0, 0])
        rep = Counter()
        for j, s in seances.items():
            sem = debut_semaine(j)
            semaines.add(sem)
            premiere = min(d for d, _f, _m in s)
            for e in eleves:
                semaine_c[sem][1] += 1
                p = pointages.get((e.pk, j))
                manque = absences[e.pk].get(j, 0)
                if p:
                    semaine_c[sem][0] += 1
                    m = (datetime.combine(j, p.date_heure.time()) - datetime.combine(j, premiere)).total_seconds() / 60
                    if m <= MAX_ARRIVEE:                       # اللي جا من بعد (فاتتو حصة) كيتحسب فالغياب
                        arrivees[max(MIN_ARRIVEE, min(MAX_ARRIVEE, int(m // 1)))] += 1
                if manque:
                    rep["absent"] += 1
                    heures_mois[(j.year, j.month)] += manque
                    par_eleve[e] = par_eleve.get(e, 0) + manque
                elif p and p.minutes_retard:
                    rep["retard"] += 1
                    retards_mois[(j.year, j.month)] += 1
                else:
                    rep["a_l_heure"] += 1
        par_classe[c.nom] = semaine_c
        repartition[c.nom] = rep

    semaines = sorted(semaines)
    mois = []
    j = debut.replace(day=1)
    while j <= fin:
        mois.append((j.year, j.month))
        j = (j + timedelta(days=32)).replace(day=1)

    # حضور الأساتذة فكل سيمانة: الحصص اللي جا فيهم الأستاذ / الحصص اللي كانو (بلا العطل والغياب المقبول)
    profs = defaultdict(lambda: [0, 0])
    for sem in semaines:
        for i in range(7):
            jour = sem + timedelta(days=i)
            if jour >= fin or jour < debut:
                continue
            for ligne in presence_du_jour(jour, datetime.combine(jour, datetime.max.time())):
                if ligne["etat"] in ("present", "retard", "absent"):
                    profs[sem][1] += 1
                    profs[sem][0] += ligne["etat"] != "absent"

    eleves_tries = sorted(par_eleve.items(), key=lambda x: -x[1])
    total = sum(sum(r.values()) for r in repartition.values())
    presents = sum(r["a_l_heure"] + r["retard"] for r in repartition.values())
    return {
        "kpi": {
            "taux": round(100 * presents / total, 1) if total else 0,
            "retards": sum(retards_mois.values()),
            "heures": en_heures(sum(heures_mois.values())),
            "justificatifs": Justificatif.objects.filter(statut="en_attente").count(),
        },
        "graphes": {
            "semaines": [s.strftime("%d/%m") for s in semaines],
            "classes": [{"nom": nom, "taux": [round(100 * v[0] / v[1], 1) if v[1] else None
                                                for v in (par_classe[nom].get(s, [0, 0]) for s in semaines)]}
                        for nom in par_classe],
            "repartition": {"classes": list(repartition),
                            "a_l_heure": [repartition[n]["a_l_heure"] for n in repartition],
                            "retard": [repartition[n]["retard"] for n in repartition],
                            "absent": [repartition[n]["absent"] for n in repartition]},
            "mois": [str(MONTHS[m]) for _a, m in mois],
            "heures_mois": [en_heures(heures_mois[m]) for m in mois],
            "retards_mois": [retards_mois[m] for m in mois],
            "arrivees": {"minutes": list(range(MIN_ARRIVEE, MAX_ARRIVEE + 1)),
                         "nombre": [arrivees[m] for m in range(MIN_ARRIVEE, MAX_ARRIVEE + 1)],
                         "marge": settings.MARGE_ENTREE},
            "eleves": {"noms": [f"{e} ({e.classe.nom})" for e, _m in eleves_tries],
                       "heures": [en_heures(m) for _e, m in eleves_tries]},
            "profs": [round(100 * v[0] / v[1], 1) if v[1] else None for v in (profs.get(s, [0, 0]) for s in semaines)],
        },
    }


@admin_requis
def statistiques_page(request):
    d = donnees(date.today())
    return render(request, "statistiques.html", {"kpi": d["kpi"], "graphes": d["graphes"]})
