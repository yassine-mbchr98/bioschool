import flet as ft

from ecrans import session
from ecrans.connexion import ecran_connexion


async def main(page: ft.Page):
    page.title = "BioSchool ID"
    page.rtl = True                                    # من اليمين لليسار
    page.fonts = {"Plex": "fonts/IBMPlexSansArabic-Regular.ttf"}
    page.theme = ft.Theme(color_scheme_seed="#1C74DB", font_family="Plex",
                          color_scheme=ft.ColorScheme(primary="#1C74DB"))     # الأزرق ديال BioSchool ID
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F2F5FA"
    page.padding = 0
    session.preparer(page)
    compte = await session.lire(page)                  # الدخول المحفوظ فالتيليفون
    if compte:
        session.ouvrir(page, compte)
    else:
        ecran_connexion(page)


ft.run(main)
