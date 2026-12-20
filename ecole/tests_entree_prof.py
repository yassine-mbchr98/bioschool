"""v8: النظام ما كيخدمش للتلاميذ حتى يدخل الأستاذ ديال الحصة (البصمة، الرمز ولا الوجه)."""
import json
from datetime import date, datetime, time, timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Classe, Eleve, Horaire, PointageProf, Professeur
from .presence_profs import entree_prof
from .services import entree_eleve


class AttendreProfTests(TestCase):
    def setUp(self):
        self.lundi = date.today() + timedelta(days=(1 - date.today().isoweekday()) % 7 or 7)
        self.classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        self.prof = Professeur.objects.create(
            user=User.objects.create_user("p1", password="x", first_name="Ahmed", last_name="Benali"),
            ppr="P1", empreinte_id=50)
        for d, f in [(8, 10), (10, 12), (14, 16)]:
            Horaire.objects.create(classe=self.classe, jour=1, debut=time(d), fin=time(f), matiere="Maths",
                                   salle="1", prof=self.prof)
        self.eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=self.classe,
                                          empreinte_id=7, absences_depuis=self.lundi)

    def a(self, h, m=0):
        return datetime.combine(self.lundi, time(h, m))

    def test_attendre_le_prof(self):
        r = entree_eleve(self.eleve, self.a(7, 50))                   # الحصة 8:00، الأستاذ ما جاش
        self.assertEqual((r["action"], r["raison"], r["seance"].debut), ("prof", "prof_absent", time(8)))
        entree_prof(self.prof, self.a(7, 52))
        self.assertEqual(entree_eleve(self.eleve, self.a(7, 55))["action"], "ouvrir")

    def test_pas_de_seance(self):
        r = entree_eleve(self.eleve, self.a(7, 30))                   # 30 دقيقة قبل الحصة: بكري
        self.assertEqual((r["action"], r["raison"]), ("prof", "pas_de_seance"))
        r = entree_eleve(self.eleve, self.a(12, 30))                  # بين الصباح والعشية
        self.assertEqual((r["action"], r["raison"]), ("prof", "pas_de_seance"))

    def test_matin_et_apres_midi(self):
        entree_prof(self.prof, self.a(7, 50))
        self.assertEqual(entree_eleve(self.eleve, self.a(10, 2))["action"], "ouvrir")    # نفس الصباح: كافي
        r = entree_eleve(self.eleve, self.a(13, 50))                  # العشية: خاصو يدخل من بعد 12:00
        self.assertEqual((r["action"], r["raison"]), ("prof", "prof_absent"))
        entree_prof(self.prof, self.a(13, 52))
        self.assertEqual(entree_eleve(self.eleve, self.a(13, 54))["action"], "ouvrir")

    def test_retard_apres_le_prof(self):
        entree_prof(self.prof, self.a(8, 1))
        r = entree_eleve(self.eleve, self.a(8, 20))
        self.assertEqual((r["action"], r["demande"].minutes_retard), ("attendre", 20))

    @override_settings(ATTENDRE_PROF=False)
    def test_desactive(self):
        self.assertEqual(entree_eleve(self.eleve, self.a(7, 55))["action"], "ouvrir")

    def test_reponse_du_site(self):
        cle = {"HTTP_X_DEVICE_KEY": settings.CLE_APPAREIL}
        with mock.patch("ecole.services.timezone.now", return_value=self.a(7, 56)):
            r = self.client.post("/api/pointages/", json.dumps({"empreinte_id": 7}), content_type="application/json",
                                 **cle).json()
        self.assertEqual((r["action"], r["raison"], r["debut"], r["eleve"]), ("prof", "prof_absent", "08:00",
                                                                              "Amine Alaoui"))
        PointageProf.objects.create(prof=self.prof, date_heure=self.a(7, 57))
        with mock.patch("ecole.services.timezone.now", return_value=self.a(7, 58)):
            r = self.client.post("/api/pointages/", json.dumps({"empreinte_id": 7}), content_type="application/json",
                                 **cle).json()
        self.assertEqual((r["action"], r["raison"]), ("ouvrir", ""))


class AssistantMotDePasseTests(TestCase):
    """v8: المساعد ديال ولي الأمر كيقول بلي كلمة المرور كتبدل من الحساب (ماشي غير الإدارة)."""

    def setUp(self):
        from django.core.cache import cache
        from .models import Parent
        cache.clear()
        classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=classe)
        Parent.objects.create(user=User.objects.create_user("parent1", password="x")).enfants.add(eleve)

    @override_settings(ANTHROPIC_API_KEY="")
    def test_site_et_application(self):
        self.client.login(username="parent1", password="x")
        r = self.client.post("/parent/assistant/", {"message": "كيفاش نبدل كلمة المرور؟"}).json()
        self.assertIn("تغيير كلمة المرور", r["reponse"])
        self.assertEqual(r["liens"][0]["url"], "/mot-de-passe/")
        t = self.client.post("/api/connexion/", json.dumps({"username": "parent1", "password": "x"}),
                             content_type="application/json").json()["token"]
        r = self.client.post("/api/app/parent/assistant/", json.dumps({"message": "كلمة السر نسيتها"}),
                             content_type="application/json", HTTP_AUTHORIZATION="Bearer " + t).json()
        self.assertEqual(r["liens"][0]["ecran"], "mot_de_passe")

    def test_consignes_suivent_les_reglages(self):
        from .assistant import consignes
        with override_settings(ATTENDRE_PROF=True, AVANCE_ENTREE=10):
            texte = consignes()
            self.assertIn("wait for the teacher", texte)
            self.assertIn("from 10 minutes", texte)
            self.assertLess(texte.index("wait for the teacher"), texte.index("Rules:"))
        with override_settings(ATTENDRE_PROF=False):
            self.assertNotIn("wait for the teacher", consignes())
