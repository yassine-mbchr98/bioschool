import secrets
from datetime import date

from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Classe(models.Model):
    NIVEAUX = [("1APIC", "1APIC"), ("2APIC", "2APIC"), ("3APIC", "3APIC")]
    niveau = models.CharField(_("المستوى"), max_length=5, choices=NIVEAUX)
    nom = models.CharField(_("اسم القسم"), max_length=20, unique=True)    # مثلاً 1APIC-2

    class Meta:
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class Eleve(models.Model):
    prenom = models.CharField(_("الاسم"), max_length=100)
    nom = models.CharField(_("النسب"), max_length=100)
    cne = models.CharField(_("رقم مسار (CNE)"), max_length=20, unique=True)
    classe = models.ForeignKey(Classe, on_delete=models.PROTECT, verbose_name=_("القسم"))
    empreinte_id = models.PositiveIntegerField(_("رقم البصمة"), unique=True, null=True, blank=True)
    # v10: إصبع ثاني (اختياري): نفس التلميذ برقم آخر فالجهاز
    empreinte2_id = models.PositiveIntegerField(_("رقم البصمة الثانية"), unique=True, null=True, blank=True)
    date_naissance = models.DateField(_("تاريخ الازدياد"), null=True, blank=True)
    SEXES = [("M", _("ذكر")), ("F", _("أنثى"))]
    sexe = models.CharField(_("الجنس"), max_length=1, choices=SEXES, blank=True)   # للتقرير الشهري (ذكور/إناث)
    # الغياب كيتحسب من هاد التاريخ. ملي كتسمح الإدارة لتلميذ ممنوع، كيرجع لليوم (العداد كيبدا من الصفر)
    absences_depuis = models.DateField(_("الغياب محسوب منذ"), default=date.today)
    # الرمز السري (6 أرقام): كيكتبو التلميذ فشاشة الباب إلا ما خدماتش البصمة ولا الوجه
    code_pin = models.CharField(_("الرمز السري"), max_length=6, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["classe__nom", "nom"]

    def __str__(self):
        return f"{self.prenom} {self.nom}"


def nouveau_pin():
    """رمز سري جديد من 6 أرقام، ما عندو حتى تلميذ ولا أستاذ آخر."""
    while True:
        pin = f"{secrets.randbelow(10 ** 6):06d}"
        if not (Eleve.objects.filter(code_pin=pin).exists()
                or Professeur.objects.filter(code_pin=pin).exists()):
            return pin


@receiver(pre_save, sender=Eleve)
def donner_pin(sender, instance, **kwargs):
    """كل تلميذ جديد (ولا اللي ما عندوش) كياخد رمز سري بوحدو."""
    if not instance.code_pin:
        instance.code_pin = nouveau_pin()


class Professeur(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    ppr = models.CharField(_("رقم التأجير (PPR)"), max_length=20, unique=True)
    empreinte_id = models.PositiveIntegerField(_("رقم البصمة (الباب)"), unique=True, null=True, blank=True)
    empreinte2_id = models.PositiveIntegerField(_("رقم البصمة الثانية"), unique=True, null=True, blank=True)  # v10
    # الرمز السري (6 أرقام): الأستاذ كيكتبو فشاشة الباب، والباب كيتحل ليه
    code_pin = models.CharField(_("الرمز السري"), max_length=6, unique=True, null=True, blank=True)

    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name}"


@receiver(pre_save, sender=Professeur)
def donner_pin_prof(sender, instance, **kwargs):
    """كل أستاذ جديد (ولا اللي ما عندوش) كياخد رمز سري بوحدو."""
    if not instance.code_pin:
        instance.code_pin = nouveau_pin()


class Horaire(models.Model):
    JOURS = [(1, _("الإثنين")), (2, _("الثلاثاء")), (3, _("الأربعاء")),
             (4, _("الخميس")), (5, _("الجمعة")), (6, _("السبت")), (7, _("الأحد"))]
    classe = models.ForeignKey(Classe, on_delete=models.CASCADE, verbose_name=_("القسم"))
    jour = models.IntegerField(_("اليوم"), choices=JOURS)
    debut = models.TimeField(_("من"))
    fin = models.TimeField(_("إلى"))
    matiere = models.CharField(_("المادة"), max_length=60)
    prof = models.ForeignKey(Professeur, on_delete=models.SET_NULL, null=True,
                             verbose_name=_("الأستاذ"))
    salle = models.CharField(_("رقم القاعة"), max_length=20)

    class Meta:
        ordering = ["jour", "debut"]


class Pointage(models.Model):
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE)
    date_heure = models.DateTimeField(default=timezone.now)
    minutes_retard = models.PositiveIntegerField(default=0)     # 0 = في الوقت

    class Meta:
        ordering = ["-date_heure"]


