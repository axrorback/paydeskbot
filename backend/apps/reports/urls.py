from django.urls import path

from apps.reports import views

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view()),
    path("reports/", views.ReportView.as_view()),
    path("reports/export/", views.ReportExportView.as_view()),
]
