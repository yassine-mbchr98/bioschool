import secrets

from django.db import migrations, models


def donner_pins_profs(apps, schema_editor):
    """كل أستاذ كياخد رمز سري عشوائي من 6 أرقام، ما عندو حتى تلميذ ولا أستاذ آخر."""
    Eleve = apps.get_model("ecole", "Eleve")
    Professeur = apps.get_model("ecole", "Professeur")
    pris = set(Eleve.objects.exclude(code_pin=None).values_list("code_pin", flat=True))
    pris |= set(Professeur.objects.exclude(code_pin=None).values_list("code_pin", flat=True))
    for prof in Professeur.objects.filter(code_pin=None):
        pin = f"{secrets.randbelow(10 ** 6):06d}"
        while pin in pris:
            pin = f"{secrets.randbelow(10 ** 6):06d}"
        pris.add(pin)
        prof.code_pin = pin
        prof.save(update_fields=["code_pin"])


class Migration(migrations.Migration):

    dependencies = [
        ("ecole", "0008_code_pin"),
    ]

    operations = [
        migrations.AddField(
            model_name="professeur",
            name="code_pin",
            field=models.CharField(
                blank=True,
                max_length=6,
                null=True,
                unique=True,
                verbose_name="الرمز السري",
            ),
        ),
        migrations.RunPython(donner_pins_profs, migrations.RunPython.noop),
    ]
