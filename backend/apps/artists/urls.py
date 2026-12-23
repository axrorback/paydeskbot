from rest_framework.routers import SimpleRouter

from apps.artists.views import ArtistViewSet

router = SimpleRouter()
router.register("artists", ArtistViewSet, basename="artist")
urlpatterns = router.urls
