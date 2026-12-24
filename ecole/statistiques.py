"""الإحصائيات ديال الغياب بالساعات: كل حصة فاتت التلميذ كتحسب بعدد الساعات ديالها.
الحصة فاتتو إلا ما حطش صبعو داك النهار، ولا وصل للباب من بعد ما سالات الحصة."""
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.db.models import Count

from .models import AbsenceProf, Eleve, Horaire, Pointage, PointageProf, Vacance
from .presence_profs import arrivee


def debut_annee(jour):
    """أول نهار فالموسم الدراسي (فاتح شتنبر)."""
    return date(jour.year if jour.month >= 9 else jour.year - 1, 9, 1)


def en_heures(minutes):
    """120 -> 2 ، 90 -> 1.5"""
    return minutes // 60 if minutes % 60 == 0 else round(minutes / 60, 1)


def seances_du_jour(classe, debut, fin):
    """{نهار: [(بداية, نهاية, دقائق), ...]} للأيام (من debut حتى قبل fin) اللي المؤسسة كانت محلولة فيهم
    (شي واحد حط صبعو) والقسم عندو فيهم حصص. الحصة اللي ما جاش ليها الأستاذ (ما حلش الباب، بمبرر ولا بلا مبرر)
    ما كتحسبش: الباب ما تحلش، إذن التلاميذ ما كيتسجلوش غائبين."""
    horaires = {}
    for jour, d, f, prof in Horaire.objects.filter(classe=classe).values_list("jour", "debut", "fin", "prof_id"):
        horaires.setdefault(jour, []).append((d, f, prof))
    ouverts = set(Pointage.objects.filter(date_heure__date__gte=debut, date_heure__date__lt=fin)
                  .values_list("date_heure__date", flat=True))
    absences = list(AbsenceProf.objects.filter(statut="accepte", date_debut__lt=fin, date_fin__gte=debut)
                    .values_list("prof_id", "date_debut", "date_fin"))
    vacances = list(Vacance.objects.filter(date_debut__lt=fin, date_fin__gte=debut).values_list("date_debut", "date_fin"))
    profs = {}                                              # {(prof, نهار): [ساعات الدخول]}
    for p_id, dh in PointageProf.objects.filter(date_heure__date__gte=debut, date_heure__date__lt=fin) \
            .values_list("prof_id", "date_heure"):
        profs.setdefault((p_id, dh.date()), []).append(dh.time())
    resultat = {}
    for j in sorted(ouverts):
        if any(d <= j <= f for d, f in vacances):          # عطلة: ما كاينش قراية
            continue
        seances = [(d, f, (datetime.combine(j, f) - datetime.combine(j, d)).seconds // 60)
                   for d, f, prof in sorted(horaires.get(j.isoweekday(), []))
                   if prof is None or not (any(a == prof and dd <= j <= ff for a, dd, ff in absences)
                                           or arrivee(_H(d, f), profs.get((prof, j), [])) is None)]
        if seances:
            resultat[j] = seances
    return resultat


class _H:
    """حصة صغيرة (بداية/نهاية) باش نستعملو arrivee بلا ما نجيبو Horaire."""
    def __init__(self, debut, fin):
        self.debut, self.fin = debut, fin


def jours_de_cours(classe, debut, fin):
    """الأيام (من debut حتى قبل fin) اللي قرا فيهم القسم."""
    return sorted(seances_du_jour(classe, debut, fin))


def minutes_absence(seances, arrivee):
    """الدقائق اللي فاتو التلميذ فنهار: كاع الحصص إلا ما جاش، ولا الحصص اللي سالاو قبل ما يوصل."""
    return sum(m for d, f, m in seances if arrivee is None or f <= arrivee)


def heures_par_eleve(classe, debut, fin, eleves=None):
    """{eleve_id: {نهار: دقائق الغياب}} (غير الأيام اللي فيهم غياب) + السيانسات ديال كل نهار."""
    seances = seances_du_jour(classe, debut, fin)
    eleves = eleves if eleves is not None else list(Eleve.objects.filter(classe=classe))
    arrivees = {}
    for e_id, dh in (Pointage.objects.filter(eleve__in=eleves, date_heure__date__in=list(seances))
                     .order_by("date_heure").values_list("eleve_id", "date_heure")):
        arrivees.setdefault((e_id, dh.date()), dh.time())     # أول دخول فالنهار
    resultat = {}
    for e in eleves:
        jours = {}
        for j, s in seances.items():
            m = minutes_absence(s, arrivees.get((e.pk, j)))
            if m:
                jours[j] = m
        resultat[e.pk] = jours
    return resultat, seances


def absences_detail(eleve, debut, fin):
    """[(نهار, ساعات الغياب)] ديال تلميذ واحد."""
    from .demo import absences_detail as detail_demo        # v10: وضع العرض (المسابقة)
    demo_jours = detail_demo(eleve)
    if demo_jours is not None:
        return [(j, h) for j, h in demo_jours if debut <= j <= fin]
    jours = heures_par_eleve(eleve.classe, debut, fin, [eleve])[0][eleve.pk]
    return [(j, en_heures(m)) for j, m in sorted(jours.items())]


MIDI = time(13)


def details_absences(eleve, debut, fin):
    """التفاصيل ديال كل نهار غياب (للإنذار): النهار، الساعات، الأوقات (08:00-11:00)،
    والنوع: complet (نهار كامل)، matin / apres_midi (نص نهار كامل)، ولا partiel."""
    seances = seances_du_jour(eleve.classe, debut, fin)
    arrivees = {}
    for dh in (Pointage.objects.filter(eleve=eleve, date_heure__date__in=list(seances))
               .order_by("date_heure").values_list("date_heure", flat=True)):
        arrivees.setdefault(dh.date(), dh.time())
    resultat = []
    for j, s in sorted(seances.items()):
        arrivee = arrivees.get(j)
        ratees = [(d, f, m) for d, f, m in s if arrivee is None or f <= arrivee]
        if not ratees:
            continue
        plages = []                                   # الحصص المتتابعين كيتجمعو: 08-09 + 09-10 = 08-10
        for d, f, _m in ratees:
            if plages and plages[-1][1] == d:
                plages[-1][1] = f
            else:
                plages.append([d, f])
        matin = [x for x in s if x[0] < MIDI]
        soir = [x for x in s if x[0] >= MIDI]
        if len(ratees) == len(s):
            genre = "complet"
        elif matin and ratees == matin:
            genre = "matin"
        elif soir and ratees == soir:
            genre = "apres_midi"
        else:
            genre = "partiel"
        resultat.append({"jour": j, "heures": en_heures(sum(m for _d, _f, m in ratees)),
                         "plages": [(d.strftime("%H:%M"), f.strftime("%H:%M")) for d, f in plages],
                         "genre": genre})
    return resultat


def jours_absence(eleve, debut, fin):
    """الأيام (من debut حتى قبل fin) اللي فاتو فيهم التلميذ شي حصة."""
    return [j for j, _h in absences_detail(eleve, debut, fin)]


def absences_annee(classe, aujourdhui=None):
    """{eleve: ساعات الغياب} اللي كتحسب للمنع: من absences_depuis حتى البارح."""
    aujourdhui = aujourdhui or date.today()
    eleves = list(Eleve.objects.filter(classe=classe).order_by("nom", "prenom"))
    par_eleve, _s = heures_par_eleve(classe, debut_annee(aujourdhui), aujourdhui, eleves)
    return {e: en_heures(sum(m for j, m in par_eleve[e.pk].items() if j >= e.absences_depuis)) for e in eleves}


def absences_eleve(eleve, aujourdhui=None):
    """ساعات الغياب ديال تلميذ واحد (للباب)."""
    aujourdhui = aujourdhui or date.today()
    debut = max(debut_annee(aujourdhui), eleve.absences_depuis)
    reelles = en_heures(sum(heures_par_eleve(eleve.classe, debut, aujourdhui, [eleve])[0][eleve.pk].values()))
    from .demo import absences as absences_demo      # v10: وضع العرض (المسابقة)
    return absences_demo(eleve, reelles)


def absences_periode(classe, debut, fin):
    """(ساعات الغياب ديال القسم, عدد أيام الدراسة, الساعات المبرمجة لكل تلميذ) بين debut و fin (بلا fin)."""
    par_eleve, seances = heures_par_eleve(classe, debut, fin)
    total = sum(m for jours in par_eleve.values() for m in jours.values())
    prevues = sum(m for s in seances.values() for _d, _f, m in s)
    return en_heures(total), len(seances), en_heures(prevues)


def bloque(nb_absences):
    return nb_absences >= settings.ABSENCES_MAX


def derniere_seance(classe, aujourdhui=None):
    """آخر نهار قبل اليوم قرا فيه القسم (البارح، ولا الجمعة إلا كنا نهار الإثنين...)."""
    aujourdhui = aujourdhui or date.today()
    jours = jours_de_cours(classe, aujourdhui - timedelta(days=14), aujourdhui)
    return jours[-1] if jours else None


def absents_du_jour(classe, jour):
    presents = set(Pointage.objects.filter(eleve__classe=classe, date_heure__date=jour)
                   .values_list("eleve_id", flat=True))
    return [e for e in Eleve.objects.filter(classe=classe).order_by("nom", "prenom") if e.pk not in presents]


def statistiques(classe, avec_eleves=False, aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    debut = aujourdhui - timedelta(days=30)                 # آخر 30 يوم (كيتسمى «mois» فالـ API)
    eleves = list(Eleve.objects.filter(classe=classe).order_by("nom", "prenom"))
    # اليوم ما كيتحسبش: مازال ما سالاش
    par_eleve, seances = heures_par_eleve(classe, debut, aujourdhui, eleves)
    jours = sorted(seances)
    absences = {e.pk: en_heures(sum(par_eleve[e.pk].values())) for e in eleves}
    retards = dict(Pointage.objects.filter(eleve__classe=classe, minutes_retard__gt=0,
                                           date_heure__date__gte=debut, date_heure__date__lte=aujourdhui)
                   .values_list("eleve_id").annotate(n=Count("id")))

    cours = Horaire.objects.filter(classe=classe, jour=aujourdhui.isoweekday()).exists()
    entrees = {}
    for p in Pointage.objects.filter(eleve__classe=classe, date_heure__date=aujourdhui).order_by("date_heure"):
        entrees.setdefault(p.eleve_id, p)                   # أول دخول ديال النهار

    veille = derniere_seance(classe, aujourdhui)
    total = sum(m for s in seances.values() for _d, _f, m in s) / 60 * len(eleves)   # الساعات المبرمجة
    nb_absences = en_heures(sum(m for j in par_eleve.values() for m in j.values()))
    resultat = {
        "id": classe.pk,
        "nom": classe.nom,
        "eleves": len(eleves),
        "aujourdhui": {
            "cours": cours,
            "presents": len(entrees),
            "absents": len(eleves) - len(entrees),
            "retards": sum(1 for p in entrees.values() if p.minutes_retard),
        },
        "mois": {
            "jours": len(jours),
            "absences": nb_absences,
            "taux": round(100 * nb_absences / total, 1) if total else 0,
        },
        "veille": {
            "date": veille,                                 # فالـ JSON كيولي "2026-10-26"
            "absents": [str(e) for e in absents_du_jour(classe, veille)] if veille else [],
        },
    }
    if avec_eleves:
        annee = absences_annee(classe, aujourdhui)

        def etat(e):
            p = entrees.get(e.pk)
            if p:
                return "retard" if p.minutes_retard else "present"
            return "absent" if cours else "sans_cours"

        resultat["liste"] = sorted(
            ({"id": e.pk, "nom": str(e), "aujourdhui": etat(e), "absences": absences[e.pk],
              "retards": retards.get(e.pk, 0), "absences_annee": annee[e], "bloque": bloque(annee[e])}
             for e in eleves),
            key=lambda x: -x["absences"])                    # الأكثر غياباً هوما الأولين
    return resultat
