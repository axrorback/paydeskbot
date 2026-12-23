from rest_framework.routers import SimpleRouter

from apps.producers.views import ProducerViewSet

router = SimpleRouter()
router.register("producers", ProducerViewSet, basename="producer")
urlpatterns = router.urls