# تلميذ واقف قدام الباب كيتسنى الإدارة: متأخر، ولا ممنوع حيت غاب بزاف
class DemandeRetard(models.Model):
    TYPES = [("retard", _("تأخر")), ("absences", _("غياب متكرر"))]
    STATUTS = [("en_attente", _("في الانتظار")), ("accepte", _("مقبول")), ("refuse", _("مرفوض"))]
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE)
    type = models.CharField(max_length=10, choices=TYPES, default="retard")
    heure_arrivee = models.DateTimeField()
    minutes_retard = models.PositiveIntegerField()
    nb_absences = models.PositiveIntegerField(default=0)
    statut = models.CharField(max_length=20, choices=STATUTS, default="en_attente")
    traite_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    traite_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-heure_arrivee"]


# ولي الأمر: حساب كيشوف فيه الغياب ديال ولادو، واستعمال الزمن، وكيصيفط المبررات
class Parent(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    telephone = models.CharField(_("الهاتف"), max_length=20, blank=True)
    enfants = models.ManyToManyField(Eleve, related_name="parents", verbose_name=_("الأبناء"))

    def __str__(self):
        return f"{self.user.first_name} {self.user.last_name}".strip() or self.user.username


# طلب غياب الأستاذ: الإدارة تقبله أو ترفضه. القبول كيوصل إشعار للأستاذ ولأولياء أمور التلاميذ ديالو
class AbsenceProf(models.Model):
    STATUTS = [("en_attente", _("في الانتظار")), ("accepte", _("مقبول")), ("refuse", _("مرفوض"))]
    prof = models.ForeignKey(Professeur, on_delete=models.CASCADE, related_name="absences", verbose_name=_("الأستاذ"))
    date_debut = models.DateField(_("من تاريخ"))
    date_fin = models.DateField(_("إلى تاريخ"))
    motif = models.TextField(_("السبب"))
    fichier = models.FileField(_("الوثيقة (شهادة طبية...)"), upload_to="absences_profs/%Y/%m/")
    envoye_le = models.DateTimeField(default=timezone.now)
    statut = models.CharField(max_length=20, choices=STATUTS, default="en_attente")
    remarque = models.CharField(_("ملاحظة الإدارة"), max_length=200, blank=True)
    traite_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    traite_le = models.DateTimeField(null=True, blank=True)
    vu_par_prof = models.BooleanField(default=True)     # False ملي كتقرر الإدارة، حتى يشوفها الأستاذ

    class Meta:
        ordering = ["-envoye_le"]

    @property
    def nb_jours(self):
        return (self.date_fin - self.date_debut).days + 1


# حضور الأستاذ: كل مرة كيحل الباب (البصمة، الرمز السري ولا الوجه)
class PointageProf(models.Model):
    prof = models.ForeignKey(Professeur, on_delete=models.CASCADE, related_name="pointages")
    date_heure = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date_heure"]


# الأستاذ ما جاش لحصة ديالو: ما حلش الباب حتى فاتت MARGE_PROF دقيقة من البداية.
# كيوصل إشعار للإدارة ولأولياء أمور التلاميذ ديال القسم. arrive_le: إلا وصل من بعد (متأخر)
class AlerteProf(models.Model):
    horaire = models.ForeignKey(Horaire, on_delete=models.CASCADE)
    prof = models.ForeignKey(Professeur, on_delete=models.CASCADE, related_name="alertes")
    jour = models.DateField()
    arrive_le = models.TimeField(null=True, blank=True)
    vu = models.BooleanField(default=False)                  # الإدارة شافت الإشعار
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
        constraints = [models.UniqueConstraint(fields=["horaire", "jour"], name="alerte_prof_unique")]


# مسطرة الغياب غير المبرر (دليل الحياة المدرسية 2008، ص 98-101): كل مرحلة وصل ليها التلميذ
# depuis = absences_depuis ديال التلميذ (ملي كيتقبل المبرر كيبدا عداد جديد)
class MesureAbsence(models.Model):
    ETAPES = [("jour1", _("غياب يوم واحد")), ("jour2", _("غياب يومين")),
              ("recidive", _("تكرار الغياب")), ("semaine", _("غياب أسبوع")),
              ("retour_semaine", _("الرجوع قبل اليوم العاشر")), ("deux_semaines", _("غياب أسبوعين")),
              ("retour_deux", _("الرجوع قبل نهاية الأسبوع الثالث")), ("trois_semaines", _("غياب 3 أسابيع متصلة")),
              ("mois", _("غياب شهر"))]
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, related_name="mesures")
    depuis = models.DateField()
    etape = models.CharField(max_length=20, choices=ETAPES)
    jour = models.DateField()                                 # النهار اللي وصل فيه التلميذ لهاد المرحلة
    jours = models.FloatField(default=0)                      # أيام الغياب غير المبرر فداك النهار
    points = models.PositiveSmallIntegerField(default=0)      # النقط المخصومة من نقطة المواظبة والسلوك
    cree_le = models.DateTimeField(auto_now_add=True)
    fait = models.BooleanField(default=False)                 # الإدارة دارت الإجراء (رسالة، استدعاء، لجنة...)
    fait_le = models.DateTimeField(null=True, blank=True)
    fait_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(_("ملاحظة"), max_length=255, blank=True)

    class Meta:
        ordering = ["-jour", "-pk"]
        constraints = [models.UniqueConstraint(fields=["eleve", "depuis", "etape"], name="mesure_absence_unique")]


