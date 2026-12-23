from django.conf import settings
from django.urls import include, path

from apps.core.views import LivenessView, ReadinessView

api_v1 = [
    path("", include("apps.accounts.urls")),
    path("", include("apps.artists.urls")),
    path("", include("apps.producers.urls")),
    path("", include("apps.services.urls")),
    path("", include("apps.expenses.urls")),
    path("", include("apps.settlements.urls")),
    path("", include("apps.transactions.urls")),
    path("", include("apps.finance.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.audit.urls")),
]

urlpatterns = [
    path("api/v1/", include(api_v1)),
    path("health/live/", LivenessView.as_view()),
    path("health/ready/", ReadinessView.as_view()),
]

if settings.DEBUG:
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    ]
