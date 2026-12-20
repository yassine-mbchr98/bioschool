from django.contrib import admin

from .models import (AbsenceProf, Classe, DemandeRetard, Eleve, Horaire, Justificatif, Notification, Parent,
                     Pointage, Professeur)

admin.site.register([Classe, Eleve, Professeur, Horaire, Pointage, DemandeRetard, Parent, Notification, Justificatif,
                     AbsenceProf])
