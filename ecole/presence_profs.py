"""حضور الأساتذة: الأستاذ كيتسجل ملي كيحل الباب (البصمة، الرمز السري ولا الوجه).
إلا بدات الحصة وفاتت MARGE_PROF دقيقة والأستاذ ما حلش الباب، كيوصل إشعار للإدارة
ولأولياء أمور التلاميذ ديال داك القسم (مرة وحدة لكل حصة)، وللأستاذ باش يجي للإدارة ويبرر فـ 24 ساعة.
إلا ما تحل الباب حتى مرة هاد النهار (حتى أستاذ ما دخل)، النظام كيبقى طافي: لا إشعارات لا غياب."""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from .models import AbsenceProf, AlerteProf, Eleve, Horaire, Notification, PointageProf, Vacance

MARGE_PROF = timedelta(minutes=getattr(settings, "MARGE_PROF", 15))
DELAI_JUSTIF_PROF = timedelta(hours=getattr(settings, "DELAI_JUSTIF_PROF", 24))
MIDI = time(12, 30)          # الحصص ديال العشية: خاص الأستاذ يحل الباب من بعد 12:00 (رجع من الغدا)
DEBUT_ACHIA = time(12, 0)


def debut_fenetre(horaire):
    """من أي ساعة كيتحسب الدخول لهاد الحصة: الصباح كامل، ولا العشية من 12:00."""
    return time(0) if horaire.debut < MIDI else DEBUT_ACHIA


def arrivee(horaire, pointages):
    """أول ساعة دخل فيها الأستاذ لهاد الحصة (قبل ما تسالي)، ولا None. pointages: ساعات الدخول ديال النهار."""
    debut = debut_fenetre(horaire)
    return next((t for t in sorted(pointages) if debut <= t < horaire.fin), None)


def excuses(jour):
    """الأساتذة اللي عندهم غياب مقبول هاد النهار (أولياء الأمور ديجا عندهم الإشعار ديالو)."""
    return set(AbsenceProf.objects.filter(statut="accepte", date_debut__lte=jour, date_fin__gte=jour)
               .values_list("prof_id", flat=True))


def pointages_du_jour(jour):
    """{prof_id: [ساعات الدخول]} ديال هاد النهار."""
    resultat = {}
    for prof_id, dh in PointageProf.objects.filter(date_heure__date=jour).values_list("prof_id", "date_heure"):
        resultat.setdefault(prof_id, []).append(dh.time())
    return resultat


def entree_prof(prof, maintenant=None):
    """الأستاذ حل الباب: كنسجلو الحضور. إلا كان عندو إشعار ديال الغياب على حصة مازال ما سالاتش، كنكتبو فاش وصل."""
    maintenant = maintenant or timezone.now()
    if not PointageProf.objects.filter(prof=prof, date_heure__gte=maintenant - timedelta(minutes=2)).exists():
        PointageProf.objects.create(prof=prof, date_heure=maintenant)      # ما نسجلوش مرتين فدقيقتين
    for a in AlerteProf.objects.filter(prof=prof, jour=maintenant.date(), arrive_le=None).select_related("horaire"):
        if debut_fenetre(a.horaire) <= maintenant.time() < a.horaire.fin:
            a.arrive_le = maintenant.time().replace(second=0, microsecond=0)
            a.vu = False                                                     # الإدارة تشوف بلي وصل
            a.save(update_fields=["arrive_le", "vu"])
            Notification.objects.filter(alerte_prof=a).update(lu=False)


