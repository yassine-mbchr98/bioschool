"""بيانات تجريبية على التلاميذ الحقيقيين ديال أولياء الأمور الموجودين: حضور، تأخر، غياب بالساعات، ومنع.

    python manage.py donnees_demo            # كيعمر آخر 14 يوم + اليوم، مع الإشعارات
    python manage.py donnees_demo --effacer  # كيمسح هاد البيانات (غير لهاد التلاميذ وفهاد المدة)

الغياب كيتحسب بالساعات: الحصص اللي سالاو قبل ما يوصل التلميذ للباب (ولا كاع الحصص إلا ما جاش).
ما كيزيد حتى تلميذ ولا ولي أمر جديد. كيمسح البيانات القديمة ديال الديمو (DEMO / demo.parent) إلا كانو.
"""
import random
from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from django.core.files.base import ContentFile

from ecole.absences_profs import decider_absence
from ecole.models import AbsenceProf, DemandeRetard, Eleve, Horaire, Notification, Parent, Pointage, Professeur
from ecole.parents import mettre_a_jour_notifications
from ecole.services import decider, entree_eleve

JOURS_DEMO = 14

# ولي الأمر (username) -> (الغياب قبل اليوم, شنو وقع اليوم فالباب, نهار الإنذار)
# الغياب: [(النهار ISO: 1=الإثنين... , ساعة الوصول "HH:MM" ولا None = ما جاش كاع)] (آخر نهار بحالو فالمدة)
# اليوم: "present" / ("retard", دقائق) = تأخر والإدارة سمحات / ("attente", دقائق) = متأخر وكيتسنى قرار الإدارة
#        / "bloque" (كيتسنى، المبرر ما تصيفطش) / "avertissement" (تقبل بإنذار اليوم)
# نهار الإنذار (اختياري): نهار ISO قبل اليوم، تبلوكا فالباب والإدارة سمحات ليه بإنذار
SCENARIOS = {
    "parent.nourdine": ([(4, "15:00")], "bloque"),            # هاجر: الخميس وصلات 15:00 -> فاتوها 3 ساعات، ممنوعة
    "parent.afifi": ([], "present"),                           # عبدالمغيت: حاضر
    "parent.amari": ([(6, "11:00")], "avertissement"),         # رضا: السبت وصل 11:00 -> 3 ساعات، اليوم تقبل بإنذار
    "parent.maaroufi": ([], ("attente", 3)),                   # ريان: متأخر بـ 3 دقائق، كيتسنى قرار الإدارة
}

# غياب أستاذ مقبول: (username, من غدا +n يوم, حتى +n يوم, السبب). الإشعار كيوصل لأولياء أمور الأقسام اللي كيقري
# الإدريسي (الرياضيات) كيقري ريان (2APIC6) الثلاثاء والخميس؛ الأربعاء ما عندهمش القراية
ABSENCE_PROF = ("prof.idrissi", 1, 3, "مرض: شهادة طبية لمدة 3 أيام")
FICHIER_DEMO = "certificat_demo"


