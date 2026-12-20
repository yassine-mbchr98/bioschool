import shutil
import tempfile
from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import Classe, Eleve, Horaire, Justificatif, Notification, Parent, Pointage
from .statistiques import absences_eleve

MEDIA_TEST = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ParentsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)

    def setUp(self):
        self.classe = Classe.objects.create(niveau="1APIC", nom="1APIC-1")
        for jour in range(1, 7):                    # حصة وحدة ديال ساعة: نهار غياب = ساعة غياب
            Horaire.objects.create(classe=self.classe, jour=jour, debut=time(8), fin=time(9),
                                   matiere="Maths", salle="12")
        debut = date.today() - timedelta(days=20)
        self.eleve = Eleve.objects.create(prenom="Amine", nom="Alaoui", cne="A1", classe=self.classe,
                                          absences_depuis=debut)
        autre = Eleve.objects.create(prenom="Sara", nom="Bennani", cne="A2", classe=self.classe,
                                     absences_depuis=debut)
        # 3 أيام دراسة (ماشي الأحد) فاتو، Sara حضرات و Amine غاب
        self.jours, j = [], date.today() - timedelta(days=1)
        while len(self.jours) < 3:
            if j.isoweekday() != 7:
                self.jours.append(j)
                Pointage.objects.create(eleve=autre, date_heure=datetime.combine(j, time(8)))
            j -= timedelta(days=1)

        u = User.objects.create_user("parent1", password="x")
        self.parent = Parent.objects.create(user=u)
        self.parent.enfants.add(self.eleve)
        self.admin = User.objects.create_user("admin1", password="x", is_staff=True)
        User.objects.create_user("parent2", password="x")
        Parent.objects.create(user=User.objects.get(username="parent2"))

    def test_parcours_complet(self):
        self.assertEqual(absences_eleve(self.eleve), 3)
        self.client.login(username="parent1", password="x")

        r = self.client.get("/")
        self.assertRedirects(r, "/parent/")
        r = self.client.get("/parent/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Notification.objects.filter(parent=self.parent, type="absence").count(), 3)
        self.assertTrue(Notification.objects.filter(parent=self.parent, type="justificatif").exists())
        self.client.get("/parent/")                                 # ما كيتعاودوش
        self.assertEqual(Notification.objects.exclude(type="mesure_absence").filter(parent=self.parent).count(), 4)
        # 3 أيام كاملة بلا مبرر: مسطرة الغياب (يوم، يومين، تكرار)
        self.assertEqual(Notification.objects.filter(parent=self.parent, type="mesure_absence").count(), 3)
        self.assertContains(self.client.get("/parent/"), "مسطرة الغياب")

        r = self.client.get(f"/parent/enfants/{self.eleve.pk}/")
        self.assertContains(r, "Maths")
        self.assertTrue(r.context["requis"])

        mauvais = SimpleUploadedFile("virus.exe", b"x")
        r = self.client.post(f"/parent/enfants/{self.eleve.pk}/", {"fichier": mauvais})
        self.assertEqual(Justificatif.objects.count(), 0)

        pdf = SimpleUploadedFile("certificat.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        r = self.client.post(f"/parent/enfants/{self.eleve.pk}/", {"fichier": pdf, "motif": "Malade"})
        self.assertEqual(r.status_code, 302)
        j = Justificatif.objects.get()
        self.assertEqual(j.nb_absences, 3)
        r = self.client.get(f"/parent/enfants/{self.eleve.pk}/")
        self.assertFalse(r.context["requis"])                       # ما يعاودش يصيفط

        # parent2 ما يشوفش التلميذ ولا الملف
        self.client.login(username="parent2", password="x")
        self.assertEqual(self.client.get(f"/parent/enfants/{self.eleve.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/justificatifs/{j.pk}/fichier/").status_code, 404)

        # الإدارة كتقبل: العداد كيرجع لصفر
        self.client.login(username="admin1", password="x")
        self.assertContains(self.client.get("/justificatifs/"), "Amine")
        self.assertEqual(self.client.get(f"/justificatifs/{j.pk}/fichier/").status_code, 200)
        self.client.post(f"/justificatifs/{j.pk}/accepter/", {"remarque": "OK"})
        j.refresh_from_db()
        self.eleve.refresh_from_db()
        self.assertEqual(j.statut, "accepte")
        self.assertEqual(absences_eleve(self.eleve), 0)
        self.assertTrue(Notification.objects.filter(parent=self.parent, type="justif_accepte").exists())

    def test_admin_cree_parent(self):
        self.client.login(username="admin1", password="x")
        r = self.client.post("/parents/", {"prenom": "Fatima", "nom": "Alaoui", "telephone": "0600000000",
                                           "enfants": [self.eleve.pk], "username": "fatima", "password": "Secret123!"})
        self.assertRedirects(r, "/parents/")
        p = Parent.objects.get(user__username="fatima")
        self.assertEqual(list(p.enfants.all()), [self.eleve])
        self.assertEqual(self.client.get(f"/parents/{p.pk}/modifier/").status_code, 200)

    def test_acces_interdit(self):
        self.client.login(username="parent1", password="x")
        self.assertEqual(self.client.get("/parents/").status_code, 302)        # ماشي الإدارة
        self.assertEqual(self.client.get("/justificatifs/").status_code, 302)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class AbsencesProfsTests(TestCase):
    """غياب الأساتذة: الطلب، القرار، الإشعارات، والغياب ديال التلاميذ."""

    def setUp(self):
        from .models import Professeur
        self.lundi = date.today() - timedelta(days=date.today().weekday() + 7)    # الإثنين ديال السيمانة اللي فاتت
        self.c1 = Classe.objects.create(niveau="2APIC", nom="2APIC-5")
        self.c2 = Classe.objects.create(niveau="2APIC", nom="2APIC-6")
        self.prof = Professeur.objects.create(user=User.objects.create_user("prof1", password="x", first_name="Yassine"), ppr="P1")
        self.autre_prof = Professeur.objects.create(user=User.objects.create_user("prof2", password="x"), ppr="P2")
        # c1: الإثنين غير مع prof1 / c2: الثلاثاء مع prof1، الإثنين مع prof2
        Horaire.objects.create(classe=self.c1, jour=1, debut=time(8), fin=time(10), matiere="الرياضيات", prof=self.prof, salle="1")
        Horaire.objects.create(classe=self.c2, jour=2, debut=time(8), fin=time(10), matiere="الرياضيات", prof=self.prof, salle="1")
        Horaire.objects.create(classe=self.c2, jour=1, debut=time(8), fin=time(10), matiere="اللغة العربية", prof=self.autre_prof, salle="2")
        self.e1 = Eleve.objects.create(prenom="Reda", nom="A", cne="C1", classe=self.c1, absences_depuis=self.lundi)
        self.e2 = Eleve.objects.create(prenom="Hajar", nom="B", cne="C2", classe=self.c2, absences_depuis=self.lundi)
        self.p1 = Parent.objects.create(user=User.objects.create_user("parent1", password="x"))
        self.p1.enfants.add(self.e1)
        self.p2 = Parent.objects.create(user=User.objects.create_user("parent2", password="x"))
        self.p2.enfants.add(self.e2)
        User.objects.create_user("admin1", password="x", is_staff=True)
        # المؤسسة كانت محلولة نهار الإثنين (شي تلميذ آخر حط صبعو)
        temoin = Eleve.objects.create(prenom="T", nom="T", cne="C3", classe=self.c2)
        Pointage.objects.create(eleve=temoin, date_heure=datetime.combine(self.lundi, time(8)))
        from .models import PointageProf            # الأساتذة حلو الباب (حصص الإثنين قراو فعلاً)
        for p in (self.prof, self.autre_prof):
            PointageProf.objects.create(prof=p, date_heure=datetime.combine(self.lundi, time(7, 50)))

    def envoyer(self, debut, fin, **kw):
        f = SimpleUploadedFile("certificat.pdf", b"%PDF-1.4", content_type="application/pdf")
        return self.client.post("/prof/absences/", {"date_debut": debut.isoformat(), "date_fin": fin.isoformat(),
                                                     "motif": "مرض", "fichier": f, **kw})

    def test_parcours_complet(self):
        from .models import AbsenceProf
        self.assertEqual(absences_eleve(self.e1, self.lundi + timedelta(days=1)), 2)   # Reda فاتتو حصة 8-10 الإثنين

        self.client.login(username="prof1", password="x")
        r = self.envoyer(self.lundi, self.lundi - timedelta(days=1))                  # النهاية قبل البداية
        self.assertEqual(r.status_code, 200)
        self.assertFalse(AbsenceProf.objects.exists())
        self.assertRedirects(self.envoyer(self.lundi, self.lundi), "/prof/absences/")
        self.envoyer(self.lundi, self.lundi)                                             # نفس المدة: مرفوض
        self.assertEqual(AbsenceProf.objects.count(), 1)
        a = AbsenceProf.objects.get()
        self.assertEqual(a.statut, "en_attente")

        self.client.login(username="prof2", password="x")
        self.assertEqual(self.client.get(f"/absences-profs/{a.pk}/fichier/").status_code, 404)

        self.client.login(username="admin1", password="x")
        self.assertContains(self.client.get("/absences-profs/"), "Yassine")
        self.client.post(f"/absences-profs/{a.pk}/accepter/")
        a.refresh_from_db()
        self.assertEqual(a.statut, "accepte")
        # غير ولي أمر c1 (عندها حصة مع prof1 نهار الإثنين). c2 ما عندهاش حصة معاه الإثنين
        self.assertTrue(Notification.objects.filter(parent=self.p1, type="prof_absent", absence_prof=a).exists())
        self.assertFalse(Notification.objects.filter(parent=self.p2, type="prof_absent").exists())
        self.client.post(f"/absences-profs/{a.pk}/accepter/")                          # ما كيتعاودش
        self.assertEqual(Notification.objects.filter(type="prof_absent").count(), 1)

        # الإثنين: جميع الحصص ديال c1 مع prof1 الغائب، إذن Reda ما غائبش
        self.assertEqual(absences_eleve(self.e1, self.lundi + timedelta(days=1)), 0)
        # c2: الحصة ديال الإثنين مع prof2 (حاضر)، إذن Hajar باقي غائبة
        self.assertEqual(absences_eleve(self.e2, self.lundi + timedelta(days=1)), 2)

        self.client.login(username="prof1", password="x")
        self.assertContains(self.client.get("/prof/"), 'class="side-badge">1<')
        self.assertContains(self.client.get("/prof/absences/"), "alert-success")
        self.assertNotContains(self.client.get("/prof/absences/"), "alert-success")   # تشاف

        self.client.login(username="parent1", password="x")
        self.client.cookies["django_language"] = "fr"
        r = self.client.get("/parent/")
        self.assertContains(r, "Mathématiques")
        self.assertContains(r, "Le/la professeur(e)")

    def test_refus(self):
        from .models import AbsenceProf
        self.client.login(username="prof1", password="x")
        self.envoyer(self.lundi, self.lundi + timedelta(days=1))
        a = AbsenceProf.objects.get()
        self.client.login(username="admin1", password="x")
        self.client.post(f"/absences-profs/{a.pk}/refuser/", {"remarque": "وثيقة ناقصة"})
        a.refresh_from_db()
        self.assertEqual((a.statut, a.remarque), ("refuse", "وثيقة ناقصة"))
        self.assertFalse(Notification.objects.filter(type="prof_absent").exists())
        self.assertEqual(absences_eleve(self.e1, self.lundi + timedelta(days=1)), 2)


class HeuresAbsenceTests(TestCase):
    """الغياب بالساعات: الحصص اللي سالاو قبل ما يوصل التلميذ للباب كيتحسبو غياب."""

    def setUp(self):
        self.classe = Classe.objects.create(niveau="2APIC", nom="2APIC-5")
        self.jeudi = date.today() - timedelta(days=(date.today().isoweekday() - 4) % 7 or 7)
        for d, f in [(8, 9), (9, 10), (14, 15), (15, 16)]:          # بحال الخميس ديال 2APIC5
            Horaire.objects.create(classe=self.classe, jour=4, debut=time(d), fin=time(f), matiere="M", salle="1")
        self.eleve = Eleve.objects.create(prenom="Hajar", nom="N", cne="H1", classe=self.classe,
                                          absences_depuis=self.jeudi)
        temoin = Eleve.objects.create(prenom="T", nom="T", cne="H2", classe=self.classe)
        Pointage.objects.create(eleve=temoin, date_heure=datetime.combine(self.jeudi, time(7, 55)))

    def test_arrivee_tardive(self):
        from .services import entree_eleve
        from .statistiques import absences_detail
        lendemain = self.jeudi + timedelta(days=1)
        self.assertEqual(absences_eleve(self.eleve, lendemain), 4)                 # ما جاتش كاع: 4 ساعات
        Pointage.objects.create(eleve=self.eleve, date_heure=datetime.combine(self.jeudi, time(15)))
        self.assertEqual(absences_eleve(self.eleve, lendemain), 3)                 # وصلات 15:00: فاتوها 3
        self.assertEqual(absences_detail(self.eleve, self.jeudi, lendemain), [(self.jeudi, 3)])
        # 3 ساعات = الحد: الباب ما كيتحلش والإشعار كيوصل لولي الأمر
        parent = Parent.objects.create(user=User.objects.create_user("p", password="x"))
        parent.enfants.add(self.eleve)
        r = entree_eleve(self.eleve, datetime.combine(lendemain + timedelta(days=6), time(7, 55)))
        self.assertEqual(r["action"], "bloque")
        self.assertEqual(r["demande"].nb_absences, 3)
        self.assertTrue(Notification.objects.filter(parent=parent, type="bloque", minutes=3).exists())


class AssistantTests(TestCase):
    """المساعد: الأسئلة المعروفة كتتجاوب محلياً، والباقي كيمشي لـ Claude (mock، بلا ما نخلصو)."""

    def setUp(self):
        self.classe = Classe.objects.create(niveau="2APIC", nom="2APIC-5")
        Horaire.objects.create(classe=self.classe, jour=1, debut=time(8), fin=time(10), matiere="الرياضيات", salle="06")
        self.eleve = Eleve.objects.create(prenom="Hajar", nom="N", cne="X1", classe=self.classe)
        autre = Eleve.objects.create(prenom="Secret", nom="Autre", cne="X2", classe=self.classe)
        self.parent = Parent.objects.create(user=User.objects.create_user("parent1", password="x"))
        self.parent.enfants.add(self.eleve)
        Parent.objects.create(user=User.objects.create_user("parent2", password="x")).enfants.add(autre)
        self.client.login(username="parent1", password="x")
        from django.core.cache import cache
        cache.clear()

    def _faux_client(self, texte="جواب Claude", stop="end_turn"):
        from types import SimpleNamespace
        from unittest import mock
        reponse = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=texte)])
        client = mock.MagicMock()
        client.beta.messages.create.return_value = reponse
        return mock.patch("ecole.assistant.anthropic.Anthropic", return_value=client), client

    def poser(self, q):
        return self.client.post("/parent/assistant/", {"message": q}).json()

    def test_bouton_sur_les_pages_parent(self):
        self.assertContains(self.client.get("/parent/"), 'id="assistant-btn"')
        self.assertRedirects(self.client.get("/parent/assistant/"), "/parent/")

    @override_settings(ANTHROPIC_API_KEY="")
    def test_reponses_locales(self):
        r = self.poser("ولدي غاب فين نحط المبرر حتى لا كان pdf")
        self.assertIn("PDF", r["reponse"])
        self.assertEqual(r["liens"][0]["url"], f"/parent/enfants/{self.eleve.pk}/#mobarrir")
        self.assertIn("Hajar: 0", self.poser("شحال من غياب عند بنتي")["reponse"])
        self.assertIn("الرياضيات", self.poser("شنو عندها نهار الاثنين")["reponse"])
        self.assertIn("مسار", self.poser("فين نشوف النقط")["reponse"])
        fr = self.poser("Ma fille était absente, où envoyer le certificat ?")
        self.assertIn("justificatif", fr["reponse"])
        for q in ["شحال من غياب", "ما هي حصص الغد؟"]:
            self.assertNotIn("Secret", self.poser(q)["reponse"])          # ما كيشوفش ولاد الناس
        self.assertIn("لم أفهم", self.poser("شنو رأيك فالماتش")["reponse"])   # بلا ساروت: رسالة المساعدة
        self.assertContains(self.client.get("/parent/"), "Hajar: 0")       # المحادثة كتبقى
        self.client.post("/parent/assistant/", {"effacer": "1"})
        self.assertNotContains(self.client.get("/parent/"), "Hajar: 0")

    @override_settings(ANTHROPIC_API_KEY="test")
    def test_claude_pour_le_reste(self):
        patch, client = self._faux_client()
        with patch:
            self.assertIn("PDF", self.poser("فين نحط المبرر")["reponse"])     # محلي: Claude ما تعيطش
            client.beta.messages.create.assert_not_called()
            self.assertEqual(self.poser("شنو رأيك فالماتش")["reponse"], "جواب Claude")
        kw = client.beta.messages.create.call_args.kwargs
        self.assertEqual((kw["model"], kw["fallbacks"]), ("claude-opus-5-5", "default"))
        self.assertEqual(kw["messages"][0]["role"], "user")
        self.assertTrue(all(set(m) == {"role", "content"} for m in kw["messages"]))
        self.assertIn("Hajar", kw["system"][1]["text"])
        self.assertNotIn("Secret", kw["system"][1]["text"])

    @override_settings(ANTHROPIC_API_KEY="test", ASSISTANT_QUESTIONS_PAR_JOUR=1)
    def test_limite_et_refus(self):
        patch, _ = self._faux_client(texte="", stop="refusal")
        with patch:
            self.assertIn("لم أفهم", self.poser("شنو رأيك فالماتش")["reponse"])
            self.assertEqual(self.client.post("/parent/assistant/", {"message": "?"}).status_code, 429)

    def test_reserve_aux_parents(self):
        User.objects.create_user("admin1", password="x", is_staff=True)
        self.client.login(username="admin1", password="x")
        self.assertEqual(self.client.post("/parent/assistant/", {"message": "?"}).status_code, 302)
        self.assertNotContains(self.client.get("/"), 'id="assistant-btn"')


