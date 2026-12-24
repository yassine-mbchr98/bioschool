"""v10: بصمتان لكل شخص: الرقم الثاني كيحل الباب لنفس الشخص، والرقم ما يتعاودش فحتى بلاصة."""
import json

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.forms.models import model_to_dict
from django.test import RequestFactory, TestCase

from . import demo
from .models import Classe, Eleve, EmpreinteAdmin, PointageProf, Professeur
from .outils import prochain_numero
from .views_eleves import EleveForm
from .views_profs import ProfForm
from .views_visages import _par_empreinte

CHAMPS_ELEVE = ["prenom", "nom", "sexe", "cne", "classe", "empreinte_id", "date_naissance"]   # بلا الرقم الثاني


class DeuxEmpreintesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_user("admin1", password="secret12", is_staff=True)
        self.prof = Professeur.objects.create(
            user=User.objects.create_user("prof1", password="x", first_name="Ikram", last_name="Jaouhar"),
            ppr="P1", empreinte_id=20, empreinte2_id=21)
        self.classe = Classe.objects.create(niveau="2APIC", nom="2APIC-1")
        self.eleve = Eleve.objects.create(prenom="Reda", nom="T", cne="C1", classe=self.classe,
                                          empreinte_id=1, empreinte2_id=2)
        self.cle = {"HTTP_X_DEVICE_KEY": settings.CLE_APPAREIL}

    # -------------------------------------------------------------- outils
    def doigt(self, numero):
        r = self.client.post("/api/pointages/", json.dumps({"empreinte_id": numero}),
                             content_type="application/json", **self.cle)
        return r.json()

    def jeton(self):
        r = self.client.post("/api/connexion/", json.dumps({"username": "admin1", "password": "secret12"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}

    def form_eleve(self, **valeurs):
        d = {"prenom": "Sara", "nom": "B", "sexe": "", "cne": "C9", "classe": self.classe.pk,
             "empreinte_id": "", "empreinte2_id": "", "date_naissance": ""}
        d.update(valeurs)
        return EleveForm(d)

    def form_prof(self, **valeurs):
        d = {"prenom": "Ali", "nom": "K", "ppr": "P9", "username": "prof9", "password": "",
             "empreinte_id": "", "empreinte2_id": ""}
        d.update(valeurs)
        return ProfForm(d)

    # -------------------------------------------------------------- الباب
    def test_le_deuxieme_doigt_ouvre_pour_la_meme_personne(self):
        r1, r2 = self.doigt(1), self.doigt(2)
        self.assertEqual((r1["type"], r1["eleve"]), ("eleve", str(self.eleve)))
        self.assertEqual((r2["type"], r2["eleve"]), ("eleve", str(self.eleve)))
        r = self.doigt(21)
        self.assertEqual((r["type"], r["action"], r["nom"]), ("prof", "ouvrir", "Ikram Jaouhar"))
        self.assertEqual(PointageProf.objects.filter(prof=self.prof).count(), 1)
        self.assertEqual(self.client.post("/api/pointages/", json.dumps({"empreinte_id": 3}),
                                          content_type="application/json", **self.cle).status_code, 404)

    def test_photo_par_deuxieme_doigt(self):
        rf = RequestFactory()
        self.assertEqual(_par_empreinte(rf.get("/", {"empreinte": "2"})), self.eleve)
        self.assertEqual(_par_empreinte(rf.get("/", {"empreinte": "21"})), self.prof)

    # -------------------------------------------------------------- عدم التكرار
    def test_numero_jamais_repete(self):
        self.assertIn("empreinte_id", self.form_eleve(empreinte_id="2").errors)        # الثاني ديال تلميذ آخر
        self.assertIn("empreinte2_id", self.form_eleve(empreinte2_id="20").errors)     # الأول ديال أستاذ
        self.assertIn("empreinte2_id", self.form_eleve(empreinte2_id="21").errors)     # الثاني ديال أستاذ
        self.assertIn("empreinte2_id", self.form_eleve(empreinte_id="5", empreinte2_id="5").errors)   # نفس الرقم
        EmpreinteAdmin.objects.create(user=self.admin, empreinte_id=100)
        self.assertIn("empreinte2_id", self.form_eleve(empreinte2_id="100").errors)    # رقم الإدارة
        self.assertTrue(self.form_eleve(empreinte_id="5", empreinte2_id="6").is_valid())
        self.assertIn("empreinte_id", self.form_prof(empreinte_id="2").errors)
        self.assertIn("empreinte2_id", self.form_prof(empreinte2_id="1").errors)
        self.assertTrue(self.form_prof(empreinte_id="30", empreinte2_id="31").is_valid())
        self.assertTrue(demo.empreinte_prise(2))                  # بصمة الإدارة ما تاخدش الرقم الثاني ديال تلميذ
        self.assertTrue(demo.empreinte_prise(21))

    def test_modifier_sans_toucher_son_propre_numero(self):
        d = model_to_dict(self.eleve, fields=CHAMPS_ELEVE)
        d.update(empreinte2_id="2", sexe="")
        self.assertTrue(EleveForm(d, instance=self.eleve).is_valid())

    def test_numerotation_automatique_saute_les_deuxiemes(self):
        EmpreinteAdmin.objects.create(user=self.admin, empreinte_id=3)
        self.assertEqual(prochain_numero(), 4)                    # 1 و2 ديال Reda، 3 ديال الإدارة
        sara = Eleve.objects.create(prenom="Sara", nom="B", cne="C2", classe=self.classe)
        self.client.force_login(self.admin)
        self.client.post(f"/classes/{self.classe.pk}/empreintes/", {"auto": "1"})
        sara.refresh_from_db()
        self.assertEqual(sara.empreinte_id, 4)
        sara.empreinte_id = None
        sara.save()
        Eleve.objects.create(prenom="Aya", nom="C", cne="C3", classe=self.classe, empreinte_id=None, empreinte2_id=4)
        r = self.client.post(f"/api/app/classes/{self.classe.pk}/empreintes/", **self.jeton())
        self.assertEqual(r.status_code, 200, r.content)
        sara.refresh_from_db()
        self.assertEqual(sara.empreinte_id, 5)                    # 4 = الرقم الثاني ديال Aya

    # -------------------------------------------------------------- التطبيق والموقع
    def test_application_garde_le_deuxieme_numero(self):
        h = self.jeton()
        d = model_to_dict(self.eleve, fields=CHAMPS_ELEVE)
        d.update(prenom="Redouane", sexe="", date_naissance="")
        r = self.client.post(f"/api/app/eleves/{self.eleve.pk}/", json.dumps(d), content_type="application/json", **h)
        self.assertEqual(r.status_code, 200, r.content)
        self.eleve.refresh_from_db()
        self.assertEqual((self.eleve.prenom, self.eleve.empreinte2_id), ("Redouane", 2))
        r = self.client.get(f"/api/app/eleves/{self.eleve.pk}/", **h)
        self.assertEqual(r.json()["empreinte2_id"], 2)
        p = {"prenom": "Ikram", "nom": "Jaouhar", "ppr": "P1", "empreinte_id": 20, "username": "prof1", "password": ""}
        r = self.client.post(f"/api/app/profs/{self.prof.pk}/", json.dumps(p), content_type="application/json", **h)
        self.assertEqual(r.status_code, 200, r.content)
        self.prof.refresh_from_db()
        self.assertEqual(self.prof.empreinte2_id, 21)

    def test_site_affiche_et_modifie(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get("/eleves/"), "1 · 2")
        self.assertContains(self.client.get("/professeurs/"), "20 · 21")
        self.assertContains(self.client.get(f"/classes/{self.classe.pk}/empreintes/"), "البصمة الثانية: 2")
        self.assertContains(self.client.get(f"/eleves/{self.eleve.pk}/modifier/"), "رقم البصمة الثانية")
        self.assertContains(self.client.get(f"/professeurs/{self.prof.pk}/modifier/"), "إصبع ثانٍ لنفس الأستاذ")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "fr"
        self.assertContains(self.client.get(f"/eleves/{self.eleve.pk}/modifier/"), "N° de la 2e empreinte")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ar"
        r = self.client.post(f"/professeurs/{self.prof.pk}/modifier/",
                             {"prenom": "Ikram", "nom": "Jaouhar", "ppr": "P1", "empreinte_id": "20",
                              "empreinte2_id": "", "username": "prof1", "password": ""})
        self.assertEqual(r.status_code, 302)
        self.prof.refresh_from_db()
        self.assertIsNone(self.prof.empreinte2_id)                # الخانة خاوية فالموقع = حيدنا الإصبع الثاني
