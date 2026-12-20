"""التجارب ديال v5: حسابات الدخول (الطباعة ديال اسم المستخدم وكلمة المرور) فالموقع والتطبيق،
والصفحات الجداد فالتطبيق (الإحصائيات، حضور الأساتذة، العطل، الرموز ديال الأساتذة). python manage.py test ecole"""
import json
import time as horloge
from datetime import date, time, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core import signing
from django.test import Client, TestCase

from .identifiants import CHIFFRES, LETTRES, connu, definir, nouveau_mot_de_passe
from .models import AlerteProf, Classe, Eleve, Horaire, Notification, Parent, Professeur, Vacance
from .views_app import SEL_FICHIER


class IdentifiantsTests(TestCase):
    def setUp(self):
        self.classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        self.autre_classe = Classe.objects.create(niveau="2APIC", nom="2APIC-1")
        self.eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=self.classe)
        self.eleve2 = Eleve.objects.create(prenom="Sara", nom="Bennani", cne="A2", classe=self.autre_classe)
        # حسابات قدام (قبل v5): كلمة المرور ما معروفاش
        self.prof = Professeur.objects.create(user=User.objects.create_user("prof1", password="ancien", first_name="Ahmed",
                                                                            last_name="Benali"), ppr="P1")
        self.parent = Parent.objects.create(user=User.objects.create_user("parent1", password="ancien", first_name="Fatima"))
        self.parent.enfants.add(self.eleve)
        self.parent2 = Parent.objects.create(user=User.objects.create_user("parent2", password="ancien"))
        self.parent2.enfants.add(self.eleve2)
        User.objects.create_user("admin1", password="x", is_staff=True)
        self.client.login(username="admin1", password="x")

    def test_mot_de_passe_lisible(self):
        for _ in range(50):
            m = nouveau_mot_de_passe()
            self.assertEqual(len(m), 8)
            self.assertTrue(all(c in LETTRES for c in m[:4]) and all(c in CHIFFRES for c in m[4:]))

    def test_ajout_prof_sans_mot_de_passe(self):
        r = self.client.post("/professeurs/", {"prenom": "Nadia", "nom": "Idrissi", "ppr": "P9", "username": "nadia"},
                             follow=True)
        self.assertEqual(r.status_code, 200)
        u = User.objects.get(username="nadia")
        mdp = connu(u)
        self.assertIsNotNone(mdp)                                        # تصاوبات بوحدها وتحفظات
        self.assertContains(r, mdp)                                      # الرسالة فيها كلمة المرور
        self.assertTrue(Client().login(username="nadia", password=mdp))

    def test_ajout_parent_avec_mot_de_passe(self):
        self.client.post("/parents/", {"prenom": "Karim", "nom": "Tazi", "enfants": [self.eleve.pk],
                                       "username": "karim", "password": "Secret123!"})
        self.assertEqual(connu(User.objects.get(username="karim")), "Secret123!")

    def test_modifier_garde_ou_change(self):
        definir(self.prof.user, "abcd2345")
        donnees = {"prenom": "Ahmed", "nom": "Benali", "ppr": "P1", "username": "prof1"}
        self.client.post(f"/professeurs/{self.prof.pk}/modifier/", {**donnees, "password": ""})
        self.prof.user.refresh_from_db()
        self.assertEqual(connu(self.prof.user), "abcd2345")              # خاوية: ما تبدلاتش
        self.client.post(f"/professeurs/{self.prof.pk}/modifier/", {**donnees, "password": "zzzz9999"})
        self.prof.user.refresh_from_db()
        self.assertEqual(connu(self.prof.user), "zzzz9999")

    def test_page_et_inconnus(self):
        r = self.client.get("/identifiants/?voir=profs")
        self.assertContains(r, "prof1")
        self.assertContains(r, "غير معروفة")
        r = self.client.get(f"/identifiants/?voir=c{self.classe.pk}")      # أولياء الأمور ديال قسم
        self.assertContains(r, "parent1")
        self.assertNotContains(r, "parent2")

    def test_nouveau_un_compte(self):
        self.client.post(f"/identifiants/parent/{self.parent.pk}/nouveau/")
        self.parent.user.refresh_from_db()
        mdp = connu(self.parent.user)
        self.assertIsNotNone(mdp)
        self.assertTrue(Client().login(username="parent1", password=mdp))
        self.assertFalse(Client().login(username="parent1", password="ancien"))   # القديمة ما بقاتش

    def test_nouveaux_pour_les_inconnus(self):
        definir(self.parent.user, "gard2345")
        self.client.post("/identifiants/nouveaux/", {"voir": "parents"})
        self.parent.user.refresh_from_db()
        self.assertEqual(connu(self.parent.user), "gard2345")            # اللي معروفة ما تبدلاتش
        self.assertIsNotNone(connu(User.objects.get(username="parent2")))
        self.assertIsNone(connu(self.prof.user))                         # الأساتذة ما تقاسوش

    def test_change_ailleurs_devient_inconnu(self):
        definir(self.prof.user, "abcd2345")
        u = User.objects.get(pk=self.prof.user.pk)
        u.set_password("autre-chose")                                     # بحال /admin/
        u.save()
        self.assertIsNone(connu(u))

    def test_impression(self):
        mdp = definir(self.parent.user)
        r = self.client.get("/identifiants/imprimer/?voir=parents")
        self.assertContains(r, mdp)
        self.assertContains(r, "parent1")
        self.assertContains(r, "Amine Alaoui")                            # الأبناء فالورقة
        self.assertContains(r, "/login/")
        self.assertContains(r, "بدون ورقة")                              # parent2: ما معروفاش
        r = self.client.get(f"/identifiants/imprimer/?voir=parents&ids={self.parent2.pk}")
        self.assertNotContains(r, mdp)

    def test_reserve_a_la_direction(self):
        c = Client()
        self.assertTrue(c.login(username="parent1", password="ancien"))
        for url in ("/identifiants/", "/identifiants/imprimer/?voir=parents"):
            self.assertEqual(c.get(url).status_code, 302)
        self.assertEqual(c.post(f"/identifiants/parent/{self.parent.pk}/nouveau/").status_code, 302)
        self.assertTrue(Client().login(username="parent1", password="ancien"))   # ما تبدلاتش


