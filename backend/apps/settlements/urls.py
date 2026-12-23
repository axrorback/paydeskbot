from rest_framework.routers import SimpleRouter

from apps.settlements.views import ShareViewSet

router = SimpleRouter()
router.register("shares", ShareViewSet, basename="share")
urlpatterns = router.urls
