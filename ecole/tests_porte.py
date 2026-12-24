"""v7: فتح الباب عن بعد (الأستاذ والإدارة، الموقع والتطبيق، والجهاز كيسول كل 2 ثواني)."""
import json
import re
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

from .models import OuverturePorte, Parent, PointageProf, Professeur


class PorteTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("admin1", password="x", is_staff=True)
        self.prof = Professeur.objects.create(
            user=User.objects.create_user("prof1", password="x", first_name="Ahmed", last_name="Benali"), ppr="P1")
        Parent.objects.create(user=User.objects.create_user("parent1", password="x"))
        self.cle = {"HTTP_X_DEVICE_KEY": settings.CLE_APPAREIL}

    def entrer(self, nom):
        r = self.client.post("/api/connexion/", json.dumps({"username": nom, "password": "x"}),
                             content_type="application/json")
        return {"HTTP_AUTHORIZATION": "Bearer " + r.json()["token"]}

    def appareil(self):
        return self.client.get("/api/porte/commande/", **self.cle).json()

    def test_application(self):
        prof, parent, admin = self.entrer("prof1"), self.entrer("parent1"), self.entrer("admin1")
        self.assertEqual(self.client.post("/api/app/porte/ouvrir/", **parent).status_code, 403)
        r = self.client.post("/api/app/porte/ouvrir/", **prof)
        self.assertEqual(r.status_code, 403)                                   # ما دخلش من الباب اليوم
        self.assertIn("سجّل دخولك", r.json()["message"])
        self.assertFalse(self.client.get("/api/app/prof/", **prof).json()["porte"]["autorise"])
        PointageProf.objects.create(prof=self.prof, date_heure=timezone.now())
        self.assertTrue(self.client.get("/api/app/prof/", **prof).json()["porte"]["autorise"])
        self.assertEqual(self.appareil(), {"ok": True, "ouvrir": False})
        r = self.client.post("/api/app/porte/ouvrir/", **prof)
        self.assertEqual(r.status_code, 201)
        i = r.json()["id"]
        self.assertEqual(self.client.get(f"/api/app/porte/ouvrir/{i}/", **prof).json()["etat"], "attente")
        self.assertEqual(self.appareil(), {"ok": True, "ouvrir": True, "par": "Ahmed Benali"})
        self.assertFalse(self.appareil()["ouvrir"])                            # الأمر كيتنفذ مرة وحدة
        self.assertEqual(self.client.get(f"/api/app/porte/ouvrir/{i}/", **prof).json()["etat"], "ouverte")
        t = self.client.get("/api/app/tableau/", **admin).json()["porte"]
        self.assertTrue(t["autorise"] and t["en_ligne"])
        self.assertEqual([(h["nom"], h["etat"]) for h in t["historique"]], [("Ahmed Benali", "ouverte")])
        # جوج طلبات فنفس الوقت: فتحة وحدة
        self.client.post("/api/app/porte/ouvrir/", **admin)
        self.client.post("/api/app/porte/ouvrir/", **prof)
        self.assertTrue(self.appareil()["ouvrir"])
        self.assertFalse(self.appareil()["ouvrir"])
        # أمر قديم (أكثر من 20 ثانية): ما كيتنفذش
        o = OuverturePorte.objects.create(par=User.objects.get(username="admin1"), source="app")
        OuverturePorte.objects.filter(pk=o.pk).update(cree_le=timezone.now() - timedelta(seconds=30))
        self.assertFalse(self.appareil()["ouvrir"])
        self.assertEqual(self.client.get(f"/api/app/porte/ouvrir/{o.pk}/", **admin).json()["etat"], "expiree")
        self.assertEqual(self.client.get(f"/api/app/porte/ouvrir/{o.pk}/", **prof).status_code, 404)
        self.assertEqual(self.client.get("/api/porte/commande/").status_code, 403)      # بلا الساروت

    def test_site(self):
        c = Client(enforce_csrf_checks=True)
        self.assertTrue(c.login(username="prof1", password="x"))
        self.assertContains(c.get("/prof/"), "سجّل دخولك عند الباب اليوم")
        PointageProf.objects.create(prof=self.prof, date_heure=timezone.now())
        page = c.get("/prof/").content.decode()
        self.assertIn('action="/porte/ouvrir/"', page)
        jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
        self.assertEqual(c.post("/porte/ouvrir/").status_code, 403)                     # بلا CSRF
        r = c.post("/porte/ouvrir/", {"csrfmiddlewaretoken": jeton})
        self.assertEqual(r.status_code, 200)
        i = r.json()["id"]
        self.assertEqual(c.get(f"/porte/ouvrir/{i}/").json()["etat"], "attente")
        self.assertTrue(self.appareil()["ouvrir"])
        self.assertEqual(c.get(f"/porte/ouvrir/{i}/").json()["etat"], "ouverte")
        a = Client()
        a.login(username="admin1", password="x")
        tableau = a.get("/")
        self.assertContains(tableau, "آخر عمليات الفتح عن بعد")
        self.assertContains(tableau, "Ahmed Benali")
        self.assertContains(tableau, "الباب متصل")
        p = Client()
        p.login(username="parent1", password="x")
        self.assertEqual(p.post("/porte/ouvrir/").status_code, 403)


class EnLigneTousLesProcessusTests(TestCase):
    """v10: الجهاز كيسول عامل (gunicorn) والتطبيق كيسول عامل آخر: «الباب متصل» خاصها تبان عند الجوج."""

    def test_contact_vu_par_un_autre_processus(self):
        import os
        import time
        from django.core.cache import cache
        from . import porte
        porte.noter_contact()
        cache.delete(porte.CLE_CONTACT)                     # عامل آخر: الذاكرة ديالو خاوية
        self.assertTrue(porte.en_ligne())
        vieux = time.time() - 60
        os.utime(porte.FICHIER_CONTACT, (vieux, vieux))      # الجهاز ما سولش من دقيقة
        self.assertFalse(porte.en_ligne())
        porte.noter_contact()
        self.assertTrue(porte.en_ligne())

    def test_toute_requete_du_boitier_compte(self):
        """الجهاز كيتسنى قرار الإدارة (3 دقايق) وما كيسولش على «فتح الباب»: يبقى «متصل»."""
        import os
        from . import porte

        def oublier():
            cache.delete(porte.CLE_CONTACT)
            try:
                os.remove(porte.FICHIER_CONTACT)
            except OSError:
                pass
        oublier()
        self.assertFalse(porte.en_ligne())
        self.client.post("/api/pointages/", json.dumps({"empreinte_id": 999}), content_type="application/json",
                         HTTP_X_DEVICE_KEY=settings.CLE_APPAREIL)
        self.assertTrue(porte.en_ligne())
        oublier()
        self.client.post("/api/pointages/", json.dumps({"empreinte_id": 999}), content_type="application/json",
                         HTTP_X_DEVICE_KEY="faux")                      # ساروت غالط: ماشي الجهاز ديالنا
        self.assertFalse(porte.en_ligne())