class Command(BaseCommand):
    help = "كيعمر الحضور والغياب (بالساعات) والتأخر للتلاميذ ديال أولياء الأمور الموجودين، مع الإشعارات."

    def add_arguments(self, parser):
        parser.add_argument("--effacer", action="store_true", help="مسح البيانات التجريبية فقط")

    @transaction.atomic
    def handle(self, *args, **opts):
        aujourdhui = date.today()
        debut = aujourdhui - timedelta(days=JOURS_DEMO)

        # النسخة القديمة: تلاميذ وأولياء أمور زدتهم أنا
        Eleve.objects.filter(cne__startswith="DEMO").delete()
        User.objects.filter(username__startswith="demo.parent").delete()

        parents = list(Parent.objects.filter(user__username__in=SCENARIOS).select_related("user"))
        eleves = {e: (SCENARIOS[p.user.username] + (None,))[:3]
                  for p in parents for e in p.enfants.select_related("classe")}
        self.effacer(eleves, debut, aujourdhui)
        if opts["effacer"]:
            self.stdout.write(self.style.SUCCESS("تمسحات البيانات التجريبية."))
            return

        rng = random.Random(2026)
        admin = User.objects.filter(is_staff=True).order_by("pk").first()
        jours = [debut + timedelta(days=i) for i in range(JOURS_DEMO)]

        for e, (absences, _cas, jour_avertissement) in eleves.items():
            seances = {}
            for h in Horaire.objects.filter(classe=e.classe).order_by("jour", "debut"):
                seances.setdefault(h.jour, h.debut)                 # أول حصة فالنهار
            # الوصول المتأخر (غياب جزئي) ولا الغياب الكامل: آخر نهار فالمدة كيوافق هاد النهار ديال السيمانة
            speciaux = {}
            for jour_iso, heure in absences:
                j = max(d for d in jours if d.isoweekday() == jour_iso)
                speciaux[j] = heure
            avert = max((d for d in jours if d.isoweekday() == jour_avertissement), default=None)
            for j in jours:
                if j.isoweekday() not in seances:
                    continue
                if j == avert:                                      # تبلوكا فالباب، والإدارة سمحات بإنذار
                    r = entree_eleve(e, datetime.combine(j, seances[j.isoweekday()]) - timedelta(minutes=5))
                    if r["action"] == "bloque":
                        decider(r["demande"], True, admin)
                    continue
                if j in speciaux:
                    if speciaux[j] is None:
                        continue                                    # ما جاش كاع
                    h, m = map(int, speciaux[j].split(":"))
                    Pointage.objects.create(eleve=e, date_heure=datetime.combine(j, time(h, m)), minutes_retard=0)
                else:
                    arrivee = datetime.combine(j, seances[j.isoweekday()]) - timedelta(
                        minutes=rng.randint(1, 12), seconds=rng.randint(0, 59))
                    Pointage.objects.create(eleve=e, date_heure=arrivee, minutes_retard=0)

        for p in parents:                       # الغيابات القديمة أولا، باش إشعارات اليوم يبانو الفوق
            mettre_a_jour_notifications(p, aujourdhui)
        self.aujourdhui(eleves, aujourdhui, admin, rng)
        self.absence_prof(aujourdhui, admin)
        self.resume(eleves, aujourdhui)

    def absence_prof(self, aujourdhui, admin):
        """الأستاذ صيفط طلب الغياب مع الشهادة، والإدارة قبلاتو: الإشعار كيوصل لأولياء الأمور."""
        username, de, a, motif = ABSENCE_PROF
        prof = Professeur.objects.filter(user__username=username).first()
        if prof is None:
            return
        absence = AbsenceProf(prof=prof, date_debut=aujourdhui + timedelta(days=de),
                              date_fin=aujourdhui + timedelta(days=a), motif=motif)
        absence.fichier.save(f"{FICHIER_DEMO}.pdf", ContentFile(b"%PDF-1.4\n% certificat medical (demo)\n"), save=False)
        absence.save()
        decider_absence(absence, True, admin, "")
        self.stdout.write(f"غياب الأستاذ {prof} من {absence.date_debut} إلى {absence.date_fin}: مقبول")

    def aujourdhui(self, eleves, aujourdhui, admin, rng):
        """اليوم: كيدوز من نفس المنطق ديال الباب (services) باش الإشعارات يوصلو لأولياء الأمور بحال الحقيقة."""
        for e, (_abs, cas, _avert) in eleves.items():
            h = Horaire.objects.filter(classe=e.classe, jour=aujourdhui.isoweekday()).order_by("debut").first()
            if h is None:
                continue
            entree = datetime.combine(aujourdhui, h.debut)
            if isinstance(cas, tuple):  # متأخر: كيتسنى قدام الباب (attente)، ولا الإدارة سمحات ليه (retard)
                genre, minutes = cas
                d = DemandeRetard.objects.create(eleve=e, type="retard", heure_arrivee=entree + timedelta(minutes=minutes),
                                                 minutes_retard=minutes)
                if genre == "retard":
                    decider(d, True, admin)
                continue
            r = entree_eleve(e, entree - timedelta(minutes=rng.randint(3, 8)))   # حط صبعو قبل الحصة
            if cas == "avertissement" and r["action"] == "bloque":
                decider(r["demande"], True, admin)                              # الإدارة سمحات ليه بإنذار

    def effacer(self, eleves, debut, aujourdhui):
        """كيمسح غير لهاد التلاميذ، وغير فالمدة ديال الديمو، وكيرجع العداد ديال الغياب لبداية المدة."""
        for a in AbsenceProf.objects.filter(fichier__contains=FICHIER_DEMO):   # غياب الأستاذ التجريبي
            a.fichier.delete(save=False)
            a.delete()
        for e in eleves:
            Pointage.objects.filter(eleve=e, date_heure__date__gte=debut, date_heure__date__lte=aujourdhui).delete()
            DemandeRetard.objects.filter(eleve=e, heure_arrivee__date__gte=debut,
                                         heure_arrivee__date__lte=aujourdhui).delete()
            Notification.objects.filter(eleve=e, jour__gte=debut, type__in=[
                "absence", "justificatif", "entree", "retard", "bloque", "avertissement", "entree_refusee"]).delete()
            e.absences_depuis = debut
            e.save(update_fields=["absences_depuis"])

    def resume(self, eleves, aujourdhui):
        from ecole.statistiques import absences_detail, absences_eleve
        for e in eleves:
            e.refresh_from_db()
            detail = absences_detail(e, aujourdhui - timedelta(days=JOURS_DEMO), aujourdhui)
            ret = Pointage.objects.filter(eleve=e, minutes_retard__gt=0).count()
            notifs = list(Notification.objects.filter(eleve=e).values_list("type", "minutes"))
            parent = ", ".join(e.parents.values_list("user__username", flat=True))
            self.stdout.write(f"{e.classe.nom:7} {e.prenom} {e.nom} ({parent}): غياب={detail} "
                              f"عداد={absences_eleve(e, aujourdhui)}س تأخر={ret} إشعارات={notifs}")
        self.stdout.write(self.style.SUCCESS("تم."))