# الإشعارات ديال ولي الأمر. jour: نهار الغياب، ولا نهار بداية العداد (للمبرر)، ولا بداية غياب الأستاذ
class Notification(models.Model):
    TYPES = [("absence", _("غياب")), ("justificatif", _("مبرر مطلوب")),
             ("justif_accepte", _("مبرر مقبول")), ("justif_refuse", _("مبرر مرفوض")),
             ("prof_absent", _("غياب أستاذ")), ("prof_non_arrive", _("الأستاذ لم يحضر")),
             # الباب: كيوصلو لولي الأمر فنفس اللحظة
             ("entree", _("دخول")), ("retard", _("تأخر")), ("bloque", _("ممنوع أمام الباب")),
             ("avertissement", _("دخول مع إنذار")), ("entree_refusee", _("دخول مرفوض")),
             ("mesure_absence", _("مسطرة الغياب"))]
    parent = models.ForeignKey(Parent, on_delete=models.CASCADE)
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE)
    type = models.CharField(max_length=20, choices=TYPES)
    jour = models.DateField()
    heure = models.TimeField(null=True, blank=True)          # ساعة الوصول للباب
    minutes = models.PositiveIntegerField(default=0)         # دقائق التأخر، ولا ساعات الغياب (غياب/ممنوع/إنذار)
    depuis = models.DateField(null=True, blank=True)         # الإنذار: الغياب اللي تحسب من هاد النهار (للتفاصيل)
    absence_prof = models.ForeignKey(AbsenceProf, null=True, blank=True, on_delete=models.CASCADE)
    alerte_prof = models.ForeignKey(AlerteProf, null=True, blank=True, on_delete=models.CASCADE)
    mesure = models.ForeignKey(MesureAbsence, null=True, blank=True, on_delete=models.CASCADE)
    cree_le = models.DateTimeField(auto_now_add=True)
    lu = models.BooleanField(default=False)

    class Meta:
        ordering = ["-cree_le", "-jour"]
        constraints = [models.UniqueConstraint(fields=["parent", "eleve", "type", "jour", "absence_prof", "alerte_prof",
                                                       "mesure"], name="notification_unique_v3")]


# المبرر اللي كيصيفط ولي الأمر ملي كيوصل التلميذ لـ ABSENCES_MAX غيابات
class Justificatif(models.Model):
    STATUTS = [("en_attente", _("في الانتظار")), ("accepte", _("مقبول")), ("refuse", _("مرفوض"))]
    eleve = models.ForeignKey(Eleve, on_delete=models.CASCADE, verbose_name=_("التلميذ"))
    parent = models.ForeignKey(Parent, on_delete=models.SET_NULL, null=True, blank=True)
    fichier = models.FileField(_("الملف"), upload_to="justificatifs/%Y/%m/")
    motif = models.TextField(_("السبب"), blank=True)
    depuis = models.DateField()                       # absences_depuis ديال التلميذ ملي تصيفط
    nb_absences = models.PositiveIntegerField(default=0)
    envoye_le = models.DateTimeField(default=timezone.now)
    statut = models.CharField(max_length=20, choices=STATUTS, default="en_attente")
    remarque = models.CharField(_("ملاحظة الإدارة"), max_length=200, blank=True)
    traite_par = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    traite_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-envoye_le"]


# الدخول بالوجه: صورة ولا جوج لكل تلميذ ولا أستاذ. vecteur: الوجه محسوب (128 رقم) باش نقارنو بسرعة فالباب
class Visage(models.Model):
    eleve = models.ForeignKey(Eleve, null=True, blank=True, on_delete=models.CASCADE, related_name="visages")
    prof = models.ForeignKey(Professeur, null=True, blank=True, on_delete=models.CASCADE, related_name="visages")
    photo = models.FileField(upload_to="visages/")       # غير الوجه، ما كتبانش للعموم (كتتقرا من /visages/<id>/photo/)
    vecteur = models.BinaryField()
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["cree_le"]


