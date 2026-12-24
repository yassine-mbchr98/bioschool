"""القواعد ديال الباب: شكون يدخل، شكون يتسنى الإدارة، وشكون ممنوع."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from . import demo
from .models import DemandeRetard, Horaire, Notification, Pointage, PointageProf
from .parents import notifier_porte
from .presence_profs import arrivee
from .statistiques import absences_eleve, bloque

MARGE = timedelta(minutes=settings.MARGE_ENTREE)
AVANCE = timedelta(minutes=getattr(settings, "AVANCE_ENTREE", 15))   # التلميذ يقدر يجي 15 دقيقة قبل الحصة


def attendre_prof():
    """v8: النظام ما كيخدمش للتلاميذ حتى يدخل الأستاذ ديال الحصة (ATTENDRE_PROF = False باش توقفيها)."""
    return getattr(settings, "ATTENDRE_PROF", True)


def seance_pour_entree(classe, maintenant):
    """الحصة اللي جا ليها التلميذ: اللي دايرة دابا، ولا اللي غادي تبدا من هنا 15 دقيقة. None إلا ما كايناش."""
    return (Horaire.objects.filter(classe=classe, jour=maintenant.isoweekday(), debut__lte=(maintenant + AVANCE).time(),
                                   fin__gt=maintenant.time()).select_related("prof__user").order_by("debut").first())


def prof_present(seance, maintenant):
    """واش دخل الأستاذ ديال هاد الحصة (البصمة، الرمز ولا الوجه)؟ نفس القاعدة ديال «حضور الأساتذة»:
    الصباح: أي دخول فالصباح، والعشية: دخول من بعد 12:00."""
    heures = PointageProf.objects.filter(prof=seance.prof, date_heure__date=maintenant.date(),
                                         date_heure__lte=maintenant).values_list("date_heure", flat=True)
    return arrivee(seance, [h.time() for h in heures]) is not None


def seance_en_cours(classe, maintenant):
    """الحصة ديال القسم اللي فيها هاد الساعة، ولا None."""
    return Horaire.objects.filter(classe=classe, jour=maintenant.isoweekday(),
                                  debut__lte=maintenant.time(), fin__gt=maintenant.time()).first()


def minutes_retard(eleve, maintenant):
    """دقائق التأخر على بداية الحصة. 0 إلا كان فالوقت (الهامش) ولا ما كاينة حصة."""
    sc = demo.scenario(eleve)
    if sc is not None:                            # v10: وضع العرض (المسابقة)
        return demo.minutes_retard(sc)
    seance = seance_en_cours(eleve.classe, maintenant)
    if seance is None:
        return 0
    debut = maintenant.replace(hour=seance.debut.hour, minute=seance.debut.minute, second=0, microsecond=0)
    if maintenant <= debut + MARGE:
        return 0
    return int((maintenant - debut).total_seconds() // 60)


def enregistrer_pointage(eleve, maintenant=None, retard=None):
    """كيسجل الدخول ديال التلميذ (يعني الباب تحل ليه)."""
    maintenant = maintenant or timezone.now()
    if retard is None:
        retard = minutes_retard(eleve, maintenant)
    return Pointage.objects.create(eleve=eleve, date_heure=maintenant, minutes_retard=retard)


def entree_eleve(eleve, maintenant=None):
    """ملي كيحط تلميذ صبعو. كترجع action: ouvrir (يدخل)، attendre (متأخر)، bloque (غاب بزاف)، refuse،
    ولا prof (v8: الأستاذ مازال ما دخلش، ولا ما كايناش حصة دابا)."""
    maintenant = maintenant or timezone.now()
    demandes = DemandeRetard.objects.filter(eleve=eleve, heure_arrivee__date=maintenant.date())
    attente = demandes.filter(statut="en_attente").first()
    if attente and attente.type == "absences" and not bloque(absences_eleve(eleve, maintenant.date())):
        # v10: المبرر تقبل من بعد الطلب: الطلب القديم ما بقاش عندو معنى، والتلميذ كيدوز بالقواعد العادية
        attente.statut, attente.traite_le = "accepte", maintenant
        attente.save(update_fields=["statut", "traite_le"])
        attente = None
    if attente:                                   # عاود حط صبعو وهو كيتسنى: نفس الطلب
        return {"action": "attendre" if attente.type == "retard" else "bloque", "demande": attente}
    if demandes.filter(statut="refuse", traite_le__gte=maintenant - timedelta(minutes=10)).exists():
        return {"action": "refuse"}               # الإدارة رفضات دابا: ما نعاودوش نزعجوها
    if Pointage.objects.filter(eleve=eleve, date_heure__gte=maintenant - timedelta(minutes=2)).exists():
        return {"action": "ouvrir", "deja": True}  # دخل قبل شوية: ما نسجلوش مرتين
    if demo.scenario(eleve) is not None:          # v10: وضع العرض: حتى يدخل الأستاذ(ة) ديال العرض
        if attendre_prof() and not demo.prof_entre(maintenant):
            return {"action": "prof", "raison": "prof_absent"}
    elif attendre_prof():                         # v8: حتى يدخل الأستاذ (ولا ما كايناش حصة دابا)
        seance = seance_pour_entree(eleve.classe, maintenant)
        if seance is None:
            return {"action": "prof", "raison": "pas_de_seance"}
        if seance.prof_id and not prof_present(seance, maintenant):
            return {"action": "prof", "raison": "prof_absent", "seance": seance}

    nb = absences_eleve(eleve, maintenant.date())
    retard = minutes_retard(eleve, maintenant)
    if bloque(nb):                                # غاب 3 مرات: الباب ما كيتحلش، والإدارة كتقرر
        d = DemandeRetard.objects.create(eleve=eleve, type="absences", heure_arrivee=maintenant,
                                         minutes_retard=retard, nb_absences=round(nb))
        # إشعار واحد فيه التفاصيل كيعوض الإشعارات القدام ديال هاد الغياب (غياب، مبرر مطلوب)
        Notification.objects.filter(eleve=eleve, jour__gte=eleve.absences_depuis, jour__lte=maintenant.date(),
                                    type__in=["absence", "justificatif"]).delete()
        notifier_porte(eleve, "bloque", maintenant, round(nb), depuis=eleve.absences_depuis)
        return {"action": "bloque", "demande": d, "nouveau": True}
    if retard:                                    # متأخر: الضو الأصفر، والإدارة كتقرر
        d = DemandeRetard.objects.create(eleve=eleve, type="retard", heure_arrivee=maintenant,
                                         minutes_retard=retard, nb_absences=round(nb))
        return {"action": "attendre", "demande": d, "nouveau": True}
    notifier_porte(eleve, "entree", maintenant)
    return {"action": "ouvrir", "pointage": enregistrer_pointage(eleve, maintenant, 0), "nouveau": True}


def decider(demande, accepte, utilisateur):
    """الإدارة كتقبل ولا كترفض. القبول: الدخول كيتسجل، والممنوع كيرجع العداد ديالو لصفر."""
    if demande.statut != "en_attente":
        return demande
    demande.statut = "accepte" if accepte else "refuse"
    demande.traite_par = utilisateur
    demande.traite_le = timezone.now()
    demande.save()
    eleve = demande.eleve
    if accepte:
        enregistrer_pointage(eleve, demande.heure_arrivee, demande.minutes_retard)
        if demande.type == "absences":            # دخل ولكن بإنذار، والعداد كيرجع لصفر
            depuis = eleve.absences_depuis
            eleve.absences_depuis = timezone.now().date()
            eleve.save(update_fields=["absences_depuis"])
            # الإنذار كيعوض الإشعارات القدام ديال هاد الغياب (غياب، مبرر مطلوب، ممنوع): فيه التفاصيل ديالهم
            Notification.objects.filter(eleve=eleve, jour__gte=depuis, jour__lte=demande.heure_arrivee.date(),
                                        type__in=["absence", "justificatif", "bloque"]).delete()
            notifier_porte(eleve, "avertissement", demande.heure_arrivee, demande.nb_absences, depuis=depuis)
        else:
            notifier_porte(eleve, "retard", demande.heure_arrivee, demande.minutes_retard)
    else:
        notifier_porte(eleve, "entree_refusee", demande.heure_arrivee)
    return demande
