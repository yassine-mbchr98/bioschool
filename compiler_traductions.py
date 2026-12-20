"""كيحول locale/fr/LC_MESSAGES/django.po لـ django.mo (بلا ما تحتاجو gettext)."""
import polib

po = polib.pofile("locale/fr/LC_MESSAGES/django.po")
po.save_as_mofile("locale/fr/LC_MESSAGES/django.mo")
print("OK:", len(po.translated_entries()), "traductions")
