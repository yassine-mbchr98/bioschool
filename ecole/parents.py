"""أولياء الأمور: الإشعارات ديال الغياب، والمبرر ملي كيوصل التلميذ لـ ABSENCES_MAX ساعات غياب."""
from datetime import date, timedelta

from django.utils import timezone

from .models import DemandeRetard, Horaire, Justificatif, Notification, Pointage
from .statistiques import absences_detail, absences_eleve, bloque

JOURS_NOTIFIES = 30       # ملي كيتصاوب الحساب، ما كنصيفطوش إشعارات على الغياب القديم بزاف


def justificatif_requis(eleve, aujourdhui=None):
    """واش خاص ولي الأمر يصيفط مبرر؟ (وصل للحد، وما كاينش مبرر فالانتظار ولا مقبول لهاد العداد)."""
    if not bloque(absences_eleve(eleve, aujourdhui)):
        return False
    return not Justificatif.objects.filter(eleve=eleve, depuis=eleve.absences_depuis,
                                           statut__in=["en_attente", "accepte"]).exists()


def notifier_porte(eleve, type, moment, minutes=0, depuis=None):
    """إشعار لكل أولياء الأمور ديال التلميذ على اللي وقع فالباب (دخول، تأخر، منع، إنذار، رفض)."""
    for parent in eleve.parents.all():
        Notification.objects.update_or_create(
            parent=parent, eleve=eleve, type=type, jour=moment.date(), absence_prof=None,
            defaults={"heure": moment.time().replace(second=0, microsecond=0), "minutes": minutes,
                      "depuis": depuis, "lu": False})


def etat_justificatif(eleve):
    """حالة المبرر ديال العداد الحالي: non_envoye، en_attente، accepte ولا refuse."""
    j = Justificatif.objects.filter(eleve=eleve, depuis=eleve.absences_depuis).order_by("-envoye_le").first()
    return j.statut if j else "non_envoye"


def mettre_a_jour_notifications(parent, aujourdhui=None):
    """كيزيد الإشعارات اللي ناقصين. الغياب كيتحسب غير من بعد ما يسالي النهار (اليوم ما كيتحسبش)."""
    aujourdhui = aujourdhui or date.today()
    for eleve in parent.enfants.select_related("classe"):
        # الأيام اللي دخلو فشي إنذار (عندهم التفاصيل فالإنذار) ما كنعاودوش نصيفطو عليهم إشعار
        couverts = list(Notification.objects.filter(parent=parent, eleve=eleve, type__in=["avertissement", "bloque"],
                                                    depuis__isnull=False).values_list("depuis", "jour"))
        for jour, heures in absences_detail(eleve, aujourdhui - timedelta(days=JOURS_NOTIFIES), aujourdhui):
            if any(d <= jour <= f for d, f in couverts):
                continue
            n, cree = Notification.objects.get_or_create(parent=parent, eleve=eleve, type="absence", jour=jour,
                                                         defaults={"minutes": round(heures)})
            if not cree and n.minutes != round(heures):          # تبدل عدد الساعات (مثلاً وصل من بعد)
                n.minutes = round(heures)
                n.save(update_fields=["minutes"])
        deja_bloque = Notification.objects.filter(parent=parent, eleve=eleve, type="bloque",
                                                  depuis=eleve.absences_depuis).exists()   # فيه طلب المبرر
        if justificatif_requis(eleve, aujourdhui) and not deja_bloque:
            Notification.objects.get_or_create(parent=parent, eleve=eleve, type="justificatif",
                                               jour=eleve.absences_depuis)


def decider_justificatif(justificatif, accepte, utilisateur, remarque=""):
    """الإدارة كتقبل ولا كترفض المبرر. القبول كيرجع العداد ديال الغياب لصفر (الباب كيتحل من جديد)."""
    if justificatif.statut != "en_attente":
        return justificatif
    justificatif.statut = "accepte" if accepte else "refuse"
    justificatif.remarque = remarque
    justificatif.traite_par = utilisateur
    justificatif.traite_le = timezone.now()
    justificatif.save()
    eleve = justificatif.eleve
    if accepte:
        from .procedure_absences import annuler_si_justifie
        annuler_si_justifie(justificatif)          # الغياب ولى مبرر: المراحل اللي ما تداروش كيتحيدو
        eleve.absences_depuis = timezone.now().date()
        eleve.save(update_fields=["absences_depuis"])
        ouvrir_si_attend(eleve, utilisateur)
    for parent in eleve.parents.all():
        Notification.objects.update_or_create(parent=parent, eleve=eleve, jour=timezone.now().date(),
                                              type="justif_accepte" if accepte else "justif_refuse",
                                              defaults={"lu": False})
    return justificatif


ATTENTE_PORTE = timedelta(minutes=10)


def ouvrir_si_attend(eleve, utilisateur):
    """v10: المبرر تقبل والتلميذ واقف قدام الباب (ممنوع، كيتسنى من أقل من 10 دقائق): الباب كيتحل ليه دابا."""
    from .services import enregistrer_pointage
    maintenant = timezone.now()
    for d in DemandeRetard.objects.filter(eleve=eleve, type="absences", statut="en_attente",
                                          heure_arrivee__gte=maintenant - ATTENTE_PORTE):
        d.statut, d.traite_par, d.traite_le = "accepte", utilisateur, maintenant
        d.save(update_fields=["statut", "traite_par", "traite_le"])
        enregistrer_pointage(eleve, d.heure_arrivee, d.minutes_retard)
        notifier_porte(eleve, "retard" if d.minutes_retard else "entree", d.heure_arrivee, d.minutes_retard)


def etat_aujourdhui(eleve, aujourdhui):
    p = Pointage.objects.filter(eleve=eleve, date_heure__date=aujourdhui).order_by("date_heure").first()
    if p:
        return "retard" if p.minutes_retard else "present"
    if Horaire.objects.filter(classe=eleve.classe, jour=aujourdhui.isoweekday()).exists():
        return "pas_encore"
    return "sans_cours"
