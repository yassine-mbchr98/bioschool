"""غياب الأساتذة: الأقسام المعنية، وقرار الإدارة، والإشعارات ديال أولياء الأمور."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import AbsenceProf, Eleve, Horaire, Notification


def jours_semaine(debut, fin):
    """أيام الأسبوع (1 = الإثنين) اللي كتدخل بين debut و fin (بجوج)."""
    return {(debut + timedelta(days=i)).isoweekday() for i in range(min((fin - debut).days + 1, 7))}


def seances_concernees(absence):
    """الحصص ديال الأستاذ اللي كتطيح فالمدة ديال الغياب."""
    return (Horaire.objects.filter(prof=absence.prof, jour__in=jours_semaine(absence.date_debut, absence.date_fin))
            .select_related("classe"))


def chevauche(prof, debut, fin, exclure=None):
    """واش عند الأستاذ طلب آخر (فالانتظار ولا مقبول) كيتقاطع مع هاد المدة؟"""
    qs = AbsenceProf.objects.filter(prof=prof, statut__in=["en_attente", "accepte"],
                                    date_debut__lte=fin, date_fin__gte=debut)
    if exclure is not None:
        qs = qs.exclude(pk=exclure.pk)
    return qs.exists()


@transaction.atomic
def decider_absence(absence, accepte, utilisateur, remarque=""):
    """الإدارة كتقبل ولا كترفض. القبول كيصيفط إشعار لأولياء أمور التلاميذ اللي عندهم حصة مع الأستاذ فهاد المدة."""
    absence = AbsenceProf.objects.select_for_update().get(pk=absence.pk)
    if absence.statut != "en_attente":
        return absence
    absence.statut = "accepte" if accepte else "refuse"
    absence.remarque = remarque
    absence.traite_par = utilisateur
    absence.traite_le = timezone.now()
    absence.vu_par_prof = False
    absence.save()
    if accepte:
        classes = {s.classe_id for s in seances_concernees(absence)}
        for eleve in Eleve.objects.filter(classe_id__in=classes).prefetch_related("parents"):
            for parent in eleve.parents.all():
                Notification.objects.get_or_create(parent=parent, eleve=eleve, type="prof_absent",
                                                   jour=absence.date_debut, absence_prof=absence)
    return absence


def seances_manquees(absence, classe):
    """الحصص اللي غادي تفوت هاد القسم بسبب غياب الأستاذ: [(نهار, بداية, نهاية, المادة)].
    غير الأيام اللي عندو فيهم القراية مع هاد القسم."""
    par_jour = {}
    for h in Horaire.objects.filter(prof=absence.prof, classe=classe).order_by("debut"):
        par_jour.setdefault(h.jour, []).append(h)
    resultat, j = [], absence.date_debut
    while j <= absence.date_fin:
        for h in par_jour.get(j.isoweekday(), []):
            resultat.append((j, h.debut, h.fin, h.matiere))
        j += timedelta(days=1)
    return resultat


def matieres_absence(absence, classe):
    """المواد اللي كيقري هاد الأستاذ لهاد القسم (للإشعار)."""
    return sorted(set(Horaire.objects.filter(prof=absence.prof, classe=classe).values_list("matiere", flat=True)))
