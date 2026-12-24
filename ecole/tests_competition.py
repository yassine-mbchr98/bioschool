"""v10: يوم المسابقة: وضع العرض (حاضر، متأخر، ممنوع ثم مبرر، ممنوع ورفض، غائب) وبصمة الإدارة."""
import io
import json
import shutil
import tempfile
from datetime import date, time

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from . import demo
from .models import (Classe, DemandeRetard, Eleve, EmpreinteAdmin, Horaire, Justificatif, ModeDemo, Notification,
                     OuverturePorte, Pointage, PointageProf, Professeur, ScenarioDemo)

MEDIA = tempfile.mkdtemp()
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


@override_settings(MEDIA_ROOT=MEDIA)
class CompetitionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("admin1", password="x", is_staff=True, first_name="Mme", last_name="Directrice")
        self.prof = Professeur.objects.create(
            user=User.objects.create_user("prof1", password="x", first_name="Ikram", last_name="Jaouhar"),
            ppr="P1", empreinte_id=20)
        c = Classe.objects.create(niveau="2APIC", nom="2APIC-1")
        # استعمال زمن حقيقي (نهار ماشي اليوم): التلاميذ عندهم بزاف ديال الغياب القديم منذ شتنبر
        jour = 1 if date.today().isoweekday() != 1 else 2
        Horaire.objects.create(classe=c, jour=jour, debut=time(8), fin=time(12), matiere="Info", prof=self.prof, salle="1")
        avant = date(2026, 9, 1)

        def eleve(prenom, n):
            return Eleve.objects.create(prenom=prenom, nom="T", cne=f"C{n}", classe=c, empreinte_id=n, absences_depuis=avant)

        self.present, self.retard, self.justifie, self.refuse, self.absent, self.hors = (
            eleve("Reda", 1), eleve("Rayan", 2), eleve("Hajar", 3), eleve("Aya", 4), eleve("Abdo", 5), eleve("Sara", 6))
        ModeDemo.objects.create(actif=True, prof=self.prof, minutes_retard=12)
        demo.enregistrer_scenarios({self.present.pk: "present", self.retard.pk: "retard", self.justifie.pk: "bloque",
                                    self.refuse.pk: "bloque", self.absent.pk: "absent"})
        self.jury = demo.compte_parent("jury", "secret12")
        demo.compte_admin("jury_admin", "secret12")
        self.cle = {"HTTP_X_DEVICE_KEY": settings.CLE_APPAREIL}

    # -------------------------------------------------------------- outils
    def doigt(self, numero):
        r = self.client.post("/api/pointages/", json.dumps({"empreinte_id": numero}), content_type="application/json",
                             **self.cle)
        return r.json()

    def jeton(self, nom, mdp="secret12"):
        r = self.client.post("/api/connexion/", json.dumps({"username": nom, "password": mdp}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}

    def types(self, eleve):
        return set(Notification.objects.filter(parent=self.jury, eleve=eleve).values_list("type", flat=True))

    # -------------------------------------------------------------- tests
    def test_prof_dabord_puis_les_cinq_cas(self):
        for n in (1, 2, 3, 4, 5):                                   # قبل الأستاذة: «انتظر وصول الأستاذ»
            r = self.doigt(n)
            self.assertEqual((r["action"], r["raison"]), ("prof", "prof_absent"))
        r = self.doigt(20)
        self.assertEqual((r["type"], r["action"], r["nom"]), ("prof", "ouvrir", "Ikram Jaouhar"))

        r = self.doigt(1)                                           # حاضر فالوقت
        self.assertEqual(r["action"], "ouvrir")
        self.assertEqual(Pointage.objects.get(eleve=self.present).minutes_retard, 0)
        self.assertIn("entree", self.types(self.present))

        admin = self.jeton("jury_admin")                            # متأخر: الإدارة كتقبل من التطبيق
        r = self.doigt(2)
        self.assertEqual((r["action"], r["minutes_retard"]), ("attendre", 12))
        self.client.post(f"/api/demandes/{r['demande']}/accepter/", **admin)
        self.assertEqual(Pointage.objects.get(eleve=self.retard).minutes_retard, 12)
        self.assertIn("retard", self.types(self.retard))

        r = self.doigt(4)                                           # ممنوع: الإدارة كترفض
        self.assertEqual((r["action"], r["absences"]), ("bloque", settings.ABSENCES_MAX + 1))
        self.client.post(f"/api/demandes/{r['demande']}/refuser/", **admin)
        self.assertEqual(self.doigt(4)["action"], "refuse")
        self.assertTrue({"bloque", "entree_refusee"} <= self.types(self.refuse))

        r = self.doigt(3)                                           # ممنوع: كيتسنى قدام الباب
        self.assertEqual(r["action"], "bloque")
        demande = r["demande"]
        parent = self.jeton("jury")                               # ولي الأمر كيصيفط المبرر من التطبيق
        f = SimpleUploadedFile("certificat.png", PNG, content_type="image/png")
        r = self.client.post(f"/api/app/parent/enfants/{self.justifie.pk}/justificatif/",
                             {"fichier": f, "motif": "شهادة طبية"}, **parent)
        self.assertEqual(r.status_code, 201, r.content)
        j = Justificatif.objects.get(eleve=self.justifie)
        r = self.client.post(f"/api/app/justificatifs/{j.pk}/accepter/", **admin)
        self.assertEqual(r.json()["statut"], "accepte")
        etat = self.client.get(f"/api/demandes/{demande}/etat/", **self.cle).json()
        self.assertEqual(etat["statut"], "accepte")                # الباب اللي كيسول كيتحل دابا
        self.assertEqual(Pointage.objects.get(eleve=self.justifie).minutes_retard, 0)
        self.assertTrue({"justif_accepte", "entree"} <= self.types(self.justifie))
        self.assertEqual(self.doigt(3)["action"], "ouvrir")          # رُفع المنع

        self.assertIn("absence", self.types(self.absent))           # غائب: إشعار ديال اليوم
        n = Notification.objects.get(parent=self.jury, eleve=self.absent, type="absence")
        self.assertEqual((n.jour, n.minutes), (date.today(), demo.HEURES_ABSENT))

        r = self.doigt(6)                                           # بلا حالة: القواعد العادية (ما كايناش حصة)
        self.assertEqual((r["action"], r["raison"]), ("prof", "pas_de_seance"))

    def test_notifications_dans_l_application(self):
        self.doigt(20)
        self.doigt(1)
        jury = self.jeton("jury")
        r = self.client.get("/api/app/parent/notifications/", **jury)
        self.assertEqual(r.status_code, 200)
        fil = [(n["type"], n["eleve_id"]) for n in r.json()["notifications"]]
        # غير ديال العرض: الدخول، الغياب ديال «غائب»، والمبرر المطلوب ديال جوج الممنوعين (بلا الغياب القديم)
        self.assertIn(("entree", self.present.pk), fil)
        self.assertIn(("absence", self.absent.pk), fil)
        self.assertIn(("justificatif", self.justifie.pk), fil)
        self.assertIn(("justificatif", self.refuse.pk), fil)
        absences = [x for x in fil if x[0] == "absence"]
        self.assertLessEqual(len(absences), 3)                     # «غائب» + يوم واحد لكل ممنوع
        self.assertFalse(any(x[0] == "mesure_absence" for x in fil))
        r = self.client.get("/api/app/parent/", **jury).json()
        etat = {e["prenom"]: (e["bloque"], e["justificatif"]) for e in r["enfants"]}
        self.assertEqual(etat["Hajar"], (True, True))
        self.assertEqual(etat["Reda"], (False, False))
        detail = self.client.get(f"/api/app/parent/enfants/{self.present.pk}/", **jury).json()
        self.assertEqual(detail["jours_absence"], [])
        self.assertEqual(demo.absences(self.hors, 7.0), 7.0)          # بلا حالة: الغياب الحقيقي كيبقى

    def test_mbarrir_apres_une_vieille_demande(self):
        self.doigt(20)
        r = self.doigt(3)
        from datetime import timedelta
        from django.utils import timezone
        DemandeRetard.objects.filter(pk=r["demande"]).update(heure_arrivee=timezone.now() - timedelta(minutes=30))
        f = SimpleUploadedFile("c.png", PNG, content_type="image/png")
        self.client.post(f"/api/app/parent/enfants/{self.justifie.pk}/justificatif/", {"fichier": f},
                         **self.jeton("jury"))
        j = Justificatif.objects.get(eleve=self.justifie)
        self.client.post(f"/api/app/justificatifs/{j.pk}/accepter/", **self.jeton("jury_admin"))
        self.assertEqual(DemandeRetard.objects.get(pk=r["demande"]).statut, "en_attente")   # قديم: ما كيتحلش
        self.assertEqual(self.doigt(3)["action"], "ouvrir")          # من بعد: الطلب القديم كيتسالا
        self.assertEqual(DemandeRetard.objects.get(pk=r["demande"]).statut, "accepte")

    def test_mode_inactif(self):
        ModeDemo.objects.update(actif=False)
        self.doigt(20)
        for n in (1, 2, 3):                                         # القواعد العادية: ما كايناش حصة دابا
            self.assertEqual(self.doigt(n)["raison"], "pas_de_seance")

    def test_sans_prof_choisi(self):
        ModeDemo.objects.update(prof=None)
        self.assertEqual(self.doigt(1)["action"], "ouvrir")

    def test_reinitialiser(self):
        self.doigt(20)
        self.doigt(1)
        admin = self.jeton("jury_admin")
        r = self.doigt(3)
        self.client.post(f"/api/demandes/{r['demande']}/accepter/", **admin)      # قبول فالباب: كيرفع المنع
        self.assertFalse(demo.etat_bloque(ScenarioDemo.objects.select_related("eleve").get(eleve=self.justifie)))
        demo.reinitialiser()
        self.assertFalse(Pointage.objects.filter(date_heure__date=date.today()).exists())
        self.assertFalse(DemandeRetard.objects.exists())
        self.assertFalse(PointageProf.objects.exists())
        self.assertTrue(demo.etat_bloque(ScenarioDemo.objects.select_related("eleve").get(eleve=self.justifie)))
        self.assertEqual(Notification.objects.filter(parent=self.jury, type="absence", eleve=self.absent).count(), 1)
        self.assertEqual(self.doigt(1)["action"], "prof")            # الأستاذة خاصها تدخل من جديد

    def test_empreinte_admin(self):
        EmpreinteAdmin.objects.create(user=self.admin, empreinte_id=150)
        r = self.doigt(150)
        self.assertEqual((r["type"], r["role"], r["action"], r["nom"]), ("prof", "admin", "ouvrir", "Mme Directrice"))
        o = OuverturePorte.objects.get()
        self.assertEqual((o.par, o.source), (self.admin, "empreinte"))
        self.assertIsNotNone(o.executee_le)
        self.assertFalse(self.client.get("/api/porte/commande/", **self.cle).json()["ouvrir"])   # ماشي أمر جديد
        self.assertFalse(PointageProf.objects.exists())             # الإدارة ماشي حضور أستاذ
        self.admin.is_staff = False
        self.admin.save()
        self.assertEqual(self.client.post("/api/pointages/", json.dumps({"empreinte_id": 150}),
                                          content_type="application/json", **self.cle).status_code, 404)

    def test_page(self):
        self.client.force_login(User.objects.get(username="jury"))
        self.assertEqual(self.client.get("/competition/").status_code, 302)       # ولي الأمر: لا
        self.client.force_login(self.admin)
        r = self.client.get("/competition/")
        self.assertContains(r, "Reda")
        self.assertContains(r, "وضع العرض مفعّل")
        r = self.client.post("/competition/scenarios/", {"prof": self.prof.pk, "minutes_retard": "7",
                                                          f"sc_{self.hors.pk}": "retard", f"sc_{self.present.pk}": "",
                                                          "actif": "oui"}, follow=True)
        self.assertContains(r, "تم الحفظ")
        self.assertEqual(ScenarioDemo.objects.get(eleve=self.hors).scenario, "retard")
        self.assertFalse(ScenarioDemo.objects.filter(eleve=self.present).exists())
        self.assertEqual(ModeDemo.objects.get().minutes_retard, 7)
        enfants = set(ModeDemo.objects.get().parent.enfants.values_list("prenom", flat=True))
        self.assertEqual(enfants, {"Rayan", "Hajar", "Aya", "Abdo", "Sara"})    # ولي الأمر كيتبع تلاميذ العرض
        r = self.client.post("/competition/empreintes/", {f"emp_{self.admin.pk}": "20"}, follow=True)
        self.assertContains(r, "مستعمل من قبل")                                   # رقم الأستاذة
        self.client.post("/competition/empreintes/", {f"emp_{self.admin.pk}": "150"})
        self.assertEqual(EmpreinteAdmin.objects.get(user=self.admin).empreinte_id, 150)
        r = self.client.post("/competition/comptes/", {"parent_username": "jury", "parent_password": "abc",
                                                       "admin_username": "prof1", "admin_password": "secret99"},
                             follow=True)
        self.assertContains(r, "كلمة السر قصيرة")
        self.assertContains(r, "مستعمل لحساب من نوع آخر")
        self.assertFalse(User.objects.get(username="prof1").is_staff)
        r = self.client.post("/competition/reinitialiser/", {}, follow=True)
        self.assertContains(r, "ضع علامة على التأكيد")
        r = self.client.post("/competition/reinitialiser/", {"confirmer": "oui", "prof_aussi": "oui"}, follow=True)
        self.assertContains(r, "تمت إعادة العرض")