def verifier_absences_profs(maintenant=None):
    """كيقلب على الحصص اللي بدات (+ MARGE_PROF) والأستاذ ما جاش. كيرجع الإشعارات الجداد."""
    maintenant = maintenant or timezone.now()
    jour = maintenant.date()
    if Vacance.du_jour(jour):
        return []
    limite = (datetime.combine(jour, maintenant.time()) - MARGE_PROF).time()
    if (datetime.combine(jour, maintenant.time()) - MARGE_PROF).date() != jour:
        return []                                                            # قبل 00:15
    seances = list(Horaire.objects.filter(jour=jour.isoweekday(), prof__isnull=False, debut__lte=limite)
                   .exclude(alerteprof__jour=jour).select_related("classe", "prof"))
    if not seances:
        return []
    if not PointageProf.objects.filter(date_heure__date=jour).exists():
        return []                                    # الباب ما تحلش اليوم: النظام طافي
    absents_ok = excuses(jour)
    pointages = pointages_du_jour(jour)
    nouvelles = []
    for h in seances:
        if h.prof_id in absents_ok:
            continue
        # دخل قبل ما نشوفو (حتى ولو متأخر شوية، ولكن قبل limite): حاضر
        if arrivee(h, [t for t in pointages.get(h.prof_id, []) if t <= maintenant.time()]) is not None:
            continue
        with transaction.atomic():
            a, cree = AlerteProf.objects.get_or_create(horaire=h, jour=jour, defaults={"prof": h.prof})
            if not cree:
                continue
            for eleve in Eleve.objects.filter(classe=h.classe).prefetch_related("parents"):
                for parent in eleve.parents.all():
                    Notification.objects.get_or_create(parent=parent, eleve=eleve, type="prof_non_arrive",
                                                       jour=jour, alerte_prof=a)
        nouvelles.append(a)
    return nouvelles


def verifier_si_besoin(maintenant=None):
    """نفس الشي، ولكن مرة فالدقيقة على الأكثر (الصفحات ديال الإدارة كيسولو كل 3 ثواني)."""
    if cache.add("verif_absences_profs", 1, 60):
        verifier_absences_profs(maintenant)


def presence_du_jour(jour, maintenant=None):
    """الحصص ديال النهار مع الحالة ديال كل أستاذ: present، retard، absent، excuse، pas_encore، vacances."""
    maintenant = maintenant or timezone.now()
    vacance = Vacance.du_jour(jour)
    absents_ok = excuses(jour)
    pointages = pointages_du_jour(jour)
    alertes = {a.horaire_id: a for a in AlerteProf.objects.filter(jour=jour)}
    lignes = []
    for h in Horaire.objects.filter(jour=jour.isoweekday(), prof__isnull=False).select_related("classe", "prof__user"):
        t = arrivee(h, pointages.get(h.prof_id, []))
        debut = datetime.combine(jour, h.debut)
        if vacance:
            etat = "vacances"
        elif h.prof_id in absents_ok:
            etat = "excuse"
        elif t is not None:
            etat = "retard" if datetime.combine(jour, t) > debut + timedelta(minutes=settings.MARGE_ENTREE) else "present"
        elif debut + MARGE_PROF <= maintenant:
            etat = "absent"
        else:
            etat = "pas_encore"
        lignes.append({"seance": h, "arrivee": t, "etat": etat, "alerte": alertes.get(h.pk)})
    lignes.sort(key=lambda l: (l["seance"].debut, str(l["seance"].prof)))
    return lignes


def justification(alerte, maintenant=None):
    """واش برر الأستاذ هاد الغياب؟ كيرجع {etat, limite, demande, tardif}.
    etat: arrive (وصل من بعد)، accepte، en_attente، a_justifier (مازال فالأجل)، hors_delai (فات 24 ساعة)."""
    maintenant = maintenant or timezone.now()
    limite = alerte.cree_le + DELAI_JUSTIF_PROF
    demande = (AbsenceProf.objects.filter(prof_id=alerte.prof_id, date_debut__lte=alerte.jour, date_fin__gte=alerte.jour)
               .order_by("-envoye_le").first())
    if alerte.arrive_le:
        etat = "arrive"
    elif demande and demande.statut in ("accepte", "en_attente"):
        etat = demande.statut
    else:                                            # ما صيفطش، ولا الإدارة رفضات
        etat = "hors_delai" if maintenant > limite else "a_justifier"
    return {"etat": etat, "limite": limite, "demande": demande,
            "tardif": bool(demande and demande.envoye_le > limite)}


def alertes_a_justifier(prof, maintenant=None):
    """الحصص اللي غاب فيها الأستاذ وخاصو يبرر (آخر 30 يوم)."""
    maintenant = maintenant or timezone.now()
    resultat = []
    for a in (AlerteProf.objects.filter(prof=prof, arrive_le=None, jour__gte=maintenant.date() - timedelta(days=30))
              .select_related("horaire__classe").order_by("-jour", "horaire__debut")):
        a.justif = justification(a, maintenant)
        if a.justif["etat"] in ("a_justifier", "hors_delai"):
            resultat.append(a)
    return resultat
