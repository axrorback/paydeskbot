from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.accounts import views

router = SimpleRouter()
router.register("users", views.UserViewSet, basename="user")

urlpatterns = [
    path("auth/telegram/", views.TelegramLoginView.as_view()),
    path("auth/web/", views.WebLoginView.as_view()),
    path("auth/session/", views.SessionView.as_view()),
    path("auth/2fa/setup/", views.TwoFactorSetupView.as_view()),
    path("auth/2fa/verify/", views.TwoFactorVerifyView.as_view()),
    path("me/", views.MeView.as_view()),
    path("capabilities/", views.CapabilityListView.as_view()),
    *router.urls,
]