class AppV5Tests(TestCase):
    def setUp(self):
        self.classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        self.eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=self.classe)
        self.prof = Professeur.objects.create(user=User.objects.create_user("prof1", password="x", first_name="Ahmed",
                                                                            last_name="Benali"), ppr="P1")
        self.parent = Parent.objects.create(user=User.objects.create_user("parent1", password="x"))
        self.parent.enfants.add(self.eleve)
        User.objects.create_user("admin1", password="x", is_staff=True)

    def entrer(self, username):
        r = self.client.post("/api/connexion/", json.dumps({"username": username, "password": "x"}),
                             content_type="application/json")
        return {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}

    def test_identifiants_api_et_lien(self):
        admin, prof = self.entrer("admin1"), self.entrer("prof1")
        r = self.client.get("/api/app/identifiants/?voir=parents", **admin).json()
        self.assertEqual(r["nb_inconnus"], 1)
        self.assertIsNone(r["personnes"][0]["mot_de_passe"])
        r = self.client.post(f"/api/app/identifiants/parent/{self.parent.pk}/nouveau/", **admin).json()
        mdp = r["mot_de_passe"]
        self.assertTrue(Client().login(username="parent1", password=mdp))
        lien = self.client.get(f"/api/app/identifiants/imprimer/?voir=parents&ids={self.parent.pk}", **admin).json()["url"]
        page = Client().get(lien)                                          # المتصفح: بلا توكن
        self.assertContains(page, mdp)
        self.assertEqual(page["Cache-Control"], "no-store")
        # الرابط كيسالا من بعد 15 دقيقة
        with mock.patch("ecole.views_app.time.time", return_value=horloge.time() + 16 * 60):
            self.assertEqual(Client().get(lien).status_code, 404)
        # غير الإدارة: الرابط ديال ولي الأمر ما كيخدمش
        faux = signing.dumps({"t": "identifiants", "pk": 0, "u": self.parent.user.pk, "voir": "parents",
                              "exp": int(horloge.time()) + 600}, salt=SEL_FICHIER, compress=True)
        self.assertEqual(Client().get(f"/api/app/fichier/{faux}/").status_code, 404)
        self.assertEqual(self.client.get("/api/app/identifiants/", **prof).status_code, 403)
        r = self.client.post("/api/app/identifiants/nouveaux/", json.dumps({"voir": "profs"}),
                             content_type="application/json", **admin).json()
        self.assertEqual(r["nb"], 1)
        # كلمة مرور جديدة من الإدارة: التيليفون اللي كان داخل بالقديمة كيخرج (v6)
        self.assertEqual(self.client.get("/api/app/prof/", **prof).status_code, 401)

    def test_ajout_par_app_donne_le_mot_de_passe(self):
        admin = self.entrer("admin1")
        r = self.client.post("/api/app/profs/", json.dumps({"prenom": "Nadia", "nom": "Idrissi", "ppr": "P9",
                                                            "username": "nadia", "password": ""}),
                             content_type="application/json", **admin)
        self.assertEqual(r.status_code, 201)
        d = r.json()
        self.assertEqual(d["username"], "nadia")
        self.assertTrue(Client().login(username="nadia", password=d["mot_de_passe"]))
        self.assertContains(Client().get(d["impression"]), d["mot_de_passe"])
        r = self.client.post("/api/app/parents/", json.dumps({"prenom": "Karim", "nom": "Tazi", "telephone": "",
                                                              "enfants": [self.eleve.pk], "username": "karim",
                                                              "password": "Secret123!"}),
                             content_type="application/json", **admin)
        self.assertEqual(r.json()["mot_de_passe"], "Secret123!")

    def test_codes_profs(self):
        admin = self.entrer("admin1")
        r = self.client.get("/api/app/codes/?voir=profs", **admin).json()
        self.assertTrue(r["profs"])
        ancien = r["eleves"][0]["pin"]
        self.assertEqual(len(ancien), 6)
        r = self.client.post(f"/api/app/codes/prof/{self.prof.pk}/nouveau/", **admin).json()
        self.assertNotEqual(r["pin"], ancien)

    def test_statistiques_presence_vacances(self):
        admin = self.entrer("admin1")
        self.assertIn("kpi", self.client.get("/api/app/statistiques/", **admin).json())
        Horaire.objects.create(classe=self.classe, jour=date.today().isoweekday(), debut=time(0, 0), fin=time(23, 59),
                               matiere="Maths", salle="12", prof=self.prof)
        r = self.client.get("/api/app/presence-profs/", **admin).json()
        self.assertEqual(len(r["seances"]), 1)
        r = self.client.post("/api/app/vacances/", json.dumps({"titre": "عطلة", "date_debut": date.today().isoformat(),
                                                               "date_fin": (date.today() + timedelta(days=3)).isoformat()}),
                             content_type="application/json", **admin)
        self.assertEqual(r.status_code, 201)
        v = Vacance.objects.get()
        r = self.client.post(f"/api/app/vacances/{v.pk}/", json.dumps({"titre": "عطلة", "date_debut": "2026-12-10",
                                                                        "date_fin": "2026-12-01"}),
                             content_type="application/json", **admin)
        self.assertEqual(r.status_code, 400)                              # النهاية قبل البداية
        self.assertEqual(self.client.get("/api/app/vacances/", **admin).json()["vacances"][0]["etat"], "en_cours")
        self.assertIn("vacances", self.client.get("/api/app/prof/", **self.entrer("prof1")).json())
        self.assertEqual(self.client.get("/api/app/parent/", **self.entrer("parent1")).json()["vacances"][0]["titre"],
                         "عطلة")
        self.client.post(f"/api/app/vacances/{v.pk}/supprimer/", **admin)
        self.assertFalse(Vacance.objects.exists())

    def test_notification_prof_non_arrive(self):
        h = Horaire.objects.create(classe=self.classe, jour=date.today().isoweekday(), debut=time(8), fin=time(9),
                                   matiere="Maths", salle="12", prof=self.prof)
        a = AlerteProf.objects.create(horaire=h, prof=self.prof, jour=date.today(), arrive_le=time(8, 40))
        Notification.objects.create(parent=self.parent, eleve=self.eleve, type="prof_non_arrive", jour=date.today(),
                                    alerte_prof=a)
        r = self.client.get("/api/app/parent/notifications/", **self.entrer("parent1")).json()
        n = r["notifications"][0]
        self.assertIn("Ahmed Benali", n["texte"])
        self.assertIn("لم يحضر", n["texte"])
        self.assertIn("08:40", n["fin"])
        k = self.client.get("/api/app/compteurs/", **self.entrer("admin1")).json()
        self.assertEqual(len(k["profs"]), 1)                               # الإدارة: الأستاذ ما جاش
        self.client.get(f"/api/app/presence-profs/?date={date.today().isoformat()}", **self.entrer("admin1"))
        self.assertEqual(self.client.get("/api/app/compteurs/", **self.entrer("admin1")).json()["profs"], [])

    def test_toutes_les_pages(self):
        """كل الصفحات ديال التطبيق كيجاوبو (الإدارة، الأستاذ، ولي الأمر)."""
        Horaire.objects.create(classe=self.classe, jour=1, debut=time(8), fin=time(9), matiere="Maths", salle="1",
                               prof=self.prof)
        admin = self.entrer("admin1")
        for url in ["tableau/", "eleves/", f"eleves/{self.eleve.pk}/", "classes/", f"classes/{self.classe.pk}/",
                    "profs/", "emploi/", "pointages/", "rapports/", "parents/", "justificatifs/", "absences-profs/",
                    "visages/", "codes/", "codes/?voir=profs", "identifiants/", "identifiants/?voir=profs",
                    f"identifiants/?voir=parents&classe={self.classe.pk}", "statistiques/", "presence-profs/",
                    "vacances/", "compteurs/"]:
            r = self.client.get("/api/app/" + url, **admin)
            self.assertEqual(r.status_code, 200, url)
        self.assertIn("liste", self.client.get(f"/api/app/classes/{self.classe.pk}/", **admin).json())
        prof = self.entrer("prof1")
        for url in ["prof/", "prof/absences/", "compteurs/"]:
            self.assertEqual(self.client.get("/api/app/" + url, **prof).status_code, 200, url)
        parent = self.entrer("parent1")
        for url in ["parent/", "parent/notifications/", f"parent/enfants/{self.eleve.pk}/", "parent/assistant/",
                    "compteurs/"]:
            self.assertEqual(self.client.get("/api/app/" + url, **parent).status_code, 200, url)
