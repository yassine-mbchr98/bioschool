import flet as ft

import api
import config
from ecrans import session


def ecran_connexion(page: ft.Page, texte=None):
    """الدخول بنفس الحسابات ديال الموقع: الحساب هو اللي كيقرر الفضاء (الإدارة، الأستاذ، ولا ولي الأمر)."""
    utilisateur = ft.TextField(label="اسم المستخدم", prefix_icon=ft.Icons.PERSON, autofocus=True)
    mot_de_passe = ft.TextField(label="كلمة المرور", prefix_icon=ft.Icons.LOCK,
                                password=True, can_reveal_password=True)
    message = ft.Text(texte or "", color=ft.Colors.RED_700, text_align=ft.TextAlign.CENTER)
    bouton = ft.FilledButton(content="دخول", width=300)
    adresse = ft.Text(config.SERVEUR, size=12, color=ft.Colors.GREY_600)

    def entrer(e):
        bouton.disabled = True
        message.value = ""
        page.update()
        try:
            compte = api.connexion(utilisateur.value.strip(), mot_de_passe.value)
        except api.ErreurApi as erreur:
            message.value = str(erreur)
            bouton.disabled = False
            page.update()
            return
        session.sauver(page, compte)                   # المرة الجاية: نيشان للفضاء
        session.ouvrir(page, compte)

    def changer_serveur(e):
        """إلا تبدل العنوان ديال الحاسوب (ipconfig): كنكتبوه هنا بلا ما نعاودو نبنيو التطبيق."""
        champ = ft.TextField(label="عنوان الحاسوب", value=config.SERVEUR, hint_text="http://192.168.1.184:8000",
                             keyboard_type=ft.KeyboardType.URL)

        def valider(ev):
            valeur = champ.value.strip().rstrip("/")
            if not valeur.startswith("http"):
                valeur = "http://" + valeur
            session.sauver_serveur(page, valeur)
            adresse.value = valeur
            page.pop_dialog()
            page.update()

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("عنوان الحاسوب"),
            content=ft.Column([ft.Text("العنوان اللي كيبان فـ ipconfig، مع البورت 8000.", size=13), champ],
                              tight=True, spacing=10),
            actions=[ft.TextButton(content="إلغاء", on_click=lambda ev: page.pop_dialog()),
                     ft.FilledButton(content="حفظ", on_click=valider)]))

    bouton.on_click = entrer
    mot_de_passe.on_submit = entrer

    page.clean()
    page.appbar = None
    page.drawer = None
    page.navigation_bar = None
    page.floating_action_button = None
    page.add(ft.Container(
        content=ft.Column([
            ft.Image(src="icon.png", width=96, height=96),
            ft.Text("BioSchool ID", size=28, weight=ft.FontWeight.BOLD),
            ft.Text("الإدارة، الأساتذة، وأولياء الأمور", color=ft.Colors.GREY_700),
            utilisateur, mot_de_passe, message, bouton,
            ft.TextButton(content="عنوان الحاسوب", icon=ft.Icons.DNS, on_click=changer_serveur), adresse,
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=16, tight=True, scroll=ft.ScrollMode.AUTO,
            width=420),
        padding=30, alignment=ft.Alignment.CENTER, expand=True))
    page.update()
