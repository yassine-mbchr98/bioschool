"""v9.2 — اختبارات صفحة النسخة الاحتياطية: التحميل، والاستبدال، وأن الملف الغالط ما كيمسح والو."""
import json
import os
import tempfile
from datetime import time

from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Classe, Eleve, Horaire, Professeur

MDP = "Mot-de-passe-test-9"


def fichier(contenu, nom="mes_donnees.json"):
    if not isinstance(contenu, bytes):
        contenu = json.dumps(contenu, ensure_ascii=False).encode("utf-8")
    return SimpleUploadedFile(nom, contenu, content_type="application/json")


def dump_comme_en_ligne_de_commande():
    """نفس الأمر اللي كتشغّل الأستاذة فـ cmd (dumpdata ... -o mes_donnees.json)."""
    dossier = tempfile.mkdtemp()
    chemin = os.path.join(dossier, "mes_donnees.json")
    call_command("dumpdata", natural_foreign=True, natural_primary=True,
                 exclude=["contenttypes", "auth.permission", "admin.logentry", "sessions"],
                 indent=2, output=chemin, verbosity=0)
    with open(chemin, "rb") as f:
        contenu = f.read()
    os.remove(chemin)
    os.rmdir(dossier)
    return contenu


class SauvegardeTests(TestCase):
    def creer_vraies_donnees(self):
        """المعطيات ديال الحاسوب: المديرة، أستاذ، قسم، تلميذ، حصة، ومجموعة فيها صلاحية."""
        ikram = User.objects.create_user("ikram", password=MDP, is_staff=True, is_superuser=True, first_name="إكرام")
        u = User.objects.create_user("prof.vrai", password=MDP, first_name="أستاذ")
        prof = Professeur.objects.create(user=u, ppr="PPR-VRAI-1", empreinte_id=7)
        classe = Classe.objects.create(niveau="2APIC", nom="2APIC-VRAI")
        Eleve.objects.create(prenom="ريان", nom="تلميذ", cne="CNE-VRAI-1", classe=classe, empreinte_id=3)
        Horaire.objects.create(classe=classe, jour=1, debut=time(8), fin=time(10), matiere="المعلوميات", prof=prof, salle="12")
        g = Group.objects.create(name="مجموعة")
        g.permissions.add(Permission.objects.get(codename="view_eleve"))
        ikram.groups.add(g)

    def remplacer_par_demo(self):
        """الموقع فالأنترنيت: معطيات وهمية ومدير آخر."""
        Horaire.objects.all().delete()
        Eleve.objects.all().delete()
        Classe.objects.all().delete()
        Professeur.objects.all().delete()
        User.objects.all().delete()
        Group.objects.all().delete()
        User.objects.create_user("admin.railway", password=MDP, is_staff=True, is_superuser=True)
        u = User.objects.create_user("prof.benali", password=MDP)
        Professeur.objects.create(user=u, ppr="PPR-DEMO")
        c = Classe.objects.create(niveau="1APIC", nom="1APIC-DEMO")
        for i in range(5):
            Eleve.objects.create(prenom="وهمي", nom=str(i), cne=f"DEMO-{i}", classe=c)

    def etat(self):
        return (sorted(User.objects.values_list("username", flat=True)), sorted(Classe.objects.values_list("nom", flat=True)),
                Eleve.objects.count(), Horaire.objects.count())

    # ---------- الدخول للصفحة ----------
    def test_page_reservee_au_superuser(self):
        url = reverse("sauvegarde")
        self.assertEqual(self.client.get(url).status_code, 302)                       # بلا دخول
        User.objects.create_user("staff", password=MDP, is_staff=True)                 # إدارة ماشي superuser
        self.client.login(username="staff", password=MDP)
        r = self.client.get(url, follow=True)
        self.assertEqual(r.redirect_chain[0][0], reverse("tableau_de_bord"))
        self.assertContains(r, "هذه الصفحة للمدير الرئيسي (superuser) فقط.")
        self.assertEqual(self.client.get(reverse("sauvegarde_exporter")).status_code, 302)
        r = self.client.post(reverse("sauvegarde_importer"), {"confirmer": "oui", "fichier": fichier([])})
        self.assertEqual(r.status_code, 302)
        User.objects.create_user("chef", password=MDP, is_staff=True, is_superuser=True)
        self.client.login(username="chef", password=MDP)
        r = self.client.get(url)
        self.assertContains(r, "استبدال كل المعطيات")
        self.assertContains(self.client.get(reverse("tableau_de_bord")), reverse("sauvegarde"))   # الرابط فالقائمة

    def test_lien_absent_pour_admin_simple(self):
        User.objects.create_user("staff", password=MDP, is_staff=True)
        self.client.login(username="staff", password=MDP)
        self.assertNotContains(self.client.get(reverse("tableau_de_bord")), reverse("sauvegarde"))

    # ---------- التحميل ثم الاستبدال ----------
    def test_export_de_la_page_puis_import(self):
        self.creer_vraies_donnees()
        self.client.login(username="ikram", password=MDP)
        r = self.client.get(reverse("sauvegarde_exporter"))
        self.assertEqual(r["Content-Type"], "application/json; charset=utf-8")
        self.assertIn("attachment;", r["Content-Disposition"])
        contenu = r.content
        modeles = {o["model"] for o in json.loads(contenu)}
        self.assertTrue({"auth.user", "ecole.eleve", "ecole.classe", "ecole.horaire", "ecole.professeur"} <= modeles)
        self.assertFalse(modeles & {"contenttypes.contenttype", "auth.permission", "sessions.session"})
        self.verifier_import(contenu)

    def test_import_du_fichier_fait_en_ligne_de_commande(self):
        self.creer_vraies_donnees()
        contenu = dump_comme_en_ligne_de_commande()
        self.verifier_import(contenu)

    def test_fichier_avec_bom(self):
        self.creer_vraies_donnees()
        self.verifier_import(b"\xef\xbb\xbf" + dump_comme_en_ligne_de_commande())

    def verifier_import(self, contenu):
        vrai = self.etat()
        self.remplacer_par_demo()
        self.assertNotEqual(self.etat(), vrai)
        self.client.login(username="admin.railway", password=MDP)
        r = self.client.post(reverse("sauvegarde_importer"), {"confirmer": "oui", "fichier": fichier(contenu)}, follow=True)
        self.assertEqual(self.etat(), vrai)                                             # المعطيات ديال الحاسوب
        self.assertFalse(User.objects.filter(username="admin.railway").exists())
        self.assertContains(r, "تم استبدال المعطيات بنجاح")                              # كيبان فصفحة الدخول
        self.assertEqual(self.client.get(reverse("sauvegarde")).status_code, 302)      # تخرج
        # الدخول بحساب الحاسوب وبنفس كلمة المرور
        self.assertTrue(self.client.login(username="ikram", password=MDP))
        self.assertEqual(self.client.get(reverse("sauvegarde")).status_code, 200)
        ikram = User.objects.get(username="ikram")
        self.assertTrue(ikram.has_perm("ecole.view_eleve"))                            # الصلاحيات رجعو
        h = Horaire.objects.get()
        self.assertEqual((h.prof.user.username, h.classe.nom), ("prof.vrai", "2APIC-VRAI"))
        e = Eleve.objects.get()
        self.assertEqual((e.empreinte_id, e.classe.nom), (3, "2APIC-VRAI"))           # رقم البصمة كيبقى
        self.assertEqual(Professeur.objects.get().empreinte_id, 7)
        self.assertTrue(Eleve.objects.get().code_pin)
        # إضافة تلميذ جديد من بعد (الأرقام ما كتتصادمش)
        Eleve.objects.create(prenom="جديد", nom="ج", cne="CNE-NOUV", classe=e.classe)
        User.objects.create_user("nouveau", password=MDP)

    # ---------- الملفات المرفوضة: ما كيتمسح والو ----------
    def poster_et_verifier_rien_ne_change(self, donnees, message, confirmer="oui"):
        self.remplacer_par_demo()
        avant = self.etat()
        self.client.login(username="admin.railway", password=MDP)
        post = {"fichier": fichier(donnees)}
        if confirmer:
            post["confirmer"] = confirmer
        r = self.client.post(reverse("sauvegarde_importer"), post, follow=True)
        self.assertContains(r, message)
        self.assertEqual(self.etat(), avant)
        self.assertEqual(self.client.get(reverse("sauvegarde")).status_code, 200)       # مازال داخل

    def test_sans_confirmation(self):
        self.creer_vraies_donnees()
        self.poster_et_verifier_rien_ne_change(dump_comme_en_ligne_de_commande(), "يجب التأكيد أولاً", confirmer=None)

    def test_pas_du_json(self):
        self.poster_et_verifier_rien_ne_change(b"ceci n'est pas du json", "ليس نسخة احتياطية صحيحة")

    def test_sans_superuser(self):
        donnees = [{"model": "auth.user", "fields": {"username": "x", "password": "!", "is_superuser": False}}]
        self.poster_et_verifier_rien_ne_change(donnees, "لا يحتوي على حساب مدير")

    def test_modele_inconnu(self):
        donnees = [{"model": "ecole.nexistepas", "fields": {}},
                   {"model": "auth.user", "fields": {"username": "x", "password": "!", "is_superuser": True}}]
        self.poster_et_verifier_rien_ne_change(donnees, "لا يعرفها هذا الموقع")

    def test_fichier_qui_casse_au_milieu_ne_change_rien(self):
        """تلميذ فقسم ما كاينش: كيتمسح كلشي ومن بعد كيطيح التحميل → كلشي خاصو يرجع كيف كان."""
        donnees = [
            {"model": "auth.user", "fields": {"username": "ikram", "password": "!", "is_superuser": True, "is_staff": True}},
            {"model": "ecole.classe", "pk": 1, "fields": {"niveau": "2APIC", "nom": "2APIC-1"}},
            {"model": "ecole.eleve", "pk": 1, "fields": {"prenom": "أ", "nom": "ب", "cne": "C1", "classe": 999,
                                                       "absences_depuis": "2026-09-01", "code_pin": "123456"}},
        ]
        self.poster_et_verifier_rien_ne_change(donnees, "لم يتم الاستبدال، والمعطيات الحالية لم تتغير")

    def test_champ_invalide_ne_change_rien(self):
        donnees = [
            {"model": "auth.user", "fields": {"username": "ikram", "password": "!", "is_superuser": True}},
            {"model": "ecole.classe", "pk": 1, "fields": {"niveau": "2APIC", "nom": "2APIC-1"}},
            {"model": "ecole.eleve", "pk": 1, "fields": {"prenom": "أ", "nom": "ب", "cne": "C1", "classe": 1,
                                                       "absences_depuis": "pas-une-date"}},
        ]
        self.poster_et_verifier_rien_ne_change(donnees, "لم يتم الاستبدال")

    def test_page_en_francais(self):
        User.objects.create_user("chef", password=MDP, is_staff=True, is_superuser=True)
        self.client.login(username="chef", password=MDP)
        self.client.cookies.load({settings.LANGUAGE_COOKIE_NAME: "fr"})
        r = self.client.get(reverse("sauvegarde"))
        for texte in ["Sauvegarde et transfert des données", "Remplacer toutes les données", "Taille maximale : 30 Mo.",
                      "Je comprends que toutes les données actuelles"]:
            self.assertContains(r, texte)
        r = self.client.post(reverse("sauvegarde_importer"), {"fichier": fichier(b"x")}, follow=True)
        self.assertContains(r, "Confirmez d’abord")