class PresenceProfsTests(TestCase):
    """الأستاذ ما جاش لحصة ديالو: إشعار للإدارة ولأولياء الأمور، مرة وحدة."""

    def setUp(self):
        from .models import Professeur
        self.jour = date.today()
        self.classe = Classe.objects.create(niveau="1APIC", nom="T-1")
        self.Professeur = Professeur
        self.prof = Professeur.objects.create(user=User.objects.create_user("p1", first_name="Ali", last_name="Prof"),
                                              ppr="P1", empreinte_id=50)
        self.h = Horaire.objects.create(classe=self.classe, jour=self.jour.isoweekday(), debut=time(14), fin=time(15),
                                        matiere="Maths", salle="1", prof=self.prof)
        self.eleve = Eleve.objects.create(prenom="A", nom="B", cne="T1", classe=self.classe)
        self.parent = Parent.objects.create(user=User.objects.create_user("par1", password="x"))
        self.parent.enfants.add(self.eleve)
        # أستاذ آخر حل الباب فالصباح: المؤسسة محلولة اليوم
        self.autre = Professeur.objects.create(user=User.objects.create_user("p2"), ppr="P2")
        from .models import PointageProf
        PointageProf.objects.create(prof=self.autre, date_heure=datetime.combine(self.jour, time(7, 50)))

    def a(self, h, m):
        return datetime.combine(self.jour, time(h, m))

    def test_porte_jamais_ouverte_systeme_eteint(self):
        from .models import PointageProf
        from .presence_profs import verifier_absences_profs
        PointageProf.objects.all().delete()
        self.assertEqual(verifier_absences_profs(self.a(14, 20)), [])
        self.assertFalse(Notification.objects.exists())

    def test_justification_24h(self):
        from .models import AbsenceProf, AlerteProf
        from .presence_profs import alertes_a_justifier, justification, verifier_absences_profs
        verifier_absences_profs(self.a(14, 16))
        al = AlerteProf.objects.get()
        al.cree_le = self.a(14, 16)
        al.save(update_fields=["cree_le"])
        self.assertEqual(justification(al, self.a(18, 0))["etat"], "a_justifier")
        self.assertEqual(justification(al, self.a(14, 16) + timedelta(hours=25))["etat"], "hors_delai")
        self.assertEqual(len(alertes_a_justifier(self.prof, self.a(18, 0))), 1)
        # الأستاذ كيشوف التنبيه فالفضاء ديالو
        self.prof.user.set_password("x")
        self.prof.user.save()
        self.client.login(username="p1", password="x")
        self.assertContains(self.client.get("/prof/"), "24")
        r = self.client.get(f"/prof/absences/?jour={self.jour.isoformat()}")
        self.assertEqual(r.context["form"].initial["date_debut"], self.jour)
        # صيفط المبرر: فالانتظار، ومن بعد مقبول
        ab = AbsenceProf.objects.create(prof=self.prof, date_debut=self.jour, date_fin=self.jour, motif="malade",
                                        fichier="x.pdf", envoye_le=self.a(18, 0))
        self.assertEqual(justification(al, self.a(19, 0))["etat"], "en_attente")
        self.assertFalse(justification(al, self.a(19, 0))["tardif"])
        ab.statut = "refuse"
        ab.save()
        self.assertEqual(justification(al, self.a(19, 0))["etat"], "a_justifier")       # مرفوض: خاصو يبرر

    def test_eleves_pas_absents_si_le_prof_n_est_pas_venu(self):
        from .presence_profs import entree_prof
        from .statistiques import seances_du_jour
        hier = self.jour - timedelta(days=7)
        Horaire.objects.create(classe=self.classe, jour=hier.isoweekday(), debut=time(8), fin=time(9),
                               matiere="SVT", salle="1", prof=self.autre)
        Pointage.objects.create(eleve=Eleve.objects.create(prenom="C", nom="D", cne="T2", classe=self.classe),
                                date_heure=datetime.combine(hier, time(7, 55)))
        from .models import PointageProf
        PointageProf.objects.create(prof=self.autre, date_heure=datetime.combine(hier, time(7, 50)))
        s = seances_du_jour(self.classe, hier, hier + timedelta(days=1))[hier]
        self.assertEqual([d for d, _f, _m in s], [time(8)])          # حصة 14:00 (الأستاذ ما جاش) ما كتحسبش
        entree_prof(self.prof, datetime.combine(hier, time(13, 55)))
        s = seances_du_jour(self.classe, hier, hier + timedelta(days=1))[hier]
        self.assertEqual([d for d, _f, _m in s], [time(8), time(14)])

    def test_absent_notifie_une_fois(self):
        from .presence_profs import verifier_absences_profs
        self.assertEqual(verifier_absences_profs(self.a(14, 10)), [])          # مازال الهامش
        self.assertEqual(len(verifier_absences_profs(self.a(14, 16))), 1)
        self.assertEqual(verifier_absences_profs(self.a(14, 30)), [])          # ما كيتعاودش
        n = Notification.objects.get(parent=self.parent, type="prof_non_arrive")
        self.assertEqual(n.alerte_prof.horaire, self.h)

    def test_present_pas_de_notification(self):
        from .presence_profs import entree_prof, verifier_absences_profs
        entree_prof(self.prof, self.a(13, 50))
        self.assertEqual(verifier_absences_profs(self.a(14, 20)), [])
        self.assertFalse(Notification.objects.filter(type="prof_non_arrive").exists())

    def test_entree_du_matin_ne_compte_pas_pour_l_apres_midi(self):
        from .presence_profs import entree_prof, verifier_absences_profs
        entree_prof(self.prof, self.a(8, 0))
        self.assertEqual(len(verifier_absences_profs(self.a(14, 20))), 1)

    def test_arrive_en_retard(self):
        from .models import AlerteProf
        from .presence_profs import entree_prof, verifier_absences_profs
        verifier_absences_profs(self.a(14, 16))
        entree_prof(self.prof, self.a(14, 25))
        self.assertEqual(AlerteProf.objects.get().arrive_le, time(14, 25))

    def test_vacances_et_absence_acceptee(self):
        from .models import AbsenceProf, Vacance
        from .presence_profs import verifier_absences_profs
        v = Vacance.objects.create(titre="Test", date_debut=self.jour, date_fin=self.jour)
        self.assertEqual(verifier_absences_profs(self.a(14, 20)), [])
        v.delete()
        AbsenceProf.objects.create(prof=self.prof, date_debut=self.jour, date_fin=self.jour, motif="x",
                                   fichier="x.pdf", statut="accepte")
        self.assertEqual(verifier_absences_profs(self.a(14, 20)), [])

    def test_porte_enregistre_le_prof(self):
        import json
        from django.conf import settings
        from .models import PointageProf
        r = self.client.post("/api/pointages/", json.dumps({"empreinte_id": 50}), content_type="application/json",
                             HTTP_X_DEVICE_KEY=settings.CLE_APPAREIL)
        self.assertEqual(r.json()["type"], "prof")
        self.assertEqual(PointageProf.objects.filter(prof=self.prof).count(), 1)

    def test_pages(self):
        from .models import Vacance
        Vacance.objects.create(titre="Fin", date_debut=self.jour, date_fin=self.jour + timedelta(days=3))
        User.objects.create_user("adm", password="x", is_staff=True, is_superuser=True)
        self.client.login(username="adm", password="x")
        for url in ["/presence-profs/", "/vacances/", "/notifications/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.login(username="par1", password="x")
        self.assertContains(self.client.get("/parent/"), "Fin")


class ProcedureAbsencesTests(TestCase):
    """مسطرة الغياب (دليل الحياة المدرسية، ص 98-101). القسم كيقرا 6 أيام فالأسبوع: أسبوع = 6 أيام."""

    def setUp(self):
        from .models import MesureAbsence
        self.Mesure = MesureAbsence
        self.classe = Classe.objects.create(niveau="2APIC", nom="2APIC-9")
        for jour in range(1, 7):
            Horaire.objects.create(classe=self.classe, jour=jour, debut=time(8), fin=time(10), matiere="Maths", salle="1")
            Horaire.objects.create(classe=self.classe, jour=jour, debut=time(14), fin=time(16), matiere="SVT", salle="1")
        self.debut = date(2026, 9, 7)                                      # الإثنين
        self.eleve = Eleve.objects.create(prenom="Ilyas", nom="Test", cne="P1", classe=self.classe,
                                          absences_depuis=self.debut, sexe="M")
        self.temoin = Eleve.objects.create(prenom="Temoin", nom="Test", cne="P2", classe=self.classe,
                                           absences_depuis=self.debut)
        u = User.objects.create_user("pere", password="x")
        self.parent = Parent.objects.create(user=u)
        self.parent.enfants.add(self.eleve)
        self.jours = []
        j = self.debut
        while len(self.jours) < 40:
            if j.isoweekday() != 7:
                self.jours.append(j)
                Pointage.objects.create(eleve=self.temoin, date_heure=datetime.combine(j, time(7, 55)))
            j += timedelta(days=1)

    def present(self, *indices, heure=time(7, 55)):
        for i in indices:
            Pointage.objects.create(eleve=self.eleve, date_heure=datetime.combine(self.jours[i], heure))

    def etapes(self):
        return list(self.Mesure.objects.filter(eleve=self.eleve).order_by("jour", "pk").values_list("etape", flat=True))

    def sync(self, n):
        from .procedure_absences import synchroniser_eleve
        return synchroniser_eleve(self.eleve, self.jours[n])

    def test_semaine_puis_retour_avant_10e_jour(self):
        self.present(*range(8, 20))                                       # غاب 8 أيام ورجع
        self.sync(20)
        self.assertEqual(self.etapes(), ["jour1", "jour2", "recidive", "semaine", "retour_semaine"])
        m = self.Mesure.objects.get(eleve=self.eleve, etape="retour_semaine")
        self.assertEqual((m.points, m.jour, m.jours), (5, self.jours[8], 8))
        self.assertEqual(Notification.objects.filter(parent=self.parent, type="mesure_absence").count(), 5)
        self.sync(20)                                                    # ما كيتعاودوش
        self.assertEqual(self.Mesure.objects.filter(eleve=self.eleve).count(), 5)

    def test_absence_continue_jusqu_a_l_exclusion(self):
        self.sync(30)                                                    # 30 يوم متصلين بلا رجوع
        self.assertEqual(self.etapes(), ["jour1", "jour2", "recidive", "semaine", "deux_semaines",
                                         "trois_semaines", "mois"])
        self.assertEqual(self.Mesure.objects.get(eleve=self.eleve, etape="trois_semaines").jour, self.jours[17])

    def test_retour_apres_deux_semaines_blame(self):
        self.present(*range(13, 20))
        self.sync(20)
        self.assertIn("retour_deux", self.etapes())
        self.assertNotIn("retour_semaine", self.etapes())
        self.assertEqual(self.Mesure.objects.get(eleve=self.eleve, etape="retour_deux").points, 10)

    def test_demi_journees_et_heures_isolees(self):
        self.present(*range(0, 10), heure=time(13, 55))                   # فات الصباح 10 أيام = 5 أيام
        self.sync(10)
        self.assertEqual(self.etapes(), ["jour1", "jour2", "recidive"])
        from .procedure_absences import parcours
        p = parcours(self.eleve, self.jours[10])
        self.assertEqual((p["total"], p["serie"]), (5, 0))               # نص النهار ما كيتحسبش فالأيام المتصلة

    def test_justificatif_accepte_annule_les_etapes_non_faites(self):
        from .parents import decider_justificatif
        self.present(*range(2, 10))
        self.sync(10)
        self.Mesure.objects.filter(etape="jour1").update(fait=True)
        j = Justificatif.objects.create(eleve=self.eleve, parent=self.parent, depuis=self.eleve.absences_depuis,
                                        fichier=SimpleUploadedFile("c.pdf", b"%PDF"),
                                        envoye_le=datetime.combine(self.jours[2], time(9)))
        from .procedure_absences import delai_justificatif
        self.assertEqual(delai_justificatif(j), (2, True))
        decider_justificatif(j, True, None)
        self.assertEqual(self.etapes(), ["jour1"])                       # المنجزة كتبقى فالملف

    def test_pages(self):
        self.client.force_login(User.objects.create_user("admin", password="x", is_staff=True))
        self.sync(30)
        m = self.Mesure.objects.get(eleve=self.eleve, etape="trois_semaines")
        self.assertEqual(self.client.get("/procedure-absences/").status_code, 200)
        r = self.client.get(f"/procedure-absences/{m.pk}/courrier/")
        self.assertContains(r, "رسالة مضمونة")
        self.assertContains(r, "ابنكم")
        r = self.client.post(f"/procedure-absences/{m.pk}/fait/", {"note": "أرسلت"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(self.Mesure.objects.get(pk=m.pk).fait)
        r = self.client.get("/procedure-absences/rapport/?mois=2026-10")
        self.assertEqual(r.status_code, 200)
        # فأكتوبر وصل لـ «mois» (التشطيب): ذكر واحد
        ligne = [x for x in r.context["lignes"] if x["total"]][0]
        self.assertEqual(ligne["cellules"][9:12], [1, 0, 1])
        self.client.force_login(User.objects.create_user("x", password="x"))
        self.assertNotEqual(self.client.get("/procedure-absences/").status_code, 200)
