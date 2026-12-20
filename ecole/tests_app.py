"""التجارب ديال الـ API ديال تطبيق الهاتف (/api/app/...): الأدوار، الإدارة، الأستاذ، ولي الأمر، والروابط المؤقتة.
python manage.py test ecole"""
import json
import shutil
import tempfile
from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from .models import (AbsenceProf, Classe, Eleve, Horaire, Justificatif, Notification, Parent, Pointage, PointageProf,
                     Professeur)

MEDIA_TEST = tempfile.mkdtemp()
PDF = b"%PDF-1.4\n%%EOF\n"


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class AppTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)

    def setUp(self):
        cache.clear()                               # «مرة فـ 10 دقائق» (مسطرة الغياب) كتبدا من جديد فكل تجربة
        self.classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        u = User.objects.create_user("prof1", password="x", first_name="Ahmed", last_name="Benali")
        self.prof = Professeur.objects.create(user=u, ppr="P1", empreinte_id=50)
        for jour in range(1, 7):                    # حصة وحدة ديال ساعة: نهار غياب = ساعة غياب
            Horaire.objects.create(classe=self.classe, jour=jour, debut=time(8), fin=time(9),
                                   matiere="Maths", salle="12", prof=self.prof)
        debut = date.today() - timedelta(days=20)
        self.eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=self.classe,
                                          absences_depuis=debut)
        autre = Eleve.objects.create(prenom="Sara", nom="Bennani", cne="A2", classe=self.classe, absences_depuis=debut)
        j, n = date.today() - timedelta(days=1), 0       # 3 أيام دراسة: Sara حضرات و Amine غاب (ممنوع)
        while n < 3:
            if j.isoweekday() != 7:
                Pointage.objects.create(eleve=autre, date_heure=datetime.combine(j, time(8)))
                # الأستاذ حل الباب: الحصة تقرات فعلاً (بلا هادشي التلاميذ ما كيتحسبوش غائبين)
                PointageProf.objects.create(prof=self.prof, date_heure=datetime.combine(j, time(7, 50)))
                n += 1
            j -= timedelta(days=1)
        self.parent = Parent.objects.create(user=User.objects.create_user("parent1", password="x"))
        self.parent.enfants.add(self.eleve)
        User.objects.create_user("admin1", password="x", is_staff=True)

    def entrer(self, username):
        r = self.client.post("/api/connexion/", json.dumps({"username": username, "password": "x"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        return {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}, r.json()["role"]

    def test_roles(self):
        admin, role = self.entrer("admin1")
        self.assertEqual(role, "admin")
        prof, role = self.entrer("prof1")
        self.assertEqual(role, "prof")
        parent, role = self.entrer("parent1")
        self.assertEqual(role, "parent")                                    # ولي الأمر كيدخل حتى هو
        self.assertEqual(Client().get("/api/app/tableau/").status_code, 401)
        for entete in (prof, parent):
            self.assertEqual(self.client.get("/api/app/eleves/", **entete).status_code, 403)
        self.assertEqual(self.client.get("/api/classes/", **parent).status_code, 403)
        self.assertEqual(self.client.get("/api/app/parent/", **admin).status_code, 403)
        self.assertEqual(self.client.get("/api/app/tableau/", **admin).json()["nb_bloques"], 1)

    def test_admin_eleve(self):
        admin, _ = self.entrer("admin1")
        donnees = {"prenom": "Mona", "nom": "Idrissi", "sexe": "F", "cne": "A3", "classe": self.classe.pk,
                   "empreinte_id": 50}
        r = self.client.post("/api/app/eleves/", json.dumps(donnees), content_type="application/json", **admin)
        self.assertEqual(r.status_code, 400)
        self.assertIn("empreinte_id", r.json()["erreurs"])                  # 50 ديال الأستاذ
        donnees["empreinte_id"] = 51
        r = self.client.post("/api/app/eleves/", json.dumps(donnees), content_type="application/json", **admin)
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Eleve.objects.get(cne="A3").code_pin)
        self.assertEqual(Eleve.objects.get(cne="A3").sexe, "F")
        r = self.client.get(f"/api/app/eleves/{self.eleve.pk}/", **admin)
        self.assertTrue(r.json()["bloque"])
        self.assertEqual(r.json()["procedure"]["total"], 3)                 # 3 أيام كاملة بلا مبرر
        self.assertEqual(r.json()["procedure"]["derniere"], "تكرار الغياب")
        self.client.post(f"/api/app/eleves/{self.eleve.pk}/debloquer/", **admin)
        self.eleve.refresh_from_db()
        self.assertEqual(self.eleve.absences_depuis, date.today())

    def test_absence_prof(self):
        prof, _ = self.entrer("prof1")
        lundi = date.today() + timedelta(days=7 - date.today().weekday())
        r = self.client.post("/api/app/prof/absences/", {
            "date_debut": lundi.isoformat(), "date_fin": lundi.isoformat(), "motif": "Formation",
            "fichier": SimpleUploadedFile("c.pdf", PDF, content_type="application/pdf")}, **prof)
        self.assertEqual(r.status_code, 201)
        admin, _ = self.entrer("admin1")
        a = AbsenceProf.objects.get()
        r = self.client.post(f"/api/app/absences-profs/{a.pk}/accepter/", json.dumps({"remarque": "ok"}),
                             content_type="application/json", **admin)
        self.assertEqual(r.json()["statut"], "accepte")
        self.assertEqual(self.client.get("/api/app/compteurs/", **prof).json()["decisions"], 1)
        self.assertTrue(Notification.objects.filter(parent=self.parent, type="prof_absent").exists())

    def test_parent_justificatif(self):
        parent, _ = self.entrer("parent1")
        r = self.client.get("/api/app/parent/", **parent)
        self.assertTrue(r.json()["enfants"][0]["justificatif"])             # ممنوع: خاص المبرر
        r = self.client.post(f"/api/app/parent/enfants/{self.eleve.pk}/justificatif/", {
            "motif": "Maladie", "fichier": SimpleUploadedFile("j.pdf", PDF, content_type="application/pdf")}, **parent)
        self.assertEqual(r.status_code, 201)
        notifs = self.client.get("/api/app/parent/notifications/", **parent).json()["notifications"]
        self.assertTrue(any(n["type"] == "absence" for n in notifs))
        admin, _ = self.entrer("admin1")
        j = self.client.get("/api/app/justificatifs/", **admin).json()["justificatifs"][0]
        self.assertIn(j["delai"]["jours"], (3, 4))                          # من أول غياب (الأحد ما فيهش قراية)
        self.assertEqual(j["delai"]["ok"], j["delai"]["jours"] <= 3)
        self.assertEqual(Client().get(j["fichier"]).status_code, 200)       # الرابط المؤقت كيخدم بلا حساب
        self.assertEqual(Client().get(j["fichier"][:-4] + "xx/").status_code, 404)
        self.client.post(f"/api/app/justificatifs/{j['id']}/accepter/", json.dumps({}),
                         content_type="application/json", **admin)
        self.assertEqual(Justificatif.objects.get().statut, "accepte")
        self.assertFalse(self.client.get("/api/app/parent/", **parent).json()["enfants"][0]["bloque"])

    def test_procedure_absences(self):
        admin, _ = self.entrer("admin1")
        prof, _ = self.entrer("prof1")
        self.assertEqual(self.client.get("/api/app/procedure/", **prof).status_code, 403)
        r = self.client.get("/api/app/procedure/", **admin).json()
        # Amine غاب 3 أيام كاملة بلا مبرر: يوم، يومين، التكرار
        self.assertEqual(sorted(m["etape"] for m in r["mesures"]), ["jour1", "jour2", "recidive"])
        self.assertEqual([(s["eleve_id"], s["total"]) for s in r["suivi"]], [(self.eleve.pk, 3)])
        m = r["mesures"][0]
        self.assertEqual(Client().get(m["courrier"]).status_code, 200)       # المراسلة: كتطبع بلا حساب
        self.assertContains(Client().get(m["courrier"]), "Amine Alaoui")
        r = self.client.post(f"/api/app/procedure/{m['id']}/fait/", json.dumps({"note": "اتصلنا بالأب"}),
                             content_type="application/json", **admin)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post(f"/api/app/procedure/{m['id']}/fait/", **admin).status_code, 400)
        r = self.client.get("/api/app/procedure/?statut=fait", **admin).json()
        self.assertEqual(r["nb"], {"a_faire": 2, "fait": 1})
        self.assertEqual((r["mesures"][0]["note"], r["mesures"][0]["fait_par"]), ("اتصلنا بالأب", "admin1"))
        r = self.client.get(f"/api/app/procedure/?statut=tout&eleve={self.eleve.pk}", **admin).json()
        self.assertEqual((r["eleve"]["id"], len(r["mesures"])), (self.eleve.pk, 3))
        self.assertEqual(self.client.get("/api/app/procedure/?classe=x&eleve=y", **admin).status_code, 200)
        self.assertEqual(self.client.get("/api/app/compteurs/", **admin).json()["mesures"], 2)
        r = self.client.get("/api/app/procedure/rapport/?mois=2026-99", **admin).json()     # شهر غالط: هاد الشهر
        self.assertEqual(r["mois"], date.today().strftime("%Y-%m"))
        self.assertEqual([x["niveau"] for x in r["lignes"]][:3], ["1APIC", "2APIC", "3APIC"])
        self.assertEqual(len(r["lignes"][0]["cellules"]), 4)                 # 4 فئات × (ذكور، إناث، المجموع)
        self.assertEqual(Client().get(r["imprimer"]).status_code, 200)
        # المبرر تقبل: المراحل اللي ما تداروش كيتحيدو (بحال الموقع)
        from .parents import decider_justificatif
        j = Justificatif.objects.create(eleve=self.eleve, depuis=self.eleve.absences_depuis, fichier="j.pdf")
        decider_justificatif(j, True, User.objects.get(username="admin1"))
        r = self.client.get("/api/app/procedure/?statut=tout", **admin).json()
        self.assertEqual(r["nb"], {"a_faire": 0, "fait": 1})

    def test_parent_procedure(self):
        parent, _ = self.entrer("parent1")
        notifs = self.client.get("/api/app/parent/notifications/", **parent).json()["notifications"]
        mesures = [n for n in notifs if n["type"] == "mesure_absence"]
        self.assertEqual(len(mesures), 3)
        self.assertTrue(all(n["titre"].startswith("مسطرة الغياب: ") and n["fin"] for n in mesures))

    def test_prof_alertes(self):
        from .models import AlerteProf
        prof, _ = self.entrer("prof1")
        jour = date.today() - timedelta(days=1)
        while jour.isoweekday() == 7:
            jour -= timedelta(days=1)
        h = Horaire.objects.get(prof=self.prof, jour=jour.isoweekday())
        AlerteProf.objects.create(horaire=h, prof=self.prof, jour=jour)
        r = self.client.get("/api/app/prof/", **prof).json()
        self.assertEqual([(a["jour"], a["etat"]) for a in r["alertes"]], [(jour.isoformat(), "a_justifier")])
        self.assertEqual(self.client.get("/api/app/compteurs/", **prof).json()["alertes"], 1)
        r = self.client.post("/api/app/prof/absences/", {
            "date_debut": jour.isoformat(), "date_fin": jour.isoformat(), "motif": "Malade",
            "fichier": SimpleUploadedFile("c.pdf", PDF, content_type="application/pdf")}, **prof)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/api/app/prof/absences/", **prof).json()["alertes"], [])
        admin, _ = self.entrer("admin1")
        r = self.client.get(f"/api/app/presence-profs/?date={jour.isoformat()}", **admin).json()
        self.assertEqual([s["justif"]["etat"] for s in r["seances"] if s["justif"]], ["en_attente"])

    def test_mot_de_passe_app(self):
        parent, _ = self.entrer("parent1")
        autre, _ = self.entrer("parent1")                              # نفس الحساب فتيليفون آخر

        def envoyer(entete, ancien, nouveau):
            return self.client.post("/api/app/mot-de-passe/", json.dumps({
                "old_password": ancien, "new_password1": nouveau, "new_password2": nouveau}),
                content_type="application/json", **entete)

        r = envoyer(parent, "faux", "Ma-fille-2026")
        self.assertEqual(r.status_code, 400)
        self.assertIn("old_password", r.json()["erreurs"])
        r = envoyer(parent, "x", "12345678")                            # أرقام فقط، ومشهورة
        self.assertEqual(r.status_code, 400)
        self.assertIn("new_password2", r.json()["erreurs"])
        r = envoyer(parent, "x", "Ma-fille-2026")
        self.assertEqual(r.status_code, 200)
        nouveau = {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}
        self.assertEqual(self.client.get("/api/app/parent/", **nouveau).status_code, 200)
        self.assertEqual(self.client.get("/api/app/parent/", **autre).status_code, 401)     # التيليفون الآخر خرج
        r = self.client.post("/api/connexion/", json.dumps({"username": "parent1", "password": "Ma-fille-2026"}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        # الإدارة: «اختارها صاحب الحساب»، و«كلمات مرور للحسابات الناقصة» ما كتقيسوش
        from .identifiants import connu, donner_manquants, personnes
        u = User.objects.get(username="parent1")
        self.assertIsNone(connu(u))
        self.assertTrue(personnes("parents")[0]["personnel"])
        self.assertEqual(donner_manquants("parents"), 0)
        self.assertTrue(User.objects.get(username="parent1").check_password("Ma-fille-2026"))
        admin, _ = self.entrer("admin1")
        r = self.client.get("/api/app/identifiants/?voir=parents", **admin).json()
        self.assertEqual((r["nb_inconnus"], r["personnes"][0]["personnel"]), (0, True))
        # الإدارة عطاتو وحدة جديدة (نساها): كتولي معروفة من جديد، والتوكن ديالو كيسالا
        r = self.client.post(f"/api/app/identifiants/parent/{self.parent.pk}/nouveau/", **admin)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(personnes("parents")[0]["personnel"])
        self.assertEqual(self.client.get("/api/app/parent/", **nouveau).status_code, 401)
        # 5 محاولات بكلمة مرور غالطة: كنحبسو 15 دقيقة
        prof, _ = self.entrer("prof1")
        for _ in range(5):
            self.assertEqual(envoyer(prof, "faux", "Abc-12345xy").status_code, 400)
        self.assertEqual(envoyer(prof, "x", "Abc-12345xy").status_code, 429)
        self.assertTrue(User.objects.get(username="prof1").check_password("x"))

    def test_mot_de_passe_site(self):
        for nom in ("admin1", "prof1", "parent1"):
            c = Client()
            self.assertTrue(c.login(username=nom, password="x"))
            self.assertContains(c.get("/mot-de-passe/"), "old_password")
            r = c.post("/mot-de-passe/", {"old_password": "x", "new_password1": "Bio-School-26",
                                          "new_password2": "Bio-School-26"})
            self.assertEqual(r.status_code, 302)
            self.assertEqual(c.get("/mot-de-passe/").status_code, 200)          # هاد المتصفح مازال داخل
            self.assertTrue(User.objects.get(username=nom).check_password("Bio-School-26"))
            r = c.post("/mot-de-passe/", {"old_password": "faux", "new_password1": "Zz-998877aa",
                                          "new_password2": "Zz-998877aa"})
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.context["form"].errors["old_password"])
        c = Client()
        c.login(username="admin1", password="Bio-School-26")
        self.assertContains(c.get("/"), "/mot-de-passe/")                          # الرابط فالقائمة
        from .models import Identifiant
        self.assertFalse(Identifiant.objects.filter(user__username="admin1").exists())
        self.assertContains(c.get("/identifiants/?voir=parents"), "اختارها صاحب الحساب")
