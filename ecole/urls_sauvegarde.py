"""v9.2 — صفحات النسخة الاحتياطية (المدير فقط). كتتزاد فـ config/urls.py بسطر واحد:
    path("sauvegarde/", include("ecole.urls_sauvegarde")),
"""
from django.urls import path

from . import views_sauvegarde

urlpatterns = [
    path("", views_sauvegarde.sauvegarde, name="sauvegarde"),
    path("exporter/", views_sauvegarde.exporter, name="sauvegarde_exporter"),
    path("importer/", views_sauvegarde.importer, name="sauvegarde_importer"),
]