@receiver(post_delete, sender=Visage)
def supprimer_photo_visage(sender, instance, **kwargs):
    """ملي كتتمسح الصورة (ولا التلميذ)، الملف كيتمسح حتى هو."""
    instance.photo.delete(save=False)


# العطل ديال الإعدادية (والأعياد): ما كاينش قراية، ما كيتحسبش الغياب، ما كيتصيفطش إشعار غياب الأستاذ.
# كيبانو لأولياء الأمور وللأساتذة.
class Vacance(models.Model):
    titre = models.CharField(_("العطلة"), max_length=100)
    date_debut = models.DateField(_("من تاريخ"))
    date_fin = models.DateField(_("إلى تاريخ"))

    class Meta:
        ordering = ["date_debut"]

    def __str__(self):
        return self.titre

    @property
    def nb_jours(self):
        return (self.date_fin - self.date_debut).days + 1

    @classmethod
    def du_jour(cls, jour):
        """العطلة اللي فيها هاد النهار، ولا None."""
        return cls.objects.filter(date_debut__lte=jour, date_fin__gte=jour).first()


# حساب الدخول ديال أستاذ ولا ولي أمر: كلمة المرور اللي عطات الإدارة، باش تطبع ورقة فيها اسم المستخدم وكلمة المرور.
# Django كيحفظ فـ User غير الـ hash. empreinte: الـ hash ملي تسجلات الكلمة، إلا تبدلات من بلاصة أخرى (/admin/) كتولي قديمة.
class Identifiant(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="identifiant")
    mot_de_passe = models.CharField(max_length=60)
    empreinte = models.CharField(max_length=128)
    modifie_le = models.DateTimeField(auto_now=True)
    # مول الحساب بدل كلمة المرور بنفسو (الموقع ولا التطبيق): ما كتتحفظش، والإدارة ما كتبدلهاش بوحدها
    personnel = models.BooleanField(default=False)


# v7: فتح الباب عن بعد (الأستاذ ولا الإدارة، من الموقع ولا التطبيق). الجهاز (ESP32) كيسول كل 2 ثواني وكياخد الأمر.
class OuverturePorte(models.Model):
    SOURCES = [("site", _("الموقع")), ("app", _("التطبيق")), ("empreinte", _("البصمة"))]   # v10: بصمة الإدارة
    par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="ouvertures_porte")
    source = models.CharField(max_length=10, choices=SOURCES, default="site")
    cree_le = models.DateTimeField(auto_now_add=True)
    executee_le = models.DateTimeField(null=True, blank=True)       # الجهاز خدا الأمر وحل الباب

    class Meta:
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.par} {self.cree_le:%d/%m %H:%M}"


# v10 (المسابقة): بصمة الإدارة. الباب كيتحل لحساب الإدارة بحال الأستاذ، وكيتسجل فسجل فتح الباب.
class EmpreinteAdmin(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="empreinte_admin")
    empreinte_id = models.PositiveIntegerField(_("رقم البصمة (الباب)"), unique=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.empreinte_id})"


# v10 (المسابقة): وضع العرض. كل تلميذ عندو حالة محددة (حاضر، متأخر، ممنوع، غائب) بلا ما نتسناو الوقت ديال استعمال
# الزمن. القرار ديال الإدارة، المبرر ديال ولي الأمر والإشعارات كيبقاو بالقواعد الحقيقية.
class ModeDemo(models.Model):
    actif = models.BooleanField(_("وضع العرض مفعّل"), default=False)
    prof = models.ForeignKey(Professeur, verbose_name=_("الأستاذ(ة) الذي تفتح بصمته الدخول للتلاميذ"),
                             null=True, blank=True, on_delete=models.SET_NULL)
    minutes_retard = models.PositiveIntegerField(_("دقائق التأخر"), default=12)
    # حساب ولي الأمر ديال اللجنة: مربوط ديما بكل تلاميذ العرض
    parent = models.ForeignKey(Parent, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    modifie_le = models.DateTimeField(auto_now=True)


class ScenarioDemo(models.Model):
    SCENARIOS = [("present", _("حاضر في الوقت")), ("retard", _("متأخر")),
                 ("bloque", _("ممنوع بسبب الغياب")), ("absent", _("غائب"))]
    eleve = models.OneToOneField(Eleve, on_delete=models.CASCADE, related_name="scenario_demo")
    scenario = models.CharField(max_length=10, choices=SCENARIOS)
    # «ممنوع»: absences_depuis ديال التلميذ ملي تحددات الحالة. ملي كيتبدل (مبرر مقبول، ولا الإدارة قبلات فالباب)
    # كيرجع التلميذ عادي، بحال الحقيقة.
    depuis = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.eleve} : {self.get_scenario_display()}"
